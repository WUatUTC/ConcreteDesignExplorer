"""Elastic bending-moment influence lines and exact adverse moving-UDL integrals.

Piecewise cubic in the position of a unit vertical point force. The unit load
is a mathematical means of generating influence lines; the moving action
considered for design exploration is a uniformly distributed reducible live
load (not a concentrated truck/axle loading analysis).
"""
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
from .beam_shear import _integrate_signed_cubic
from .moment_frame import _beam_k, MomentEnvelope


@lru_cache(maxsize=48)
def _rotation_inverse(spans:tuple, ei:tuple, springs:tuple):
    n=len(spans);K=np.diag(springs).astype(float)
    for i,(L,v) in enumerate(zip(spans,ei)):
        beam=_beam_k(L,v)
        K[i:i+2,i:i+2]+=beam[np.ix_([1,3],[1,3])]
    return np.linalg.inv(K)


def _polys_for_point(env:MomentEnvelope,target:int,x:float,source:int):
    """Polynomial coefficients for M(x) due to downward unit load at z*L.

    Two polynomials differ at unit-load crossing z=x/L, but M is continuous.
    """
    L=env.spans_ft[source]
    inv=_rotation_inverse(env.spans_ft,env.beam_ei,env.rotational_springs)
    # Hermite N2, N4 at a downward point load; equivalent external nodal
    # rotational loads are -N2, -N4 (translations at supports fixed).
    n2=np.array([0.,L,-2*L,L]);n4=np.array([0.,0.,-L,L])
    theta_l=-(inv[target,source]*n2+inv[target,source+1]*n4)
    theta_r=-(inv[target+1,source]*n2+inv[target+1,source+1]*n4)
    k=_beam_k(env.spans_ft[target],env.beam_ei[target])
    coeff=(-k[1,1]+x*k[0,1])*theta_l+(-k[1,3]+x*k[0,3])*theta_r
    if source==target:
        n1=np.array([1.,0.,-3.,2.])
        coeff=coeff-n2+x*n1
    coeff_left=coeff.copy()
    if source==target:
        coeff_left[0]-=x
        coeff_left[1]+=L
    return tuple(coeff),tuple(coeff_left)


def point_moment_ordinate(env,target:int,x_ft:float,source:int,location_ft:float):
    L=env.spans_ft[source]
    if not (0<=target<env.nspans and 0<=source<env.nspans and
            0<=x_ft<=env.spans_ft[target] and 0<=location_ft<=L):
        raise ValueError('Moment section or point-load station is out of range.')
    z=location_ft/L
    right,left=_polys_for_point(env,target,x_ft,source)
    c=left if source==target and location_ft < x_ft else right
    return sum(v*z**i for i,v in enumerate(c))


@dataclass(frozen=True)
class MomentInfluence:
    target_span:int
    x_ft:float
    positions_ft:tuple[float,...]
    ordinates:tuple[float,...]
    positive_regions:tuple[tuple[float,float],...]
    negative_regions:tuple[tuple[float,float],...]
    positive_contribution_kft:float
    negative_contribution_kft:float


def moving_moment_integrals(env,target:int,x:float):
    if not (0<=target<env.nspans and 0<=x<=env.spans_ft[target]):
        raise ValueError('Section outside the beam.')
    pos=neg=0.
    pos_regions=[];neg_regions=[]
    offset=0.
    for j,L in enumerate(env.spans_ft):
        poly_right,poly_left=_polys_for_point(env,target,x,j)
        split=x/L if j==target else 0.
        pieces=([(0.,split,poly_left),(split,1.,poly_right)]
                if j==target else [(0.,1.,poly_right)])
        for a,b,p in pieces:
            if b-a<1e-12:continue
            p_area,n_area,p_ranges,n_ranges=_integrate_signed_cubic(p,0.,a,b)
            pos+=1.6*env.live_klf[j]*L*p_area
            neg+=1.6*env.live_klf[j]*L*n_area
            pos_regions.extend((offset+L*u,offset+L*v) for u,v in p_ranges)
            neg_regions.extend((offset+L*u,offset+L*v) for u,v in n_ranges)
        offset+=L
    return pos,neg,tuple(pos_regions),tuple(neg_regions)


def moving_moment_range(env:MomentEnvelope,target:int,x:float):
    d14=env.cases[0].moment(target,x)
    d12=env.cases[1].moment(target,x) # the all-zero live pattern
    pos,neg,_,_=moving_moment_integrals(env,target,x)
    return min(d14,d12+neg),max(d14,d12+pos)


def moment_influence_line(env:MomentEnvelope,target:int,x:float,points:int=40):
    if points<8:raise ValueError('At least eight locations per span required.')
    p,n,p_ranges,n_ranges=moving_moment_integrals(env,target,x)
    xs=[];ys=[];offset=0.
    for j,L in enumerate(env.spans_ft):
        candidates=np.linspace(0.,L,points+1)
        if j==target:candidates=np.unique(np.append(candidates,x))
        for a in candidates:
            xs.append(float(offset+a))
            ys.append(point_moment_ordinate(env,target,x,j,float(a)))
        offset+=L
    return MomentInfluence(target,x,tuple(xs),tuple(ys),p_ranges,n_ranges,p,n)