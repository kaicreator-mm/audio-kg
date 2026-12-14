"""Explicit independent-stem, lead-keyed spectral unmasking, generated only."""
import math,json
import numpy as np
from scipy import fft
from .r46_section_contrast import sha,canon,clock,peak4,hold
from .r44_candidates.p04_spectral_dynamic_eq.spectral_dynamic_eq import Settings,band_mask,NFFT,HOP,WINDOW,WEIGHTS

def _duck(lead,bed):
    p=Settings(center_hz=3000,width_oct=1.,max_cut_db=2.)
    mask=band_mask(p);pad=NFFT//2;total=math.ceil(len(bed)/HOP)*HOP+NFFT
    def padded(x):return np.pad(x.astype(float),((pad,total-len(x)-pad),(0,0)),mode='reflect')
    z=padded(bed);v=padded(lead);out=np.zeros_like(z);norm=np.zeros(len(z))
    cal=NFFT*np.dot(WINDOW,WINDOW);w2=WINDOW**2;state=0.;maxcut=0.;active=0
    attack=math.exp(-HOP/(48000*.015));release=math.exp(-HOP/(48000*.1))
    for i in range(0,len(z)-NFFT+1,HOP):
        X=fft.rfft(z[i:i+NFFT]*WINDOW[:,None],axis=0)
        V=fft.rfft(v[i:i+NFFT]*WINDOW[:,None],axis=0)
        bp=np.max(np.sum(abs(X)**2*(WEIGHTS*mask)[:,None],axis=0)/cal)
        lp=np.max(np.sum(abs(V)**2*(WEIGHTS*mask)[:,None],axis=0)/cal)
        # Lead must be active and bed band energy within 12 dB of lead.
        target=2. if lp>1e-4 and bp>max(1e-5,lp*10**(-1.2)) else 0.
        active+=int(target>0)
        coef=attack if target>state else release
        state=coef*state+(1-coef)*target;maxcut=max(maxcut,state)
        Y=fft.irfft(X*10**(-state*mask[:,None]/20),n=NFFT,axis=0)*WINDOW[:,None]
        out[i:i+NFFT]+=Y;norm[i:i+NFFT]+=w2
    sl=slice(pad,pad+len(bed))
    if min(norm[sl])<=1e-10:raise ValueError('WOLA_COVERAGE')
    return out[sl]/norm[sl,None],maxcut,active

def _band_energy(x,sel):
    w=np.hanning(len(x))[:,None]
    X=fft.rfft(x.astype(float)*w,axis=0)
    return np.sum(abs(X[sel])**2,axis=0)

