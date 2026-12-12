"""Generated-fixture cross-stage timing + local pitch/envelope use.
No real-source reader, inferred event map, arbitrary registry dispatch or active ACU.
Source intervals may be translated exactly only in identity-length gaps; changed
length gaps require independently supplied output-clock observations.
"""
import argparse,json,platform
from pathlib import Path
import numpy as np
import scipy
import workflows as w
import timing as t
import vocal_timbre as v
HERE=Path(__file__).resolve().parent
BASE='4756254ba0a48c89a1afb464f5951131e2cca7de'

def safe_span(a,b,gaps):
    # Keep the adjacent protected sample and timing fade outside the edit.
    return any(c+481<=a<b<=d-481 for _,_,c,d in gaps)

def translate(gaps,a,b):
    for s,e,c,d in gaps:
        if s<=a<b<=e:
            if e-s!=d-c:return None
            q=(a+c-s,b+c-s)
            return q if safe_span(*q,gaps) else None
    return None

def prepare(case,x,s,d,n,lab=None):
    lab=t.Lab() if lab is None else lab
    gaps=t.geometry(x,s,d,n)
    y,info=t.compose(x,s,d,n,t.prepare(lab,case,x,s,d,n))
    return y,dict(case=case,input=w.fp(x),output=w.fp(y),source=list(s),target=list(d),gaps=[list(g) for g in gaps],info=info),lab

def plan(timed,span,src,dst,ar,exc,cap,origin,source_span=None):
    return dict(clock=w.fp(timed),span=list(span),source_hz=src,target_hz=dst,ar=list(ar),excitation=list(exc),max_db=cap,origin=origin,source_span=source_span)

