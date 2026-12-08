"""Regression checks for load, signed shear-envelope, and stirrup graphics."""
import math
import pytest

from concrete.beam_shear import beam_envelope
from concrete.shear import ShearSection, stirrup_options
from concrete.shear_layout import illustrative_span_layout
from concrete.shear_visuals import (
    loaded_beam_figure, reinforcement_elevation_figure, shear_envelope_figure,
)


def _choice(span_peak=40.,s=None):
    opts=stirrup_options(s or ShearSection(),span_peak)
    assert opts
    return opts[0]


def test_stirrup_positions_cover_span_without_exceeding_selected_max_spacing():
    option=_choice(40.)
    z=illustrative_span_layout(1,20.,3.,option,40.)
    assert z.count==math.ceil((20*12-6)/option.spacing)
    assert z.actual_pitch_in<=option.spacing+1e-9
    assert z.positions_ft[0]*12-3.==pytest.approx(z.actual_pitch_in/2)
    assert (20.-z.positions_ft[-1])*12-3.==pytest.approx(z.actual_pitch_in/2)
    assert all(a<b for a,b in zip(z.positions_ft,z.positions_ft[1:]))
    assert z.capacity_kip>=z.demand_kip


def test_long_span_stirrup_spacing_count_and_support_faces():
    option=_choice(40.)
    z=illustrative_span_layout(1,80.,0.,option,40.)
    assert z.count>0 and z.count<1000
    assert z.positions_ft[0]>0 and z.positions_ft[-1]<80
    assert z.actual_pitch_in==pytest.approx(80*12/z.count)


def test_invalid_illustrative_layout_is_not_issued():
    option=_choice(40.)
    with pytest.raises(ValueError):
        illustrative_span_layout(1,3.,19.,option,40.)
    with pytest.raises(ValueError):
        illustrative_span_layout(1,20.,3.,option,1e6)
    with pytest.raises(ValueError):
        illustrative_span_layout(0,20.,3.,option,40.)


def test_loading_diagram_depicts_each_span_and_load_case():
    f=loaded_beam_figure([20.,25.],[.8,1.0],[1.0,.5],load_factor=[2.56,1.2])
    labels=[a.text for a in f.layout.annotations]
    assert sum('kip/ft' in s for s in labels)==4
    assert any('D=0.8' in s for s in labels)
    assert any('20 ft' in s for s in labels)
    assert any('25 ft' in s for s in labels)
    assert f.layout.title.text=='Beam and applied distributed loads'


def test_shear_envelope_figure_shows_signed_extrema_and_selected_capacity():
    env=beam_envelope([30],[1.3],[1.6])
    f=shear_envelope_figure(env,capacities=[55.],face_offset_in=3.,d_in=20.,critical_d=True)
    assert len(f.data)==4 # min, max, +/- selected capacity
    assert f.data[1].fill=='tonexty'
    assert f.data[1].y[0]==pytest.approx(61.8)
    assert f.data[0].y[-1]==pytest.approx(-61.8)
    assert list(f.data[2].y)==[-55.,-55.]
    assert list(f.data[3].y)==[55.,55.]
    assert len(f.layout.shapes)>=4 # support line, 2 critical lines, zero line


def test_continuous_beam_envelope_and_selected_rebar_elevation_are_spanwise():
    env=beam_envelope([20,25],[.8,.9],[1.,.8],[1.,1.5])
    samples=env.stations(3.,20.,False)
    peak=[max(x[4] for x in samples if x[0]==i) for i in range(2)]
    opt=_choice(max(peak))
    z=[illustrative_span_layout(i+1,L,3.,opt,p) for i,(L,p) in enumerate(zip(env.spans,peak))]
    f=reinforcement_elevation_figure(z)
    assert len(f.data)==1
    assert len([a for a in f.layout.annotations if 'Span' in a.text])==2
    assert len(f.data[0].x)==3*sum(i.count for i in z)
    ef=shear_envelope_figure(env,capacities=[i.capacity_kip for i in z])
    assert len(ef.data)==8
    assert all(a.capacity_kip >= a.demand_kip for a in z)


def test_load_fig_rejects_mismatch():
    with pytest.raises(ValueError):
        loaded_beam_figure([20,20],[1],[1,1])