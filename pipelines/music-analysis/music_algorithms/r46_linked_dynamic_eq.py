"""Bounded generated stereo linked dynamic EQ; no automatic sibilance labels."""
import json,math
import numpy as np
from scipy import fft
from .r46_section_contrast import sha,canon,clock,peak4,hold
from .r44_candidates.p04_spectral_dynamic_eq.spectral_dynamic_eq import Settings,band_mask,NFFT,HOP,WINDOW,WEIGHTS

def _linked(x,p):
    mask=band_mask(p)
    pad=NFFT//2
    total=math.ceil(len(x)/HOP)*HOP+NFFT
    z=np.pad(x.astype(float),((pad,total-len(x)-pad),(0,0)),mode='reflect')
    out=np.zeros_like(z);norm=np.zeros(len(z));state=0.;maxcut=0.
    attack=math.exp(-HOP/(48000*p.attack_ms/1000))
    release=math.exp(-HOP/(48000*p.release_ms/1000))
    cal=NFFT*np.dot(WINDOW,WINDOW);w2=WINDOW**2
    # Same nonnegative frequency gain for both channels; one detector state.
    for i in range(0,len(z)-NFFT+1,HOP):
        X=fft.rfft(z[i:i+NFFT]*WINDOW[:,None],axis=0)
        power=np.max(np.sum(abs(X)**2*(WEIGHTS*mask)[:,None],axis=0)/cal)
        level=10*np.log10(max(power,1e-30))
        target=min(p.max_cut_db,max(0.,level-p.threshold_db)*(1-1/p.ratio))
        c=attack if target>state else release
        state=c*state+(1-c)*target;maxcut=max(maxcut,state)
        Y=fft.irfft(X*10**(-state*mask[:,None]/20),n=NFFT,axis=0)*WINDOW[:,None]
        out[i:i+NFFT]+=Y;norm[i:i+NFFT]+=w2
    sl=slice(pad,pad+len(x))
    if min(norm[sl])<=1e-10:raise ValueError('WOLA_COVERAGE')
    return (out[sl]/norm[sl,None]).astype('<f4'),maxcut

def _witness(x,y,center):
    # Independent whole-core Hann FFT energy and normalized complex cross-power
    # witness, not a general phase/transient or perceptual certification.
    w=np.hanning(len(x))[:,None];f=fft.rfftfreq(len(x),1/48000)
    a=fft.rfft(x.astype(float)*w,axis=0);b=fft.rfft(y.astype(float)*w,axis=0)
    target=(f>=center*2**(-.25))&(f<=center*2**.25)
    outside=(f<center*2**(-.65))|(f>center*2**.65)
    def stats(X,sel):
        u=X[sel];p=np.sum(abs(u)**2,axis=0)
        if min(p)<1e-7:raise ValueError('UNOBSERVABLE_BAND')
        cross=np.sum(u[:,0]*u[:,1].conj())/np.sqrt(p[0]*p[1])
        return p,cross
    p,c=stats(a,target);q,d=stats(b,target)
    po,co=stats(a,outside);qo,do=stats(b,outside)
    cuts=10*np.log10(p/q);off=10*np.log10(qo/po)
    return dict(target_cut_db=cuts.tolist(),outband_change_db=off.tolist(),channel_cut_difference_db=float(abs(cuts[0]-cuts[1])),cross_power_change=float(max(abs(c-d),abs(co-do))))

def render_generated(x,c,pin,*,authorize=None,generated_dev=False):
    def no(reason,**kw):return x.copy(),hold(reason,**kw)
    if generated_dev is not True:return no('GENERATED_SCOPE')
    try:
        if sha(canon(c))!=pin:return no('CONTEXT_PIN')
        if set(c)!=set(('rate','clock_id','source_sha256','support','protected','transients','role','intent','center_hz')):return no('CONTEXT_FIELDS')
        if c['role']!='GENERATED_EXPLICIT_MIX' or c['intent'] not in ('BAND_CONFLICT','HIGH_BAND_EXCESS'):return no('UNKNOWN_CONTEXT')
        center=c['center_hz']
        if type(center) is not int or (c['intent'],center) not in (('BAND_CONFLICT',3000),('HIGH_BAND_EXCESS',6500)):return no('BAND_SCOPE')
        if type(c['rate']) is not int or c['rate']!=48000:return no('SAMPLE_RATE')
        if not isinstance(x,np.ndarray) or x.dtype!=np.dtype('<f4') or x.ndim!=2 or x.shape[1]!=2 or not 96000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(abs(x))>1:return no('GEOMETRY')
        if c['source_sha256']!=sha(x.tobytes()) or c['clock_id']!=clock(x,48000):return no('SOURCE_CLOCK')
        def span(v):return isinstance(v,list) and len(v)==2 and all(type(i) is int for i in v) and 0<=v[0]<v[1]<=len(x)
        if not span(c['support']):return no('SUPPORT')
        a,b=c['support'];fade=4800
        if b-a<48000:return no('SUPPORT')
        for k in ('protected','transients'):
            if not isinstance(c[k],list) or not all(span(v) for v in c[k]):return no('SUPPORT')
        if not c['transients']:return no('UNKNOWN_TRANSIENT_CONTEXT')
        if any(max(a,l)<min(b,r) for l,r in c['protected']+c['transients']):return no('PROTECTED_OR_TRANSIENT_SUPPORT')
        proposal=dict(state='PROPOSAL',context_sha256=pin,center_hz=center,max_cut_db=2.,threshold_db=-24.,ratio=2.,execution_authority=False)
        try:ok=callable(authorize) and authorize(pin,json.loads(canon(c)),dict(proposal)) is True
        except Exception:ok=False
        if not ok:return no('AUTHORITY')
        p=Settings(center_hz=center,width_oct=1.,threshold_db=-24.,ratio=2.,max_cut_db=2.,attack_ms=15.,release_ms=100.)
        z,cut=_linked(x[a:b].copy(),p)
        if cut<.1:return no('NO_BAND_EXCESS')
        if cut>2+1e-9:return no('GAIN_BOUND')
        env=np.ones(b-a);w=.5-.5*np.cos(np.linspace(0,np.pi,fade));env[:fade]=w;env[-fade:]=w[::-1]
        y=x.copy();v=x[a:b].astype(float);y[a:b]=(v+env[:,None]*(z.astype(float)-v)).astype('<f4')
        if not np.isfinite(y).all() or y[:a].tobytes()!=x[:a].tobytes() or y[b:].tobytes()!=x[b:].tobytes() or y[a].tobytes()!=x[a].tobytes() or y[b-1].tobytes()!=x[b-1].tobytes():return no('GEOMETRY_OR_SEAM')
        try:m=_witness(x[a+fade:b-fade],y[a+fade:b-fade],center)
        except ValueError:return no('UNOBSERVABLE_BAND')
        if min(m['target_cut_db'])<.3 or max(m['target_cut_db'])>2.1 or max(map(abs,m['outband_change_db']))>.15 or m['channel_cut_difference_db']>.25 or m['cross_power_change']>.05:return no('MATCHED_CONTROL',measurement=m)
        pk=peak4(y)
        if pk>10**(-1/20):return no('PEAK_PROXY',peak4x=pk)
        return y,dict(proposal,state='RENDERED_GENERATED',actual_max_cut_db=cut,measurement=m,peak4x=pk,output_sha256=sha(y.tobytes()),quality='NOT_ASSESSED')
    except Exception as exc:return no('ROUTE_REFUSED',exception_type=type(exc).__name__)
