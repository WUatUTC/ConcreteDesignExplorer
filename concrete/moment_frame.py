"""Transparent gravity-load moment envelopes for classroom reinforced-concrete beams.

Linear Euler-Bernoulli members, vertical translations restrained at beam support
centers, continuous beam rotations, optional elastic rotational column springs.
No sidesway, columns as rotational restraints only; not a complete plane frame.
Units: ft, kip, kip/ft. Beam/column inertias may be in any CONSISTENT units.
"""
from dataclasses import dataclass
from itertools import product
import math
import numpy as np


def rectangular_inertia(width_in: float, depth_in: float) -> float:
    if min(width_in, depth_in) <= 0:
        raise ValueError('Section dimensions must be positive.')
    return width_in * depth_in**3 / 12.0


def floor_line_loads(tributary_left_ft: float = 12.0,
                     tributary_right_ft: float = 11.0,
                     slab_in: float = 6.0,
                     beam_width_in: float = 12.0,
                     beam_depth_in: float = 24.0,
                     sdl_psf: float = 20.0,
                     live_psf: float = 50.0,
                     unit_weight_pcf: float = 150.0):
    """Floor beam gravity line loads; beam drop avoids double-counting slab.

    Assumes tributary slab is continuous over the beam and rectangular beam's
    volume already within slab thickness is counted in slab self weight.
    """
    vals=(tributary_left_ft,tributary_right_ft,slab_in,beam_width_in,
          beam_depth_in,sdl_psf,live_psf,unit_weight_pcf)
    if any(not math.isfinite(v) or v < 0 for v in vals):
        raise ValueError('Load geometry and surface loads must be finite and nonnegative.')
    if slab_in<=0 or beam_width_in<=0 or beam_depth_in<=0 or unit_weight_pcf<=0:
        raise ValueError('Beam and slab dimensions and concrete weight must be positive.')
    tributary=tributary_left_ft+tributary_right_ft
    slab_dead=(slab_in/12)*unit_weight_pcf*tributary/1000
    sdl=sdl_psf*tributary/1000
    beam_drop=max(0,beam_depth_in-slab_in)/12*beam_width_in/12*unit_weight_pcf/1000
    return {'tributary_ft':tributary,'slab_self_klf':slab_dead,
            'superimposed_klf':sdl,'beam_drop_klf':beam_drop,
            'dead_klf':slab_dead+sdl+beam_drop,'live_klf':live_psf*tributary/1000}


def _beam_k(L, EI):
    return EI/L**3*np.array([
        [12,6*L,-12,6*L],
        [6*L,4*L*L,-6*L,2*L*L],
        [-12,-6*L,12,-6*L],
        [6*L,2*L*L,-6*L,4*L*L]],dtype=float)


@dataclass(frozen=True)
class MomentCase:
    name: str
    pattern: tuple[int,...]  # 0/1 on each span; -1 for dead-only combination
    loads_klf: tuple[float,...]
    left_shears_kip: tuple[float,...]
    left_moments_kft: tuple[float,...]
    support_reactions_kip: tuple[float,...]
    rotations: tuple[float,...]

    def moment(self, span_index: int, x_ft: float) -> float:
        return (self.left_moments_kft[span_index]
                +self.left_shears_kip[span_index]*x_ft
                -self.loads_klf[span_index]*x_ft*x_ft/2)

    def shear(self, span_index: int, x_ft: float) -> float:
        return self.left_shears_kip[span_index]-self.loads_klf[span_index]*x_ft


