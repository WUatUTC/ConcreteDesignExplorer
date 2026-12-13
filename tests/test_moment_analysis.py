"""Independent classroom structural-analysis verification (original cases only)."""
import ast
import math
from pathlib import Path

import pytest

from concrete.moment_frame import (
    analyze_moment_frame, floor_line_loads, rectangular_inertia,
    rotational_springs_from_columns, with_moving_live_load,
)
from concrete.moment_aci import coefficient_eligibility, approximate_moment_table
from concrete.moment_influence import (
    point_moment_ordinate, moving_moment_integrals, moving_moment_range,
    moment_influence_line,
)
from concrete.moment_visuals import beam_load_figure, moment_envelope_figure, moment_influence_figure


def test_single_span_simple_support_classical_solution():
    e = analyze_moment_frame([26], [1.25], [0])
    case = e.cases[0]  # 1.4D -> 1.75 kip/ft
    w=1.75; L=26
    assert case.left_moments_kft[0] == pytest.approx(0,abs=1e-10)
    assert case.moment(0,L) == pytest.approx(0,abs=1e-10)
    assert case.moment(0,L/2) == pytest.approx(w*L*L/8)
    assert case.left_shears_kip[0] == pytest.approx(w*L/2)
    assert sum(case.support_reactions_kip) == pytest.approx(w*L)


def test_two_span_continuous_uniform_load_closed_form():
    e=analyze_moment_frame([18,18],[1,1],[0,0])
    case=e.cases[0];w=1.4;L=18
    assert case.moment(0,0) == pytest.approx(0,abs=1e-10)
    assert case.moment(1,L) == pytest.approx(0,abs=1e-10)
    # Equal EI and equal spans under full uniform loading: M_middle = -w L²/8.
    assert case.moment(0,L) == pytest.approx(-w*L*L/8)
    assert case.moment(1,0) == pytest.approx(-w*L*L/8)
    assert sum(case.support_reactions_kip) == pytest.approx(2*w*L)


def test_patterns_all_enumerated_and_reactions_are_balanced():
    lengths=[26.,30.,28.];D=[.8,.9,1.];L=[1.2,1.3,.8]
    e=analyze_moment_frame(lengths,D,L)
    assert len(e.cases)==1+2**3
    assert len({c.pattern for c in e.cases if c.pattern[0]!=-1})==8
    for case in e.cases:
        assert sum(case.support_reactions_kip)==pytest.approx(
            sum(w*span for w,span in zip(case.loads_klf,lengths)),abs=1e-7)
        for i,span in enumerate(lengths):
            assert case.moment(i,span)==pytest.approx(
                case.moment(i,0)+case.left_shears_kip[i]*span-case.loads_klf[i]*span*span/2)


def test_original_scenario_is_not_textbook_homework_dimensions():
    source=(Path(__file__).parents[1]/"pages"/"moment_workflows.py").read_text()
    tree=ast.parse(source)
    assign=next(x for x in tree.body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="ORIGINAL_SPANS" for t in x.targets))
    ORIGINAL_SPANS=ast.literal_eval(assign.value)
    assert ORIGINAL_SPANS==(26.,30.,28.)
    assert ORIGINAL_SPANS!=(30.,25.,30.)


def test_column_rotational_springs_change_end_moments():
    L=[24.,28.,26.]; D=[1.]*3; live=[.5]*3
    I=rectangular_inertia(12,26)
    springs=rotational_springs_from_columns(16,16,12,12,4)
    a=analyze_moment_frame(L,D,live,beam_ei=[I]*3)
    b=analyze_moment_frame(L,D,live,beam_ei=[I]*3,rotational_springs=springs)
    assert abs(a.cases[0].left_moments_kft[0])<1e-8
    assert b.cases[0].left_moments_kft[0]<-0.01
    assert b.cases[0].moment(0,L[0]/2)<a.cases[0].moment(0,L[0]/2)
    assert sum(b.cases[0].support_reactions_kip)==pytest.approx(sum(1.4*d*x for d,x in zip(D,L)))


def test_column_far_end_assumptions_and_factor():
    fixed=rotational_springs_from_columns(16,16,12,12,4)
    pin=rotational_springs_from_columns(16,16,12,12,4,False,False)
    assert len(fixed)==4
    assert fixed[0]/pin[0]==pytest.approx(4/3)
    double=rotational_springs_from_columns(16,16,12,12,4,stiffness_factor=2.)
    assert double[2]==pytest.approx(2*fixed[2])


