"""Simple/continuous elastic shear-envelope teaching models (no professional detailing).

Simply supported: exact moving live-load boundary at each point for uniformly
loaded beam (as explained in the user's Chapter 6 example).
Continuous: prismatic Euler–Bernoulli beam FE, vertically immovable support
nodes with continuous rotation; independent uniform live load on each complete
span, up to four spans. This is NOT a full frame/lateral load analysis.
"""
from dataclasses import dataclass
from functools import lru_cache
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
    stiffness: tuple[float, ...] = ()
    influence_moving: bool = False

    @property
    def nspans(self):
        return len(self.spans)

    @property
    def support_positions(self):
        return np.cumsum([0.0, *self.spans])

    @lru_cache(maxsize=30000)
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
        if self.influence_moving:
            return self._influence_envelope_at(span_index, x_ft)
        vals=[c.left_shear[span_index]-c.span_load[span_index]*x_ft for c in self.cases]
        return min(vals),max(vals)

    def _influence_envelope_at(self, span_index: int, x_ft: float):
        """Exact adverse UDL placement by signs of unit-shear influence lines.

        This is an elastic continuous-beam model: moving *distributed* live
        load can occupy any positive/negative influence-line segment. It is
        not a moving concentrated-axle vehicle load model.
        """
        if not self.cases or not self.stiffness:
            raise ValueError("Continuous-beam influence calculation needs stiffness and dead load cases.")
        # The first two cases contain 1.4D and 1.2D without live load.
        d14=self.cases[0].left_shear[span_index]-self.cases[0].span_load[span_index]*x_ft
        d12=self.cases[1].left_shear[span_index]-self.cases[1].span_load[span_index]*x_ft
        positive,negative,_,_=self.influence_areas(span_index,x_ft)
        return (min(d14,d12+1.6*negative), max(d14,d12+1.6*positive))

    def _influence_coefficients(self, target_span: int, source_span: int):
        """Cubic unit-load influence coefficient in normalized source coordinate.

        Uses stiffness-method consistent nodal loads for a unit downward
        point load at normalized coordinate z, plus the local shear jump when
        the point is to the left of the inspected section.
        """
        if self.simple_moving:
            # For a pinned single-span beam, the left reaction is 1-z.
            return (1.0,-1.0,0.0,0.0)
        response=_rotation_shear_response(self.spans,self.stiffness)
        L=self.spans[source_span]
        alpha,beta=response[target_span,source_span:source_span+2]
        same=float(target_span==source_span)
        return (same, -alpha*L, -3*same+2*alpha*L+beta*L,
                2*same-alpha*L-beta*L)

    def influence_areas(self, target_span: int, x_ft: float):
        """Return the positive and negative unit-shear areas and intervals.

        Areas have length units (ft), so multiplying them by unfactored live
        intensity (kip/ft) gives the corresponding live-load shear (kip).
        Each interval gives [start,end] positions in the *global* beam axis.
        """
        if not (0<=target_span<self.nspans and 0<=x_ft<=self.spans[target_span]):
            raise ValueError("Selected shear section is outside the beam.")
        pos=neg=0.0
        pos_regions=[];neg_regions=[]
        left=0.0
        for j,L in enumerate(self.spans):
            coeff=self._influence_coefficients(target_span,j)
            zcut=x_ft/L if j==target_span else None
            segments=[(0.,1.,0.)] if zcut is None else [(0.,zcut,1.),(zcut,1.,0.)]
            for z0,z1,jump in segments:
                if z1-z0<1e-12:
                    continue
                area_p,area_n,rp,rn=_integrate_signed_cubic(coeff,jump,z0,z1)
                pos+=self.live[j]*L*area_p
                neg+=self.live[j]*L*area_n
                pos_regions.extend((left+u*L,left+v*L) for u,v in rp)
                neg_regions.extend((left+u*L,left+v*L) for u,v in rn)
            left+=L
        return pos,neg,tuple(pos_regions),tuple(neg_regions)

    def shear_influence_line(self, target_span:int, x_ft:float, points_per_span:int=100):
        """Unit-point-load ordinates to illustrate the moving-UDL envelope.

        A duplicated x-coordinate at the inspected section depicts the shear
        influence line's unit jump; this is not a concentrated-load design.
        """
        if points_per_span<8:
            raise ValueError("Use at least eight sample positions per span.")
        pos,neg,p_regions,n_regions=self.influence_areas(target_span,x_ft)
        axes=[];values=[];left=0.
        for j,L in enumerate(self.spans):
            c=self._influence_coefficients(target_span,j)
            z=np.linspace(0,1,points_per_span+1)
            if j==target_span:
                z=np.unique(np.concatenate((z,[x_ft/L])))
            for zz in z:
                q=float(left+zz*L)
                val=_cubic_value(c,float(zz))-(1. if j==target_span and zz<x_ft/L-1e-12 else 0.)
                axes.append(q);values.append(float(val))
                if j==target_span and abs(zz-x_ft/L)<1e-12:
                    # Left and right one-sided values differ by 1.
                    axes.insert(-1,q)
                    values.insert(-1,float(val-1.))
            left+=L
        return ShearInfluenceLine(target_span,x_ft,tuple(axes),tuple(values),
                                   p_regions,n_regions,1.6*pos,1.6*neg)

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