@dataclass(frozen=True)
class MomentEnvelope:
    spans_ft: tuple[float,...]
    dead_klf: tuple[float,...]
    live_klf: tuple[float,...]
    face_widths_in: tuple[float,...]
    beam_ei: tuple[float,...]
    rotational_springs: tuple[float,...]
    cases: tuple[MomentCase,...]

    @property
    def nspans(self): return len(self.spans_ft)

    @property
    def supports_ft(self): return tuple(np.cumsum((0.,*self.spans_ft)))

    def faces(self, span_index: int) -> tuple[float,float]:
        length=self.spans_ft[span_index]
        x1=self.face_widths_in[span_index]/24.
        x2=length-self.face_widths_in[span_index+1]/24.
        return x1,x2

    def at(self, span_index: int, x_ft: float) -> tuple[float,float]:
        if not (0<=span_index<self.nspans and 0<=x_ft<=self.spans_ft[span_index]):
            raise ValueError('Point is outside selected span.')
        vals=[case.moment(span_index,x_ft) for case in self.cases]
        return min(vals),max(vals)

    def governing(self, span_index:int, x_ft:float, extreme: str):
        if extreme not in ('min','max'):
            raise ValueError('Extreme must be min or max.')
        return (min if extreme=='min' else max)(self.cases,
                key=lambda case:case.moment(span_index,x_ft))

    def sample(self, per_span:int=101):
        if per_span<3: raise ValueError('At least three points per span required.')
        return [(i,float(x),*self.at(i,float(x))) for i,L in enumerate(self.spans_ft)
                for x in np.linspace(*self.faces(i),per_span)]

    def span_results(self):
        """Critical positive maximum within clear span and support face negatives.

        Returns both fixed midspan and search-over-x maxima; the maximum of each
        parabolic moment diagram lies at a face or at the V=0 location.
        """
        rows=[]
        for i,L in enumerate(self.spans_ft):
            left,right=self.faces(i)
            mid=(left+right)/2
            available=[]
            for case in self.cases:
                x=(case.left_shears_kip[i]/case.loads_klf[i]
                   if case.loads_klf[i]>1e-12 else mid)
                x=min(right,max(left,x))
                available.extend([(case.moment(i,left),left,case),
                                  (case.moment(i,right),right,case),
                                  (case.moment(i,x),x,case)])
            pos=max(available,key=lambda z:z[0])
            min_mid,max_mid=self.at(i,mid)
            lcase=self.governing(i,left,'min')
            rcase=self.governing(i,right,'min')
            rows.append({
                'span':i+1,'length_ft':L,'clear_ft':right-left,
                'left_face_ft':left,'right_face_ft':right,
                'midspan_ft':mid,
                'midspan_max_kft':max_mid,
                'midspan_case':self.governing(i,mid,'max').name,
                'peak_positive_kft':max(0.0,pos[0]),
                'peak_positive_local_ft':pos[1],
                'peak_positive_case':pos[2].name,
                'left_face_min_kft':lcase.moment(i,left),
                'left_face_case':lcase.name,
                'right_face_min_kft':rcase.moment(i,right),
                'right_face_case':rcase.name})
        return rows


def analyze_moment_frame(spans_ft,dead_klf,live_klf,
                         beam_ei=None,rotational_springs=None,
                         support_widths_in=None):
    """Evaluate 1.4D and every whole-span on/off 1.2D+1.6L pattern.

    Column restraint spring is assumed linear and diagonal, with no lateral
    frame DOF or moment transfer modeled explicitly into columns.
    """
    spans=tuple(float(x) for x in spans_ft); n=len(spans)
    D=tuple(float(x) for x in dead_klf); Q=tuple(float(x) for x in live_klf)
    EI=tuple(float(x) for x in (beam_ei if beam_ei is not None else [1.]*n))
    springs=tuple(float(x) for x in (rotational_springs if rotational_springs is not None else [0.]*(n+1)))
    widths=tuple(float(x) for x in (support_widths_in if support_widths_in is not None else [0.]*(n+1)))
    if not (1<=n<=5 and len(D)==len(Q)==len(EI)==n and len(springs)==len(widths)==n+1):
        raise ValueError('Provide 1–5 spans, n loads/EI, and n+1 supports.')
    if any(not math.isfinite(x) for x in spans+D+Q+EI+springs+widths):
        raise ValueError('All quantities must be finite.')
    if any(x<=0 for x in spans+EI) or any(x<0 for x in D+Q+springs+widths):
        raise ValueError('Lengths and stiffnesses must be positive; loads and springs nonnegative.')
    if any((widths[i]+widths[i+1])/24 >= spans[i] for i in range(n)):
        raise ValueError('Support widths leave no clear span.')
    k=np.zeros((n+1,n+1));ks=[]
    for j,L in enumerate(spans):
        local=_beam_k(L,EI[j]);ks.append(local)
        k[j:j+2,j:j+2]+=local[np.ix_([1,3],[1,3])]
    k+=np.diag(springs)
    
    def solve(loads,name,pattern):
        f=np.zeros(n+1)
        feqs=[]
        for j,(L,w) in enumerate(zip(spans,loads)):
            feq=np.array([-w*L/2,-w*L**2/12,-w*L/2,w*L**2/12])
            feqs.append(feq);f[j]+=feq[1];f[j+1]+=feq[3]
        theta=np.linalg.solve(k,f)
        reactions=np.zeros(n+1)
        leftV=[];leftM=[]
        for j,(local,feq) in enumerate(zip(ks,feqs)):
            disp=np.array([0.,theta[j],0.,theta[j+1]])
            ends=local@disp-feq
            leftV.append(float(ends[0]));leftM.append(float(-ends[1]))
            reactions[j]+=ends[0];reactions[j+1]+=ends[2]
        return MomentCase(name,tuple(pattern),tuple(loads),tuple(leftV),tuple(leftM),
                          tuple(float(v) for v in reactions),tuple(float(v) for v in theta))

    cases=[solve([1.4*x for x in D],'1.4D',[-1]*n)]
    for p in product((0,1),repeat=n):
        w=[1.2*d+1.6*q*z for d,q,z in zip(D,Q,p)]
        desc='1.2D + 1.6L ['+''.join('●' if x else '○' for x in p)+']'
        cases.append(solve(w,desc,p))
    return MomentEnvelope(spans,D,Q,widths,EI,springs,tuple(cases))


