"""Original Plotly learning illustrations for load paths, shear envelopes and stirrups."""
import math
import numpy as np
import plotly.graph_objects as go

from .shear_layout import SpanStirrupLayout
from .shear_zones import ZonedSpanLayout

INK = '#263c4d'
DEAD = '#366c8c'
LIVE = '#c1784d'
STEEL = '#277c83'


def _axis(fig, total, low, high, height):
    fig.update_layout(
        height=height, margin=dict(l=20,r=20,t=48,b=25),
        plot_bgcolor='rgba(0,0,0,0)', paper_bgcolor='rgba(0,0,0,0)',
        showlegend=False,
        xaxis=dict(range=[-total*.045,total*1.045],visible=False),
        yaxis=dict(range=[low,high],visible=False,fixedrange=True),
    )
    return fig


def _supports(fig, positions, baseline=0.0):
    for i,x in enumerate(positions):
        w=max(0.14, (positions[-1]-positions[0])*.012)
        fig.add_shape(type='path',path=f'M {x},{baseline-.12} L {x-w},{baseline-.55} L {x+w},{baseline-.55} Z',
                      line=dict(color=INK,width=1.5),fillcolor='rgba(83,114,133,.16)')
        fig.add_annotation(x=x,y=baseline-.84,text=f'<b>{chr(65+i)}</b>',showarrow=False,font=dict(size=12,color=INK))


def loaded_beam_figure(spans_ft, dead, live, load_factor=None, title='Beam and applied distributed loads'):
    """Elevation of support positions and uniform loads, with input D and L labels.

    `load_factor` gives *illustrated factored uniform line loads* (kip/ft),
    not the entire moving or pattern-loading envelope.
    """
    if not (len(spans_ft)==len(dead)==len(live) and 1 <= len(spans_ft)<=4):
        raise ValueError('Matching arrays for 1–4 spans are required.')
    if any(L<=0 for L in spans_ft) or any(v<0 for v in list(dead)+list(live)):
        raise ValueError('Positive spans and nonnegative loads are required.')
    if load_factor is None:
        load_factor=[1.2*d+1.6*l for d,l in zip(dead,live)]
    if len(load_factor)!=len(spans_ft):
        raise ValueError('Illustrated load case must match span count.')
    boundaries=np.cumsum([0.,*spans_ft])
    total=float(boundaries[-1])
    fig=go.Figure()
    fig.add_shape(type='line',x0=0,x1=total,y0=0,y1=0,line=dict(color=INK,width=7))
    _supports(fig,boundaries)
    for i,L in enumerate(spans_ft):
        x0=boundaries[i];x1=boundaries[i+1];mid=(x0+x1)/2
        # All input loads are uniform in this teaching model. Display a few arrows
        # for nonzero loads and retain the magnitude as exact text.
        if load_factor[i]>1e-12:
            arrow_x=np.linspace(x0+.08*L,x1-.08*L,7)
            for xx in arrow_x:
                fig.add_annotation(x=float(xx),y=.08,ax=float(xx),ay=1.0,
                                   xref='x',yref='y',axref='x',ayref='y',
                                   text='',showarrow=True,arrowhead=2,arrowsize=.85,
                                   arrowwidth=1.7,arrowcolor=DEAD)
        fig.add_annotation(x=mid,y=1.65,
                           text=f'<b>D={dead[i]:g}, L={live[i]:g} kip/ft</b>',
                           showarrow=False,font=dict(size=12,color=INK))
        fig.add_annotation(x=mid,y=1.3,
                           text=f'Illustrated factored w={load_factor[i]:.2f} kip/ft',
                           showarrow=False,font=dict(size=11,color=DEAD))
        fig.add_annotation(x=mid,y=-1.05,text=f'{L:g} ft',showarrow=False,
                           font=dict(size=11,color=INK))
    fig.update_layout(title=dict(text=title,font=dict(size=15,color=INK),x=.03))
    return _axis(fig,total,-1.32,2.05,280)