def apply(case,x,timed,stage,plans,lab=None,peak_cap=.95):
    lab=v.Lab() if lab is None else lab
    def stop(reason,rows=()):
        grid=w.grid(timed)
        return timed.copy(),dict(status='TIMING_ONLY',reason=reason,notes=list(rows),output=w.fp(timed),final_selected=False,fallback_grid16=grid,requested_final_cap_satisfied=grid<=peak_cap),lab
    if stage['input']!=w.fp(x) or stage['output']!=w.fp(timed):raise ValueError('stage binding')
    if stage['info']['status']=='ABSTAIN':
        if not np.array_equal(timed,x):raise ValueError('non-atomic timing refusal')
        return x.copy(),dict(status='ABSTAIN',reason='TIMING_REFUSED',notes=[],output=w.fp(x),final_selected=False),lab
    gaps=stage['gaps'];s,d=stage['source'],stage['target']
    if type(peak_cap) not in (float,int) or not np.isfinite(peak_cap) or not 0<peak_cap<=.95:raise ValueError('peak cap')
    if gaps!=[list(g) for g in t.geometry(x,s,d,len(timed))]:raise ValueError('geometry binding')
    if not all(np.array_equal(x[a-t.H-1:a+t.H+2],timed[b-t.H-1:b+t.H+2]) for a,b in zip(s,d)):raise ValueError('core binding')
    if not 1<=len(plans)<=4:return stop('PLAN_COUNT')
    spans=[]
    for p in plans:
        if p['clock']!=stage['output']:return stop('STALE_CLOCK')
        a,b=p['span']
        if type(a) is not int or type(b) is not int or not 14400<=b-a<=24000 or not safe_span(a,b,gaps):return stop('UNSAFE_SPAN')
        if p['origin']=='exact-translation':
            if p['source_span'] is None or translate(gaps,*p['source_span'])!=(a,b):return stop('UNBOUND_TRANSLATION')
        elif p['origin']!='output-observation' or p['source_span'] is not None:return stop('UNBOUND_OBSERVATION')
        spans.append((a,b))
    if spans!=sorted(spans) or any(e>a for (_,e),(a,_) in zip(spans,spans[1:])):return stop('OVERLAPPING_SPANS')
    # An immutable core sample above the requested ceiling is an infeasibility
    # witness independent of all local render choices (sample, not 16x estimate).
    if any(w.peak(timed[b-t.H-1:b+t.H+2])>peak_cap for b in d):return stop('IMMUTABLE_CORE_PEAK')
    out=timed.copy();mask=np.ones(len(out),bool);rows=[]
    for p,(a,b) in zip(plans,spans):
        # Existing renderer requires one 48k-frame buffer; crop the same timed
        # artifact for every disjoint plan, not a previously edited buffer.
        origin=min(max(0,a-1000),len(timed)-w.N)
        if origin<0 or not origin<=a<b<=origin+w.N:return stop('CROP_SUPPORT',rows)
        window=timed[origin:origin+w.N].copy()
        pitch,y,r=v.render(lab,case,window,a-origin,b-origin,p['source_hz'],p['target_hz'],p['ar'],p['excitation'],p['max_db'])
        if not np.array_equal(y[:a-origin],window[:a-origin]) or not np.array_equal(y[b-origin:],window[b-origin:]):raise ValueError('local exterior')
        before=timed[a:b];edited=y[a-origin:b-origin];out[a:b]=edited;mask[a:b]=False
        q=slice(v.FADE+v.INNER_FADE,len(before)-v.FADE-v.INNER_FADE)
        # Relative envelope target only, no output waveform/phase truth claim.
        expected=np.asarray(p['excitation'])*v.response(p['ar'],p['target_hz'])
        pa,pr=v.profile(pitch[a-origin:b-origin][q],p['target_hz']);ya,yr=v.profile(edited[q],p['target_hz'])
        rows.append(dict(span=[a,b],crop_origin=origin,plan=p,local=r,prior_shape_db=v.shape_error(pa,expected),output_shape_db=v.shape_error(ya,expected),pitch_residual=pr,output_residual=yr,input=w.fp(before),output=w.fp(edited)))
    exact=bool(np.array_equal(out[mask],timed[mask]));cores=all(np.array_equal(out[b-t.H-1:b+t.H+2],x[a-t.H-1:a+t.H+2]) for a,b in zip(s,d));grid=w.grid(out)
    if not exact or not cores or grid>peak_cap:return stop('FINAL_GUARD',rows)
    return out,dict(status='TIMING_ONLY' if np.array_equal(out,timed) else 'RENDERED',reason='OK',notes=rows,exterior_exact=exact,cores_exact=cores,grid16=grid,output=w.fp(out),final_selected=True,requested_final_cap_satisfied=True),lab

def fixture(i):
    # Four known stationary harmonic gaps with explicit percussive cores.
    n=144000;s=[36000,72000,108000];d=[37200,73200,109200];nout=n
    if i==2:d=[37200,74400,111600];nout=147600
    if i==5:d=[17000,68400,111600]
    x=np.zeros(n,'f4');ar=np.array([1.,-2*.965*np.cos(2*np.pi*(680+40*(i%3))/w.RATE),.965**2]);exc=np.array([1.,.8,.62,.5,.4,.32]);rng=np.random.default_rng(810+i)
    fs=[160.,180.+20*(i%3),220.+20*(i%3),240.]
    for j,(a,b) in enumerate(zip([0]+s,s+[n])):
        m=exc*v.response(ar,fs[j]);tar=exc*v.response(ar,fs[j]*1.12);scale=.25/max(m.sum(),tar.sum());ph=rng.uniform(-np.pi,np.pi,v.H)
        x[a:b]=(np.cos(2*np.pi*np.arange(b-a)[:,None]/w.RATE*fs[j]*np.arange(1,v.H+1)+ph)@(m*scale)).astype('f4')
    for a in s:
        x[a-t.H:a+t.H+1]=(.05*rng.normal(size=2*t.H+1)*np.hanning(2*t.H+1)).astype('f4');x[a]=.65
    return x,s,d,nout,ar,exc,fs

