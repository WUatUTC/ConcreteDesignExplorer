"""Simple/continuous elastic shear-envelope teaching models (no professional detailing).

Simply supported: exact moving live-load boundary at each point for uniformly
loaded beam (as explained in the user's Chapter 6 example).
Continuous: prismatic Euler–Bernoulli beam FE, vertically immovable support
nodes with continuous rotation; independent uniform live load on each complete
span, up to four spans. This is NOT a full frame/lateral load analysis.
"""
from dataclasses import dataclass
from itertools import product
import math
import numpy as np


@dataclass(frozen=True)
class LoadCase:
    name: str
    left_shear: tuple[float, ...]  # kip at start of each span
    span_load: tuple[float, ...]  # kip/ft downward in each span
    left_moment: tuple[float, ...]  # kip-ft (sagging positive)


@dataclass(frozen=True)
class BeamEnvelope:
    spans: tuple[float, ...]
    dead: tuple[float, ...]
    live: tuple[float, ...]
    cases: tuple[LoadCase, ...]
    simple_moving: bool = False

    @property
    def nspans(self):
        return len(self.spans)

    @property
    def support_positions(self):
        return np.cumsum([0.0, *self.spans])

    def at(self, span_index: int, x_ft: float):
        """Signed shear range (Vmin,Vmax) in kip at local station x (ft)."""
        if not (0 <= span_index < self.nspans and 0 <= x_ft <= self.spans[span_index]):
            raise ValueError('Station is outside the selected span.')
        if self.simple_moving:
            L=self.spans[0]
            wd=1.2*self.dead[0]
            wl=1.6*self.live[0]
            # Supplied lecture example: exact envelope under a moving live-load boundary.
            dpart=wd*(L/2.0-x_ft)
            vpos=dpart + wl*(L-x_ft)**2/(2*L)
            vneg=dpart - wl*x_ft**2/(2*L)
            # Include 1.4 D combination as a distinct alternative.
            vdead=1.4*self.dead[0]*(L/2.0-x_ft)
            return min(vpos,vneg,vdead),max(vpos,vneg,vdead)
        vals=[c.left_shear[span_index]-c.span_load[span_index]*x_ft for c in self.cases]
        return min(vals),max(vals)

    def magnitude_at(self, span_index:int, x_ft:float):
        vmin,vmax=self.at(span_index,x_ft)
        return max(abs(vmin),abs(vmax))

    def stations(self, face_offset_in:float, effective_depth_in:float,
                 use_d_section:bool=True, points_per_span:int=120):
        """Sample candidate design region, excluding bearing region on each end.

        use_d_section=True only when ACI §9.4.3.2 conditions are met, verified
        by instructor; NOT assumed automatically by this solver.
        """
        if face_offset_in<0 or effective_depth_in<=0 or points_per_span<3:
            raise ValueError('Invalid sample setting or support geometry.')
        offset=(face_offset_in+(effective_depth_in if use_d_section else 0.0))/12.0
        result=[]
        for i,L in enumerate(self.spans):
            if 2*offset>=L:
                raise ValueError('Span too short for the selected support checking offset.')
            x=np.linspace(offset,L-offset,points_per_span)
            for xx in x:
                vm,vp=self.at(i,float(xx))
                result.append((i,float(xx),float(vm),float(vp),max(abs(vm),abs(vp))))
        return result

    def support_checks(self, face_offset_in:float,effective_depth_in:float,use_d_section:bool=True):
        offset=(face_offset_in+(effective_depth_in if use_d_section else 0.0))/12.0
        rows=[]
        for i,L in enumerate(self.spans):
            if L <= 2*offset:
                raise ValueError('Selected section offset exceeds half of a span.')
            for side,x in [('Left',offset),('Right',L-offset)]:
                vm,vp=self.at(i,x)
                rows.append({'span':i+1,'side':side,'x_ft':x,'v_min':vm,'v_max':vp,'vu':max(abs(vm),abs(vp))})
        return rows


def _local_stiffness(L:float,EI:float):
    return EI/L**3*np.array([
        [12,6*L,-12,6*L],
        [6*L,4*L*L,-6*L,2*L*L],
        [-12,-6*L,12,-6*L],
        [6*L,2*L*L,-6*L,4*L*L]],dtype=float)


def _one_pattern(spans,EI,loads,description):
    n=len(spans)
    K=np.zeros((2*(n+1),2*(n+1)),dtype=float)
    F=np.zeros(2*(n+1),dtype=float)
    data=[]
    for i,(L,ei,w) in enumerate(zip(spans,EI,loads)):
        k=_local_stiffness(L,ei)
        # v positive upward; θ CCW. Distributed downward w.
        feq=np.array([-w*L/2,-w*L*L/12,-w*L/2,w*L*L/12])
        ix=[2*i,2*i+1,2*i+2,2*i+3]
        for a in range(4):
            F[ix[a]]+=feq[a]
            for b in range(4):
                K[ix[a],ix[b]]+=k[a,b]
        data.append((k,feq,ix))
    # All vertical support translations =0. Joint rotations unrestricted.
    free=[2*i+1 for i in range(n+1)]
    u=np.zeros(2*(n+1))
    u[free]=np.linalg.solve(K[np.ix_(free,free)],F[free])
    left_shears=[];left_moments=[]
    for k,feq,ix in data:
        ends=k@u[ix]-feq
        left_shears.append(float(ends[0]))
        left_moments.append(float(-ends[1]))
    return LoadCase(description,tuple(left_shears),tuple(loads),tuple(left_moments))


def beam_envelope(spans_ft, dead_klf, live_klf, stiffness=None):
    """Return uniform-load envelope (factored 1.4D and 1.2D+1.6L cases).

    n=1 uses exact within-span moving-live-load envelope. n>=2 uses
    2^n span-pattern combinations; does NOT optimize partial-span patches.
    """
    spans=tuple(float(v) for v in spans_ft)
    dead=tuple(float(v) for v in dead_klf)
    live=tuple(float(v) for v in live_klf)
    n=len(spans)
    if not (1<=n<=4 and len(dead)==len(live)==n):
        raise ValueError('Specify 1–4 spans with matching dead/live load arrays.')
    EI=tuple(float(v) for v in (stiffness if stiffness is not None else [1.0]*n))
    if len(EI)!=n or not all(math.isfinite(v) and v>0 for v in EI):
        raise ValueError('Each span needs positive relative EI.')
    if not all(math.isfinite(v) and v>0 for v in spans):
        raise ValueError('Every span length must be positive.')
    if not all(math.isfinite(v) and v>=0 for v in dead+live):
        raise ValueError('Uniform loads must be finite and nonnegative.')
    if n==1:
        return BeamEnvelope(spans,dead,live,(),simple_moving=True)
    cases=[_one_pattern(spans,EI,[1.4*x for x in dead],'1.4D')]
    for pattern in product((0,1),repeat=n):
        w=[1.2*d+1.6*l*t for d,l,t in zip(dead,live,pattern)]
        description='1.2D + 1.6L on spans '+(', '.join(str(i+1) for i,p in enumerate(pattern) if p) if any(pattern) else 'none')
        cases.append(_one_pattern(spans,EI,w,description))
    return BeamEnvelope(spans,dead,live,tuple(cases))