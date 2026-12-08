"""Transparent ACI 318-19 sectional one-way shear *teaching* calculations.

Nonprestressed, prismatic beam, vertical bar stirrups, US customary units.
For educational visualization only; NOT a construction-ready design engine.
Code references: Tables 22.5.5.1, 9.7.6.2.2, 21.2.1; §§9.6.3, 22.5.1.2.
"""
from dataclasses import dataclass
from math import sqrt, floor, isfinite
from .aci318 import REBAR

PHI = 0.75


@dataclass(frozen=True)
class ShearSection:
    bw: float = 12.0  # in
    h: float = 23.0  # in
    d: float = 20.0  # in
    as_long: float = 3.0  # in² (effective tension-side longitudinal bars)
    fc: float = 4.0  # ksi
    fyt: float = 60.0  # ksi stirrup yield strength (ordinary bars <= 60 ksi)
    lam: float = 1.0  # lambda for lightweight concrete
    nu: float = 0.0  # kip compression positive; assumed concurrent with Vu

    def __post_init__(self):
        inputs = (self.bw, self.h, self.d, self.as_long, self.fc, self.fyt, self.lam, self.nu)
        if not all(isfinite(x) for x in inputs):
            raise ValueError('All sectional inputs must be finite.')
        if not (self.bw > 0 and self.h > self.d > 0 and self.as_long > 0):
            raise ValueError('Require bw > 0, h > d > 0 and As > 0.')
        if not (2.5 <= self.fc <= 10.0):
            raise ValueError("For this limited ACI tutorial, 2.5 <= f'c <= 10 ksi.")
        if not (0 < self.fyt <= 60.0):
            raise ValueError('Ordinary shear reinforcing bars must use 0 < fyt <= 60 ksi.')
        if not (0.5 <= self.lam <= 1.0):
            raise ValueError('Lightweight concrete factor must be 0.5–1.0.')

    @property
    def rho(self):
        return self.as_long / (self.bw * self.d)

    @property
    def ag(self):
        return self.bw * self.h  # rectangular gross area; T sections out of scope

    @property
    def lambda_s(self):
        return min(1.0, sqrt(2.0 / (1.0 + self.d / 10.0)))

    @property
    def min_av_over_s(self):
        root = sqrt(self.fc * 1000.0)
        return max(0.75 * root, 50.0) * self.bw / (self.fyt * 1000.0)

    @property
    def trigger_kip(self):
        """Ordinary beam requirement for Av,min unless permitted exception applies."""
        return PHI * self.lam * sqrt(self.fc * 1000) * self.bw * self.d / 1000.0


@dataclass(frozen=True)
class ShearResult:
    vc: float  # kip
    vs: float  # kip
    vn: float  # kip
    phi_vn: float  # kip
    vc_branch: str
    has_minimum_stirrups: bool
    min_av_over_s: float
    actual_av_over_s: float
    rho: float
    lambda_s: float
    section_limit: float  # kip φ(Vc+8sqrt(fc)bw d), no lambda in +8 term



def concrete_shear(section: ShearSection, av_over_s: float = 0.0,
                   minimum_branch: str = 'a') -> tuple[float, str]:
    """Nominal Vc (kip). Table 22.5.5.1 (a)/(b)/(c).

    Chosen (a) or (b) only when Av/s >= Av,min/s; otherwise (c).
    fc<=10 ksi confines sqrt(fc') to <=100 psi^0.5 without higher-fc exceptions.
    """
    if not isfinite(av_over_s) or av_over_s < 0:
        raise ValueError('Av/s must be nonnegative and finite.')
    if minimum_branch not in ('a', 'b'):
        raise ValueError('Select concrete equation a or b.')
    fcpsi = section.fc * 1000.0
    root = sqrt(fcpsi)
    n = min(section.nu * 1000.0 / (6.0 * section.ag), .05 * fcpsi)
    rho_cuberoot = section.rho ** (1.0/3.0)
    has_min = av_over_s + 1e-12 >= section.min_av_over_s
    if not has_min:
        coefficient = 8.0 * section.lambda_s * section.lam * rho_cuberoot * root
        branch = 'c · below minimum shear reinforcement'
    elif minimum_branch == 'a':
        coefficient = 2.0 * section.lam * root
        branch = 'a · minimum shear reinforcement provided'
    else:
        coefficient = 8.0 * section.lam * rho_cuberoot * root
        branch = 'b · minimum shear reinforcement provided'
    vc_psi_in2 = max(0.0, coefficient + n) * section.bw * section.d
    cap_lb = 5.0 * section.lam * root * section.bw * section.d
    return min(vc_psi_in2, cap_lb) / 1000.0, branch