def shear_envelope_figure(env, capacities=None, face_offset_in=None, d_in=None,
                          critical_d=False, comparison_env=None, zoned_layouts=None):
    """Plot both signed envelope boundaries and optional selected per-span φVn.

    Envelope for simple spans accounts for moving live-load boundaries; continuous
    spans account for whole-span live-load patterns in the FE model.
    """
    if comparison_env is not None and comparison_env.spans != env.spans:
        raise ValueError("Comparison envelope must use the same span geometry.")
    if capacities is not None and zoned_layouts is not None:
        raise ValueError("Select either uniform capacities or zoned capacities, not both.")
    if zoned_layouts is not None and (len(zoned_layouts) != env.nspans or
                                      any(abs(z.length_ft - L) > 1e-8
                                          for z,L in zip(zoned_layouts,env.spans))):
        raise ValueError("Zoned layouts must match the shear envelope spans.")
    fig=go.Figure()
    left=0.
    for i,L in enumerate(env.spans):
        local=np.linspace(0,float(L),161)
        ranges=[env.at(i,float(x)) for x in local]
        g=local+left
        lower=np.array([a for a,b in ranges]);upper=np.array([b for a,b in ranges])
        fig.add_trace(go.Scatter(x=g,y=lower,mode='lines',line=dict(color='#6389b2',width=2),
                                 name='Minimum Vu',showlegend=i==0,legendgroup='lower',
                                 hovertemplate='x=%{x:.2f} ft<br>Vmin=%{y:.2f} kip<extra></extra>'))
        fig.add_trace(go.Scatter(x=g,y=upper,mode='lines',line=dict(color='#b8664a',width=2),
                                 fill='tonexty',fillcolor='rgba(120,153,185,.13)',
                                 name='Maximum Vu',showlegend=i==0,legendgroup='upper',
                                 hovertemplate='x=%{x:.2f} ft<br>Vmax=%{y:.2f} kip<extra></extra>'))
        if comparison_env is not None:
            compare=[comparison_env.at(i,float(x)) for x in local]
            for which,title in [(0,'Whole-span pattern minimum'),(1,'Whole-span pattern maximum')]:
                vals=[v[which] for v in compare]
                fig.add_trace(go.Scatter(x=g,y=vals,mode='lines',
                             line=dict(color='#646e7c',width=1.7,dash='dash'),
                             name=title,showlegend=i==0,
                             legendgroup='pattern_'+str(which),
                             hovertemplate='x=%{x:.2f} ft<br>'+title+'=%{y:.2f} kip<extra></extra>'))
        if capacities is not None:
            cap=capacities[i]
            for sign in [-1,1]:
                fig.add_trace(go.Scatter(x=[left,left+L],y=[sign*cap]*2,
                         mode='lines',line=dict(color=STEEL,width=2,dash='dash'),
                         showlegend=i==0 and sign==1,
                         name='Selected ±φVn',legendgroup='capacity',
                         hovertemplate='Selected φVn='+f'{cap:.2f} kip<extra></extra>'))
        if zoned_layouts is not None:
            for zone in zoned_layouts[i].zones:
                for sign in (-1, 1):
                    fig.add_trace(go.Scatter(
                        x=[left+zone.start_ft,left+zone.end_ft],
                        y=[sign*zone.capacity_kip]*2,mode='lines',
                        line=dict(color=STEEL,width=2.6,dash='dash'),
                        name='Zoned ±φVn',legendgroup='zoned_capacity',
                        showlegend=(i==0 and zone is zoned_layouts[0].zones[0] and sign==1),
                        hovertemplate=(f'Span {i+1}, {zone.side} zone {zone.number}'
                            f'<br>{zone.label}<br>φVn={zone.capacity_kip:.2f} kip'
                            '<extra></extra>')))
        if face_offset_in is not None and d_in is not None:
            offset=(face_offset_in+(d_in if critical_d else 0))/12
            if offset < L/2:
                for station in (left+offset,left+L-offset):
                    fig.add_vline(x=station,line_dash='dot',line_width=1,line_color='#94a5b0')
        left+=L
        fig.add_vline(x=left,line_width=1,line_color='#b2bcc4')
    fig.add_hline(y=0,line_color='#556773',line_width=1)
    fig.update_layout(height=385,margin=dict(l=16,r=28,t=25,b=50),
                      xaxis_title='Distance from left support center (ft)',
                      yaxis_title='Factored shear Vu (kip)',
                      legend=dict(orientation='h',y=-.29),hovermode='x unified')
    return fig


