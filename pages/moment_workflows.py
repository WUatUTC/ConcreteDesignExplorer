"""Public classroom tool: factored bending-moment envelopes for RC beams.

Uses an original practice example, never the uploaded Wight homework problem.
Separate elastic stiffness analysis from conditional ACI 318-19 §6.5
approximate moments; neither is a full RC beam-column frame design.
"""
import pandas as pd
import streamlit as st

from concrete.moment_frame import (
    analyze_moment_frame, floor_line_loads, rectangular_inertia,
    rotational_springs_from_columns, with_moving_live_load,
)
from concrete.moment_aci import approximate_moment_table, coefficient_eligibility
from concrete.moment_influence import moment_influence_line
from concrete.moment_visuals import beam_load_figure, moment_envelope_figure, moment_influence_figure


# Deliberately ORIGINAL example. Do not copy students' current textbook problems.
ORIGINAL_SPANS = (26., 30., 28.)


def _header():
    st.title('Structural Analysis · RC Beam Moments')
    st.caption('Factored positive and negative bending moments · ACI 318-19 reference · US customary units')
    st.write('**Explore → predict → verify.** Compare how continuity, live-load patterns, and column restraint affect '
             'bending moments at support faces and near midspan. This is an educational elastic analysis model, '
             '**not** a complete beam–column frame or design software.')
    st.info('The default 26–30–28 ft example is an **original teaching scenario**, not a copy of a textbook homework problem or answer table.')


def _inputs():
    with st.container(border=True):
        st.markdown('### 1 · Beam geometry and floor loading')
        n = st.slider('Number of continuous spans', 2, 4, 3, key='mo_n')
        st.caption('Beam joints are located at column centerlines; support-face moments are evaluated at the **interior faces** using the chosen column width.')
        model = st.radio('Load inputs', ('Floor tributary loading', 'Direct beam line loads'), horizontal=True, key='mo_load_mode')
        c1, c2, c3 = st.columns(3)
        with c1:
            width = st.number_input('Beam web width (in)', 8., 30., 12., step=1., key='mo_bw')
            depth = st.number_input('Beam overall depth (in)', 12., 48., 26., step=1., key='mo_bh')
        with c2:
            col_w = st.number_input('Column width along beam (in)', 10., 40., 16., step=1., key='mo_cw')
            col_d = st.number_input('Column section depth for bending (in)', 10., 40., 16., step=1., key='mo_cd')
        with c3:
            relative = st.checkbox('Explore different relative beam stiffnesses', value=False, key='mo_variable_ei')
            support_faces = st.checkbox('Evaluate support-face (not centerline) moments', value=True, key='mo_faces')

        spans = []
        dead, live, factors = [], [], []
        for i in range(n):
            with st.container(border=True):
                row = st.columns(4)
                default = ORIGINAL_SPANS[i] if i < 3 else 27.
                spans.append(row[0].number_input(f'Span {i+1} centerline length (ft)', 8., 80., default, step=1., key=f'mo_span_{i}'))
                if model == 'Direct beam line loads':
                    dead.append(row[1].number_input(f'Span {i+1} D (kip/ft)', 0., 20., 2.35, step=.05, key=f'mo_d_{i}'))
                    live.append(row[2].number_input(f'Span {i+1} L (kip/ft)', 0., 20., 1.26, step=.05, key=f'mo_l_{i}'))
                else:
                    row[1].caption('Tributary floor loads below')
                    row[2].caption('Shared D and L across spans')
                factors.append(row[3].number_input(f'Span {i+1} EI factor', .2, 5., 1., step=.1,
                                                   disabled=not relative, key=f'mo_ei_{i}'))
        load_parts = None
        if model == 'Floor tributary loading':
            st.markdown('**Tributary floor load calculation**')
            a,b,c = st.columns(3)
            with a:
                tleft=st.number_input('Tributary width left of beam (ft)',0.,30.,11.,step=.5,key='mo_tleft')
                tright=st.number_input('Tributary width right of beam (ft)',0.,30.,10.,step=.5,key='mo_tright')
                slab=st.number_input('Slab thickness (in)',3.,16.,6.,step=.5,key='mo_slab')
            with b:
                sdl=st.number_input('Superimposed dead load (psf)',0.,300.,25.,step=5.,key='mo_sdl')
                livepsf=st.number_input('Floor live load (psf)',0.,300.,60.,step=5.,key='mo_ll')
                gamma=st.number_input('Concrete unit weight (pcf)',100.,165.,150.,step=5.,key='mo_weight')
            with c:
                st.write('Uniform tributary-width teaching assumption. Beam self-weight is the web **below the slab** so slab weight is not counted twice.')
            load_parts = floor_line_loads(tleft,tright,slab,width,depth,sdl,livepsf,gamma)
            dead = [load_parts['dead_klf']]*n
            live = [load_parts['live_klf']]*n
            st.dataframe(pd.DataFrame([
                {'Dead load component':'Slab self weight','kip/ft':load_parts['slab_self_klf']},
                {'Dead load component':'Superimposed dead load','kip/ft':load_parts['superimposed_klf']},
                {'Dead load component':'Beam drop below slab','kip/ft':load_parts['beam_drop_klf']},
                {'Dead load component':'Total dead D','kip/ft':load_parts['dead_klf']},
                {'Dead load component':'Live L','kip/ft':load_parts['live_klf']},
            ]), hide_index=True, use_container_width=True)
        return spans, dead, live, factors, width, depth, col_w, col_d, support_faces, load_parts, relative


