"""Research-only temporal gain budgeting on generated mono fixtures.
Same source/band split, finite-grid ceiling and lead floor as quality.py.
Piecewise-linear gain envelopes with bounded slope; no hidden truth or dispatch.
"""
import argparse,json
from pathlib import Path
import numpy as np
from scipy import optimize,signal
import workflows as w
import quality as q
HERE=Path(__file__).resolve().parent
BASE='449f4d116a9dd615f44a811f0852a37ff5571456'


def basis(n,k):
    pos=np.linspace(0,n-1,k); t=np.arange(n,dtype=float)
    return np.column_stack([np.interp(t,pos,np.eye(k)[j]) for j in range(k)])


def prepare(lead,bg,band,k=7):
    w.validate_pcm(lead);w.validate_pcm(bg)
    if type(k) is not int or not 3<=k<=9:raise ValueError('knots')
    a,b=q.split_band(bg,*band); h=basis(len(lead),k)
    # Interpolate the already weighted samples; multiplying interpolated
    # signals by interpolated gains is NOT the same linear operator.
    mat=np.column_stack([lead.astype(float),a[:,None]*h,b[:,None]*h])
    v=signal.resample_poly(mat,8,1,axis=0,window=('kaiser',10.))
    return a,b,h,v


def solve(lead,band,prep,ceiling=.4,min_retention=0.,min_lead=.95,max_step=.25):
    if any(type(x) not in (float,int) or not np.isfinite(x) for x in (ceiling,min_retention,min_lead,max_step)) or not(.05<=ceiling<=.95 and 0<=min_retention<=1 and .9<=min_lead<=1 and 0<=max_step<=.5):raise ValueError('budget')
    a,b,h,v=prep;k=h.shape[1];cap=ceiling-.001
    def refusal(reason,**kw):return None,dict(status='ABSTAIN',reason=reason,**kw)
    if w.rms(a)<1e-5 or w.rms(b)<1e-5:return refusal('MISSING_BAND_ENERGY')
    # No foreground-only early refusal: cancellation may make a signed sum feasible.
    # A positive bound on knot-to-knot change limits gain slew, not audibility.
    diff=np.zeros((2*(k-1),1+2*k))
    for block in range(2):
        for j in range(k-1):diff[block*(k-1)+j,1+block*k+j:3+block*k+j]=[-1,1]
    slope=np.r_[diff,-diff]; bounds=[(min_lead,1.)]+[(.05,.5)]*k+[(min_retention,1.)]*k
    weights=h.mean(axis=0);obj=np.r_[0.,-.01*weights,-weights]
    # Include extrema for each column and all time blocks; add the maximum
    # absolute violation in each block per iteration, rather than a full LP.
    indices=set(int(i) for col in v.T for i in (np.argmax(col),np.argmin(col)))
    blocks=np.linspace(0,len(v),25,dtype=int)
    for iteration in range(48):
        m=v[sorted(indices)]; A=np.r_[m,-m,slope];lim=np.r_[np.full(2*len(m),cap),np.full(len(slope),max_step)]
        fit=optimize.linprog(obj,A_ub=A,b_ub=lim,bounds=bounds,method='highs')
        if not fit.success:return refusal('NO_FEASIBLE_BUDGET',iterations=iteration+1)
        g=fit.x; z=v@g; top=[]
        for lo,hi in zip(blocks[:-1],blocks[1:]):
            i=lo+int(np.argmax(abs(z[lo:hi])))
            if abs(z[i])>cap+1e-8:top.append(i)
        if not top:break
        new=set(top)-indices
        if not new:return refusal('NUMERIC_RESIDUAL',iterations=iteration+1)
        indices.update(new)
    else:return refusal('ITERATION_LIMIT',iterations=48)
    ga=h@g[1:1+k];gb=h@g[1+k:];
    if np.any(g<np.array([x[0] for x in bounds])-1e-8) or np.any(g>np.array([x[1] for x in bounds])+1e-8) or np.max(abs(diff@g))>max_step+1e-8:return refusal('GAIN_CONSTRAINT_GUARD')
    y=(lead.astype(float)*g[0]+a*ga+b*gb).astype('f4');w.validate_pcm(y)
    final=w.grid(y)
    if final>ceiling-.00025:return refusal('FINAL_GRID_GUARD',grid16=final)
    return y,dict(status='RENDERED',lead_gain=float(g[0]),overlap_knots=g[1:1+k].tolist(),residual_knots=g[1+k:].tolist(),max_step=max_step,iterations=iteration+1,active_rows=len(indices),grid8=w.peak(z),grid16=final,output=w.fp(y),band=list(band),lead_floor=min_lead,retention_floor=min_retention,objective=float(-obj@g),mean_residual_gain=float(gb.mean()),residual_energy_ratio=w.rms(b*gb)/w.rms(b),scope='FINITE_GRID_ONLY')


