"""Local stereo contrast and read-only repetition cues, not song section truth."""
import numpy as np
from .r46_section_contrast import sha,canon,clock,validate,peak4,hold

def mid_side(x):
    v=x.astype(float)
    return (v[:,0]+v[:,1])*.5,(v[:,0]-v[:,1])*.5

def powers(m,s):
    p=float(np.mean(m*m));q=float(np.mean(s*s))
    return p,q

def render_generated(x,c,pin,*,authorize=None,generated_dev=False):
    if generated_dev is not True:return x.copy(),hold('GENERATED_SCOPE')
    try:
        if sha(canon(c))!=pin:return x.copy(),hold('CONTEXT_PIN')
        d=c['width_delta_db']
        if type(d) not in (float,int) or not np.isfinite(d) or abs(d)>1.5:return x.copy(),hold('WIDTH_BOUND')
        v={k:z for k,z in c.items() if k!='width_delta_db'}
        if v.get('contrast_delta_db')!=0:return x.copy(),hold('SEPARATE_DYNAMIC_ROUTE')
        err=validate(x,v,sha(canon(v)))
        if err:return x.copy(),hold(err)
        if d==0:return x.copy(),dict(state='NO_CHANGE',execution_authority=False)
        i,j=c['target'];a,b=c['baseline'];fade=4800
        m,s=mid_side(x[i:j]);p,q=powers(m[fade:-fade],s[fade:-fade])
        if min(p,q)<1e-9:return x.copy(),hold('UNOBSERVABLE_SPACE')
        bm,bs=mid_side(x[a:b]);bp,bq=powers(bm,bs)
        if min(bp,bq)<1e-9:return x.copy(),hold('UNOBSERVABLE_BASELINE')
        g=10**(d/20);w=.5-.5*np.cos(np.linspace(0,np.pi,fade))
        env=np.ones(j-i);env[fade:-fade]=g;env[:fade]=1+(g-1)*w;env[-fade:]=1+(g-1)*w[::-1]
        # Inherit historical mid/side power guard, but reject rather than
        # blockwise alter a requested local gain or introduce discontinuities.
        for k in range(0,len(m),4800):
            u=m[k:k+4800];v=s[k:k+4800]*env[k:k+4800];P,Q=powers(u,v)
            if P<1e-10 or (P-Q)/(P+Q)<.4:return x.copy(),hold('CORRELATION_GUARD')
        proposal=dict(state='PROPOSAL',width_delta_db=float(d),source_sha256=c['source_sha256'],clock_id=c['clock_id'],rate=48000,scope='GENERATED_ONLY',execution_authority=False)
        try:ok=callable(authorize) and authorize(pin,__import__('json').loads(canon(c)),dict(proposal)) is True
        except Exception:ok=False
        if not ok:return x.copy(),hold('AUTHORITY')
        y=x.copy();z=s*env
        y[i:j]=np.column_stack((m+z,m-z)).astype('<f4')
        if not np.isfinite(y).all() or y[:i].tobytes()!=x[:i].tobytes() or y[j:].tobytes()!=x[j:].tobytes() or y[i].tobytes()!=x[i].tobytes() or y[j-1].tobytes()!=x[j-1].tobytes():return x.copy(),hold('GEOMETRY_OR_SEAM')
        pk=peak4(y)
        if pk>10**(-1/20):return x.copy(),hold('PEAK_PROXY',peak4x=pk)
        ym,ys=mid_side(y[i:j]);yp,yq=powers(ym[fade:-fade],ys[fade:-fade])
        change=10*np.log10((yq/yp)/(q/p))
        mid_error=float(np.max(np.abs(ym-m)));inverse_error=float(np.max(np.abs(ys/env-s)))
        if abs(change-d)>1e-5 or max(mid_error,inverse_error)>2e-7:return x.copy(),hold('MATCHED_CONTROL')
        # Check realized correlation proxy, not just proposed float64 samples.
        corr=[]
        for k in range(0,len(ym),4800):
            P,Q=powers(ym[k:k+4800],ys[k:k+4800]);corr.append((P-Q)/(P+Q))
        if min(corr)<.4:return x.copy(),hold('CORRELATION_GUARD')
        base_ratio=10*np.log10(bq/bp);before=10*np.log10(q/p);after=10*np.log10(yq/yp)
        return y,dict(proposal,state='RENDERED_GENERATED',width_change_db=float(change),section_contrast_before_db=float(before-base_ratio),section_contrast_after_db=float(after-base_ratio),min_cross_power_proxy=float(min(corr)),mono_mid_error=mid_error,inverse_side_error=inverse_error,peak4x=pk,output_sha256=sha(y.tobytes()),quality='NOT_ASSESSED')
    except (TypeError,ValueError,KeyError,IndexError,ArithmeticError):return x.copy(),hold('INVALID_CONTEXT')

