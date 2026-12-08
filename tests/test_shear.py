"""ACI 318-19 beam shear tutorial tests; supplied revised teaching examples."""
import math
import pytest
from concrete.shear import (
    PHI, ShearSection, concrete_shear, shear_analysis, no_stirrups_allowed,
    required_vs, spacing_limits, transverse_leg_separation, stirrup_options,
)
from concrete.beam_shear import beam_envelope


def test_chapter_example_no_reinforcement_40_ksi_concrete():
    s=ShearSection(bw=12,h=23,d=20,as_long=3,fc=4,fyt=60)
    r=shear_analysis(s)
    assert r.lambda_s == pytest.approx(math.sqrt(2/3))
    assert r.rho == pytest.approx(.0125)
    assert r.vc == pytest.approx(23.010,abs=.002)
    assert r.phi_vn == pytest.approx(17.258,abs=.002)
    assert s.trigger_kip == pytest.approx(11.384,abs=.002)
    assert no_stirrups_allowed(s,10)[0]
    assert not no_stirrups_allowed(s,14)[0]  # Strength passes, minimum steel fails.


def test_chapter_example_two_number_three_stirrups_at_ten_inches():
    s=ShearSection()
    r=shear_analysis(s,.22,10)
    vsreq,vc=required_vs(s,40)
    assert vc==pytest.approx(30.358,abs=.002)
    assert vsreq==pytest.approx(22.975,abs=.002)
    assert s.min_av_over_s==pytest.approx(.01)
    assert r.vs==pytest.approx(26.4)
    assert r.phi_vn==pytest.approx(42.568,abs=.002)
    assert r.has_minimum_stirrups
    assert r.section_limit==pytest.approx(113.842,abs=.002)
    assert spacing_limits(s,vsreq)==pytest.approx((10,20))
    assert shear_analysis(s,.22,12).phi_vn==pytest.approx(39.268,abs=.002)


def test_long_depth_size_effect_and_below_trigger_failure():
    s=ShearSection(bw=12,h=64,d=60,as_long=3)
    r=shear_analysis(s)
    assert s.lambda_s==pytest.approx(math.sqrt(2/7))
    assert r.phi_vn==pytest.approx(23.500,abs=.002)
    assert 30<s.trigger_kip
    assert not no_stirrups_allowed(s,30)[0]


def test_equal_minimum_ratio_uses_a_or_b_below_uses_c():
    s=ShearSection()
    c,branch=concrete_shear(s,s.min_av_over_s)
    assert 'a' in branch
    b,_=concrete_shear(s,s.min_av_over_s,'b')
    assert b>0
    below,branch=concrete_shear(s,s.min_av_over_s-1e-6)
    assert 'c' in branch
    assert below<c


def test_lambda_s_capped_below_10_inches():
    for d in [5,10]:
        s=ShearSection(h=14,d=d)
        assert s.lambda_s==pytest.approx(1)
    assert ShearSection(h=30,d=21).lambda_s<1


def test_steel_strength_restriction_and_concrete_limits():
    with pytest.raises(ValueError):
        ShearSection(fyt=80)
    with pytest.raises(ValueError):
        ShearSection(fc=12)
    s=ShearSection(nu=200)
    v,_=concrete_shear(s,0)
    # Positive axial stress capped at 0.05fc; shear concrete max also capped.
    assert v<=5*s.lam*math.sqrt(s.fc*1000)*s.bw*s.d/1000+1e-9
    assert v>=0
    t=ShearSection(nu=-200)
    assert concrete_shear(t,0)[0]==0


def test_section_upper_limit_has_no_lambda_in_8_sqrt_term():
    s=ShearSection(lam=.75)
    r=shear_analysis(s,.22,10)
    assert r.section_limit==pytest.approx(PHI*(r.vc+8*math.sqrt(4000)*s.bw*s.d/1000))


def test_transverse_and_longitudinal_spacing_switch():
    s=ShearSection()
    bound=4*math.sqrt(4000)*s.bw*s.d/1000
    assert spacing_limits(s,bound)==pytest.approx((10,20))
    assert spacing_limits(s,bound+0.01)==pytest.approx((5,10))
    assert transverse_leg_separation(12,1.5,.375,2)==pytest.approx(8.625)
    assert transverse_leg_separation(40,1.5,.375,2)>20
    assert transverse_leg_separation(40,1.5,.375,3)<20


def test_stirrup_selection_no_unsafe_rounding():
    s=ShearSection()
    options=stirrup_options(s,40)
    assert options
    assert any(c.bar=='#3' and c.legs==2 and c.spacing==10 for c in options)
    for c in options:
        assert c.spacing<=c.along_limit+1e-8
        assert c.transverse_spacing<=c.across_limit+1e-8
        assert c.result.phi_vn>=40-1e-8
        assert c.result.has_minimum_stirrups
    assert stirrup_options(s,120)==[]


def test_wide_web_filters_two_leg_option():
    s=ShearSection(bw=40,h=23,d=20,as_long=7)
    alternatives=stirrup_options(s,50,cover=1.5)
    assert alternatives
    assert all(z.legs>=3 for z in alternatives)


def test_example_6_1_exact_moving_uniform_live_load():
    env=beam_envelope([30],[1.3],[1.6])
    mn,mx=env.at(0,0)
    assert mx==pytest.approx(61.8)
    assert env.at(0,(3+23.5)/12)[1]==pytest.approx(52.90974,abs=1e-4)
    assert env.magnitude_at(0,15)==pytest.approx(9.6)
    assert env.at(0,30)[0]==pytest.approx(-61.8)
    assert len(env.support_checks(3,23.5))==2
    assert env.support_checks(3,23.5)[0]['vu']==pytest.approx(52.90974,abs=1e-4)


def test_single_span_dead_only_matches_simple_statics():
    env=beam_envelope([24],[1],[0])
    assert env.at(0,0)[1]==pytest.approx(16.8) # 1.4D*L/2
    assert env.magnitude_at(0,12)==pytest.approx(0)


def test_two_equal_spans_support_negative_moment_and_shears():
    env=beam_envelope([20,20],[1,1],[0,0])
    case=next(c for c in env.cases if c.name=='1.4D')
    assert case.left_moment[0]==pytest.approx(0,abs=1e-8)
    assert case.left_moment[1]==pytest.approx(-1.4*20**2/8)
    assert case.left_shear[0]==pytest.approx(1.4*20*3/8)
    assert case.left_shear[1]==pytest.approx(1.4*20*5/8)
    assert len(env.cases)==1+4


def test_continuous_pattern_changes_interior_support_shear():
    env=beam_envelope([20,25,20],[1,1,1],[1,1,1])
    assert len(env.cases)==1+8
    at=env.at(1,2)
    assert at[1]>at[0]
    spans_checks=env.support_checks(3,20,use_d_section=True)
    assert len(spans_checks)==6
    assert max(row['vu'] for row in spans_checks)>0


def test_ei_ratio_changes_continuous_moment_distribution():
    a=beam_envelope([20,25],[1,1],[0,0],[1,1])
    b=beam_envelope([20,25],[1,1],[0,0],[1,2])
    assert a.cases[0].left_moment[1]!=pytest.approx(b.cases[0].left_moment[1])


def test_invalid_beam_support_geometry_and_inputs():
    e=beam_envelope([12,12],[1,1],[1,1])
    with pytest.raises(ValueError):
        e.support_checks(80,40,True)
    with pytest.raises(ValueError):
        beam_envelope([12,20],[1],[1,1])
    with pytest.raises(ValueError):
        beam_envelope([12,20],[1,1],[-.5,1])