def render(lead,bg,band,**kw):return solve(lead,band,prepare(lead,bg,band),**kw)


def fixture(i):
    t=np.arange(w.N)/w.RATE;f=[375.,500.,625.,500.,500.,500.][i]
    # Two quiet sections and a loud central section, smooth explicit envelope.
    env=.45+.55*np.sin(np.pi*t)**2 if i<3 else np.ones_like(t)
    lead=(w.tone(f,.32 if i!=4 else .54)*env).astype('f4');bg=(w.tone(f,.22)+w.tone(3000,.2)).astype('f4')
    if i==5:bg=w.tone(f,.22).astype('f4')
    return lead,bg,(f-25,f+25)


def choose(a,b,max_modulation=.30):
    if not 0<=max_modulation<=1:raise ValueError('modulation budget')
    return 'temporal' if b is not None and b['modulation_residual_ratio']<=max_modulation and (a is None or b['retention']>1.01*a['retention']) else ('constant' if a is not None else None)

def case(lab,i):
    lead,bg,band=fixture(i);name=f'temporal-{i}';floor=.95 if i==4 else 0.
    variants={}; outputs={};a,b=q.split_band(bg,*band)
    y,d=q.mix_budget(lead,bg,band,min_lead=.95,min_retention=floor)
    candidates=[('constant',y,d),('temporal',*render(lead,bg,band,min_retention=floor))]
    for label,z,detail in candidates:
        final=None
        if z is not None:
            final,ok=lab.call(name,label+'-master','p04.tpdf_dither',z,16,120+i);assert ok
            peak=w.grid(final)
            if peak>.4:final=None
        m=None
        if final is not None:
            if label=='constant':g=detail['gains'];ga,gb=g[1],g[2];lead_gain=g[0]
            else:
                k=len(detail['residual_knots']);h=basis(len(lead),k);ga=h@detail['overlap_knots'];gb=h@detail['residual_knots'];lead_gain=detail['lead_gain']
            component=b*gb;mean=float(np.mean(gb));modulation=w.rms(component-b*mean)/max(w.rms(b),1e-12)
            # Difference from constant mean gain on the isolated residual term;
            # captures gain modulation, not perceived artifacts.
            m=dict(grid16=peak,retention=w.amp(final,3000)/max(w.amp(bg,3000),1e-12),rms=w.rms(final),output=w.fp(final),lead_gain=lead_gain,residual_gain_min=float(np.min(gb)),residual_gain_max=float(np.max(gb)),modulation_residual_ratio=modulation,quantization_rmse=w.err(final,z))
            if m['residual_gain_min']<floor-1e-8:raise AssertionError('gain floor')
        variants[label]=dict(budget=detail,measured=m)
        if final is not None:outputs[label]=final
    # Explicit post-render preference: choose temporal only for >1% carrier
    # improvement. A new gain envelope can cause modulation sidebands.
    a,b=[variants[k]['measured'] for k in ('constant','temporal')]
    winner=choose(a,b)
    return dict(case=name,lead=w.fp(lead),background=w.fp(bg),variants=variants,selected=winner,strict_modulation_selected=choose(a,b,.01),output=None if winner is None else w.fp(outputs[winner]))


def run():
    lab=w.Lab();cases=[case(lab,i) for i in range(6)]
    return dict(format='audio-kg-r44-temporal-budget/1',base_head=BASE,scope='GENERATED_FIXTURES_ONLY',quality='NOT_ASSESSED',execution_authority=False,source_sha256=w.sha(Path(__file__).read_bytes()),prior_sha256=w.sha((HERE/'QUALITY-RESULTS.json').read_bytes()),catalog_sha256=w.sha((w.ROOT/'CAPABILITIES.json').read_bytes()),association_sha256=w.sha((w.ROOT/'ASSOCIATIONS.json').read_bytes()),cases=cases,calls=lab.rows)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['run','verify']);args=p.parse_args();r=run()
    if args.action=='verify':assert r==json.loads((HERE/'TEMPORAL-RESULTS.json').read_text());r=dict(exact_replay=True,cases=len(r['cases']),calls=len(r['calls']))
    print(json.dumps(r,indent=2,allow_nan=False))
