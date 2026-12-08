"""Shear Analysis and Shear Design are distinct public learning workflows.

The numerical calculations come from the independent ACI 318-19 teaching
engines. No professional detailing or construction schedules are issued.
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from concrete.aci318 import REBAR
from concrete.shear import (
    ShearSection, shear_analysis, no_stirrups_allowed, required_vs,
    spacing_limits, transverse_leg_separation, stirrup_options,
)
from concrete.beam_shear import beam_envelope
from concrete.shear_zones import design_zoned_span
from concrete.shear_visuals import (
    loaded_beam_figure, zoned_reinforcement_elevation_figure, shear_envelope_figure, influence_line_figure, critical_live_loading_figure,
)


def _section_image(s, bar, legs, cover):
    """Symbolic rectangular web section; not a fabrication drawing."""
    fig=go.Figure()
    bw=s.bw; h=s.h
    fig.add_shape(type='rect',x0=0,y0=0,x1=bw,y1=h,
                  line=dict(color='#2d4755',width=2),fillcolor='rgba(120,145,155,.17)')
    # Symbolic top and bottom bars because the tension face can reverse in a
    # continuous beam. Actual longitudinal steel layout varies with moment.
    for y in (2.3,h-2.3):
        fig.add_trace(go.Scatter(x=[bw*.22,bw*.50,bw*.78],y=[y]*3,mode='markers',
                      marker=dict(color='#3f596e',size=11),hoverinfo='skip'))
    if legs:
        db=REBAR[bar][0]
        left=cover+db/2;right=bw-left
        xx=[left+j*(right-left)/(legs-1) for j in range(legs)]
        fig.add_shape(type='rect',x0=left,y0=cover+db/2,x1=right,y1=h-cover-db/2,
                      line=dict(color='#b4644e',width=2.7),fillcolor='rgba(0,0,0,0)')
        for x in xx:
            fig.add_shape(type='line',x0=x,y0=cover+db/2,x1=x,y1=h-cover-db/2,
                          line=dict(color='#b4644e',width=2))
    fig.update_layout(height=325,showlegend=False,margin=dict(l=22,r=20,t=10,b=10),
                      xaxis=dict(range=[-bw*.2,bw*1.2],visible=False,scaleanchor='y'),
                      yaxis=dict(range=[h*1.1,-h*.1],visible=False),
                      paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)')
    return fig


def _section_inputs(mat):
    with st.container(border=True):
        st.markdown('### 1 · Define the beam section and materials')
        a,b,c,dcol=st.columns(4,gap='medium')
        with a:
            bw=st.number_input('Web width bw (in)',6.0,60.0,12.0,step=1.0,key='sh_bw')
            h=st.number_input('Overall depth h (in)',10.0,90.0,23.0,step=1.0,key='sh_h')
        with b:
            d=st.number_input('Effective depth d (in)',2.0,h-0.5,min(20.0,h-.5),step=.5,key='sh_d')
            as_long=st.number_input('Effective longitudinal As (in²)',.1,45.0,3.0,step=.25,key='sh_as')
        with c:
            fc=st.number_input("Concrete strength f'c (ksi)",2.5,10.0,
                               min(4.0,float(mat.fc) if mat else 4.0),step=.5,key='sh_fc')
            fyt=st.selectbox('Stirrup yield fyt (ksi)',[40.,60.],index=1,key='sh_fyt')
        with dcol:
            lam=st.selectbox('Weight factor λ',[1.0,.85,.75],index=0,
                             format_func=lambda v:f'{v:g}'+(' (normalweight)' if v==1 else ''),key='sh_lam')
            nu=st.number_input('Concurrent axial Nu (kip; +compression)',-200.,200.,0.,step=5.,key='sh_nu')
        model=st.selectbox('Vc equation when at least minimum stirrups are provided',
             ['ACI Table 22.5.5.1(a) — simplified','ACI Table 22.5.5.1(b) — steel ratio'],key='sh_branch')
        branch='a' if '(a)' in model else 'b'
        s=ShearSection(bw=bw,h=h,d=d,as_long=as_long,fc=fc,fyt=fyt,lam=lam,nu=nu)
        st.caption('Enter bw for a flanged section. The simplified teaching model uses constant section properties and axial force along the beam. Use effective longitudinal steel for the local **tension face**, including top bars in negative-moment regions.')
        m1,m2,m3,m4=st.columns(4)
        m1.metric('Longitudinal ρw',f'{s.rho:.4f}')
        m2.metric('Size factor λs',f'{s.lambda_s:.3f}')
        m3.metric('Minimum Av/s',f'{s.min_av_over_s:.4f} in²/in')
        m4.metric('Minimum-stirrup trigger',f'{s.trigger_kip:.1f} kip')
        return s,branch


def _demand_inputs(s,branch):
    with st.container(border=True):
        st.markdown('### 2 · Specify loading and examine the beam')
        basis=st.radio('Shear demand source',['Loads on a beam','Known factored shear at one section'],
                       horizontal=True,key='sh_basis')
        if basis!='Loads on a beam':
            vu=st.number_input('Given factored |Vu| (kip)',0.,1000.,40.,step=5.,key='sh_vu')
            st.info('This option examines one section only. Load diagrams, beam-wide shear envelopes, and stirrup elevations require a defined beam loading model.')
            return vu,None,3.0,False,[]
        system=st.radio('Structural system',['Simply supported','Continuous (2–4 spans)'],
                        horizontal=True,key='sh_system')
        n=1 if system=='Simply supported' else st.slider('Number of continuous spans',2,4,2,key='sh_nspans')
        st.caption('Specify **unfactored** uniform dead and live loads. Envelopes consider 1.4D and 1.2D+1.6L. For continuous beams, the governing envelope places live load on **positive/negative influence-line regions**, including partial-span regions. Whole-span patterns remain for comparison.')
        span=[];dead=[];live=[];EI=[]
        for i in range(n):
            with st.container(border=True):
                c1,c2,c3,c4=st.columns(4)
                span.append(c1.number_input(f'Span {i+1} length (ft)',6.,80.,30. if n==1 else 20.,step=1.,key=f'sh_L_{i}'))
                dead.append(c2.number_input(f'Span {i+1} D (kip/ft)',0.,10.,1.3 if n==1 else .8,step=.1,key=f'sh_D_{i}'))
                live.append(c3.number_input(f'Span {i+1} L (kip/ft)',0.,10.,1.6 if n==1 else 1.,step=.1,key=f'sh_Live_{i}'))
                if n>1:
                    EI.append(c4.number_input(f'Span {i+1} relative EI',.1,20.,1.,step=.1,key=f'sh_EI_{i}'))
        if any(L*12<=4*s.h for L in span):
            st.error('One span has length ≤4h. Deep-beam provisions may apply; the ordinary beam model is not appropriate for that geometry.')
            st.stop()
        with st.expander('Support-face location and ACI §9.4.3.2',expanded=False):
            st.write('Checking at d from a support face requires all three: a compressive reaction in the direction of shear, loading at or near the top, and no concentrated force between the support face and the d section.')
            face=st.number_input('Distance from each support center to its inner face (in)',0.,18.,3.,step=.5,key='sh_face')
            use_d=st.checkbox('I confirm the three conditions apply at the studied supports',value=False,key='sh_dok')
        # The influence-line envelope is the governing learning calculation.
        # The original whole-span stiffness-pattern model is shown only as a
        # comparison; it can miss adverse partial-span placement.
        env=beam_envelope(span,dead,live,stiffness=EI if EI else None,
                          live_load_method='influence-line')
        pattern_env=(beam_envelope(span,dead,live,stiffness=EI if EI else None,
                                   live_load_method='whole-span') if n>1 else None)
        # Render a reference load case, and let students select individual
        # continuous-beam live-load patterns to study the envelope mechanism.
        if n==1:
            view=st.selectbox('Displayed load case',
                 ['1.2D + 1.6L (full-span reference)','1.4D (dead load only)'],key='sh_case_simple')
            load_case=[1.4*dead[0]] if view.startswith('1.4D') else [1.2*dead[0]+1.6*live[0]]
            st.caption('The illustrated full-span load is **one reference case**; the exact simply supported live-load shear envelope also considers partial-span placement.')
        else:
            cases=env.cases
            selected=st.selectbox('Displayed load pattern',range(len(cases)),
                    format_func=lambda i: cases[i].name,key='sh_case_cont')
            load_case=list(cases[selected].span_load)
            st.caption('This drawing shows **one reference whole-span pattern**, not the complete critical moving-live-load arrangement. The governing envelope uses positive and negative regions of the shear influence line. No column rotational restraint is included.')
        st.plotly_chart(loaded_beam_figure(span,dead,live,load_case),use_container_width=True)
    with st.container(border=True):
        st.markdown('### Explore shear influence lines and moving live loads')
        st.write('Choose a section. A moving **unit downward force** determines its shear influence line. A distributed live load is then applied **only where the ordinates have the sign** that increases the selected shear extreme.')
        c1,c2=st.columns(2)
        with c1:
            inspected=c1.selectbox('Inspect span',list(range(n)),
                        format_func=lambda i:f'Span {i+1}',key='sh_il_span')
        with c2:
            chosen_x=st.slider('Section distance from left span support (ft)',
                        min_value=0.,max_value=float(span[inspected]),
                        value=float(span[inspected])/2.,step=.25,key='sh_il_position')
        inf=env.shear_influence_line(inspected,chosen_x,points_per_span=90)
        st.plotly_chart(influence_line_figure(inf,env.support_positions),use_container_width=True)
        selected_sign=st.radio('Display governing partial-span live loading',
                       ['Maximum positive shear','Minimum negative shear'],
                       horizontal=True,key='sh_il_load_sign')
        st.plotly_chart(critical_live_loading_figure(span,dead,live,inf,
                       extreme='positive' if selected_sign.startswith('Maximum') else 'negative'),
                       use_container_width=True)
        with st.expander('See the influence-line integration used for moving uniform live loading'):
            st.latex(r'V_{u,\max}=V_{1.2D}+1.6\sum_j w_{L,j}\int_{I_V>0} I_V(z)\,dz')
            st.latex(r'V_{u,\min}=V_{1.2D}+1.6\sum_j w_{L,j}\int_{I_V<0} I_V(z)\,dz')
            st.caption('The actual envelope also checks 1.4D. The integration is performed over the positive or negative portion of each span influence line using exact piecewise cubic areas in this elastic model.')
        columns=st.columns(3)
        columns[0].metric('Maximum factored live-load shear',f'+{inf.positive_live_kip:.2f} kip')
        columns[1].metric('Minimum factored live-load shear',f'{inf.negative_live_kip:.2f} kip')
        vm,vp=env.at(inspected,chosen_x)
        columns[2].metric('Maximum studied |Vu| at section',f'{max(abs(vm),abs(vp)):.2f} kip')
        if pattern_env is not None:
            pmin,pmax=pattern_env.at(inspected,chosen_x)
            st.caption(f'At this section: influence-line envelope = [{vm:.2f}, {vp:.2f}] kip; '
                       f'whole-span pattern envelope = [{pmin:.2f}, {pmax:.2f}] kip. '
                       'Positive and negative live-load regions are separate loading cases, not simultaneous loads.')
        else:
            st.caption('For the simply supported beam, positive shear is maximized by loading to the right of the selected section, and negative shear by loading to the left.')
    with st.container(border=True):
        st.markdown('### 3 · Shear-force envelope')
        try:
            samples=env.stations(face,s.d,use_d,points_per_span=181)
            peak=max(samples,key=lambda a:a[4]);vu=peak[4]
            span_demands=[max(a[4] for a in samples if a[0]==i) for i in range(n)]
        except ValueError as exc:
            st.error(f'Support geometry: {exc}')
            st.stop()
        st.plotly_chart(shear_envelope_figure(env,face_offset_in=face,d_in=s.d,
                                              critical_d=use_d,comparison_env=pattern_env),use_container_width=True)
        v1,v2,v3=st.columns(3)
        v1.metric('Governing studied |Vu|',f'{vu:.2f} kip')
        v2.metric('Governing span',f'{peak[0]+1}')
        v3.metric('Station within span',f'{peak[1]:.2f} ft')
        st.caption('The solid curves are the maximum and minimum **signed** shear from critical moving uniform live-load placement. Dashed gray curves compare whole-span live-load patterns for continuous beams. The shaded region shows the bounds, not a simultaneous loading case. Dotted lines indicate support-adjacent checking stations.')
        rows=[]
        support_rows=env.support_checks(face,s.d,use_d)
        for i,L in enumerate(env.spans):
            left,right=support_rows[2*i:2*i+2]
            rows.append({'Span':i+1,'Left-end |Vu| (kip)':round(left['vu'],2),
                         'Right-end |Vu| (kip)':round(right['vu'],2),
                         'Peak within checked region (kip)':round(span_demands[i],2)})
        with st.expander('Inspect support-adjacent shear demands'):
            st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
        return vu,env,face,use_d,span_demands


def _analysis(s,branch,vu,env,face,use_d):
    with st.container(border=True):
        st.markdown('### 4 · Check an **existing** stirrup arrangement')
        st.write('**Analysis asks:** Given the concrete section and its actual stirrups, what are Vc, Vs and φVn, and which limits govern?')
        c1,c2,c3,c4=st.columns(4)
        absent=c1.checkbox('No stirrups provided',value=False,key='sh_no_bar')
        size=c2.selectbox('Existing stirrup bar',['#3','#4','#5'],disabled=absent,key='sh_size')
        legs=c3.selectbox('Existing legs per stirrup',[2,3,4,5,6],disabled=absent,key='sh_legs')
        pitch=c4.number_input('Existing s (in)',2.,36.,10.,step=.5,disabled=absent,key='sh_spacing')
        cover=st.number_input('Clear cover to outer stirrup (in)',.75,4.,1.5,step=.25,key='sh_cover')
        av=0 if absent else legs*REBAR[size][1]
        result=shear_analysis(s,av,0 if absent else pitch,branch)
        can_omit,_=no_stirrups_allowed(s,vu)
        req,_=required_vs(s,vu,branch)
        along,across=spacing_limits(s,req)
        c1,c2,c3,c4=st.columns(4)
        c1.metric('Vc (kip)',f'{result.vc:.2f}')
        c2.metric('Vs (kip)',f'{result.vs:.2f}')
        c3.metric('φVn (kip)',f'{result.phi_vn:.2f}')
        c4.metric('|Vu| (kip)',f'{vu:.2f}')
        strength=vu<=result.phi_vn+1e-8
        section_limit=vu<=result.section_limit+1e-8
        minsteel=(result.has_minimum_stirrups or vu<=s.trigger_kip+1e-8) if not absent else can_omit
        if absent:
            xgap=0.;along_ok=True;across_ok=True
        else:
            try:
                xgap=transverse_leg_separation(s.bw,cover,REBAR[size][0],legs)
                along_ok=pitch<=along+1e-8
                across_ok=xgap<=across+1e-8
            except ValueError:
                xgap=float('inf');along_ok=False;across_ok=False
        checks=[('Limited strength check',strength),('Section upper bound',section_limit),
                ('Minimum stirrups / no-stirrup decision',minsteel),
                ('Stirrup spacing along member',along_ok),('Leg spacing across web',across_ok)]
        left,right=st.columns([1.2,1],gap='large')
        with left:
            st.dataframe(pd.DataFrame([{'Check':label,'Result':'Within limit' if ok else 'Needs review'}
                         for label,ok in checks]),hide_index=True,use_container_width=True)
            if all(ok for _,ok in checks):
                st.success('The **limited sectional** strength and spacing checks pass. Other member provisions remain unverified.')
            else:
                st.warning('One or more sectional limits do not pass. Capacity alone does not establish a compliant detail.')
            st.caption(f'Vc branch: {result.vc_branch}; required Vs={req:.2f} kip; smax={along:.2f} in; maximum adjacent leg distance={across:.2f} in.')
        with right:
            st.plotly_chart(_section_image(s,size,0 if absent else legs,cover),use_container_width=True)
            st.caption('Schematic reinforcement cross section. Actual longitudinal bars, bends and hooks are not designed.')
        if env is not None:
            st.markdown('#### Compare the existing capacity against the full shear envelope')
            st.plotly_chart(shear_envelope_figure(env,capacities=[result.phi_vn]*env.nspans,
                           face_offset_in=face,d_in=s.d,critical_d=use_d),use_container_width=True)
            st.caption('Constant existing stirrup properties assumed across all spans for this comparison. A real member may have changing reinforcement and tension faces.')


def _design(s,branch,vu,env,face,use_d,span_demands):
    with st.container(border=True):
        st.markdown('### 4 · **Design**: select stirrups and spacing')
        st.write('**Design asks:** Given the required factored shear, which vertical stirrup arrangement provides sufficient strength while satisfying the selected minimum-reinforcement and spacing limits?')
        cover=st.number_input('Clear cover to outside stirrup (in)',.75,4.,1.5,step=.25,key='sh_design_cover')
        may_omit,_=no_stirrups_allowed(s,vu)
        if may_omit:
            st.info('At the governing studied section, the two limited no-stirrup tests permit omitting stirrups. You can still select stirrups below for learning or for continuity of detailing.')
        options=stirrup_options(s,vu,cover=cover,minimum_branch=branch)
        if not options:
            st.error('No adequate alternative found among the explored #3–#5, 2–6 leg options. Try a larger beam, smaller shear demand, or a different design situation. No reinforcement layout is issued.')
            return
        table=[{'Choice':o.label,'Av (in²)':round(o.av,2),'s (in)':o.spacing,
                'φVn (kip)':round(o.result.phi_vn,2),
                'Maximum along (in)':round(o.along_limit,2),
                'Leg gap (in)':round(o.transverse_spacing,2)} for o in options[:15]]
        st.dataframe(pd.DataFrame(table),hide_index=True,use_container_width=True)
        selected=st.selectbox('Select a stirrup type / leg arrangement to explore',
                              list(range(min(len(options),25))),
                              format_func=lambda i: f'{options[i].label}  ·  φVn={options[i].result.phi_vn:.1f} kip',
                              key='sh_design_choice')
        choice=options[selected]
        l,r=st.columns([1.3,1],gap='large')
        with l:
            st.metric('Selected stirrup arrangement',choice.label)
            st.metric('Reduced shear strength φVn',f'{choice.result.phi_vn:.2f} kip')
            st.caption(f'Av/s={choice.result.actual_av_over_s:.4f} in²/in; required Vs={required_vs(s,vu,branch)[0]:.2f} kip; selected max s={choice.spacing:g} in. Values are for the governing studied section.')
        with r:
            st.plotly_chart(_section_image(s,choice.bar,choice.legs,cover),use_container_width=True)
        if env is None:
            st.info('An applied load model is required to explore the selected reinforcement along an actual beam; enter beam loads in Section 2 to see the elevation and capacity envelope.')
            return
    with st.container(border=True):
        st.markdown('### 5 · Explore one, two, or three spacing zones')
        st.write('In a typical beam, shear demand is greatest near supports and decreases toward midspan. '
                 'Select how many **spacing zones to explore from each support toward the span midpoint**. '
                 'The two halves of a continuous span are considered independently because the left and right support demands can differ.')
        n_zones = st.radio('Spacing zones per half-span', [1, 2, 3],
                           horizontal=True, index=1, key='sh_design_nzones',
                           format_func=lambda value: f'{value} zone' if value==1 else f'{value} zones')
        st.caption('The app selects each zone boundary on a 12-interval grid using the moving-load shear envelope. '
                   'It rounds allowable stirrup spacing DOWN to the nearest 0.5 in and checks capacity and ACI spacing limits for each zone. '
                   'Actual illustrated stirrups are placed no farther apart than the selected limit; transitions share a stirrup.')
        layouts=[]
        baseline=[]
        try:
            for i,L in enumerate(env.spans):
                layouts.append(design_zoned_span(env,i,s,choice.bar,choice.legs,cover,face,
                           use_d,minimum_branch=branch,zones_per_half=n_zones))
                if n_zones>1:
                    baseline.append(design_zoned_span(env,i,s,choice.bar,choice.legs,cover,face,
                               use_d,minimum_branch=branch,zones_per_half=1))
        except ValueError as err:
            st.error(f'Cannot construct the chosen zone arrangement: {err}')
            st.info('Try fewer zones, a larger bar size or more legs, or revise the trial section. '
                    'No stirrup elevation is issued when the selected checks cannot be satisfied.')
            return
        all_zones=[zone for item in layouts for zone in item.zones]
        total_sets=sum(z.count for z in layouts)
        distinct=sorted({z.spacing_in for z in all_zones})
        m1,m2,m3=st.columns(3)
        m1.metric('Illustrated stirrup sets',f'{total_sets}')
        m2.metric('Distinct nominal spacings',f'{len(distinct)}',
                  help='Different sides/spans can independently select spacings; only the requested number of zones per half-span is constrained.')
        m3.metric('Stirrup size and legs',f'{choice.legs}-leg {choice.bar}')
        if n_zones>1:
            reference=sum(z.count for z in baseline)
            if total_sets<=reference:
                st.caption(f'Illustrative one-zone-per-half comparison: {reference} stirrup sets; '
                           f'{reference-total_sets} fewer sets in this {n_zones}-zone study.')
            else:
                st.caption(f'Illustrative one-zone-per-half comparison: {reference} stirrup sets. '
                           f'The {n_zones}-zone illustration has {total_sets}; transitions can add extra bars. '
                           'More zones do not necessarily save reinforcement.')
        if n_zones>len(distinct):
            st.info('Some zones use the same spacing because the ACI spacing cap or strength requirement governs. '
                    'Requesting three zones does not guarantee three different permissible spacings.')
        rows=[]
        for item in layouts:
            for z in item.zones:
                rows.append({'Span':z.span_number,
                             'From support':z.side,
                             'Zone from support':z.number,
                             'Start x (ft)':round(z.start_ft,2),
                             'End x (ft)':round(z.end_ft,2),
                             'Stirrups':z.label,
                             'Maximum |Vu| (kip)':round(z.demand_kip,2),
                             'φVn (kip)':round(z.capacity_kip,2),
                             'smax, longitudinal (in)':round(z.along_limit_in,2)})
        st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
        st.plotly_chart(zoned_reinforcement_elevation_figure(layouts),use_container_width=True)
        st.caption('Colors identify the zones measured inward from their nearest support. The shown stirrup lines '
                   'are illustrative physical positions, not a checked construction detail. '
                   'Zone boundaries and nominal maximum spacings are also listed in the table.')
        st.markdown('#### Shear envelope and stepped stirrup capacities')
        st.plotly_chart(shear_envelope_figure(env,zoned_layouts=layouts,
                       face_offset_in=face,d_in=s.d,critical_d=use_d),use_container_width=True)
        st.caption('The dashed ±φVn plateaus show the selected sectional strength in each zone. '
                   'All zones use the full moving-live-load envelope, not just the reference loading pattern. '
                   'When the ACI §9.4.3.2 conditions are confirmed, demand between a support face and the d-section '
                   'is represented by the demand at d; otherwise the actual envelope is checked to the face.')
        st.warning('This is a **teaching exploration**, not a construction reinforcement schedule. '
                   'A detailed member design must separately verify the first stirrup and zone transitions, '
                   'bar development/cutoffs, anchorage and hooks, continuity of stirrups, stirrup leg locations, '
                   'variation of longitudinal steel and d, torsion, support-transfer forces, and other ACI requirements.')


def _learning_footer(mode):
    with st.container(border=True):
        st.markdown('### Think like an engineer')
        if mode=='analysis':
            st.write('**Predict:** Could φVn exceed |Vu| while the beam still requires minimum stirrups? What changes if the stirrups are removed?')
            st.write('**Explain:** Why does increasing d change both the concrete strength contribution and the permissible stirrup spacing?')
        else:
            st.write('**Predict:** Which spans or supports should need the closest stirrup spacing, based on the shear envelope?')
            st.write('**Explore:** Change one live load or span stiffness. How do the envelope, one/two/three spacing zones, and illustrated bar count change?')
        with st.expander('Equations, ACI references and modeling limits'):
            st.latex(r'\phi(V_c+V_s)\geq |V_u|,\qquad V_s=\frac{A_vf_{yt}d}{s},\quad \phi=0.75')
            st.latex(r'\rho_w=\frac{A_s}{b_wd},\quad \lambda_s=\min\left(1,\sqrt{\frac{2}{1+d/(10\,\mathrm{in.})}}\right)')
            st.latex(r'\frac{A_{v,\min}}{s}=\frac{b_w}{f_{yt}}\max\left(0.75\sqrt{f_c^{\prime}},50\right)')
            st.write('ACI 318-19: §9.4.3.2, §9.6.3, Table 9.7.6.2.2, Table 21.2.1, Table 22.5.5.1, §§22.5.1 and 22.5.8. The concrete Vc equation depends on the actual minimum shear reinforcement. Loads and shear at each station use the stated simplified beam model.')
            st.write('Outside the scope: prestressing, deep beams, torsion, seismic shear, concentrated loads, actual frame/column restraint, nonprismatic sections, development, full detailing and construction-ready reinforcement schedules.')


def shear_page(mat=None,mode='analysis'):
    if mode not in ('analysis','design'):
        raise ValueError('Mode must be analysis or design.')
    name='Shear Analysis' if mode=='analysis' else 'Shear Design'
    st.title(f'Beam {name}')
    st.caption('ACI 318-19 · Interactive learning tool · Ordinary nonprestressed beams · US customary units')
    if mode=='analysis':
        st.write('**Analysis workflow:** Start with a known beam and existing stirrups. Examine applied loads, signed shear envelopes, Vc, Vs, φVn, and the checks on the provided reinforcement.')
    else:
        st.write('**Design workflow:** Begin with beam geometry and loads. Explore the shear-force envelope, compare potential stirrup sizes and spacings, and compare one, two, or three stirrup spacing zones from each support toward midspan.')
    st.info('Educational exploration only—not structural design software or a construction-ready reinforcement schedule.')
    s,branch=_section_inputs(mat)
    vu,env,face,use_d,span_demands=_demand_inputs(s,branch)
    if mode=='analysis':
        _analysis(s,branch,vu,env,face,use_d)
    else:
        _design(s,branch,vu,env,face,use_d,span_demands)
    _learning_footer(mode)