"""Bounded conventional spectral dropout repair, generated known-defect only."""
import numpy as np
from scipy import signal
from .r46_masked_repair import sha,canon,clock,rms,hold
from .r44_candidates.p05_repair.repair import spectral_inpaint

def spectra(x):
    return signal.stft(x.astype(float),fs=48000,nperseg=1024,noverlap=768)[2]
def render_generated(x,c,pin,*,authorize=None,generated_dev=False):
    def no(reason,**kw):return x.copy(),hold(reason,**kw)
    if generated_dev is not True:return no('GENERATED_SCOPE')
    try:
        if sha(canon(c))!=pin:return no('CONTEXT_PIN')
        if set(c)!=set(('rate','clock_id','source_sha256','bins','frames','protected','defect_evidence','role')):return no('CONTEXT_FIELDS')
        if c['role']!='GENERATED_EXPLICIT_SPECTRAL_MASK' or c['defect_evidence']!='KNOWN_INSERTED_SPECTRAL_DROPOUT':return no('UNKNOWN_DEFECT')
        if type(c['rate']) is not int or c['rate']!=48000:return no('SAMPLE_RATE')
        if not isinstance(x,np.ndarray) or x.dtype!=np.dtype('<f4') or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(abs(x))>1:return no('GEOMETRY')
        if c['source_sha256']!=sha(x.tobytes()) or c['clock_id']!=clock(x,48000):return no('SOURCE_CLOCK')
        k,l=c['bins'];a,b=c['frames']
        if any(type(v) is not int for v in (k,l,a,b)) or not 1<=k<l<=512 or l-k>16 or not 10<=a<b or not 4<=b-a<=16 or (b+10)*256>len(x):return no('MASK_SUPPORT')
        lo=a*256-512;hi=(b-1)*256+512
        if not isinstance(c['protected'],list) or not all(isinstance(v,list) and len(v)==2 and all(type(i) is int for i in v) and 0<=v[0]<v[1]<=len(x) for v in c['protected']):return no('PROTECTION')
        if any(max(lo,i)<min(hi,j) for i,j in c['protected']):return no('PROTECTED_SUPPORT')
        z=spectra(x);p=np.abs(z[k:l])**2
        left=float(np.mean(p[:,a-8:a-4]));right=float(np.mean(p[:,b+4:b+8]));mid=float(np.mean(p[:,a:b]))
        ref=min(left,right)
        if ref<1e-8 or max(left,right)>2*ref:return no('BOUNDARY_MISMATCH')
        if mid>.55*ref:return no('NO_DROPOUT_WITNESS',ratio=mid/ref)
        proposal=dict(state='PROPOSAL',context_sha256=pin,route='P05_SPECTRAL_INPAINT',sample_support=[lo,hi],dropout_ratio=mid/ref,execution_authority=False)
        try:ok=callable(authorize) and authorize(pin,__import__('json').loads(canon(c)),dict(proposal)) is True
        except Exception:ok=False
        if not ok:return no('AUTHORITY')
        r=spectral_inpaint(x.copy(),k,l,a,b)
        if r.status!='RENDERED':return no('BACKEND_REFUSED',backend=r.reason)
        y=r.audio
        if y.shape!=x.shape or y.dtype!=x.dtype or not np.isfinite(y).all() or y[:lo].tobytes()!=x[:lo].tobytes() or y[hi:].tobytes()!=x[hi:].tobytes():return no('MASK_ESCAPE')
        q=spectra(y);after=float(np.mean(abs(q[k:l,a:b])**2))
        # Independent reanalysis of the actual PCM, not the ideal modified STFT.
        if not mid<after<=1.5*max(left,right) or abs(ref-after)>=abs(ref-mid):return no('NO_SPECTRAL_BENEFIT',after_ratio=after/ref)
        outside=np.ones(z.shape[0],bool);outside[max(0,k-2):min(len(outside),l+2)]=False
        leak=rms(abs(q[outside,a-3:b+3]-z[outside,a-3:b+3]))
        scale=rms(abs(z[k:l,a-8:a-4]))
        if leak>.08*scale:return no('SPECTRAL_LEAKAGE',relative_leakage=leak/scale)
        # Guard sample-domain seam and overshoot. A 4x proxy is not certified TP.
        edges=max(abs(float(y[lo])-float(x[lo])),abs(float(y[hi-1])-float(x[hi-1])))
        if edges>.002:return no('SEAM_GUARD')
        peak=float(np.max(abs(signal.resample_poly(y.astype(float),4,1,window=('kaiser',8)))))
        if peak>1:return no('PEAK_PROXY')
        return y,dict(proposal,state='RENDERED_GENERATED',output_sha256=sha(y.tobytes()),repaired_ratio=after/ref,relative_leakage=leak/scale,edge_change=edges,peak4x=peak,quality='NOT_ASSESSED')
    except Exception as exc:return no('ROUTE_REFUSED',exception_type=type(exc).__name__)
