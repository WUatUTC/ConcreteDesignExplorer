"""Regression checks for moving-uniform-live-load shear influence lines.

These validate the new continuous-beam model against an independent
unit-point-load stiffness assembly and the existing whole-span uniform-load
solver. The Streamlit app is instructional, not a construction design engine.
"""
import ast
from pathlib import Path

import numpy as np
import pytest

from concrete.beam_shear import (
    _cubic_value, _one_pattern, beam_envelope,
)
from concrete.shear_visuals import (
    critical_live_loading_figure, influence_line_figure, shear_envelope_figure,
)


def _unit_point_shear(spans, stiffness, source_span, source_x, target_span, target_x):
    """Independent point-load FEM, not the influence-line polynomial routine."""
    n = len(spans)
    kglobal = np.zeros((2 * (n + 1), 2 * (n + 1)))
    force = np.zeros(2 * (n + 1))
    members = []
    for i, (length, ei) in enumerate(zip(spans, stiffness)):
        k = ei / length**3 * np.array([
            [12, 6 * length, -12, 6 * length],
            [6 * length, 4 * length**2, -6 * length, 2 * length**2],
            [-12, -6 * length, 12, -6 * length],
            [6 * length, 2 * length**2, -6 * length, 4 * length**2],
        ])
        ids = [2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3]
        kglobal[np.ix_(ids, ids)] += k
        members.append((k, ids))
    length = spans[source_span]
    z = source_x / length
    hermite = np.array([
        1 - 3 * z**2 + 2 * z**3,
        length * (z - 2 * z**2 + z**3),
        3 * z**2 - 2 * z**3,
        length * (-z**2 + z**3),
    ])
    ids = members[source_span][1]
    force[ids] -= hermite  # unit *downward* concentrated test force
    free = list(range(1, 2 * (n + 1), 2))
    displacements = np.zeros_like(force)
    displacements[free] = np.linalg.solve(kglobal[np.ix_(free, free)], force[free])
    k, target_ids = members[target_span]
    local_force = np.zeros(4)
    if target_span == source_span:
        local_force = -hermite
    end_forces = k @ displacements[target_ids] - local_force
    shear = end_forces[0]
    if target_span == source_span and source_x < target_x:
        shear -= 1.0
    return shear


def test_simple_midspan_moving_live_load_area_matches_revised_example():
    env = beam_envelope([30], [1.3], [1.6], live_load_method="influence-line")
    influence = env.shear_influence_line(0, 15.)
    assert influence.positive_live_kip == pytest.approx(9.6, abs=1e-9)
    assert influence.negative_live_kip == pytest.approx(-9.6, abs=1e-9)
    # Source's revised 30-ft lecture example evaluated at face + d.
    x = (3.0 + 23.5) / 12
    assert env.at(0, x)[1] == pytest.approx(52.909722, abs=0.0005)
    assert any(abs(a - 15) < 1e-8 and abs(b - 30) < 1e-8
               for a,b in influence.positive_regions)
    assert any(abs(a) < 1e-8 and abs(b - 15) < 1e-8
               for a,b in influence.negative_regions)


@pytest.mark.parametrize("spans,ei", [
    ((20.,20.), (1.,1.)),
    ((17.,24.,19.), (1.,1.5,.8)),
    ((16.,20.,14.,24.), (1.,2.,.8,1.3)),
])
def test_cubic_influence_matches_independent_unit_point_stiffness(spans,ei):
    env = beam_envelope(spans,[0.8]*len(spans),[1.]*len(spans),
                        stiffness=ei,live_load_method="influence-line")
    for target_span in range(len(spans)):
        at = spans[target_span] * .37
        for source_span in range(len(spans)):
            for z in (.08,.26,.61,.89):
                load_x = spans[source_span]*z
                c=env._influence_coefficients(target_span,source_span)
                calc=_cubic_value(c,z)-(1. if target_span==source_span and load_x < at else 0.)
                expected=_unit_point_shear(spans,ei,source_span,load_x,target_span,at)
                assert calc == pytest.approx(expected,abs=1e-10)


def test_integrated_influence_recovers_uniform_load_stiffness_shears():
    spans=(17.,24.,19.);ei=(.7,1.8,.9)
    env=beam_envelope(spans,[.8]*3,[1.]*3,stiffness=ei,
                      live_load_method="influence-line")
    for target in range(3):
        x=spans[target]*.41
        for source in range(3):
            load=[1. if j==source else 0. for j in range(3)]
            case=_one_pattern(spans,ei,load,"independent uniform load")
            expected=case.left_shear[target]-case.span_load[target]*x
            coeff=env._influence_coefficients(target,source)
            zcut=x/spans[source] if source==target else None
            segments=[(0.,1.,0.)] if zcut is None else [(0.,zcut,1.),(zcut,1.,0.)]
            from concrete.beam_shear import _integrate_signed_cubic
            integrated=sum((a+b)*spans[source]
                  for z0,z1,step in segments
                  for a,b,_,_ in [_integrate_signed_cubic(coeff,step,z0,z1)])
            assert integrated==pytest.approx(expected,abs=1e-8)


