"""Original instructional Plotly drawings for multi-span beam bending moments."""
from itertools import accumulate
import numpy as np
import plotly.graph_objects as go

INK='#30485e';BLUE='#3a7ca5';ORANGE='#c07848';RED='#bc6161';TEAL='#268577'


def beam_load_figure(env, case=None, show_columns=True):
    case=case or env.cases[-1]
    xnodes=np.cumsum([0.,*env.spans_ft]);total=float(xnodes[-1])
    fig=go.Figure()
    fig.add_shape(type='line',x0=0,x1=total,y0=0,y1=0,line=dict(color=INK,width=7))
    for j,x in enumerate(xnodes):
        a=max(.3,total*.011)
        fig.add_shape(type='path',path=f'M {x},-.08 L {x-a},-.40 L {x+a},-.40 Z',
                      line=dict(color=INK,width=1.5),fillcolor='rgba(100,120,140,.22)')
        if show_columns:
            # Original schematic: columns only as rotational restraint springs.
            fig.add_shape(type='rect',x0=x-a*.36,x1=x+a*.36,y0=-.9,y1=.0,
                          line=dict(color='#738a9d',width=1),fillcolor='rgba(115,138,157,.16)')
            fig.add_shape(type='rect',x0=x-a*.36,x1=x+a*.36,y0=.0,y1=.65,
                          line=dict(color='#738a9d',width=1),fillcolor='rgba(115,138,157,.16)')
        fig.add_annotation(x=x,y=-1.06,text=f'<b>{chr(65+j)}</b>',showarrow=False,
                           font=dict(size=12,color=INK))
    for i,L in enumerate(env.spans_ft):
        x0=xnodes[i];x1=xnodes[i+1];mid=(x0+x1)/2
        w=case.loads_klf[i]
        if w>1e-10:
            for xx in np.linspace(x0+.09*L,x1-.09*L,8):
                fig.add_annotation(x=float(xx),y=.12,ax=float(xx),ay=1.03,
                    xref='x',yref='y',axref='x',ayref='y',text='',showarrow=True,
                    arrowcolor=BLUE,arrowhead=2,arrowwidth=1.5)
        fig.add_annotation(x=mid,y=1.31,text=f'<b>Factored w={w:.2f} kip/ft</b>',
                           showarrow=False,font=dict(size=11,color=BLUE))
        fig.add_annotation(x=mid,y=-1.30,text=f'{L:g} ft',showarrow=False,
                           font=dict(size=11,color=INK))
    fig.update_layout(height=300,margin=dict(l=12,r=12,t=37,b=15),
                      title=dict(text='Beam loading · '+case.name,x=.03,font=dict(size=15)),
                      xaxis=dict(range=[-total*.06,total*1.06],visible=False),
                      yaxis=dict(range=[-1.6,1.65],visible=False),
                      plot_bgcolor='rgba(0,0,0,0)',paper_bgcolor='rgba(0,0,0,0)')
    return fig


def moment_envelope_figure(env,selected_case=None,comparison=None):
    total=float(sum(env.spans_ft));fig=go.Figure()
    offset=0.
    for i,L in enumerate(env.spans_ft):
        local=np.linspace(0.,L,91)
        x=offset+local
        ext=[env.at(i,float(xx)) for xx in local]
        lo=[z[0] for z in ext];hi=[z[1] for z in ext]
        fig.add_trace(go.Scatter(x=x,y=lo,mode='lines',name='Minimum Mu',
                     legendgroup='min',showlegend=i==0,line=dict(color=RED,width=2),
                     hovertemplate='x=%{x:.2f} ft<br>Mmin=%{y:.2f} kip-ft<extra></extra>'))
        fig.add_trace(go.Scatter(x=x,y=hi,mode='lines',name='Maximum Mu',
                     legendgroup='max',showlegend=i==0,
                     fill='tonexty',fillcolor='rgba(80,145,181,.10)',
                     line=dict(color=BLUE,width=2),
                     hovertemplate='x=%{x:.2f} ft<br>Mmax=%{y:.2f} kip-ft<extra></extra>'))
        if comparison is not None:
            cmp=[comparison.at(i,float(xx)) for xx in local]
            for side,col,name in ((0,ORANGE,'Whole-span min'),(1,TEAL,'Whole-span max')):
                fig.add_trace(go.Scatter(x=x,y=[v[side] for v in cmp],mode='lines',
                       line=dict(dash='dot',color=col,width=1.5),
                       name=name,showlegend=i==0,legendgroup=name))
        if selected_case is not None:
            fig.add_trace(go.Scatter(x=x,y=[selected_case.moment(i,float(xx)) for xx in local],
                       mode='lines',name='Selected load case',showlegend=i==0,
                       line=dict(color=INK,width=2.5,dash='dash'),legendgroup='selection'))
        f1,f2=env.faces(i)
        for xmark in (offset+f1,offset+f2):
            fig.add_vline(x=xmark,line_dash='dot',line_color='#9aa9b9',line_width=.8)
        offset+=L
        fig.add_vline(x=offset,line_color='#a7b5c2',line_width=1)
    fig.add_hline(y=0,line_color=INK,line_width=.8)
    fig.update_layout(height=440,margin=dict(l=15,r=22,t=25,b=78),
            xaxis_title='Distance from column A centerline (ft)',
            yaxis_title='Factored bending moment Mu (kip-ft; sagging positive)',
            legend=dict(orientation='h',y=-.27),hovermode='x unified')
    return fig


def moment_influence_figure(influence,supports):
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=influence.positions_ft,y=influence.ordinates,
                  mode='lines',line=dict(color=BLUE,width=2),name='Moment influence line'))
    for color,intervals,label in [(TEAL,influence.positive_regions,'Load for +moment'),
                                   (ORANGE,influence.negative_regions,'Load for −moment')]:
        for a,b in intervals:
            fig.add_vrect(x0=a,x1=b,fillcolor=color,opacity=.10,line_width=0)
    for s in supports:fig.add_vline(x=s,line_color='#9aa9b9',line_width=.8)
    fig.add_hline(y=0,line_color=INK,line_width=1)
    fig.update_layout(height=285,margin=dict(l=10,r=20,t=20,b=45),
                    xaxis_title='Position of unit load (ft from A)',
                    yaxis_title='Influence ordinate (kip-ft/kip)',showlegend=False)
    return fig