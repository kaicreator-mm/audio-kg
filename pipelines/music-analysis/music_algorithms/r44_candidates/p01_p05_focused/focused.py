"""FOCUSED-01 bounded, source-free professional DSP routes.
Caller-supplied tracks, masks and references are hypotheses, not trusted annotations.
48 kHz mono float32; no dispatch, rights or natural-quality assertion.
"""
from dataclasses import dataclass
import numpy as np
from scipy import signal, interpolate, linalg, optimize, ndimage
SR=48000
@dataclass(frozen=True)
class Result:
    audio: np.ndarray
    status: str
    reason: str
    detail: dict

def _audio(x):
    if not isinstance(x,np.ndarray) or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or np.max(abs(x))>1:raise ValueError('mono float32 48k .25–10s')
    return x

def _num(x,lo,hi):
    if isinstance(x,(bool,np.bool_)) or not isinstance(x,(float,int,np.floating,np.integer)) or not np.isfinite(x) or not lo<=x<=hi:raise ValueError('parameter range')
    return float(x)

def _int(x,lo,hi):
    if type(x) is not int or not lo<=x<=hi:raise ValueError('integer range')
    return x

def _vec(x,lo,hi,nmin=1,nmax=2000):
    a=np.asarray(x)
    if a.dtype.kind not in 'iuf' or a.ndim!=1 or not nmin<=len(a)<=nmax or not np.isfinite(a).all() or np.any((a<lo)|(a>hi)):raise ValueError('finite vector range')
    return a.astype(float)

def _copy(x,status,reason,**detail):return Result(x.copy(),status,reason,detail)
def _render(x,y,**detail):
    if y.shape!=x.shape or not np.isfinite(y).all() or np.max(abs(y))>1:return _copy(x,'ABSTAIN','OUTPUT_RANGE_OR_SHAPE')
    return Result(y.astype('f4'),'RENDERED','OK',detail)

def _span(x,start,end,minlen=1,maxlen=480000):
    _int(start,0,len(x)-1);_int(end,start+1,len(x));_int(end-start,minlen,maxlen);return start,end

def _track(v,n,lo,hi):return _vec(v,lo,hi,n,n)

def _rmse(a,b):return float(np.sqrt(np.mean((np.asarray(a,float)-b)**2)))