def test_floor_dead_load_no_double_count():
    r=floor_line_loads(11,10,6,12,26,25,60,150)
    assert r['tributary_ft']==pytest.approx(21)
    assert r['slab_self_klf']==pytest.approx(.5*150*21/1000)
    assert r['superimposed_klf']==pytest.approx(25*21/1000)
    assert r['beam_drop_klf']==pytest.approx((26-6)/12*1*150/1000)
    assert r['dead_klf']==pytest.approx(2.35)
    assert r['live_klf']==pytest.approx(1.26)


def test_face_results_at_actual_column_faces():
    e=analyze_moment_frame([26,30,28],[1.]*3,[.5]*3,
                           support_widths_in=[16,16,16,16])
    rs=e.span_results()
    assert rs[0]['left_face_ft']==pytest.approx(16/24)
    assert rs[0]['right_face_ft']==pytest.approx(26-16/24)
    assert rs[1]['midspan_ft']==pytest.approx(15)
    assert rs[0]['left_face_min_kft']==pytest.approx(
        min(c.moment(0,16/24) for c in e.cases))
    assert rs[0]['peak_positive_kft'] >= rs[0]['midspan_max_kft']-1e-7


def test_aci_coefficient_eligibility_and_values():
    lengths=[26,30,28];D=[2.]*3;L=[1.]*3
    e=analyze_moment_frame(lengths,D,L,support_widths_in=[16]*4,
                            beam_ei=[14000.]*3,rotational_springs=[1200.]*4)
    eligible,why=coefficient_eligibility(e)
    assert eligible and not why
    rows,errors=approximate_moment_table(e)
    assert rows and not errors
    wu=max(1.4*2,1.2*2+1.6*1)
    mid0=next(x for x in rows if x.kind=='Positive midspan' and x.location.startswith('A–B'))
    assert mid0.value_kft==pytest.approx(wu*(26-16/12)**2/14)
    supp0=next(x for x in rows if x.location.startswith('A interior face'))
    assert supp0.value_kft==pytest.approx(-wu*(26-16/12)**2/16)
    # Ineligible 25 versus 33 ft >20%, or live load >3D.
    bad=analyze_moment_frame([25,33],[1,1],[4,4])
    allowed,issues=coefficient_eligibility(bad)
    assert not allowed and len(issues)>=2


def test_moving_moment_envelope_matches_whole_span_or_exceeds_it():
    e=analyze_moment_frame([24,29,27],[1.,1.,1.],[1.,1.,1.],
                           beam_ei=[20000.]*3,rotational_springs=[1400.]*4)
    v=with_moving_live_load(e)
    for i,L in enumerate(e.spans_ft):
        for x in (.22*L,.5*L,.78*L):
            a,b=e.at(i,x);am,bm=v.at(i,x)
            assert am<=a+1e-6
            assert bm>=b-1e-6
            assert am<=bm


def test_moment_influence_reproduces_distributed_load_integration():
    e=analyze_moment_frame([24,29,27],[.8]*3,[1.]*3)
    for span in range(3):
        x=e.spans_ft[span]*.38
        # For each single-live-span pattern, integrate the influence ordinates numerically.
        baseline=e.cases[1].moment(span,x)
        for src,L in enumerate(e.spans_ft):
            xs=[(i+.5)*L/1200 for i in range(1200)]
            numeric=sum(point_moment_ordinate(e,span,x,src,xx) for xx in xs)*L/1200*1.6
            pattern=tuple(int(j==src) for j in range(3))
            selected=next(c for c in e.cases if c.pattern==pattern)
            expected=selected.moment(span,x)-baseline
            assert numeric==pytest.approx(expected,abs=.015)


def test_plotly_figures_and_streamlit_route():
    e=analyze_moment_frame([26,30,28],[.7]*3,[1.2]*3,
                           support_widths_in=[16]*4)
    assert len(beam_load_figure(e).layout.annotations)>5
    assert len(moment_envelope_figure(e).data)>=6
    i=moment_influence_line(e,0,13)
    assert len(moment_influence_figure(i,e.supports_ft).data)>=1
    root=Path(__file__).resolve().parents[1]
    app=(root/'app.py').read_text(encoding='utf-8')
    page=(root/'pages'/'moment_workflows.py').read_text(encoding='utf-8')
    assert 'pages.moment_workflows import moment_page' in app
    assert '"moment": st.Page(moment_page' in app
    ast.parse(page)
    assert 'def moment_page()' in page


def test_invalid_geometry_fails_safely():
    with pytest.raises(ValueError):
        analyze_moment_frame([4.,20.],[1.,1.],[1.,1.],support_widths_in=[120,120,120])
    with pytest.raises(ValueError):
        analyze_moment_frame([20.],[1.,1.],[1.])
    with pytest.raises(ValueError):
        floor_line_loads(-1,20)