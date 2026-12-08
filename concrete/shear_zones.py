"""One-, two-, or three-zone stirrup *learning* layouts for beam shear.

Zones run independently from each support face toward the midpoint of each
span; in continuous beams the two halves need not have matching spacing.
This is NOT a construction schedule: no anchorage, support/congestion,
bar-curtailment, first-bar code approval, or serviceability checks are made.
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from math import ceil, isfinite

from .aci318 import REBAR
from .beam_shear import BeamEnvelope
from .shear import (
    ShearSection, ShearResult, required_vs, shear_analysis,
    spacing_limits, transverse_leg_separation,
)


@dataclass(frozen=True)
class StirrupZone:
    span_number: int
    side: str  # "Left" or "Right" support, from which the zone is numbered
    number: int  # 1 nearest support; 2 or 3 toward midpoint
    start_ft: float  # local ascending coordinate from left support center
    end_ft: float
    bar: str
    legs: int
    spacing_in: float  # chosen nominal max longitudinal center-to-center spacing
    demand_kip: float
    capacity_kip: float
    along_limit_in: float
    across_limit_in: float
    leg_gap_in: float
    positions_ft: tuple[float, ...]  # stirrups credited to this zone; transitions shared

    @property
    def label(self) -> str:
        return f"{self.legs}-leg {self.bar} @ {self.spacing_in:g} in"


@dataclass(frozen=True)
class ZonedSpanLayout:
    span_number: int
    length_ft: float
    face_offset_in: float
    bar: str
    legs: int
    zones_per_half: int
    zones: tuple[StirrupZone, ...]
    positions_ft: tuple[float, ...]  # unique physical stirrup locations

    @property
    def count(self) -> int:
        return len(self.positions_ft)

    @property
    def distinct_spacings(self) -> tuple[float, ...]:
        return tuple(sorted({z.spacing_in for z in self.zones}))


def _max_spacing(section: ShearSection, bar: str, legs: int, cover: float,
                 demand_kip: float, branch: str, increment: float) -> tuple[float, ShearResult, float, float, float] | None:
    """Largest rounded-down spacing meeting selected sectional ACI teaching checks."""
    diameter, area = REBAR[bar]
    av = legs * area
    v_required, vc = required_vs(section, demand_kip, branch)
    along, across = spacing_limits(section, v_required)
    leg_gap = transverse_leg_separation(section.bw, cover, diameter, legs)
    if leg_gap > across + 1e-9:
        return None
    # ACI upper bound limits Vu even with arbitrarily close stirrups.
    upper_strength = .75 * (vc + 8 * (section.fc * 1000)**.5 * section.bw * section.d / 1000)
    if demand_kip > upper_strength + 1e-8:
        return None
    ratio = max(section.min_av_over_s, v_required / (section.fyt * section.d))
    max_s = min(along, av / ratio)
    rounded = int((max_s + 1e-10) / increment) * increment
    if rounded < 2.0 - 1e-9:
        return None
    r = shear_analysis(section, av, rounded, branch)
    if not (r.has_minimum_stirrups and r.phi_vn + 1e-8 >= demand_kip and
            r.section_limit + 1e-8 >= demand_kip):
        return None
    return rounded, r, along, across, leg_gap


def _sample_half(env: BeamEnvelope, span: int, side: str, face_ft: float,
                 d_ft: float, check_at_d: bool, points: int = 96) -> tuple[list[float], list[float]]:
    """Sample distance from support face toward midpoint; apply §9.4.3.2 shortcut only if confirmed."""
    length = env.spans[span]
    half_length = length / 2 - face_ft
    if half_length <= (d_ft if check_at_d else 0.0):
        raise ValueError("Support-face/d-section geometry is not within the span's half-length.")
    ds = [half_length * i / points for i in range(points + 1)]
    demands = []
    for delta in ds:
        inward = face_ft + (max(delta, d_ft) if check_at_d else delta)
        x = inward if side == "Left" else length - inward
        demands.append(float(env.magnitude_at(span, x)))
    return ds, demands


def _half_zones(env: BeamEnvelope, span: int, side: str,
                section: ShearSection, bar: str, legs: int, cover: float,
                face_ft: float, at_d: bool, branch: str,
                n_zones: int, increment: float):
    """Choose zone boundaries on a transparent 12-cell grid.

    Among valid candidates, minimize a simple sum(length / spacing) teaching
    indicator. This is NOT material optimization; discrete anchorage, geometry,
    labor, constructability, and first-stirrup detailing are excluded.
    Preference is given to nondecreasing spacing away from each support.
    """
    offsets, demands = _sample_half(env, span, side, face_ft,
                                     section.d / 12, at_d)
    length_half = offsets[-1]
    n_cells = 12
    samples_per_cell = (len(offsets) - 1) // n_cells
    pre = {}
    for i in range(n_cells):
        for j in range(i+1,n_cells+1):
            demand = max(demands[i*samples_per_cell:j*samples_per_cell+1])
            pre[i,j] = (demand, _max_spacing(section,bar,legs,cover,demand,branch,increment))
    candidates = []
    for splits in combinations(range(1,n_cells),n_zones-1):
        edges = (0,*splits,n_cells)
        # Avoid impractically tiny zones in the teaching sketches.
        if any(b-a < 2 for a,b in zip(edges,edges[1:])):
            continue
        choices=[pre[a,b] for a,b in zip(edges,edges[1:])]
        if any(option is None for demand,option in choices):
            continue
        pitches=[option[0] for demand,option in choices]
        nondecreasing=all(a<=b+1e-9 for a,b in zip(pitches,pitches[1:]))
        if not nondecreasing:
            continue
        steel_indicator=sum((b-a)*length_half/n_cells / option[0]
                             for (a,b),(demand,option) in zip(zip(edges,edges[1:]),choices))
        distinct=len(set(pitches))
        # Tiny preference for seeing genuinely different spacings if they are
        # economically similar; do not force arbitrary or noncompliant gaps.
        objective=steel_indicator + .02 * (n_zones-distinct)
        candidates.append((objective,edges,choices))
    if not candidates:
        raise ValueError(f"No feasible {n_zones}-zone layout for span {span+1}, {side.lower()} support. "
                         "Try fewer zones, larger stirrups, or revise geometry and demand.")
    _, edges, choices = min(candidates, key=lambda z:z[0])
    distance_edges=[face_ft + length_half*k/n_cells for k in edges]
    # Ensure a first/last stirrup no farther than half the local maximum
    # chosen spacing from the adjacent support face (illustrative convention).
    first_spacing=choices[0][1][0]/12
    first=face_ft + min(first_spacing/2, (distance_edges[1]-face_ft)/2)
    along=[first]
    assigned=[]
    for idx,((start,end),(demand,option)) in enumerate(zip(zip(distance_edges,distance_edges[1:]),choices)):
        spacing, res, lim_along, lim_across, leg_gap=option
        start_bar=along[-1]
        count=max(1,ceil((end-start_bar)*12/spacing-1e-10))
        step=(end-start_bar)/count
        region=[start_bar+step*i for i in range(1,count+1)]
        along.extend(region)
        # Shared transition endpoints are credited in neighboring zones.
        credited=tuple([start_bar]+region)
        xa,xb=(start,end) if side=="Left" else (env.spans[span]-end,env.spans[span]-start)
        positions=credited if side=="Left" else tuple(env.spans[span]-x for x in credited)
        zone=StirrupZone(span+1,side,idx+1,xa,xb,bar,legs,spacing,demand,res.phi_vn,
                         lim_along,lim_across,leg_gap,positions)
        assigned.append(zone)
    # All positions in the half are ordered away from the support.
    positions=tuple(along if side=="Left" else [env.spans[span]-x for x in along])
    return assigned,positions


def design_zoned_span(env: BeamEnvelope, span_index: int,
                      section: ShearSection, bar: str, legs: int,
                      cover: float, face_offset_in: float,
                      use_d_section: bool, minimum_branch: str='a',
                      zones_per_half: int=2, increment: float=.5) -> ZonedSpanLayout:
    """Illustrative up-to-3 support-to-midspan spacing zones in each half-span."""
    if not 0 <= span_index < env.nspans:
        raise ValueError("Invalid span index.")
    if zones_per_half not in (1,2,3):
        raise ValueError("Select one, two, or three zones per half span.")
    if minimum_branch not in ('a','b') or bar not in ('#3','#4','#5'):
        raise ValueError("Unsupported stirrup bar or Vc branch.")
    if not (2<=legs<=6 and isfinite(cover) and cover>=0 and
            isfinite(face_offset_in) and face_offset_in>=0 and increment>0):
        raise ValueError("Invalid stirrup geometry or spacing increment.")
    face=face_offset_in/12
    length=env.spans[span_index]
    all_zones=[];all_pos=[]
    for side in ('Left','Right'):
        zones,points=_half_zones(env,span_index,side,section,bar,legs,
                                 cover,face,use_d_section,minimum_branch,
                                 zones_per_half,increment)
        all_zones.extend(zones)
        all_pos.extend(points)
    # The midpoint is the common endpoint of the two half layouts.
    positions=tuple(sorted({round(x,9) for x in all_pos}))
    return ZonedSpanLayout(span_index+1,length,face_offset_in,bar,legs,
                           zones_per_half,tuple(all_zones),positions)