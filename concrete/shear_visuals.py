"""Original Plotly learning illustrations for load paths, shear envelopes and stirrups."""
import math
import numpy as np
import plotly.graph_objects as go

from .shear_layout import SpanStirrupLayout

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
                          critical_d=False):
    """Plot both signed envelope boundaries and optional selected per-span φVn.

    Envelope for simple spans accounts for moving live-load boundaries; continuous
    spans account for whole-span live-load patterns in the FE model.
    """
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
        if capacities is not None:
            cap=capacities[i]
            for sign in [-1,1]:
                fig.add_trace(go.Scatter(x=[left,left+L],y=[sign*cap]*2,
                         mode='lines',line=dict(color=STEEL,width=2,dash='dash'),
                         showlegend=i==0 and sign==1,
                         name='Selected ±φVn',legendgroup='capacity',
                         hovertemplate='Selected φVn='+f'{cap:.2f} kip<extra></extra>'))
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