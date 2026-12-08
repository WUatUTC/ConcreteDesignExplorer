"""Regression tests for instructional 1/2/3-zone shear-stirrup arrangements."""
import ast
from pathlib import Path

import pytest

from concrete.beam_shear import beam_envelope
from concrete.shear import ShearSection, shear_analysis, spacing_limits, required_vs
from concrete.shear_visuals import shear_envelope_figure, zoned_reinforcement_elevation_figure
from concrete.shear_zones import design_zoned_span
from concrete.aci318 import REBAR


@pytest.fixture
def lecture():
    section = ShearSection(bw=12, h=27, d=23.5, as_long=3, fc=4, fyt=40)
    env = beam_envelope([30], [1.3], [1.6], live_load_method='influence-line')
    return env, section


def _build(env, section, zones=3, bar='#3', legs=2, at_d=True, span=0):
    return design_zoned_span(env, span, section, bar, legs, 1.5, 3,
                            at_d, zones_per_half=zones)


def test_selectable_one_two_three_zones_and_increasing_spacing(lecture):
    env, section = lecture
    distinct = {}
    for n in (1, 2, 3):
        layout = _build(env, section, zones=n)
        assert layout.zones_per_half == n
        assert len(layout.zones) == 2*n
        assert layout.zones[0].start_ft == pytest.approx(3/12)
        assert layout.zones[n-1].end_ft == pytest.approx(15)
        assert layout.zones[n].end_ft == pytest.approx(30-3/12)
        assert layout.zones[-1].start_ft == pytest.approx(15)
        pitches = [z.spacing_in for z in layout.zones[:n]]
        assert pitches == sorted(pitches)
        distinct[n] = pitches
    assert distinct[1] == [5.5]
    assert distinct[2] == [5.5, 11.5]
    assert distinct[3] == [5.5, 7.5, 11.5]


def test_zone_strength_aci_spacing_and_every_selected_demand(lecture):
    env, section=lecture
    layout=_build(env,section,zones=3)
    for z in layout.zones:
        r = shear_analysis(section,z.legs*REBAR[z.bar][1],z.spacing_in)
        required,_ = required_vs(section,z.demand_kip)
        along,across=spacing_limits(section,required)
        assert r.phi_vn + 1e-8 >= z.demand_kip
        assert r.has_minimum_stirrups
        assert r.section_limit + 1e-8 >= z.demand_kip
        assert z.spacing_in <= along+1e-8
        assert z.leg_gap_in <= across+1e-8
        assert z.capacity_kip==pytest.approx(r.phi_vn)
        for j in range(100):
            x=z.start_ft+(z.end_ft-z.start_ft)*j/99
            # ACI 9.4.3.2 demand shortcut was explicitly enabled in this scenario
            xcheck=max(x,.25+section.d/12) if z.side=='Left' else min(x,30-.25-section.d/12)
            assert env.magnitude_at(0,xcheck) <= z.demand_kip+1e-5


def test_positions_are_unique_with_shared_transition_and_half_pitch_to_face(lecture):
    env, section=lecture
    layout=_build(env,section,zones=3)
    xs=layout.positions_ft
    assert xs==tuple(sorted(set(xs)))
    assert xs[0]*12-3<=layout.zones[0].spacing_in/2+1e-6
    assert (30-xs[-1])*12-3<=layout.zones[3].spacing_in/2+1e-6
    assert any(abs(x-15)<1e-8 for x in xs)  # shared midspan set
    for z in layout.zones:
        for boundary in (z.start_ft,z.end_ft):
            if boundary not in (0.25,29.75):
                assert any(abs(x-boundary)<1e-8 for x in xs)
        zone_bars=[x for x in xs if z.start_ft-1e-8<=x<=z.end_ft+1e-8]
        assert len(zone_bars)>=2
        assert max((b-a)*12 for a,b in zip(zone_bars,zone_bars[1:]))<=z.spacing_in+1e-6
    assert layout.count < _build(env,section,zones=1).count


def test_no_fabricated_spacing_changes_when_aci_cap_governs():
    section=ShearSection()
    env=beam_envelope([20,20],[.8,.8],[1,1],live_load_method='influence-line')
    for i in (0,1):
        layout=_build(env,section,3,bar='#3',legs=2,span=i)
        assert len(layout.zones)==6
        assert all(z.spacing_in==10 for z in layout.zones)  # d/2 governs


def test_multiple_continuous_spans_have_independent_half_zone_checks():
    spans=[20,24,17,22]
    env=beam_envelope(spans,[.8,.9,1,1.1],[.7,1.1,.8,1.2],
                      stiffness=[1,1.5,.8,1.2],live_load_method='influence-line')
    section=ShearSection()
    layouts=[_build(env,section,2,bar='#4',legs=2,span=i) for i in range(4)]
    assert len(layouts)==4
    for layout in layouts:
        assert len(layout.zones)==4
        assert layout.positions_ft[0]>3/12
        assert layout.positions_ft[-1]<layout.length_ft-3/12
        assert all(z.capacity_kip>=z.demand_kip for z in layout.zones)
        assert all(z.start_ft<z.end_ft for z in layout.zones)
    assert all(abs(layout.zones[0].demand_kip-layout.zones[2].demand_kip)>1e-2
               for layout in layouts if abs(layout.zones[0].demand_kip-layout.zones[2].demand_kip)>1e-2)


def test_zoned_plots_show_actual_bars_and_stepwise_strength(lecture):
    env,section=lecture
    layout=_build(env,section,3)
    elev=zoned_reinforcement_elevation_figure([layout])
    assert any('Zone 3' in str(t.name) for t in elev.data)
    assert any(len(t.x)>=3*layout.count for t in elev.data)
    curve=shear_envelope_figure(env,zoned_layouts=[layout])
    caps=[t for t in curve.data if t.name=='Zoned ±φVn']
    assert len(caps)==2*len(layout.zones)
    assert {round(abs(float(t.y[0])),2) for t in caps} == {
        round(z.capacity_kip,2) for z in layout.zones}
    with pytest.raises(ValueError):
        shear_envelope_figure(env,zoned_layouts=[layout],capacities=[50])


def test_zones_validation_rejects_bad_inputs(lecture):
    env,section=lecture
    for kwargs in ({'zones_per_half':0},{'zones_per_half':4},
                   {'bar':'#11'},{'minimum_branch':'z'},{'span_index':1},
                   {'face_offset_in':200}):
        args=dict(env=env,span_index=0,section=section,bar='#3',legs=2,
                  cover=1.5,face_offset_in=3,use_d_section=True,zones_per_half=2)
        args.update(kwargs)
        with pytest.raises(ValueError):
            design_zoned_span(**args)


def test_shear_design_ui_exposes_spacing_zone_control():
    root=Path(__file__).parents[1]
    text=(root/'pages/shear_workflows.py').read_text()
    assert "Spacing zones per half-span" in text
    assert 'design_zoned_span' in text
    assert 'zoned_reinforcement_elevation_figure' in text
    assert 'zoned_layouts=layouts' in text
    assert ast.parse(text)