def shear_analysis(section: ShearSection, av: float = 0.0, spacing: float = 0.0,
                   minimum_branch: str = 'a') -> ShearResult:
    """Evaluate supplied stirrups at one section; no anchorage or support checks."""
    if av < 0 or not isfinite(av) or not isfinite(spacing):
        raise ValueError('Invalid stirrup area or spacing.')
    if av > 0 and spacing <= 0:
        raise ValueError('Positive stirrup area requires positive spacing.')
    avs = av / spacing if av > 0 else 0.0
    vc, branch = concrete_shear(section, avs, minimum_branch)
    vs = avs * section.fyt * section.d  # (in²/in)·(kip/in²)·in = kip
    sect_limit = PHI * (vc + 8.0 * sqrt(section.fc * 1000) * section.bw * section.d / 1000.0)
    return ShearResult(
        vc=vc, vs=vs, vn=vc + vs, phi_vn=PHI * (vc + vs),
        vc_branch=branch, has_minimum_stirrups=avs + 1e-12 >= section.min_av_over_s,
        min_av_over_s=section.min_av_over_s, actual_av_over_s=avs,
        rho=section.rho, lambda_s=section.lambda_s, section_limit=sect_limit,
    )


def no_stirrups_allowed(section: ShearSection, vu: float) -> tuple[bool, ShearResult]:
    """Ordinary-beam two tests; exceptions to minimum reinforcement not modeled."""
    r = shear_analysis(section)
    return (abs(vu) <= r.phi_vn + 1e-8 and abs(vu) <= section.trigger_kip + 1e-8), r


def required_vs(section: ShearSection, vu: float, minimum_branch: str = 'a') -> tuple[float, float]:
    """Required nominal steel strength (kip), assuming at least minimum stirrups."""
    vc, _ = concrete_shear(section, section.min_av_over_s, minimum_branch)
    return max(0.0, abs(vu) / PHI - vc), vc


def spacing_limits(section: ShearSection, vs_required: float) -> tuple[float, float]:
    """Table 9.7.6.2.2: along beam and transverse between legs (in)."""
    threshold = 4.0 * sqrt(section.fc * 1000) * section.bw * section.d / 1000.0
    if vs_required <= threshold + 1e-10:
        return min(section.d / 2, 24.0), min(section.d, 24.0)
    return min(section.d / 4, 12.0), min(section.d / 2, 12.0)


def transverse_leg_separation(bw: float, cover: float, stirrup_diameter: float,
                               nlegs: int) -> float:
    """Approximate maximum adjacent leg-center separation for equally spaced legs."""
    if nlegs < 2 or cover < 0 or stirrup_diameter <= 0 or bw <= 2*cover+stirrup_diameter:
        raise ValueError('Impossible transverse leg geometry.')
    return (bw - 2 * cover - stirrup_diameter) / (nlegs - 1)


@dataclass(frozen=True)
class StirrupOption:
    bar: str
    legs: int
    spacing: float
    av: float
    strength_spacing_limit: float
    along_limit: float
    across_limit: float
    transverse_spacing: float
    result: ShearResult

    @property
    def label(self):
        return f'{self.legs}-leg {self.bar} @ {self.spacing:g} in.'

    @property
    def steel_per_foot(self):
        return self.av * 12 / self.spacing  # in² per ft (indicator only)


def stirrup_options(section: ShearSection, vu: float, cover: float = 1.5,
                    min_spacing: float = 2.0, increment: float = 0.5,
                    minimum_branch: str = 'a') -> list[StirrupOption]:
    """Illustrative single-zone options only; excludes hooks, cutoffs, and zones."""
    if not (cover >= 0 and min_spacing > 0 and increment > 0):
        raise ValueError('Invalid detailing inputs.')
    vreq, vc = required_vs(section, vu, minimum_branch)
    section_limit = PHI * (vc + 8*sqrt(section.fc*1000)*section.bw*section.d/1000)
    if abs(vu) > section_limit + 1e-8:
        return []  # section too small: adding stirrups does not fix it
    along, across = spacing_limits(section, vreq)
    out=[]
    for size in ('#3','#4','#5'):
        db, a = REBAR[size]
        for legs in range(2,7):
            try:
                transverse = transverse_leg_separation(section.bw, cover, db, legs)
            except ValueError:
                continue
            if transverse > across + 1e-8:
                continue
            av=legs*a
            target = max(section.min_av_over_s, vreq/(section.fyt*section.d))
            s_strength = av / target
            max_s = min(s_strength, along)
            s = floor((max_s + 1e-10)/increment)*increment
            if s < min_spacing:
                continue
            r=shear_analysis(section,av,s,minimum_branch)
            if (r.phi_vn+1e-8>=abs(vu) and r.has_minimum_stirrups
                  and r.section_limit+1e-8>=abs(vu)):
                out.append(StirrupOption(size,legs,s,av,s_strength,along,across,transverse,r))
    return sorted(out,key=lambda z:(z.steel_per_foot,-z.spacing,z.legs))