def render_generated(mix,lead,bed,c,pin,*,authorize=None,generated_dev=False):
    def no(reason,**kw):return mix.copy(),hold(reason,**kw)
    if generated_dev is not True:return no('GENERATED_SCOPE')
    try:
        if sha(canon(c))!=pin:return no('CONTEXT_PIN')
        if set(c)!=set(('rate','clock_id','source_sha256','lead_sha256','bed_sha256','support','protected','transients','role','intent')):return no('CONTEXT_FIELDS')
        if c['role']!='GENERATED_INDEPENDENT_STEMS' or c['intent']!='LEAD_BAND_UNMASK':return no('STEM_PROVENANCE')
        if type(c['rate']) is not int or c['rate']!=48000:return no('SAMPLE_RATE')
        if lead is None or bed is None:return no('MISSING_INDEPENDENT_STEMS')
        if not all(isinstance(x,np.ndarray) and x.dtype==np.dtype('<f4') and x.ndim==2 and x.shape[1]==2 and x.shape==mix.shape and 96000<=len(x)<=480000 and np.isfinite(x).all() and np.max(abs(x))<=1 for x in (mix,lead,bed)):return no('GEOMETRY')
        if c['source_sha256']!=sha(mix.tobytes()) or c['clock_id']!=clock(mix,48000) or c['lead_sha256']!=sha(lead.tobytes()) or c['bed_sha256']!=sha(bed.tobytes()):return no('SOURCE_CLOCK')
        if not np.array_equal((lead.astype(float)+bed.astype(float)).astype('<f4'),mix):return no('COMPOSITION_MISMATCH')
        def span(v):return isinstance(v,list) and len(v)==2 and all(type(k) is int for k in v) and 0<=v[0]<v[1]<=len(mix)
        if not span(c['support']):return no('SUPPORT')
        a,b=c['support'];fade=4800
        if b-a<48000:return no('SUPPORT')
        for k in ('protected','transients'):
            if not isinstance(c[k],list) or not all(span(v) for v in c[k]):return no('SUPPORT')
        if not c['transients']:return no('UNKNOWN_TRANSIENT_CONTEXT')
        if any(max(a,l)<min(b,r) for l,r in c['protected']+c['transients']):return no('PROTECTED_OR_TRANSIENT_SUPPORT')
        proposal=dict(state='PROPOSAL',context_sha256=pin,lead_sha256=c['lead_sha256'],bed_sha256=c['bed_sha256'],max_cut_db=2.,execution_authority=False)
        try:ok=callable(authorize) and authorize(pin,json.loads(canon(c)),dict(proposal)) is True
        except Exception:ok=False
        if not ok:return no('AUTHORITY')
        z,cut,active=_duck(lead[a:b].copy(),bed[a:b].copy())
        if not active or cut<.1:return no('NO_OBSERVED_CONFLICT')
        if cut>2.+1e-9:return no('GAIN_BOUND')
        w=.5-.5*np.cos(np.linspace(0,np.pi,fade));env=np.ones(b-a);env[:fade]=w;env[-fade:]=w[::-1]
        original=bed[a:b].astype(float)
        new_bed=(original+env[:,None]*(z-original)).astype('<f4')
        y=mix.copy();y[a:b]=(lead[a:b].astype(float)+new_bed.astype(float)).astype('<f4')
        if not np.isfinite(y).all() or y[:a].tobytes()!=mix[:a].tobytes() or y[b:].tobytes()!=mix[b:].tobytes() or y[a].tobytes()!=mix[a].tobytes() or y[b-1].tobytes()!=mix[b-1].tobytes():return no('GEOMETRY_OR_SEAM')
        core=slice(a+fade,b-fade);bc=new_bed[fade:-fade]
        freq=fft.rfftfreq(len(bc),1/48000);target=(freq>=2600)&(freq<=3400);other=(freq<1800)|(freq>5000)
        before=_band_energy(bed[core],target);after=_band_energy(bc,target)
        lp=_band_energy(lead[core],target);ob=_band_energy(bed[core],other);oa=_band_energy(bc,other)
        if min(np.concatenate((before,after,lp,ob,oa)))<=1e-7:return no('UNOBSERVABLE_BAND')
        gains=10*np.log10(before/after);drift=10*np.log10(oa/ob)
        # Recomposition witness from the actual float32 mix.
        residual=float(np.max(abs(y[a:b].astype(float)-new_bed.astype(float)-lead[a:b].astype(float))))
        if min(gains)<.3 or max(gains)>2.1 or abs(gains[0]-gains[1])>.25 or max(abs(drift))>.15 or residual>2e-7:return no('MATCHED_CONTROL')
        if any(sha(x.tobytes())!=c[k] for x,k in ((lead,'lead_sha256'),(bed,'bed_sha256'),(mix,'source_sha256'))):return no('SOURCE_MUTATION')
        pk=peak4(y)
        if pk>10**(-1/20):return no('PEAK_PROXY',peak4x=pk)
        return y,dict(proposal,state='RENDERED_GENERATED',active_frames=active,actual_max_cut_db=cut,lead_to_bed_before_db=(10*np.log10(lp/before)).tolist(),lead_to_bed_after_db=(10*np.log10(lp/after)).tolist(),improvement_db=gains.tolist(),bed_outband_change_db=drift.tolist(),recomposition_residual=residual,peak4x=pk,output_sha256=sha(y.tobytes()),quality='NOT_ASSESSED')
    except Exception as exc:return no('ROUTE_REFUSED',exception_type=type(exc).__name__)