def make_plans(i,timed,stage,ar,exc,fs,cap=9.):
    gaps=stage['gaps'];plans=[]
    for j,a in enumerate((40000,76000),1):
        b=a+18000;span=translate(gaps,a,b);origin='exact-translation';ss=[a,b]
        if span is None:
            # Explicit generated-fixture output observation, not a source-span map.
            c,d=gaps[j][2:];span=(c+4000,c+22000);origin='output-observation';ss=None
        model=ar if i!=3 else np.array([1.,-2*.965*np.cos(2*np.pi*1300/w.RATE),.965**2])
        plans.append(plan(timed,span,fs[j],fs[j]*1.12,model,exc,cap,origin,ss))
    return plans

def run():
    cases=[];tcalls=[];vcalls=[];diagnostic=None
    for i in range(8):
        case=f'cross-stage-{i}';x,s,d,n,ar,exc,fs=fixture(i);timed,stage,tl=prepare(case,x,s,d,n)
        plans=[] if i==5 else make_plans(i,timed,stage,ar,exc,fs)
        if i==4:plans[0]['clock']=w.fp(x) # stale pre-timing clock
        if i==6:plans[0]['span']=[d[0]-1000,d[0]+17000] # touches protected core
        y,r,vl=apply(case,x,timed,stage,plans,peak_cap=.4 if i==7 else .95)
        cases.append(dict(case=case,stage=stage,plans=plans,final=r,input=w.fp(x),timed=w.fp(timed),output=w.fp(y),input_exact=bool(np.array_equal(x,y)),timed_exact=bool(np.array_equal(timed,y))))
        tcalls.extend(tl.calls);vcalls.extend(vl.rows)
        if i==0:
            # Controlled wrong-intent comparator: deliberately claim the stale
            # source coordinates are fresh output observations. This demonstrates
            # why hash + geometry alone cannot establish semantic intent.
            stale=[dict(p,span=p['source_span'],origin='output-observation',source_span=None) for p in plans]
            bad,br,bl=apply(case+'-wrong-observation',x,timed,stage,stale)
            mask=np.ones(len(timed),bool)
            for p in plans:
                a,b=p['span'];mask[a:b]=False
            diagnostic=dict(case=case,wrong_observations=stale,status=br['status'],reason=br['reason'],wrong_output=w.fp(bad),correct_output=w.fp(y),wrong_outside_intended_changed=int(np.count_nonzero(bad[mask]!=timed[mask])),wrong_outside_intended_rmse=w.err(bad[mask],timed[mask]),correct_outside_intended_changed=int(np.count_nonzero(y[mask]!=timed[mask])),wrong_vs_correct_rmse=w.err(bad,y),calls=bl.rows)
    return dict(format='audio-kg-r44-cross-stage/1',base_head=BASE,scope='GENERATED_FIXTURES_ONLY',execution_authority=False,quality='NOT_ASSESSED',source_sha256=w.sha(Path(__file__).read_bytes()),upstream={n:w.sha((HERE/n).read_bytes()) for n in ('timing.py','vocal_timbre.py','workflows.py')},catalog_sha256=w.sha((w.ROOT/'CAPABILITIES.json').read_bytes()),association_sha256=w.sha((w.ROOT/'ASSOCIATIONS.json').read_bytes()),runtime=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__),cases=cases,timing_calls=tcalls,vocal_calls=vcalls,wrong_observation_control=diagnostic)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['run','verify']);a=p.parse_args();r=run()
    if a.action=='verify':
        if r!=json.loads((HERE/'CROSS-STAGE-RESULTS.json').read_text()):raise ValueError('replay mismatch')
        r=dict(exact_replay=True,cases=len(r['cases']),timing_calls=len(r['timing_calls']),vocal_calls=len(r['vocal_calls']))
    print(json.dumps(r,indent=2,allow_nan=False))