def voicing_hysteresis(x,confidence,enter=.8,leave=.4,hop=480,min_frames=3):
    """Stateful two-threshold voicing decisions on external frame confidence."""
    x=_audio(x);h=_int(hop,120,960);c=_track(confidence,(len(x)+h-1)//h,0,1);e=_num(enter,.5,1);l=_num(leave,0,.8);m=_int(min_frames,1,10)
    if l>=e:raise ValueError('threshold order')
    state=False;v=np.zeros(len(c),bool)
    for i,q in enumerate(c):
        state=q>=l if state else q>=e;v[i]=state
    edges=np.flatnonzero(np.diff(np.r_[False,v,False]));runs=[(int(a*h),min(int(b*h),len(x))) for a,b in zip(edges[::2],edges[1::2]) if b-a>=m]
    return _copy(x,'OBSERVED','UNBOUND_VOICING',runs=runs)

def note_drift_target(x,cents,score_cents,window=21,max_correction=100.):
    """Remove slow score-relative error, leave short modulation; returns a target track only."""
    x=_audio(x);c=_vec(cents,-2400,2400,11,1000);s=_track(score_cents,len(c),-2400,2400);w=_int(window,5,101);cap=_num(max_correction,0,200)
    if w%2==0 or w>len(c):raise ValueError('odd bounded window')
    # Split exactly at supplied score changes so correction does not smooth across notes.
    edges=np.r_[0,np.flatnonzero(np.diff(s)!=0)+1,len(s)];out=c.copy();correction=np.zeros_like(c)
    for a,b in zip(edges[:-1],edges[1:]):
        if b-a<w:continue
        baseline=ndimage.uniform_filter1d(c[a:b]-s[a:b],size=w,mode='nearest');correction[a:b]=np.clip(baseline,-cap,cap);out[a:b]-=correction[a:b]
    return _copy(x,'OBSERVED','UNBOUND_TARGET_TRACK',target_cents=out.tolist(),correction=correction.tolist())

def _phase(track,n):
    hz=np.interp(np.arange(n),np.linspace(0,n-1,len(track)),track)
    return np.r_[0.,np.cumsum(hz[:-1])*2*np.pi/SR]

def _basis(phase,h):
    k=phase[:,None]*np.arange(1,h+1);return np.concatenate((np.cos(k),np.sin(k)),axis=1)

def chirp_correct(x,start,end,source_hz,target_hz,harmonics=3,fade=480):
    """Fit harmonic chirps on an explicit voiced span and re-synthesize with a new phase track."""
    x=_audio(x);a,b=_span(x,start,end,4800,96000);src=_vec(source_hz,70,700,2,64);dst=_track(target_hz,len(src),70,700);h=_int(harmonics,1,8);f=_int(fade,120,960)
    if np.max(abs(1200*np.log2(dst/src)))>300:return _copy(x,'ABSTAIN','PITCH_CHANGE')
    ph=_phase(src,b-a);q=_basis(ph,h);v=x[a:b].astype(float)
    if _rmse(v,0)<1e-5:return _copy(x,'ABSTAIN','LOW_ENERGY')
    coef=np.linalg.lstsq(q,v,rcond=1e-8)[0];res=v-q@coef
    if np.sqrt(np.mean(res*res))>max(1e-5,.15*np.sqrt(np.mean(v*v))):return _copy(x,'ABSTAIN','HARMONIC_MODEL_MISMATCH')
    target=_basis(_phase(dst,b-a),h)@coef+res;w=np.ones(b-a);w[:f]=np.sin(np.linspace(0,np.pi/2,f))**2;w[-f:]=w[:f][::-1];y=x.astype(float);y[a:b]+=w*(target-v)
    return _render(x,y,span=[a,b],fit_rmse=_rmse(res,0),fade=f)

def epoch_check(x,epochs,expected_hz,tolerance=.15):
    """Check explicit epoch spacing against caller-supplied per-interval F0."""
    x=_audio(x);e=np.asarray(epochs);t=_num(tolerance,.03,.4)
    if e.dtype.kind not in 'iu' or e.ndim!=1 or not 3<=len(e)<=5000 or np.any(e>=len(x)) or np.any(e<0):raise ValueError('epochs')
    e=e.astype(np.int64);d=np.diff(e)
    if np.any(d<=0):raise ValueError('epoch order')
    hz=_track(expected_hz,len(d),70,700);err=abs(d*hz/SR-1);bad=np.flatnonzero(err>t)
    return _copy(x,'OBSERVED','UNBOUND_EPOCH_SPACING',bad_intervals=bad.tolist(),relative_error=err.tolist())

def _ar(a):
    c=_vec(a,-4,4,2,13)
    if c[0]!=1 or np.max(abs(np.roots(c)))>=.985:raise ValueError('stable monic AR polynomial')
    return c

def lpc_residual_recolor(x,source_ar,target_ar):
    """Explicit all-pole analysis filter followed by target synthesis filter."""
    x=_audio(x);a=_ar(source_ar);b=_ar(target_ar);res=signal.lfilter(a,[1],x.astype(float));y=signal.lfilter([1],b,res)
    return _render(x,y,source_order=len(a)-1,target_order=len(b)-1,initial_state='zero')

def harmonic_filter_compensation(x,source_hz,target_hz,ar,harmonics=4,max_db=9.):
    """Known source-filter model: compensate shifted harmonic amplitudes at original formant envelope."""
    x=_audio(x);s=_num(source_hz,70,700);t=_num(target_hz,70,700);a=_ar(ar);h=_int(harmonics,2,10);cap=_num(max_db,1,18)
    if h*max(s,t)>=12000:raise ValueError('harmonic support')
    q=_basis(2*np.pi*t*np.arange(len(x))/SR,h);v=x.astype(float);coef=np.linalg.lstsq(q,v,rcond=1e-8)[0];res=v-q@coef
    if _rmse(res,0)>.15*max(_rmse(v,0),1e-6):return _copy(x,'ABSTAIN','STATIONARY_MODEL_MISMATCH')
    k=np.arange(1,h+1);_,hs=signal.freqz([1],a,worN=k*s,fs=SR);_,ht=signal.freqz([1],a,worN=k*t,fs=SR)
    # Source shifted partials retain original H(k*s); target timbre uses H(k*t).
    g=np.clip(abs(ht)/abs(hs),10**(-cap/20),10**(cap/20));y=q@(coef*np.tile(g,2))+res
    return _render(x,y,gains=g.tolist(),model_only=True)

def varying_ar_recolor(x,source_rows,target_rows):
    """Time-varying causal AR analysis/synthesis; conservative contraction bound."""
    x=_audio(x)
    def rows(v):
        a=np.asarray(v)
        if a.dtype.kind not in 'iuf' or a.ndim!=2 or not 2<=len(a)<=64 or not 1<=a.shape[1]<=6 or not np.isfinite(a).all() or np.any(np.sum(abs(a),axis=1)>.9):raise ValueError('AR row L1 bound')
        return a.astype(float)
    s=rows(source_rows);t=rows(target_rows)
    if s.shape!=t.shape:raise ValueError('AR shape')
    n=len(x);grid=np.linspace(0,n-1,len(s));idx=np.arange(n);v=x.astype(float);r=v.copy();y=np.zeros(n);order=s.shape[1]
    sc=np.stack([np.interp(idx,grid,s[:,k]) for k in range(order)],axis=1);tc=np.stack([np.interp(idx,grid,t[:,k]) for k in range(order)],axis=1)
    for k in range(1,order+1):r[k:]+=sc[k:,k-1]*v[:-k]
    for i in range(n):
        m=min(i,order);y[i]=r[i]-sum(tc[i,k]*y[i-k-1] for k in range(m))
    return _render(x,y,order=order,contraction=.9)

def cepstral_distance_track(x,reference,frame=2048,coefficients=16):
    """Local log-envelope distance; unaligned/different phonemes are not identity truth."""
    x=_audio(x);ref=_audio(reference);n=_int(frame,512,4096);k=_int(coefficients,4,32)
    if len(x)!=len(ref):raise ValueError('matched geometry')
    def cep(z):
        frames=np.lib.stride_tricks.sliding_window_view(z,n)[::n//2].astype(float);a=np.abs(np.fft.rfft(frames*np.hanning(n),axis=1));c=np.fft.irfft(np.log(np.maximum(a,1e-5)),n=n,axis=1);return c[:,1:k+1]
    a=cep(x);b=cep(ref);dist=np.sqrt(np.mean((a-b)**2,axis=1));return _copy(x,'OBSERVED','RELATIVE_ENVELOPE_DISTANCE',distance=dist.tolist(),hop=n//2)

def transient_move(x,start,end,destination):
    """Move an explicitly bounded event into exact silence with zero boundary conditions."""
    x=_audio(x);a,b=_span(x,start,end,32,12000);d=_int(destination,1,len(x)-(b-a)-1);e=d+b-a
    if a==0 or b==len(x) or not (e<=a or d>=b):raise ValueError('disjoint interior')
    if np.any(x[d-1:e+1]!=0) or x[a-1]!=0 or x[b]!=0 or abs(x[a])+abs(x[b-1])>1e-5:return _copy(x,'ABSTAIN','NONZERO_BOUNDARY_OR_DESTINATION')
    y=x.copy();y[d:e]=x[a:b];y[a:b]=0;return _render(x,y,source=[a,b],destination=[d,e])

def _lag_scores(segment,guide):
    n=len(guide);energy=np.r_[0.,np.cumsum(segment*segment)];norms=np.sqrt(np.maximum(0.,energy[n:]-energy[:-n]))*np.linalg.norm(guide)
    return np.correlate(segment,guide,mode="valid")/np.maximum(norms,1e-12)

def lag_join(x,cut,guide,overlap=480,max_lag=120):
    """Length-preserving phase-aware splice: align second side to explicit continuation guide and crossfade locally."""
    x=_audio(x);n=_int(overlap,120,1920);m=_int(max_lag,1,n//2);c=_int(cut,n+m,len(x)-n-m);left=_track(guide,n,-1,1);segment=x[c-m:c+n+m].astype(float);scores=_lag_scores(segment,left);i=int(np.argmax(scores));lag=i-m
    if np.linalg.norm(left)<1e-5:return _copy(x,"ABSTAIN","LOW_GUIDE_ENERGY")
    if scores[i]<.7:return _copy(x,'ABSTAIN','WEAK_MATCH')
    # Only the seam span changes; do not shift the remainder of the file.
    w=np.sin(np.linspace(0,np.pi/2,n))**2;y=x.astype(float);y[c:c+n]=(1-w)*segment[i:i+n]+w*x[c:c+n];return _render(x,y,lag=lag,correlation=float(scores[i]),support=[c,c+n])

def transient_reset_pv(x,start,end,stretch,reset_frames):
    """Local phase-vocoder stretch with explicit source-frame phase resets; splice into fixed-size destination span.
    The output clip replaces the first target-length samples of the explicit span, leaving zero pad for contraction.
    """
    x=_audio(x);a,b=_span(x,start,end,8192,96000);r=_num(stretch,.8,1.2);size=1024;hop=256;v=x[a:b].astype(float);win=np.hanning(size);frames=np.lib.stride_tricks.sliding_window_view(v,size)[::hop];z=np.fft.rfft(frames*win,axis=1)
    resets=np.asarray(reset_frames)
    if resets.ndim!=1 or resets.dtype.kind not in 'iu' or len(resets)>64 or np.any(resets<0) or np.any(resets>=len(z)):raise ValueError('frame resets')
    target=round(len(v)*r)
    if a+target>len(x) or (target>len(v) and np.any(x[b:a+target]!=0)):return _copy(x,'ABSTAIN','EXPANSION_SUPPORT')
    steps=np.arange(0,len(z)-1,1/r);ph=np.angle(z[0]);omega=2*np.pi*hop*np.arange(z.shape[1])/size;out=np.zeros((len(steps)-1)*hop+size);den=np.zeros_like(out);previous=-1
    for j,s in enumerate(steps):
        i=int(s);f=s-i;crossed=any(previous<k<=i for k in resets)
        if crossed:ph=np.angle(z[i])
        mag=(1-f)*abs(z[i])+f*abs(z[i+1]);frame=np.fft.irfft(mag*np.exp(1j*ph),n=size)*win;lo=j*hop;out[lo:lo+size]+=frame;den[lo:lo+size]+=win*win
        d=np.angle(z[i+1])-np.angle(z[i])-omega;ph+=omega+(d+np.pi)%(2*np.pi)-np.pi;previous=i
    out=np.divide(out,den,out=np.zeros_like(out),where=den>1e-5);out=np.pad(out,(0,max(0,target-len(out))))[:target];f=min(480,target//2);out[:f]*=np.linspace(0,1,f);out[-f:]*=np.linspace(1,0,f)
    y=x.astype(float);y[a:max(b,a+target)]=0;y[a:a+target]=out;return _render(x,y,source=[a,b],target=[a,a+target],reset_frames=resets.tolist(),tail_adjustment=target-len(den))

def monotone_anchor_map(x,source_frames,destination_frames,queries):
    """PCHIP coordinate proposals; reject nonmonotone or excessive local stretch."""
    x=_audio(x);s=_vec(source_frames,0,len(x)-1,3,64);d=_track(destination_frames,len(s),0,len(x)-1);q=_vec(queries,s[0],s[-1],1,2000)
    if np.any(np.diff(s)<=0) or np.any(np.diff(d)<=0):raise ValueError('strict anchors')
    f=interpolate.PchipInterpolator(s,d);grid=np.unique(np.r_[np.linspace(s[0],s[-1],4096),s]);slopes=f.derivative()(grid)
    if np.min(slopes)<.25 or np.max(slopes)>4:return _copy(x,'ABSTAIN','LOCAL_SLOPE')
    return _copy(x,'OBSERVED','UNBOUND_ANCHOR_MAP',mapped=f(q).tolist(),sampled_slope_range=[float(min(slopes)),float(max(slopes))])

def compound_defect_evidence(x,plateau=.8,impulse=.25,zero_min=16):
    """Joint read-only plateau, curvature spike and dropout proposals with overlap accounting."""
    x=_audio(x);p=_num(plateau,.2,.99);q=_num(impulse,.05,1);n=_int(zero_min,4,480);v=x.astype(float);flat=np.zeros(len(x),bool);flat[1:]=((abs(v[1:])>=p)&(v[1:]==v[:-1]));flat[:-1]|=flat[1:].copy();click=np.zeros_like(flat);click[1:-1]=abs(v[2:]-2*v[1:-1]+v[:-2])>=q;zero=np.zeros_like(flat);edges=np.flatnonzero(np.diff(np.r_[False,v==0,False]));
    for a,b in zip(edges[::2],edges[1::2]):
        if b-a>=n and a>0 and b<len(v):zero[a:b]=True
    def runs(mask):return np.flatnonzero(np.diff(np.r_[False,mask,False])).reshape(-1,2).tolist()
    return _copy(x,'OBSERVED','UNVERIFIED_DEFECT_PROPOSALS',plateau=runs(flat),impulse=runs(click),dropout=runs(zero),union=runs(flat|click|zero),overlap=int(np.count_nonzero(flat&click)))

def matrix_pencil_gap(x,start,end,context=256,rank=4):
    """Hankel matrix-pencil modes fitted on left context; validate right context before gap fill."""
    x=_audio(x);a,b=_span(x,start,end,1,256);n=_int(context,64,512);r=_int(rank,2,12)
    if a<n or b+n>len(x):raise ValueError('context')
    v=x[a-n:a].astype(float);m=n//2;H=np.lib.stride_tricks.sliding_window_view(v,m+1);u,s,vt=np.linalg.svd(H[:,:-1],full_matrices=False)
    if s[0]<1e-8 or s[r-1]<1e-8*s[0]:return _copy(x,'ABSTAIN','RANK')
    A=(u[:,:r].T@H[:,1:]@vt[:r].T)/s[:r][None,:];roots=np.linalg.eigvals(A)
    if np.any(abs(abs(roots)-1)>.02):return _copy(x,'ABSTAIN','UNSTABLE_MODES')
    basis=roots[None,:]**np.arange(n+(b-a)+n)[:,None];coef=np.linalg.lstsq(basis[:n],v,rcond=1e-9)[0];pred=np.real(basis@coef);right=x[b:b+n];err=_rmse(pred[n+b-a:],right)
    if err>.12*max(_rmse(right,0),1e-5):return _copy(x,'ABSTAIN','RIGHT_CONTEXT_MISMATCH',right_rmse=err)
    y=x.astype(float);y[a:b]=pred[n:n+b-a];return _render(x,y,right_rmse=err,rank=r,span=[a,b])

def protected_spectral_subtract(x,reference,protected,amount=1.):
    """Noise-reference subtraction with explicit transient protection and matched overlap-add."""
    x=_audio(x);ref=_audio(reference);a=_num(amount,.1,2);p=np.asarray(protected)
    if p.dtype!=bool or p.shape!=x.shape:raise ValueError('explicit PCM protection mask')
    n=1024;hop=256;w=np.hanning(n);pad=n//2;v=np.pad(x.astype(float),(pad,pad));frames=np.lib.stride_tricks.sliding_window_view(v,n)[::hop];z=np.fft.rfft(frames*w,axis=1);rf=np.lib.stride_tricks.sliding_window_view(ref.astype(float),n)[::hop];noise=np.mean(abs(np.fft.rfft(rf*w,axis=1))**2,axis=0);g=np.sqrt(np.maximum(.04,1-a*noise/np.maximum(abs(z)**2,1e-12)));out=np.fft.irfft(z*g,n=n,axis=1)*w;y=np.zeros(len(v));den=np.zeros(len(v))
    for i,row in enumerate(out):lo=i*hop;y[lo:lo+n]+=row;den[lo:lo+n]+=w*w
    y=np.divide(y,den,out=v.copy(),where=den>1e-8)[pad:pad+len(x)];blend=np.minimum(1,ndimage.distance_transform_edt(~p)/480) if p.any() else np.ones(len(x));y=x.astype(float)+blend*(y-x);y[p]=x[p];return _render(x,y,protected_frames=int(p.sum()),transition=480)

def robust_poly_gap(x,start,end,context=24,degree=2):
    """Huber iteratively reweighted local interpolation with explicit gap support."""
    x=_audio(x);a,b=_span(x,start,end,1,64);n=_int(context,8,64);d=_int(degree,1,3)
    if a<n or b+n>len(x):raise ValueError('context')
    idx=np.r_[np.arange(a-n,a),np.arange(b,b+n)];v=x[idx].astype(float);t=(idx-(a+b-1)/2)/(n+b-a);A=np.vander(t,d+1,increasing=True);w=np.ones(len(v))
    for _ in range(8):
        c=np.linalg.lstsq(A*w[:,None],v*w,rcond=None)[0];res=v-A@c;scale=max(1e-6,1.4826*np.median(abs(res-np.median(res))));w=np.sqrt(np.minimum(1,1.5*scale/np.maximum(abs(res),1e-12)))
    pred=np.polynomial.polynomial.polyval((np.arange(a,b)-(a+b-1)/2)/(n+b-a),c);y=x.astype(float);y[a:b]=pred;return _render(x,y,span=[a,b],min_weight=float(min(w)))

def regularized_band_match(x,reference,edges=(400.,2200.),ridge=.001,max_db=6.):
    """Aligned target fit of complementary zero-phase bands via bounded regularized least squares."""
    x=_audio(x);ref=_audio(reference);e=_vec(edges,80,12000,1,5);r=_num(ridge,1e-6,.1);cap=_num(max_db,1,12)
    if len(x)!=len(ref) or np.any(np.diff(e)<=0):raise ValueError('aligned target / ascending bands')
    v=x.astype(float);z=np.fft.rfft(v);f=np.fft.rfftfreq(len(v),1/SR);bands=np.searchsorted(e,f);A=np.stack([np.fft.irfft(z*(bands==k),n=len(v)) for k in range(len(e)+1)],axis=1);lam=np.sqrt(r*len(x));mat=np.vstack([A,lam*np.eye(A.shape[1])]);rhs=np.r_[ref.astype(float),np.full(A.shape[1],lam)];fit=optimize.lsq_linear(mat,rhs,bounds=(10**(-cap/20),10**(cap/20)))
    if not fit.success:return _copy(x,'ABSTAIN','SOLVER')
    y=A@fit.x
    if _rmse(y,ref)>=_rmse(x,ref):return _copy(x,'ABSTAIN','NO_IMPROVEMENT')
    return _render(x,y,gains=fit.x.tolist(),fit_rmse=_rmse(y,ref))

def crest_target(x,target_db=6.,max_drive=4.):
    """Search bounded normalized tanh curves for target crest while preserving RMS."""
    x=_audio(x);t=_num(target_db,2,15);m=_num(max_drive,1,8);v=x.astype(float);rms=_rmse(v,0)
    if rms<1e-5:return _copy(x,'ABSTAIN','LOW_ENERGY')
    def crest(a):return 20*np.log10(np.max(abs(a))/_rmse(a,0))
    baseline=crest(v);best=(abs(baseline-t),0.,v)
    for d in np.linspace(.1,m,40):
        y=np.tanh(d*v/rms);y*=rms/_rmse(y,0)
        if np.max(abs(y))>1:continue
        score=abs(crest(y)-t)
        if score<best[0]:best=(score,float(d),y)
    if best[1]==0:return _copy(x,'ABSTAIN','NO_IMPROVEMENT')
    return _render(x,best[2],drive=best[1],crest_before=float(baseline),crest_after=float(crest(best[2])),rms=rms)

def weighted_span_level(x,spans,target_db,weights,max_db=12.):
    """Least-squares global dB gain against multiple explicitly weighted region level targets."""
    x=_audio(x);g=_num(max_db,1,18);s=list(spans);t=_track(target_db,len(s),-60,-6);w=_track(weights,len(s),.01,10)
    if not 1<=len(s)<=32:raise ValueError('span count')
    levels=[];end=0
    for a,b in s:
        _span(x,a,b,120); 
        if a<end:raise ValueError('ordered disjoint spans')
        end=b;r=_rmse(x[a:b],0)
        if r<1e-5:return _copy(x,'ABSTAIN','SILENT_SPAN')
        levels.append(20*np.log10(r))
    delta=t-np.array(levels);gain=float(np.clip(w@delta/w.sum(),-g,g));y=x.astype(float)*10**(gain/20);return _render(x,y,gain_db=gain,weighted_error_before=float(np.sqrt(w@(delta*delta)/w.sum())),weighted_error_after=float(np.sqrt(w@((delta-gain)**2)/w.sum())))

def paired_fir_transfer(x,reference,calibration,validation,taps=8,ridge=1e-5):
    """Fit causal FIR transfer on one span, require improvement on disjoint held-out span."""
    x=_audio(x);ref=_audio(reference);k=_int(taps,2,32);r=_num(ridge,1e-8,.01)
    if len(x)!=len(ref):raise ValueError('same geometry')
    a,b=_span(x,*calibration,1024);c,d=_span(x,*validation,1024)
    if not (b<=c or d<=a):raise ValueError('disjoint validation')
    A=np.lib.stride_tricks.sliding_window_view(np.pad(x.astype(float),(k-1,0)),k)[:,::-1];M=A[a:b];z=ref[a:b].astype(float);reg=r*np.eye(k);h=np.linalg.solve(M.T@M+reg,M.T@z);y=signal.lfilter(h,[1],x.astype(float));before=_rmse(x[c:d],ref[c:d]);after=_rmse(y[c:d],ref[c:d])
    v=y[c:d];q=ref[c:d].astype(float);corr=float(v@q/max(np.linalg.norm(v)*np.linalg.norm(q),1e-12))
    if before<1e-6 or after>=.9*before or corr<.8 or after>.25*max(_rmse(q,0),1e-6) or np.sum(abs(h))>4:return _copy(x,'ABSTAIN','HELDOUT_OR_GAIN',heldout_before=before,heldout_after=after,heldout_correlation=corr)
    return _render(x,y,taps=h.tolist(),heldout_before=before,heldout_after=after,heldout_correlation=corr)