def reinforcement_elevation_figure(layouts: list[SpanStirrupLayout]):
    """Show a *selected illustrative* uniform-per-span reinforcement arrangement.

    Geometry is intentionally schematic; horizontal distances follow inputs,
    but no construction hooks or anchorage have been checked.
    """
    if not layouts:
        raise ValueError('At least one span arrangement is required.')
    lengths=[z.length_ft for z in layouts]
    b=np.cumsum([0.,*lengths]);total=float(b[-1]);fig=go.Figure()
    fig.add_shape(type='rect',x0=0,x1=total,y0=-.42,y1=.42,
                  line=dict(color=INK,width=2),fillcolor='rgba(127,148,164,.15)')
    fig.add_shape(type='line',x0=0,x1=total,y0=-.24,y1=-.24,
                  line=dict(color='#73899a',width=2))
    fig.add_shape(type='line',x0=0,x1=total,y0=.24,y1=.24,
                  line=dict(color='#73899a',width=2))
    _supports(fig,b)
    xs=[];ys=[]
    for i,z in enumerate(layouts):
        start=b[i]
        # One continuous trace (rather than hundreds of individual shapes).
        for x in z.positions_ft:
            xx=start+x
            xs.extend([xx,xx,None]);ys.extend([-.30,.30,None])
        mid=(b[i]+b[i+1])/2
        fig.add_annotation(x=mid,y=.92,text=f'<b>Span {i+1}</b> · {z.label}',
                           showarrow=False,font=dict(size=12,color=STEEL))
        fig.add_annotation(x=mid,y=-1.08,
                           text=f'{z.count} stirrup sets · illustrated pitch {z.actual_pitch_in:.2f} in',
                           showarrow=False,font=dict(size=11,color=INK))
    fig.add_trace(go.Scatter(x=xs,y=ys,mode='lines',connectgaps=False,
                             line=dict(color=STEEL,width=2),name='Selected stirrup sets',
                             hoverinfo='skip'))
    fig.update_layout(title=dict(text='Selected stirrup arrangement (instructional elevation)',
                                 font=dict(size=15,color=INK),x=.03))
    return _axis(fig,total,-1.40,1.43,305)


def influence_line_figure(influence, support_positions):
    """Unit-load shear influence line and exact adverse UDL loading intervals.

    Colored vertical bands show where a moving uniform *live load* should be
    applied to maximize positive (blue) and negative (amber) factored shear.
    Only one sign of the influence line is loaded for either extreme.
    """
    fig=go.Figure()
    pos_color='rgba(54,129,174,.14)'
    neg_color='rgba(196,124,70,.14)'
    for z0,z1 in influence.positive_regions:
        if z1-z0>1e-7:
            fig.add_vrect(x0=z0,x1=z1,fillcolor=pos_color,line_width=0,layer='below')
    for z0,z1 in influence.negative_regions:
        if z1-z0>1e-7:
            fig.add_vrect(x0=z0,x1=z1,fillcolor=neg_color,line_width=0,layer='below')
    fig.add_trace(go.Scatter(x=influence.positions_ft,y=influence.ordinates,
            name='Shear influence line',mode='lines',line=dict(color=INK,width=2.5),
            hovertemplate='Moving load at x=%{x:.2f} ft<br>Shear ordinate=%{y:.3f}<extra></extra>'))
    fig.add_hline(y=0,line_color='#7a8790',line_width=1)
    x= float(support_positions[influence.target_span]+influence.station_ft)
    fig.add_vline(x=x,line_dash='dot',line_color='#ad463a',line_width=2,
                  annotation_text='Selected section',annotation_position='top right')
    for j,location in enumerate(support_positions):
        fig.add_vline(x=float(location),line_color='#bdc8d0',line_width=1,
                      annotation_text=chr(65+j),annotation_position='bottom')
    fig.add_trace(go.Scatter(x=[None],y=[None],mode='markers',name='Load for maximum +Vu',
                 marker=dict(color=pos_color,size=11,symbol='square')))
    fig.add_trace(go.Scatter(x=[None],y=[None],mode='markers',name='Load for minimum −Vu',
                 marker=dict(color=neg_color,size=11,symbol='square')))
    fig.update_layout(height=355,margin=dict(l=15,r=25,t=30,b=55),
                 xaxis_title='Position of moving unit load (ft)',
                 yaxis_title='Shear influence-line ordinate (dimensionless)',
                 hovermode='x',legend=dict(orientation='h',y=-.32))
    return fig


