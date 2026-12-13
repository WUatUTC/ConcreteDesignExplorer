"""Selected ACI 318-19 Table 6.5.2 coefficients for classroom comparison.

Approximate-moment reference ONLY when §6.5.1 conditions are satisfied. This
is separate from stiffness-method analysis. Figures and interpretations are
original, not a reproduction of the published code table.
"""
import math
from dataclasses import dataclass
from .moment_frame import MomentEnvelope


@dataclass(frozen=True)
class ApproximateMoment:
    label:str
    kind:str
    location:str
    coefficient:str
    value_kft:float
    structural_kft:float


def coefficient_eligibility(env:MomentEnvelope, prismatic=True,
                            integral_exterior=True):
    notes=[]
    n=env.nspans
    if n<2:notes.append('At least two spans are required.')
    if not prismatic:notes.append('The members must be prismatic.')
    for a,b in zip(env.spans_ft[:-1],env.spans_ft[1:]):
        if max(a,b)>1.2*min(a,b)+1e-8:
            notes.append('Adjacent span-length ratio exceeds 1.20.');break
    for d,l in zip(env.dead_klf,env.live_klf):
        if l>3*d+1e-8:
            notes.append('Unfactored live load exceeds three times dead load.');break
    # Limit this educational table implementation to a single uniform beam
    # line-load intensity across spans; the code may support other situations
    # that require project-specific selection of w_u.
    if any(abs(x-env.dead_klf[0])>1e-7 for x in env.dead_klf) or any(abs(x-env.live_klf[0])>1e-7 for x in env.live_klf):
        notes.append('The comparison requires the same D and L line loads in every span.')
    if any(abs(x-env.beam_ei[0])>1e-7 for x in env.beam_ei):
        notes.append('The comparison requires common beam EI across spans in this tutorial.')
    if not integral_exterior:
        notes.append('End-support coefficient selection assumes an integral column connection.')
    return not bool(notes),tuple(notes)


def approximate_moment_table(env:MomentEnvelope, integral_exterior=True):
    eligible,notes=coefficient_eligibility(env,integral_exterior=integral_exterior)
    if not eligible:return (),notes
    n=env.nspans
    D=env.dead_klf[0];L=env.live_klf[0]
    wu=max(1.4*D,1.2*D+1.6*L)
    clears=[env.faces(i)[1]-env.faces(i)[0] for i in range(n)]
    results=[]
    letters=[chr(65+i) for i in range(n+1)]
    for i,ln in enumerate(clears):
        is_end=i in (0,n-1)
        den=14 if is_end else 16
        x=sum(env.faces(i))/2
        structural=env.at(i,x)[1]
        results.append(ApproximateMoment(f'Span {letters[i]}–{letters[i+1]}',
                'Positive midspan',f'{letters[i]}–{letters[i+1]} midspan',f'wᵤℓₙ²/{den}',
                wu*ln**2/den,structural))
    # Exterior supports (integral with columns)
    for i in [0,n]:
        j=0 if i==0 else n-1
        xf=env.faces(j)[0] if i==0 else env.faces(j)[1]
        results.append(ApproximateMoment(f'Column {letters[i]}',
                 'Negative support face',f'{letters[i]} interior face','−wᵤℓₙ²/16',
                 -wu*clears[j]**2/16,env.at(j,xf)[0]))
    for i in range(1,n):
        avg=(clears[i-1]+clears[i])/2
        is_first_from_end=(i in (1,n-1))
        den=(9 if n==2 else 10) if is_first_from_end else 11
        leftface=env.faces(i-1)[1];rightface=env.faces(i)[0]
        # Column face reactions need not be equal on both sides; display both
        # the same code-based approximate moment and their actual structural minima.
        for j,x,suffix in ((i-1,leftface,'left'),(i,rightface,'right')):
            results.append(ApproximateMoment(f'Column {letters[i]}',
                    'Negative support face',f'{letters[i]} {suffix} face',f'−wᵤℓₙ²/{den}',
                    -wu*avg**2/den,env.at(j,x)[0]))
    return tuple(results),()