def test_partial_span_patterns_can_govern_shear_within_continuous_span():
    moving=beam_envelope([20.,20.],[.8,.8],[1.,1.],
                         live_load_method="influence-line")
    pattern=beam_envelope([20.,20.],[.8,.8],[1.,1.],
                          live_load_method="whole-span")
    mmin,mmax=moving.at(0,10.)
    pmin,pmax=pattern.at(0,10.)
    assert mmax>pmax+2.0  # partial span gives stronger positive shear
    assert mmin<pmin-2.0  # and stronger negative shear
    inf=moving.shear_influence_line(0,10.)
    assert any(a<10<b or (a>=10 and b<=40) for a,b in inf.positive_regions)
    assert inf.positive_live_kip>0 and inf.negative_live_kip<0


def test_influence_envelope_dominates_all_whole_span_patterns():
    for spans, ei in [((20.,20.),(1.,1.)),
                      ((18.,25.,20.),(.8,1.6,.9)),
                      ((16.,20.,14.,24.),(1.1,2.,.7,1.3))]:
        dead=[.8]*len(spans);live=[1.0]*len(spans)
        m=beam_envelope(spans,dead,live,stiffness=ei,
                        live_load_method="influence-line")
        p=beam_envelope(spans,dead,live,stiffness=ei,
                        live_load_method="whole-span")
        for i,L in enumerate(spans):
            for xx in (0.,L*.15,L*.5,L*.85,L):
                mm,mp=m.at(i,xx);pm,pp=p.at(i,xx)
                assert mp>=pp-1e-7
                assert mm<=pm+1e-7


def test_no_live_load_gives_identical_envelopes():
    kwargs=dict(spans_ft=[20.,25.],dead_klf=[.9,1.2],live_klf=[0.,0.])
    m=beam_envelope(**kwargs,live_load_method="influence-line")
    p=beam_envelope(**kwargs,live_load_method="whole-span")
    for i,L in enumerate(m.spans):
        for x in (0.,.25*L,.5*L,.75*L,L):
            assert m.at(i,x)==pytest.approx(p.at(i,x),abs=1e-8)


def test_influence_and_critical_loading_plots_show_partial_regions():
    moving=beam_envelope([20.,20.],[.8,.8],[1.,1.],
                         live_load_method="influence-line")
    pattern=beam_envelope([20.,20.],[.8,.8],[1.,1.],
                          live_load_method="whole-span")
    inf=moving.shear_influence_line(0,10.)
    graph=influence_line_figure(inf,moving.support_positions)
    assert len(graph.data)>=3
    assert len(graph.layout.shapes)>=3
    for extreme in ('positive','negative'):
        load=critical_live_loading_figure(moving.spans,moving.dead,moving.live,inf,extreme)
        assert load.layout.annotations
    chart=shear_envelope_figure(moving,comparison_env=pattern)
    assert len(chart.data)==4*len(moving.spans)
    assert any('Whole-span pattern' in str(trace.name) for trace in chart.data)


def test_page_uses_moving_method_and_module_exports_mode_signature():
    root=Path(__file__).parents[1]
    ui=(root/'pages'/'shear_workflows.py').read_text(encoding='utf-8')
    source=(root/'concrete'/'beam_shear.py').read_text(encoding='utf-8')
    assert "live_load_method='influence-line'" in ui
    assert 'comparison_env=pattern_env' in ui
    assert 'critical_live_loading_figure' in ui
    assert 'def shear_influence_line' in source
    module=ast.parse(ui)
    shear_page=next(node for node in module.body
                    if isinstance(node,ast.FunctionDef) and node.name=='shear_page')
    assert 'mode' in [p.arg for p in shear_page.args.args]


def test_invalid_method_and_influence_station_are_rejected():
    with pytest.raises(ValueError):
        beam_envelope([20.,20.],[1.,1.],[1.,1.],live_load_method='traffic-truck')
    env=beam_envelope([20.,20.],[1.,1.],[1.,1.],live_load_method='influence-line')
    with pytest.raises(ValueError):
        env.shear_influence_line(0,21.)
    with pytest.raises(ValueError):
        env.shear_influence_line(3,10.)