def critical_live_loading_figure(spans_ft, dead_klf, live_klf, influence,
                                 extreme='positive'):
    """Beam elevation displaying influence-line-selected partial-span live loads.

    Factored dead load is present throughout. Colored arrows identify only the
    regions loaded by factored live load to maximize the requested shear sign.
    This figure explains the demand envelope, not a load specification.
    """
    if extreme not in ('positive','negative'):
        raise ValueError("Choose positive or negative shear extreme.")
    if not (len(spans_ft)==len(dead_klf)==len(live_klf)):
        raise ValueError("Span, dead load and live load arrays must match.")
    boundaries=np.cumsum([0.,*spans_ft]);total=float(boundaries[-1])
    fig=go.Figure()
    fig.add_shape(type='line',x0=0,x1=total,y0=0,y1=0,
                  line=dict(color=INK,width=7))
    _supports(fig,boundaries)
    for i,L in enumerate(spans_ft):
        start=boundaries[i]
        xs=np.linspace(start+.05*L,start+.95*L,8)
        if dead_klf[i]>0:
            for xx in xs:
                fig.add_annotation(x=float(xx),y=.12,ax=float(xx),ay=.95,
                                   xref='x',yref='y',axref='x',ayref='y',
                                   text='',showarrow=True,arrowhead=2,
                                   arrowwidth=1.2,arrowcolor='#8997a0')
        fig.add_annotation(x=start+.5*L,y=1.06,
                text=f'1.2D={1.2*dead_klf[i]:.2f} kip/ft',
                showarrow=False,font=dict(size=11,color='#667681'))
        fig.add_annotation(x=start+.5*L,y=-.92,text=f'{L:g} ft',
                showarrow=False,font=dict(size=11,color=INK))
    regions=influence.positive_regions if extreme=='positive' else influence.negative_regions
    for a,b in regions:
        if b-a<=1e-7:
            continue
        mid=(a+b)/2
        j=min(len(spans_ft)-1,int(np.searchsorted(boundaries[1:],mid,side='right')))
        if live_klf[j]<=1e-12:
            continue
        fig.add_shape(type='rect',x0=a,x1=b,y0=1.23,y1=1.43,
                line=dict(width=0),fillcolor='rgba(47,125,170,.22)' if extreme=='positive' else 'rgba(197,118,62,.22)')
        xvals=np.linspace(a+.05*(b-a),b-.05*(b-a),
                          min(14,max(2,int((b-a)/3)+1)))
        for xx in xvals:
            fig.add_annotation(x=float(xx),y=.14,ax=float(xx),ay=1.45,
                               xref='x',yref='y',axref='x',ayref='y',
                               text='',showarrow=True,arrowhead=2,
                               arrowwidth=1.65,arrowcolor='#3380ac' if extreme=='positive' else '#c57740')
        fig.add_annotation(x=mid,y=1.79,text=f'1.6L={1.6*live_klf[j]:.2f} kip/ft',
                 showarrow=False,font=dict(size=11,color=INK))
    section_x=float(boundaries[influence.target_span]+influence.station_ft)
    fig.add_annotation(x=section_x,y=-.04,ax=section_x,ay=-.67,
                       xref='x',yref='y',axref='x',ayref='y',showarrow=True,
                       arrowhead=2,arrowcolor='#ae4b47',arrowwidth=2,text='Section')
    sign='maximum positive' if extreme=='positive' else 'minimum negative'
    fig.update_layout(title=dict(text=f'Critical partial-span live loading for {sign} shear',
                                 font=dict(size=15,color=INK),x=.03))
    return _axis(fig,total,-1.22,2.15,305)


