"""Bounded generated-fixture quality optimization, not a real audio dispatcher.
Explicit band budget, near-gap holdouts, and protection-aware fade selection.
"""
import argparse,json
from pathlib import Path
import numpy as np
from scipy import signal,optimize
import workflows as w
import selection as s
HERE=Path(__file__).resolve().parent
BASE='32ac36ea56795f0d24b3f9a6d78f4dc03556c11c'

def split_band(x,lo,hi):
    w.validate_pcm(x)
    if not (0<lo<hi<w.RATE/2):raise ValueError('band')
    f=np.fft.rfftfreq(len(x),1/w.RATE);z=np.fft.rfft(x.astype(float));a=np.fft.irfft(z*((f>=lo)&(f<=hi)),n=len(x));return a,x.astype(float)-a

def _budget_prepare(lead,bg,band):
    w.validate_pcm(lead);w.validate_pcm(bg);a,b=split_band(bg,*band)
    # Linear interpolation operator: same grid and kernel for all terms.
    v=signal.resample_poly(np.column_stack([lead.astype(float),a,b]),8,1,axis=0,window=('kaiser',10.))
    return a,b,v,w.grid(lead)

def mix_budget(lead,bg,band,ceiling=.4,min_overlap=.05,max_overlap=.5,min_retention=.0,min_lead=1.):
    """Constrained gain allocation on sampled 8x grid; independent 16x check.
    No inference of source separation, continuous peak or perceptual quality.
    """
    return _budget_solve(lead,band,_budget_prepare(lead,bg,band),ceiling,min_overlap,max_overlap,min_retention,min_lead)

def mix_budget_pair(lead,bg,band,min_retention=0.):
    """Shared request-local preprocessing; independent solution and final meter."""
    prep=_budget_prepare(lead,bg,band)
    return {label:_budget_solve(lead,band,prep,.4,.05,.5,min_retention,floor) for label,floor in [('fixed',1.),('bounded',.95)]}

def _budget_solve(lead,band,prep,ceiling,min_overlap,max_overlap,min_retention,min_lead):
    if any(type(v) not in (int,float) or not np.isfinite(v) for v in (ceiling,min_overlap,max_overlap,min_retention,min_lead)) or not (.05<=ceiling<=.95 and 0<=min_overlap<=max_overlap<=1 and 0<=min_retention<=1 and .9<=min_lead<=1):raise ValueError('budget')
    def refuse(reason,**kw):return None,dict(status='ABSTAIN',reason=reason,**kw)
    cap=ceiling-.001;a,b,v,lead_peak=prep
    if lead_peak*min_lead>cap:return refuse('FOREGROUND_OVER_BUDGET')
    if w.rms(a)<1e-5 or w.rms(b)<1e-5:return refuse('MISSING_BAND_ENERGY')
    bounds=[(min_lead,1.),(min_overlap,max_overlap),(min_retention,1.)]
    # Seed constraints at extrema of lead and individual components. Each
    # successful iteration adds a newly violated signed row; bounded fail closed.
    indices=set(int(i) for c in v.T for i in (np.argmax(c),np.argmin(c)))
    for iteration in range(32):
        idx=sorted(indices);mat=v[idx]
        fit=optimize.linprog([0.,-.01,-1.],A_ub=np.r_[mat,-mat],b_ub=np.full(2*len(idx),cap),bounds=bounds,method='highs')
        if not fit.success:return refuse('NO_FEASIBLE_BUDGET',iterations=iteration+1)
        g=fit.x;z=v[:,0]*g[0]+v[:,1]*g[1]+v[:,2]*g[2];i=int(np.argmax(abs(z)))
        if abs(z[i])<=cap+1e-8:break
        if i in indices:return refuse('NUMERIC_RESIDUAL',iterations=iteration+1)
        indices.add(i)
    else:return refuse('ITERATION_LIMIT',iterations=32)
    y=(lead.astype(float)*g[0]+a*g[1]+b*g[2]).astype('f4');w.validate_pcm(y)
    final=w.grid(y)
    if final>ceiling-.00025:return refuse('FINAL_GRID_GUARD',grid16=final)
    return y,dict(status='RENDERED',gains=g.tolist(),iterations=iteration+1,active_rows=len(indices),grid8=w.peak(z),grid16=final,output=w.fp(y),band=list(band),lead=w.fp(lead),lead_floor=min_lead,budget=ceiling,objective=float(g[2]+.01*g[1]),scope='FINITE_GRID_ONLY')