def recurrence_advisory(x,*,rate,source_sha256,pcm_sha256,clock_id,decoder):
    """Fixed-window spectral resemblance only, no phase/alignment/lyric claim.
    Caller supplies source-bound decoder receipt; this cannot certify decoder use.
    Read-only and never an edit authorization. Same-source comparisons only.
    """
    if type(rate) is not int or rate not in (44100,48000):return hold('SAMPLE_RATE')
    if not isinstance(x,np.ndarray) or x.dtype!=np.dtype('<f4') or x.ndim!=2 or x.shape[1]!=2 or not 20*rate<=len(x)<=300*rate or not np.isfinite(x).all() or np.max(np.abs(x))>2:return hold('GEOMETRY')
    if not isinstance(source_sha256,str) or len(source_sha256)!=64 or any(c not in '0123456789abcdef' for c in source_sha256) or not isinstance(decoder,str) or not decoder or sha(x.tobytes())!=pcm_sha256:return hold('SOURCE_PIN')
    expected=sha(canon(dict(source_sha256=source_sha256,pcm_sha256=pcm_sha256,rate=rate,channels=2,frames=len(x),decoder=decoder,format='f32le',no_resampling=True)))
    if clock_id!=expected:return hold('CLOCK_PIN')
    edges=[80,160,320,640,1280,2560,5120,10240];f=np.fft.rfftfreq(rate,1/rate);bands=[(f>=a)&(f<b) for a,b in zip(edges,edges[1:])];w=np.hanning(rate);features=[]
    for a in range(0,len(x)-10*rate+1,10*rate):
        z=x[a:a+10*rate].astype(float);v=z.reshape(10,rate,2)
        power=np.mean(abs(np.fft.rfft(v*w[None,:,None],axis=1))**2,axis=2)
        if np.mean(z*z)<1e-8 or np.any(np.mean(v*v,axis=(1,2))<1e-8):
            features.append(None);continue
        b=np.array([10*np.log10(np.maximum(power[:,k].sum(axis=1),1e-12)) for k in bands]).T
        b-=b.mean(axis=1,keepdims=True);features.append(b)
    rows=[]
    for i in range(len(features)):
        for j in range(i+2,len(features)):
            if features[i] is None or features[j] is None:continue
            d=float(np.sqrt(np.mean((features[i]-features[j])**2)))
            rows.append((d,i*10,j*10))
    rows.sort()
    return dict(state='ADVISORY_ONLY',execution_authority=False,source_sha256=source_sha256,pcm_sha256=pcm_sha256,clock_id=clock_id,windows=len(features),compared_pairs=len(rows),tail_frames=len(x)%(10*rate),best=[dict(distance_db=d,starts_seconds=[a,b]) for d,a,b in rows[:5]],candidate_count=sum(d<=2.5 for d,_,_ in rows),threshold_db=2.5,hook_truth='UNKNOWN',alignment_truth='UNKNOWN',quality='NOT_ASSESSED')
