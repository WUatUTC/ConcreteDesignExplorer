"""Public beam shear learning laboratory; deterministic ACI 318-19 teaching subset."""
import math
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from concrete.aci318 import REBAR
from concrete.shear import (
    PHI, ShearSection, shear_analysis, no_stirrups_allowed,
    required_vs, spacing_limits, transverse_leg_separation, stirrup_options,
)
from concrete.beam_shear import beam_envelope


COLORS = {'demand': '#c16b56', 'limit': '#32748f', 'concrete': '#699b87'}


def _section_image(s: ShearSection, bar: str, legs: int, cover: float):
    """Original illustrative section showing transverse legs and bottom longitudinal steel."""
    fig=go.Figure()
    bw=s.bw;h=s.h
    fig.add_shape(type='rect',x0=0,y0=0,x1=bw,y1=h,
                  line=dict(color='#2d4755',width=2), fillcolor='rgba(120,145,155,.17)')
    longx=[bw*.22,bw*.50,bw*.78]
    fig.add_trace(go.Scatter(x=longx,y=[s.d]*3,mode='markers',name='Longitudinal tension steel (symbolic)',
                             marker=dict(color='#3f596e',size=13),hoverinfo='skip'))
    if legs:
        db=REBAR[bar][0]
        l=cover+db/2; r=bw-l
        leg_x=[l+i*(r-l)/(legs-1) for i in range(legs)]
        # Lines schematic. Closed ties and hook geometry require separate verification.
        fig.add_shape(type='rect',x0=l,y0=cover+db/2,x1=r,y1=h-cover-db/2,
                      line=dict(color='#b4644e',width=2.7),fillcolor='rgba(0,0,0,0)')
        for xx in leg_x:
            fig.add_shape(type='line',x0=xx,y0=cover+db/2,x1=xx,y1=h-cover-db/2,
                          line=dict(color='#b4644e',width=2))
        fig.add_trace(go.Scatter(x=leg_x,y=[h/2]*legs,mode='markers',
                                 marker=dict(size=9,color='#b4644e'),name='Stirrup legs',hoverinfo='skip'))
    fig.update_layout(height=325,showlegend=False,margin=dict(l=30,r=20,t=10,b=15),
                      xaxis=dict(range=[-bw*.2,bw*1.2],visible=False,scaleanchor='y'),
                      yaxis=dict(range=[h*1.12,-h*.12],visible=False),
                      paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)')
    return fig


def _envelope_plot(env, capacity=None, face_offset_in=None, d_in=None, critical_d=True):
    fig=go.Figure()
    offset=0.0
    for i,L in enumerate(env.spans):
        xs=[L*k/80 for k in range(81)]
        bounds=[env.at(i,x) for x in xs]
        vmin=[v[0] for v in bounds];vmax=[v[1] for v in bounds]
        gx=[offset+x for x in xs]
        fig.add_trace(go.Scatter(x=gx,y=vmax,mode='lines',line=dict(color=COLORS['demand'],width=2.2),
                                 name='Maximum signed Vu',legendgroup='max',showlegend=i==0,
                                 hovertemplate='x=%{x:.2f} ft<br>Vmax=%{y:.2f} kip<extra></extra>'))
        fig.add_trace(go.Scatter(x=gx,y=vmin,mode='lines',line=dict(color='#668bad',width=2.2),
                                 name='Minimum signed Vu',legendgroup='min',showlegend=i==0,
                                 hovertemplate='x=%{x:.2f} ft<br>Vmin=%{y:.2f} kip<extra></extra>'))
        if face_offset_in is not None and d_in is not None:
            chk=(face_offset_in+(d_in if critical_d else 0))/12.0
            if 2*chk < L:
                for local in (chk,L-chk):
                    fig.add_vline(x=offset+local,line_color='#8b999d',line_width=1,line_dash='dot')
        offset+=L
        fig.add_vline(x=offset,line_color='#b2bbc0',line_width=1)
    if capacity is not None:
        for sign in (-1,1):
            fig.add_hline(y=sign*capacity,line=dict(color=COLORS['limit'],dash='dash',width=2),
                          annotation_text='±φVn' if sign>0 else None,
                          annotation_position='top left' if sign>0 else 'bottom left')
    fig.add_hline(y=0,line_color='#7b8992',line_width=1)
    fig.update_layout(height=390,margin=dict(l=20,r=28,t=24,b=20),
                      xaxis_title='Distance from left end (ft)',yaxis_title='Factored shear Vu (kip)',
                      legend=dict(orientation='h',y=-.25),hovermode='x unified')
    return fig