@dataclass(frozen=True)
class ShearInfluenceLine:
    target_span: int
    station_ft: float
    positions_ft: tuple[float, ...]
    ordinates: tuple[float, ...]
    positive_regions: tuple[tuple[float,float], ...]
    negative_regions: tuple[tuple[float,float], ...]
    positive_live_kip: float
    negative_live_kip: float


def _cubic_value(c,z):
    return ((c[3]*z+c[2])*z+c[1])*z+c[0]


def _integrate_signed_cubic(c,step,z0,z1):
    """Integrate +/- portions of a cubic exactly, splitting at its real roots."""
    coeff=(c[0]-step,c[1],c[2],c[3])
    poly=np.array(coeff[::-1],dtype=float)
    while len(poly)>1 and abs(poly[0])<1e-12:
        poly=poly[1:]
    roots=np.roots(poly) if len(poly)>1 else []
    cuts=[z0,z1]
    for r in roots:
        if abs(r.imag)<1e-8 and z0+1e-10 < r.real < z1-1e-10:
            cuts.append(float(r.real))
    cuts=sorted(cuts)
    def anti(z):
        return coeff[0]*z+coeff[1]*z*z/2+coeff[2]*z**3/3+coeff[3]*z**4/4
    positive=negative=0.0
    pos_intervals=[];neg_intervals=[]
    for lo,hi in zip(cuts[:-1],cuts[1:]):
        if hi-lo<1e-10:
            continue
        mid=(lo+hi)/2
        integral=anti(hi)-anti(lo)
        if _cubic_value(coeff,mid)>=0:
            positive+=max(0.,integral)
            pos_intervals.append((lo,hi))
        else:
            negative+=min(0.,integral)
            neg_intervals.append((lo,hi))
    return positive,negative,pos_intervals,neg_intervals


@lru_cache(maxsize=50)
def _rotation_shear_response(spans,stiffness):
    """Map equivalent rotational nodal loading to each span's left shear."""
    n=len(spans)
    K=np.zeros((n+1,n+1))
    sensitivities=np.zeros((n,n+1))
    for i,(L,EI) in enumerate(zip(spans,stiffness)):
        k=EI/L*np.array([[4.,2.],[2.,4.]])
        K[i:i+2,i:i+2]+=k
        sensitivities[i,i]+=6*EI/L**2
        sensitivities[i,i+1]+=6*EI/L**2
    return sensitivities@np.linalg.inv(K)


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


def beam_envelope(spans_ft, dead_klf, live_klf, stiffness=None,
                  live_load_method="whole-span"):

    """Return uniform-load envelope (factored 1.4D and 1.2D+1.6L cases).

    n=1 uses exact within-span moving-live-load envelope. For n>=2,
    'whole-span' uses 2^n span patterns. 'influence-line' also permits
    independently loaded positive/negative IL segments within a span.
    """
    if live_load_method not in ("whole-span", "influence-line"):
        raise ValueError("Select whole-span or influence-line live-load method.")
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
        return BeamEnvelope(spans,dead,live,(),simple_moving=True,stiffness=EI)
    cases=[_one_pattern(spans,EI,[1.4*x for x in dead],'1.4D')]
    for pattern in product((0,1),repeat=n):
        w=[1.2*d+1.6*l*t for d,l,t in zip(dead,live,pattern)]
        description='1.2D + 1.6L on spans '+(', '.join(str(i+1) for i,p in enumerate(pattern) if p) if any(pattern) else 'none')
        cases.append(_one_pattern(spans,EI,w,description))
    return BeamEnvelope(spans,dead,live,tuple(cases),stiffness=EI,
                        influence_moving=live_load_method=="influence-line")