def mix_case(lab,i):
    f=[375.,500.,625.,500.,500.][i];case=f'budget-{i}';lead=w.tone(f,.32 if i!=4 else .48).astype('f4');bg=(w.tone(f,.22)+w.tone(3000,.2)).astype('f4')
    # Old pipeline reproduced on identical foreground/background; never use its
    # selection result as a proof of loudness-matched quality.
    old=None
    if i<4:
        carved,ok=lab.call(case,'prior-carve','p04.spectral_carve',bg,lead,2.,18.,1024);assert ok
        mid,ok=lab.call(case,'prior-mix','p04.priority_peak_mix',lead,carved,.45,960);assert ok
        old,ok=lab.chain(case,'prior-master',mid,[w.step('p04.uniform_peak_headroom',20*np.log10(.4)),w.step('p04.tpdf_dither',16,88+i)]);assert ok
    floor=.95 if i==3 else .0
    def measure(q):return None if q is None else dict(grid16=w.grid(q),retention=w.amp(q,3000)/w.amp(bg,3000),overlap_amplitude=w.amp(q,f),rms=w.rms(q),output=w.fp(q))
    variants={}
    for label,(y,detail) in mix_budget_pair(lead,bg,(f-25,f+25),min_retention=floor).items():
        z=None
        if y is not None:
            z,ok=lab.call(case,label+'-master','p04.tpdf_dither',y,16,88+i);assert ok
            if w.grid(z)>.4 or w.amp(z,3000)/w.amp(bg,3000)<floor:z=None
        variants[label]=dict(budget=detail,selected=measure(z))
    # No automatic choice between the different foreground preservation contracts.
    return dict(case=case,prior=measure(old),variants=variants,retention_floor=floor,lead=w.fp(lead),background=w.fp(bg))

def repair_case(lab,i):
    """Challenge previous distant holdouts using two nearer disjoint shoulders.
    Unknown gap content never enters decisions. Near holdouts do not overlap
    actual damaged span or either training context of the opposite holdout.
    """
    a,b=16000,16064;t=np.arange(w.N)/w.RATE;f=300.;case=f'near-gap-{i}'
    x=(.23*np.sin(2*np.pi*f*t)+.06*np.cos(4*np.pi*f*t)).astype('f4')
    if i==1:
        # Local off-model region separated from distant validation and actual gap shoulders.
        q=np.arange(a-1400,a-400);x[q]+=(.1*np.random.default_rng(71).normal(size=len(q))).astype('f4')
    if i==2:
        # Hidden-only counterfactual: identical observed PCM, different truth.
        x[a:b]+=(.09*w.tone(7100.,1.,n=b-a)).astype('f4')
    damaged=x.copy();damaged[a:b]=0;rows=[];outputs={}
    for name,ident,args in [('am','p05.harmonic_am_gap',(f,2,256)),('pencil','p05.matrix_pencil_gap',(256,4))]:
        errs={}
        for group,positions in [('far',[a-2048,b+2048]),('near',[a-832,b+832])]:
            for j,p in enumerate(positions):
                v=damaged.copy();v[p:p+64]=0
                y,good=lab.call(case,f'{name}-{group}-{j}',ident,v,p,p+64,*args)
                if good and np.array_equal(y[:p],v[:p]) and np.array_equal(y[p+64:],v[p+64:]):errs[f'{group}-{j}']=w.err(y[p:p+64],damaged[p:p+64])/max(w.rms(damaged[p:p+64]),1e-8)
                else:errs[f'{group}-{j}']=None
        far=all(errs[k] is not None and errs[k]<=.08 for k in ('far-0','far-1'));near=all(errs[k] is not None and errs[k]<=.08 for k in ('near-0','near-1'))
        # Prior far-only branch actual render, independently check exterior.
        actual=None
        if far:
            y,good=lab.call(case,name+'-actual',ident,damaged,a,b,*args)
            if good and np.array_equal(y[:a],damaged[:a]) and np.array_equal(y[b:],damaged[b:]):actual=w.fp(y);outputs[name]=y
        rows.append(dict(route=name,errors=errs,far_eligible=far,near_eligible=near,actual=actual))
    def pick(require_near):
        eligible=[r for r in rows if r['actual'] is not None and (r['near_eligible'] or not require_near)]
        return min(eligible,key=lambda r:(max(r['errors']['far-0'],r['errors']['far-1']),r['route']))['route'] if eligible else None
    old=pick(False);new=pick(True);out=outputs.get(new,damaged)
    return dict(case=case,rows=rows,prior=old,selected=new,output=w.fp(out),observed=w.fp(damaged),gap_rmse=w.err(out[a:b],x[a:b]),no_change=bool(np.array_equal(out,damaged)))

