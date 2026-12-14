"""Bounded linked compressor selection; generated 48k stereo only."""
import json
import numpy as np
from .r46_section_contrast import sha,canon,clock,rms_db,peak4,hold
from .r44_candidates.p04_peak_compressor.r44_peak_compressor import compress,Settings

GRID=((-9.,1.5),(-9.,2.),(-12.,1.5),(-12.,2.))
def compare_generated(x,c,pin,*,authorize=None,generated_dev=False):
    def no(reason,**kw):return x.copy(),hold(reason,**kw)
    if generated_dev is not True:return no('GENERATED_SCOPE')
    try:
        if sha(canon(c))!=pin:return no('CONTEXT_PIN')
        if set(c)!=set(('rate','clock_id','source_sha256','support','protected','transients','target_cut_db','role','intent')):return no('CONTEXT_FIELDS')
        if c['role']!='GENERATED_EXPLICIT_MIX' or c['intent']!='LOCAL_DYNAMIC_CONTRAST':return no('UNKNOWN_CONTEXT')
        if type(c['rate']) is not int or c['rate']!=48000:return no('SAMPLE_RATE')
        if not isinstance(x,np.ndarray) or x.dtype!=np.dtype('<f4') or x.ndim!=2 or x.shape[1]!=2 or not 96000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(abs(x))>1:return no('GEOMETRY')
        if c['source_sha256']!=sha(x.tobytes()) or c['clock_id']!=clock(x,48000):return no('SOURCE_CLOCK')
        def span(v):return isinstance(v,list) and len(v)==2 and all(type(k) is int for k in v) and 0<=v[0]<v[1]<=len(x)
        if not span(c['support']):return no('SUPPORT')
        a,b=c['support'];fade=4800
        if b-a<24000:return no('SUPPORT')
        for field in ('protected','transients'):
            if not isinstance(c[field],list) or not all(span(v) for v in c[field]):return no('SUPPORT')
        if any(max(a,l)<min(b,r) for l,r in c['protected']):return no('PROTECTED_SUPPORT')
        if not c['transients']:return no('UNKNOWN_TRANSIENT_CONTEXT')
        d=c['target_cut_db']
        if type(d) not in (int,float) or not np.isfinite(d) or not .5<=d<=2:return no('TARGET_BOUND')
        before=rms_db(x[a+fade:b-fade])
        if before is None:return no('LOW_ENERGY')
        proposal=dict(state='PROPOSAL',context_sha256=pin,grid=[list(z) for z in GRID],max_gain_reduction_db=3.,transient_max_cut_db=.5,execution_authority=False)
        try:ok=callable(authorize) and authorize(pin,json.loads(canon(c)),json.loads(canon(proposal))) is True
        except Exception:ok=False
        if not ok:return no('AUTHORITY')
        w=.5-.5*np.cos(np.linspace(0,np.pi,fade));env=np.ones(b-a);env[:fade]=w;env[-fade:]=w[::-1]
        xloc=x[a:b].astype(float);power=np.sum(xloc*xloc,axis=1);valid=[];attempts=[]
        for threshold,ratio in GRID:
            report=dict(threshold_db=threshold,ratio=ratio)
            try:
                z,r=compress(x[a:b].copy(),sample_rate=48000,settings=Settings(threshold_db=threshold,ratio=ratio,knee_db=0.,attack_ms=8.,release_ms=100.,hold_ms=5.))
                report['backend_state']=r['state'];report['backend_max_cut_db']=r['max_gain_reduction_db']
                if r['state']!='RENDERED' or r['max_gain_reduction_db']>3.:
                    report.update(state='ABSTAIN',reason='BACKEND_OR_GAIN_BOUND');attempts.append(report);continue
                y=x.copy();y[a:b]=(xloc+env[:,None]*(z.astype(float)-xloc)).astype('<f4')
                u=y[a:b].astype(float);gain=np.ones(len(u));active=power>1e-12
                gain[active]=np.sum(u[active]*xloc[active],axis=1)/power[active]
                residual=float(np.max(np.abs(u-gain[:,None]*xloc)))
                cut=-20*np.log10(np.maximum(gain,1e-15))
                transient_cut=max([float(np.max(cut[max(l,a)-a:min(r,b)-a])) for l,r in c['transients'] if max(l,a)<min(r,b)] or [0.])
                after=rms_db(y[a+fade:b-fade])
                report.update(linked_residual=residual,transient_cut_db=transient_cut,core_cut_db=None if after is None else before-after)
                if not np.isfinite(y).all() or y[:a].tobytes()!=x[:a].tobytes() or y[b:].tobytes()!=x[b:].tobytes() or y[a].tobytes()!=x[a].tobytes() or y[b-1].tobytes()!=x[b-1].tobytes() or residual>2e-7 or np.min(gain)<10**(-3/20)-1e-6 or np.max(gain)>1+1e-6 or not np.array_equal(np.signbit(x),np.signbit(y)):
                    report.update(state='ABSTAIN',reason='LINKED_OR_PROTECTION');attempts.append(report);continue
                if transient_cut>.5:
                    report.update(state='ABSTAIN',reason='TRANSIENT_GUARD');attempts.append(report);continue
                if after is None or abs(before-after-d)>.5:
                    report.update(state='ABSTAIN',reason='TARGET_MISMATCH');attempts.append(report);continue
                pk=peak4(y);report['peak4x']=pk
                if pk>10**(-1/20):
                    report.update(state='ABSTAIN',reason='PEAK_PROXY');attempts.append(report);continue
                report.update(state='PASS',output_sha256=sha(y.tobytes()));attempts.append(report)
                valid.append((abs(before-after-d),r['max_gain_reduction_db'],len(attempts)-1,y))
            except Exception as exc:
                report.update(state='ABSTAIN',reason='ROUTE_EXCEPTION',exception_type=type(exc).__name__);attempts.append(report)
        if not valid:return no('NO_ELIGIBLE_CANDIDATE',attempts=attempts)
        _,_,idx,y=min(valid,key=lambda v:v[:3])
        return y,dict(proposal,state='RENDERED_GENERATED',selected_index=idx,attempts=attempts,quality='NOT_ASSESSED')
    except Exception as exc:return no('INVALID_CONTEXT',exception_type=type(exc).__name__)