def _restraint(spans, factors, beam_width, beam_depth, col_w, col_d, face_option):
    with st.container(border=True):
        st.markdown('### 2 · Choose an elastic structural model')
        model = st.radio('Column rotational restraint',
            ('Beam continuous over vertically supported joints (no columns)',
             'Beam with equivalent upper and lower column rotational springs'),
            index=1, key='mo_restraint')
        gross_i=rectangular_inertia(beam_width,beam_depth)
        beam_ei = tuple(gross_i*x for x in factors)
        springs=(0.,)*(len(spans)+1)
        if model.startswith('Beam with'):
            c1,c2,c3=st.columns(3)
            with c1:
                top=st.number_input('Upper column clear height (ft)',6.,24.,12.,step=1.,key='mo_top')
                bottom=st.number_input('Lower column clear height (ft)',6.,24.,12.,step=1.,key='mo_bottom')
            with c2:
                far_fixed=st.radio('Column far-end rotation restraint',
                                  ('Fixed rotations', 'Pinned rotations'), key='mo_fixed')
            with c3:
                multiplier=st.slider('Column-to-beam effective EI multiplier',.25,2.,1.,step=.05,key='mo_ratio')
            springs=rotational_springs_from_columns(col_w,col_d,top,bottom,len(spans)+1,
                      upper_far_end_fixed=far_fixed=='Fixed rotations',
                      lower_far_end_fixed=far_fixed=='Fixed rotations',
                      stiffness_factor=multiplier)
            st.caption('Each upper/lower column is represented by a rotational spring (4EI/L for a fixed far end or 3EI/L for a pinned far end). '
                'No story sway, joint translation, column shears or frame redistribution is modeled. '
                'Gross-section EI (with adjustable effective ratio) is an assumption, not a calculated cracked stiffness.')
        else:
            st.caption('All joints are vertically supported and can rotate. Interior joints remain rotationally continuous across adjacent beam spans. '
                       'The external spans are therefore not fixed at their far ends.')
        face_widths = (col_w if face_option else 0.,)*(len(spans)+1)
        return beam_ei,springs,face_widths,model.startswith('Beam with')


def _results_table(envelope):
    rows=[]
    for result in envelope.span_results():
        i=result['span']; letter=chr(64+i); next_letter=chr(65+i)
        rows.extend([
            {'Member/location':f'{letter}–{next_letter} · midspan', 'Type':'Positive midspan',
             'Factored Mu (kip-ft)':result['midspan_max_kft'], 'Governing pattern':result['midspan_case']},
            {'Member/location':f'{letter}–{next_letter} · peak sagging', 'Type':'Maximum positive in clear span',
             'Factored Mu (kip-ft)':result['peak_positive_kft'], 'Governing pattern':result['peak_positive_case']},
            {'Member/location':f'{letter}–{next_letter} · {letter} face', 'Type':'Minimum at left face',
             'Factored Mu (kip-ft)':result['left_face_min_kft'], 'Governing pattern':result['left_face_case']},
            {'Member/location':f'{letter}–{next_letter} · {next_letter} face', 'Type':'Minimum at right face',
             'Factored Mu (kip-ft)':result['right_face_min_kft'], 'Governing pattern':result['right_face_case']},
        ])
    df=pd.DataFrame(rows)
    df['Factored Mu (kip-ft)']=df['Factored Mu (kip-ft)'].round(2)
    return df