def vocal_case(lab,i):
    f=[196.,220.,261.63,220.][i];case=f'fade-{i}';t=np.arange(w.N)/w.RATE
    x=(.14*np.sin(2*np.pi*f*t)+.05*np.sin(4*np.pi*f*t)).astype('f4');a,b=19000,21000;x[a:b]+=(w.tone(6500,.22,n=b-a)*np.hanning(b-a)).astype('f4')
    ds=w.step('p04.relative_energy_deess',w.relative_deess.Settings(absolute_db=-40,relative_db=-12,ratio=4,max_cut_db=12));comp=w.step('p04.sliding_peak_compressor',settings=w.r44_peak_compressor.Settings(threshold_db=-19,ratio=3,attack_ms=3,release_ms=80));y,ok=lab.chain(case,'shared-dynamics',x,[ds,comp]);assert ok
    rows=[];out={};voice=np.r_[0:a,b:w.N]
    # Variable fade widths change actual support; all constrained by explicit max support.
    for fade in (120,240,480,960):
        lo,hi=a-fade,b+fade;z=s.local_blend(x,y,lo,hi,fade);out[str(fade)]=z;delta=z.astype(float)-x.astype(float)
        # Edge smoothness proxy: derivative of edit, not raw signal derivative.
        edge=np.r_[np.diff(delta[lo-1:a+1]),np.diff(delta[b-1:hi+1])]
        exact=np.array_equal(z[:lo],x[:lo]) and np.array_equal(z[hi:],x[hi:]);assert exact
        rows.append(s.row(str(fade),True,cut_db=s.db(w.amp(x[a:b],6500),w.amp(z[a:b],6500)),outside_error=w.err(z[voice],x[voice]),edge_delta=w.peak(edge),exterior_error=0.,peak=w.grid(z)))
    limits={'cut_db':(30. if i==3 else 10.,None),'edge_delta':(0.,.035),'exterior_error':(0.,0.),'peak':(0.,.6)}
    d=s.choose(rows,limits,'outside_error');z=out.get(d['selected'],x)
    return dict(case=case,rows=rows,decision=d,output=w.fp(z),no_change=bool(np.array_equal(x,z)))

def run():
    lab=w.Lab();cases=[fn(lab,i) for fn,n in [(mix_case,5),(repair_case,3),(vocal_case,4)] for i in range(n)]
    return dict(format='audio-kg-r44-use-quality/1',base_head=BASE,scope='GENERATED_FIXTURES_ONLY',quality='NOT_ASSESSED',execution_authority=False,source_sha256=w.sha(Path(__file__).read_bytes()),prior_sha256=w.sha((HERE/'SELECTION-RESULTS.json').read_bytes()),catalog_sha256=w.sha((w.ROOT/'CAPABILITIES.json').read_bytes()),association_sha256=w.sha((w.ROOT/'ASSOCIATIONS.json').read_bytes()),cases=cases,calls=lab.rows,unique_algorithms=sorted({r['candidate'] for r in lab.rows}))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['run','verify']);a=p.parse_args();r=run()
    if a.action=='verify':assert r==json.loads((HERE/'QUALITY-RESULTS.json').read_text());r=dict(exact_replay=True,cases=len(r['cases']),calls=len(r['calls']))
    print(json.dumps(r,indent=2,allow_nan=False))