def rotational_springs_from_columns(column_width_in:float,
                                     column_depth_in:float,
                                     upper_height_ft:float,
                                     lower_height_ft:float,
                                     support_count:int,
                                     upper_far_end_fixed:bool=True,
                                     lower_far_end_fixed:bool=True,
                                     stiffness_factor:float=1.0):
    """Approximate kθ of upper+lower columns: (4EI/L) fixed / (3EI/L) pinned.

    E is factored out of beam and column stiffness. The model locks far-end
    lateral translations and treats columns only as rotational springs.
    """
    if min(upper_height_ft,lower_height_ft,stiffness_factor)<=0:
        raise ValueError('Column lengths and stiffness multiplier must be positive.')
    I=rectangular_inertia(column_width_in,column_depth_in)*stiffness_factor
    coef_up=4 if upper_far_end_fixed else 3
    coef_down=4 if lower_far_end_fixed else 3
    per=I*(coef_up/upper_height_ft+coef_down/lower_height_ft)
    return (per,)*support_count

# Influence-line support is imported only when the optional moving-UDL mode is
# invoked, preserving a fast path for classical whole-span load-pattern lessons.

def with_moving_live_load(envelope: MomentEnvelope):
    """Wrap the same section analysis with adverse partial-span live loading."""
    return MovingMomentEnvelope(envelope)


@dataclass(frozen=True)
class MovingMomentEnvelope:
    base: MomentEnvelope

    def __getattr__(self,name):
        return getattr(self.base,name)

    def at(self, span_index:int, x_ft:float):
        from .moment_influence import moving_moment_range
        return moving_moment_range(self.base,span_index,x_ft)

    def span_results(self):
        results=[]
        for i,L in enumerate(self.base.spans_ft):
            left,right=self.base.faces(i)
            mid=(left+right)/2
            x_values=np.linspace(left,right,101)
            maxvalues=[self.at(i,float(x))[1] for x in x_values]
            ix=int(np.argmax(maxvalues))
            worstleft=self.at(i,left)[0]
            worstright=self.at(i,right)[0]
            results.append({
                'span':i+1,'length_ft':L,'clear_ft':right-left,
                'left_face_ft':left,'right_face_ft':right,'midspan_ft':mid,
                'midspan_max_kft':self.at(i,mid)[1],
                'midspan_case':'Moving UDL on + influence-line regions',
                'peak_positive_kft':max(0.,maxvalues[ix]),
                'peak_positive_local_ft':float(x_values[ix]),
                'peak_positive_case':'Moving UDL on + influence-line regions',
                'left_face_min_kft':worstleft,
                'left_face_case':'Moving UDL on − influence-line regions',
                'right_face_min_kft':worstright,
                'right_face_case':'Moving UDL on − influence-line regions'})
        return results