def moment_page():
    _header()
    spans,D,L,factors,b,h,cw,cd,faces,parts,variable=_inputs()
    EI,springs,face_widths,has_columns=_restraint(spans,factors,b,h,cw,cd,faces)
    try:
        beam=analyze_moment_frame(spans,D,L,EI,springs,face_widths)
    except (ValueError,ArithmeticError) as ex:
        st.error(f'Please revise beam geometry and load assumptions: {ex}')
        return

    with st.container(border=True):
        st.markdown('### 3 · Applied factored loads and pattern cases')
        st.write('The stiffness model evaluates **1.4D** plus every on/off arrangement of **1.2D + 1.6L** over complete spans. '
                 f'For {beam.nspans} spans, this gives **{len(beam.cases)}** load cases.')
        choice=st.selectbox('View a factored loading pattern',range(len(beam.cases)),
              format_func=lambda i:beam.cases[i].name,key='mo_case')
        pattern=beam.cases[choice]
        st.plotly_chart(beam_load_figure(beam,pattern,has_columns),use_container_width=True)
        st.caption('This diagram illustrates a single selected case. The moment envelope below combines *all* cases, '
                   'so its positive and negative extremes need not arise from the same loading pattern.')

    with st.container(border=True):
        st.markdown('### 4 · Moment envelope and governing sections')
        st.plotly_chart(moment_envelope_figure(beam,pattern),use_container_width=True)
        df=_results_table(beam)
        st.dataframe(df,hide_index=True,use_container_width=True)
        st.download_button('Download moment summary (CSV)',df.to_csv(index=False).encode('utf-8'),
                           file_name='rc_beam_moment_envelope.csv',mime='text/csv',key='mo_download')
        st.caption('Sagging (bottom tension) is positive; hogging (top tension) is negative. '
                   'Support-face values are evaluated from **centerline reactions and member-end moments**, '
                   'using the specified half-column width. Interior support faces can have different moments on their two sides.')

    with st.container(border=True):
        st.markdown('### 5 · Compare with ACI 318-19 approximate moment coefficients')
        st.write('ACI §6.5.1 limits the coefficient method to prismatic members, uniformly distributed loads, '
                 'at least two spans, live load no more than three times dead load, and adjacent lengths within 20%. '
                 'These checks are kept separate from the stiffness solver.')
        if not has_columns:
            st.warning('This example does not include integral exterior column restraint. The simplified comparison '
                       'below assumes exterior supports integral with columns, so it is disabled for the current structural model.')
        else:
            eligible,reasons=coefficient_eligibility(beam,prismatic=not variable or len(set(factors))==1)
            if eligible:
                aci,notice=approximate_moment_table(beam)
                frame_df=pd.DataFrame([{
                    'Location':r.location,'Type':r.kind,'ACI approximation':r.coefficient,
                    'ACI |Mu| (kip-ft)':round(abs(r.value_kft),2),
                    'Elastic |Mu| (kip-ft)':round(abs(r.structural_kft),2),
                    'Elastic / ACI':(round(abs(r.structural_kft)/abs(r.value_kft),3) if abs(r.value_kft)>1e-12 else float("nan"))
                } for r in aci])
                st.dataframe(frame_df,hide_index=True,use_container_width=True)
                st.caption('The elastic value is evaluated at the named face/midspan from complete-span live-load patterns. '
                           'The coefficient method is a separate **approximation**, not a proof of structural-analysis accuracy. '
                           'Table locations and special support conditions must be checked against the adopted ACI edition.')
            else:
                st.warning('Coefficient comparison is unavailable under these trial assumptions: '+ ' '.join(reasons))

    with st.container(border=True):
        st.markdown('### 6 · Influence-line exploration (optional)')
        st.write('Select a section to see how a moving *uniformly distributed* live load changes its moment. '
                 'This illustrates partial-span adverse loading; the primary structural-analysis results above use whole-span load patterns.')
        show=st.checkbox('Show moment influence line and moving-live-load comparison',value=False,key='mo_influence_on')
        if show:
            span_id=st.selectbox('Span containing selected section',list(range(len(spans))),
                                 format_func=lambda x:f'Span {x+1}',key='mo_inf_span')
            left,right=beam.faces(span_id)
            x=st.slider('Position of selected section (ft from span left joint)',left,right,(left+right)/2,
                        step=.1,key='mo_inf_x')
            infl=moment_influence_line(beam,span_id,x)
            st.plotly_chart(moment_influence_figure(infl,beam.supports_ft),use_container_width=True)
            old_range=beam.at(span_id,x)
            moving=with_moving_live_load(beam)
            new_range=moving.at(span_id,x)
            st.dataframe(pd.DataFrame([
                {'Envelope':'Whole-span live-load patterns','Minimum Mu (kip-ft)':old_range[0],
                 'Maximum Mu (kip-ft)':old_range[1]},
                {'Envelope':'Moving UDL on adverse influence regions','Minimum Mu (kip-ft)':new_range[0],
                 'Maximum Mu (kip-ft)':new_range[1]},
            ]).round(2),hide_index=True,use_container_width=True)
            st.caption('The influence line models a unit vertical point force for *influence ordinates*; the actual variable live loading is uniform. '
                       'Only gravity loading and linear elastic beam response are considered.')
    with st.container(border=True):
        st.markdown('### Think like an engineer')
        st.write('**Before changing the model:** Predict which span has the largest midspan positive moment and which support has the largest negative moment.')
        st.write('**Try:** Load alternate spans; increase column stiffness; change one beam EI factor. '
                 'Which effects change the support negative moment most?')
        st.write('**Explain:** Why might a beam stiffness model differ from the approximate ACI coefficient method? '
                 'Why must the actual section at the face of a column be checked?')
        st.caption('Important limitations: no lateral sidesway, no joint translation or beam-column joint panel analysis; '
                   'column stiffness is approximated by springs, not actual frame members. '
                   'No cracked-section stiffness iteration, shear deformation, concentrated point loads, '
                   'torsion, member capacity, development, detailing, or seismic analysis.')