def _station_rows(env, offset_in, d, use_d, s: ShearSection, cover: float = 1.5, branch: str = "a"):
    checks=env.support_checks(offset_in,d,use_d)
    rows=[]
    for c in checks:
        vu=c['vu']
        may_omit,_=no_stirrups_allowed(s,vu)
        req,vc=required_vs(s,vu,branch)
        opts=stirrup_options(s,vu,cover=cover,minimum_branch=branch)
        rows.append({
            'Span':c['span'],'Side':c['side'],'x in span (ft)':round(c['x_ft'],2),
            '|Vu| (kip)':round(vu,2),'Vsr (kip)':round(req,2),
            'Example single-zone option':('No stirrups required¹' if may_omit else
                                           opts[0].label if opts else 'Increase section / revise layout'),
        })
    return rows


def shear_page(mat=None):
    st.title('Beam shear · Analyze & explore')
    st.caption('ACI 318-19 · Ordinary nonprestressed beams · US customary units · Teaching tool')
    st.write('Explore **shear demand**, **concrete and stirrup contributions**, and the reasons a detailing limit may govern even when calculated strength is sufficient. This is not a construction-ready design program.')

    with st.container(border=True):
        st.markdown('### 1 · Define a beam section')
        c1,c2,c3,c4=st.columns(4,gap='medium')
        with c1:
            bw=st.number_input('Web width bw (in)',min_value=6.0,max_value=60.0,value=12.0,step=1.0,key='sh_bw')
            h=st.number_input('Overall depth h (in)',min_value=10.0,max_value=90.0,value=23.0,step=1.0,key='sh_h')
        with c2:
            d=st.number_input('Effective depth d (in)',min_value=2.0,max_value=h-0.5,
                              value=min(20.0,h-0.5),step=0.5,key='sh_d')
            a_s=st.number_input('Effective longitudinal As (in²)',min_value=0.1,max_value=45.0,value=3.0,step=0.25,key='sh_as')
        with c3:
            fc=st.number_input("Concrete strength f'c (ksi)",min_value=2.5,max_value=10.0,
                               value=min(4.0,float(mat.fc) if mat else 4.0),step=0.5,key='sh_fc')
            fyt=st.selectbox('Stirrup steel yield fyt (ksi)',[40.,60.],index=1,key='sh_fyt')
        with c4:
            lam=st.selectbox('Concrete weight factor λ',[1.0,0.85,0.75],index=0,
                             format_func=lambda v: f'{v:g}'+(' (normalweight)' if v==1 else ' (user selected)'),key='sh_lam')
            nu=st.number_input('Concurrent axial Nu (kip; compression +)',min_value=-200.0,max_value=200.0,
                               value=0.0,step=5.0,key='sh_nu')
        st.caption('For T-beams, enter **web width** bw. As is the effective longitudinal steel on the tension face at the checking station. For negative-moment regions, this is generally the TOP steel. The simplified model assumes this section and Nu are constant along the member.')
        model=st.selectbox('Concrete contribution with at least Av,min',
                           ['Table 22.5.5.1(a) — simpler','Table 22.5.5.1(b) — longitudinal steel ratio'],key='sh_branch')
        branch='a' if '(a)' in model else 'b'
        s=ShearSection(bw=bw,h=h,d=d,as_long=a_s,fc=fc,fyt=fyt,lam=lam,nu=nu)
        mc1,mc2,mc3,mc4=st.columns(4)
        mc1.metric('ρw = As/(bw d)',f'{s.rho:.4f}')
        mc2.metric('Size factor λs',f'{s.lambda_s:.3f}')
        mc3.metric('Av,min/s',f'{s.min_av_over_s:.4f} in²/in')
        mc4.metric('Minimum-stirrup trigger',f'{s.trigger_kip:.1f} kip')

    with st.container(border=True):
        st.markdown('### 2 · Explore shear demand')
        basis=st.radio('Demand source',['Loads on a beam','Given factored Vu at a section'],horizontal=True,key='sh_basis')
        env=None
        face_in=3.0
        use_d=False
        if basis=='Loads on a beam':
            system=st.radio('Structural system',['Simply supported','Continuous (2–4 spans)'],horizontal=True,key='sh_system')
            n=1 if system=='Simply supported' else st.slider('Number of continuous spans',2,4,2,key='sh_nspans')
            st.caption('Enter unfactored uniformly distributed dead and live loads. Factored envelopes include 1.4D and 1.2D + 1.6L.')
            span=[];dead=[];live=[];EI=[]
            for i in range(n):
                with st.container(border=True):
                    z1,z2,z3,z4=st.columns(4)
                    span.append(z1.number_input(f'Span {i+1} L (ft)',6.,80.,30. if n==1 else 20.,step=1.,key=f'sh_L_{i}'))
                    dead.append(z2.number_input(f'Span {i+1} dead D (kip/ft)',0.,10.,1.3 if n==1 else 0.8,step=.1,key=f'sh_D_{i}'))
                    live.append(z3.number_input(f'Span {i+1} live L (kip/ft)',0.,10.,1.6 if n==1 else 1.,step=.1,key=f'sh_Live_{i}'))
                    if n>1:
                        EI.append(z4.number_input(f'Span {i+1} relative EI',.1,20.,1.,step=.1,key=f'sh_EI_{i}'))
            with st.expander('Support-face shear: when is checking at d permitted?',expanded=True):
                st.write('ACI §9.4.3.2 permits using the demand at **d from the support face** only when the reaction introduces compression in the direction of shear, loads act at or near the top, and no concentrated load lies between the face and that section.')
                face_in=st.number_input('Distance from support center to inner face (in)',0.,18.,3.,step=.5,key='sh_face')
                use_d=st.checkbox('All three conditions are met for the stations considered; evaluate from d beyond each face',value=False,key='sh_dok')
            env=beam_envelope(span,dead,live,stiffness=EI if EI else None)
            if any(L*12<=4*h for L in span):
                st.error('At least one span is at or below 4h. Deep-beam/strut-and-tie requirements may apply; this ordinary beam demonstration is outside that scope.')
            if n>1:
                st.info('Continuous-beam educational model: linearly elastic prismatic spans, vertical supports, continuous rotations, no column rotational restraint; live loads patterned by **whole spans**, not partial-span patches. Do not treat this as a general frame analysis.')
            else:
                st.caption('Simply supported example uses the exact moving uniformly distributed live-load boundary for the signed shear envelope (rather than a straight-chord approximation).')
            try:
                checks=env.support_checks(face_in,d,use_d)
                samples=env.stations(face_in,d,use_d)
                governing=max(samples,key=lambda rec:rec[4])
                vu=governing[4]
                st.metric('Governing |Vu| within studied checking regions',f'{vu:.2f} kip')
                st.caption(f'Governing span {governing[0]+1}, x = {governing[1]:.2f} ft from its left support center. Do not use the d-section shortcut when its conditions are not satisfied.')
                st.plotly_chart(_envelope_plot(env,face_offset_in=face_in,d_in=d,critical_d=use_d),use_container_width=True,key='sh_env')
                with st.expander('Compare shear demands at support-adjacent stations'):
                    st.dataframe(pd.DataFrame(_station_rows(env,face_in,d,use_d,s,branch=branch)),hide_index=True,use_container_width=True)
                    st.caption('¹ No stirrups required only by the two limited ordinary-beam strength/minimum tests; additional reinforcement/detailing requirements may still govern.')
            except ValueError as ex:
                st.error(f'Beam geometry: {ex}. Enter a longer span or smaller support offset.')
                st.stop()
        else:
            vu=st.number_input('Factored shear demand |Vu| (kip)',min_value=0.0,max_value=1000.0,value=40.,step=5.,key='sh_vu')
            st.caption('Use this option to study a section when shear demand comes from a separate structural analysis. Verify the correct station, load combination, and accompanying axial load independently.')

    with st.container(border=True):
        st.markdown('### 3 · Analyze existing shear reinforcement')
        c1,c2,c3,c4=st.columns(4)
        no_bar=c1.checkbox('No stirrups',value=False,key='sh_no_bar')
        size=c2.selectbox('Stirrup size',['#3','#4','#5'],index=0,disabled=no_bar,key='sh_size')
        legs=c3.selectbox('Number of credited legs',[2,3,4,5,6],index=0,disabled=no_bar,key='sh_legs')
        sp=c4.number_input('Longitudinal spacing s (in)',min_value=2.,max_value=36.,value=10.,step=.5,disabled=no_bar,key='sh_spacing')
        cover=st.number_input('Clear cover to outer stirrup (in)',min_value=.75,max_value=4.,value=1.5,step=.25,key='sh_cover')
        av=0 if no_bar else legs*REBAR[size][1]
        actual=shear_analysis(s,av,0 if no_bar else sp,branch)
        can_omit,without=no_stirrups_allowed(s,vu)
        needed,vc_with_min=required_vs(s,vu,branch)
        max_along,max_across=spacing_limits(s,needed)
        metrics=st.columns(4)
        metrics[0].metric('Concrete Vc',f'{actual.vc:.2f} kip')
        metrics[1].metric('Stirrups Vs',f'{actual.vs:.2f} kip')
        metrics[2].metric('Reduced φVn',f'{actual.phi_vn:.2f} kip')
        metrics[3].metric('Factored |Vu|',f'{vu:.2f} kip')
        left,right=st.columns([1.1,1],gap='large')
        with left:
            st.markdown('**Check the actual arrangement**')
            strength_ok=vu<=actual.phi_vn+1e-8
            cap_ok=vu<=actual.section_limit+1e-8
            required_min=vu>s.trigger_kip+1e-8
            min_ok=actual.has_minimum_stirrups or not required_min
            try:
                leg_gap=transverse_leg_separation(s.bw,cover,REBAR[size][0],legs) if not no_bar else 0
                along_ok=bool(no_bar or sp<=max_along+1e-8)
                across_ok=bool(no_bar or leg_gap<=max_across+1e-8)
            except ValueError:
                leg_gap=float('inf');along_ok=False;across_ok=False
            rows=[
                ('Section strength φVn ≥ |Vu|',strength_ok),
                ('Section upper bound §22.5.1.2',cap_ok),
                ('Minimum stirrup requirement',min_ok if not no_bar else can_omit),
                ('Longitudinal spacing (if stirrups)',along_ok),
                ('Across-web leg spacing (if stirrups)',across_ok),
            ]
            st.dataframe(pd.DataFrame([{'Check':t,'Status':'Within limit' if ok else 'Needs review'} for t,ok in rows]),hide_index=True,use_container_width=True)
            if all(x[1] for x in rows):
                st.success('The selected *limited sectional* checks pass. Anchorage, development, zone transitions, cutoffs, torsion, and other applicable requirements remain unverified.')
            else:
                st.warning('One or more sectional/spacing checks need review. Increasing stirrup quantity alone cannot repair an undersized concrete section.')
            st.caption(f'Applied Vc branch: {actual.vc_branch}. Required Vs = {needed:.2f} kip for the min-stirrup design branch; maximum s along = {max_along:.2f} in; maximum leg gap across = {max_across:.2f} in.')
        with right:
            st.plotly_chart(_section_image(s,size,0 if no_bar else legs,cover),use_container_width=True,key='sh_section')
            st.caption('Original schematic only: bar and hook placement is not a construction detail.')
        if env is not None:
            st.plotly_chart(_envelope_plot(env,capacity=actual.phi_vn,face_offset_in=face_in,d_in=d,critical_d=use_d),use_container_width=True,key='sh_capacity_env')
            st.caption('For exploration, one reinforcement section is applied everywhere; the plotted capacity does not represent a validated member-wide stirrup schedule.')

    with st.container(border=True):
        st.markdown('### 4 · Compare possible stirrup choices')
        st.write('Explore alternatives assuming the chosen section and design demand. Candidate spacing is **rounded down** in 0.5-in. increments; a smaller steel-per-foot indicator is not automatically the best constructed detail.')
        if can_omit:
            st.info('For this demand, the two no-stirrup tests permit omission of ordinary web reinforcement (subject to applicable exceptions and other requirements). Try raising |Vu| to see when minimum stirrups become necessary.')
        opts=stirrup_options(s,vu,cover=cover,minimum_branch=branch)
        if not opts:
            st.error('No candidates among two-to-six-legged #3–#5 stirrups at ≥2 in. spacing. The section upper shear limit or the permitted geometric range may govern; revise the section or assumptions.')
        else:
            data=[{'Alternative':o.label,'Av (in²)':round(o.av,3),'s (in)':o.spacing,
                   'Av/s (in²/in)':round(o.result.actual_av_over_s,4),
                   'φVn (kip)':round(o.result.phi_vn,2),
                   'Max along (in)':round(o.along_limit,2),
                   'Leg gap (in)':round(o.transverse_spacing,2),
                   'Steel/ft (in²/ft)':round(o.steel_per_foot,3)} for o in opts[:12]]
            st.dataframe(pd.DataFrame(data),hide_index=True,use_container_width=True)
            st.caption('The alternatives represent individually adequate **single-section** examples, not a completed stirrup distribution along a member.')
        if env is not None:
            with st.expander('Investigate why reinforcement may vary along the beam'):
                sample=[]
                for i,L in enumerate(env.spans):
                    for label,x in [('Near left support',(face_in+(d if use_d else 0))/12),
                                    ('Midspan',L/2),('Near right support',L-(face_in+(d if use_d else 0))/12)]:
                        v=env.magnitude_at(i,x)
                        ok,_=no_stirrups_allowed(s,v)
                        designs=stirrup_options(s,v,cover=cover,minimum_branch=branch)
                        sample.append({'Span':i+1,'Station':label,'|Vu| (kip)':round(v,2),
                                       'Illustrative choice':('No stirrups²' if ok else designs[0].label if designs else 'Revise section')})
                st.dataframe(pd.DataFrame(sample),hide_index=True,use_container_width=True)
                st.caption('² Verify all applicable provisions. Designs shown at individual stations must NOT be combined into a member schedule without checking zone transitions, anchorage, first/last stirrup positions, flexural cutoffs, and the full demand envelope.')

    with st.container(border=True):
        st.markdown('### 5 · Explain the engineering')
        p1,p2,p3=st.columns(3)
        with p1:
            st.markdown('**Predict**')
            st.write('If φVc is greater than Vu, can stirrups always be omitted? Compare the minimum-stirrup trigger.')
        with p2:
            st.markdown('**Explore**')
            st.write('Increase d or the number of stirrup legs. Which control changes: section strength, smax, or cross-web spacing?')
        with p3:
            st.markdown('**Discuss**')
            st.write('For a continuous beam, pattern live loading on adjacent spans. Why can shear near an interior support differ from a simply supported span?')
        with st.expander('Show equations, references, and model limitations'):
            st.latex(r'\phi(V_c+V_s)\geq |V_u|,\qquad V_s=\frac{A_v f_{yt}d}{s},\quad\phi=0.75')
            st.latex(r'\rho_w=\frac{A_s}{b_w d},\quad \lambda_s=\min\left(1,\sqrt{\frac{2}{1+d/(10\ \mathrm{in.})}}\right)')
            st.latex(r'\frac{A_{v,\min}}{s}=\frac{b_w}{f_{yt}}\max\left(0.75\sqrt{f^{\prime}_c},50\right)')
            st.latex(r'V_c=\left(2\lambda\sqrt{f^{\prime}_c}+\frac{N_u}{6A_g}\right)b_wd\quad[A_v\geq A_{v,\min};\ \mathrm{Table\ 22.5.5.1(a)}]')
            st.latex(r'V_c=\left(8\lambda_s\lambda\rho_w^{1/3}\sqrt{f^{\prime}_c}+\frac{N_u}{6A_g}\right)b_wd\quad[\mathrm{Table\ 22.5.5.1(c)}]')
            st.write('Equations shown in psi/lb/in; calculator inputs and outputs use ksi/kip/in with explicit conversions. With minimum stirrups, equation (b) may alternatively be selected. The calculator caps axial compression contribution and Vc according to §22.5.5.1 and limits f′c to 10 ksi for this teaching subset.')
            st.write('References: ACI 318-19 §§9.4.3, 9.6.3, 9.7.6.2, 22.5.1, 22.5.5, 22.5.8; Tables 21.2.1, 22.5.5.1 and 9.7.6.2.2. Consult the adopted edition and errata.')
            st.warning('Outside the app scope: deep beams, prestressing, seismic/torsional shear, concentrated loads, beam-column frame effects, axial-force envelopes, nonprismatic members, bar anchorage/hook details, full support-region detailing, and construction-ready stirrup zoning. The complete ACI beam design cannot be inferred from these sectional checks.')