ZONED_COLORS = ('#bd6b50', '#3c7fa8', '#348478')


def zoned_reinforcement_elevation_figure(layouts: list[ZonedSpanLayout]):
    """Illustrate selected physical stirrup locations and 1–3 zones per half-span.

    Stirrups are drawn at their actual longitudinal positions, with one set
    shared at each change of spacing; hooks and anchorage are NOT modeled.
    """
    if not layouts:
        raise ValueError('At least one zoned span is required.')
    lengths=[z.length_ft for z in layouts]
    boundaries=np.cumsum([0.,*lengths]);total=float(boundaries[-1]);fig=go.Figure()
    fig.add_shape(type='rect',x0=0,x1=total,y0=-.35,y1=.35,
                  line=dict(color=INK,width=1.7),fillcolor='rgba(127,148,164,.12)')
    fig.add_shape(type='line',x0=0,x1=total,y0=-.23,y1=-.23,
                  line=dict(color='#73899a',width=2))
    fig.add_shape(type='line',x0=0,x1=total,y0=.23,y1=.23,
                  line=dict(color='#73899a',width=2))
    _supports(fig,boundaries)
    for i,span in enumerate(layouts):
        offset=float(boundaries[i]);mid=offset+span.length_ft/2
        for zone in span.zones:
            color=ZONED_COLORS[zone.number-1]
            x0=offset+zone.start_ft;x1=offset+zone.end_ft
            fig.add_shape(type='rect',x0=x0,x1=x1,y0=-.34,y1=.34,
                          line=dict(width=0),fillcolor=['rgba(189,107,80,.14)',
                          'rgba(60,127,168,.13)','rgba(52,132,120,.13)'][zone.number-1])
            fig.add_trace(go.Scatter(x=[(x0+x1)/2],y=[0],mode='markers',
                      marker=dict(size=12,color=color,opacity=0.01),showlegend=False,
                      hovertemplate=(f'Span {span.span_number}, {zone.side} support'
                           f'<br>Zone {zone.number}: {zone.label}'
                           f'<br>Local segment {zone.start_ft:.2f}–{zone.end_ft:.2f} ft'
                           f'<br>Max studied |Vu| {zone.demand_kip:.2f} kip'
                           f'<br>φVn {zone.capacity_kip:.2f} kip<extra></extra>')))
            # Use labels only when enough display width to avoid collisions.
            if (x1-x0)/total >= .075:
                fig.add_annotation(x=(x0+x1)/2,y=.72,
                       text=f'<b>Z{zone.number} · s ≤ {zone.spacing_in:g} in</b>',
                       font=dict(size=10,color=color),showarrow=False)
        # Bars are drawn once even at coincident transitions and at midspan.
        xvalues=[];yvalues=[]
        for x in span.positions_ft:
            g=offset+x
            xvalues.extend([g,g,None]);yvalues.extend([-.27,.27,None])
        fig.add_trace(go.Scatter(x=xvalues,y=yvalues,mode='lines',
                    line=dict(color=INK,width=1.6),name='Stirrups (schematic)',
                    showlegend=(i==0),hoverinfo='skip'))
        fig.add_annotation(x=mid,y=-1.07,
                    text=f'Span {i+1} · {span.count} stirrup sets',
                    showarrow=False,font=dict(size=11,color=INK))
    for i,color in enumerate(ZONED_COLORS):
        if any(z.number==i+1 for span in layouts for z in span.zones):
            fig.add_trace(go.Scatter(x=[None],y=[None],mode='markers',
              name=f'Zone {i+1} from support',marker=dict(color=color,size=10,symbol='square')))
    fig.update_layout(height=340,margin=dict(l=15,r=15,t=42,b=42),
        title=dict(text='Stirrup spacing zones (instructional elevation)',x=.02,
                   font=dict(color=INK,size=15)),
        legend=dict(orientation='h',y=-.18))
    fig.update_xaxes(range=[-total*.03,total*1.03],title='Beam length from left end (ft)',showgrid=False)
    fig.update_yaxes(range=[-1.34,1.12],visible=False)
    return fig