"""Bounded source-free use recipe: pitch correction followed by local envelope compensation.
Explicit stationary voiced spans, supplied excitation/filter hypothesis. No natural-song admission.
"""
import argparse,json,sys
from pathlib import Path
import numpy as np
from scipy import signal
import workflows as w
HERE=Path(__file__).resolve().parent
BASE='efff7285881c5d87a91627edd66a93014c2bdef2'
PITCH='p01.chirp_correct'; TIMBRE='p02.harmonic_filter_compensation'
H=6; FADE=480; INNER_FADE=240

def check(x):
    if type(x) is not np.ndarray or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=48000 or not np.isfinite(x).all() or w.peak(x)>1:raise ValueError('bounded mono PCM')

def response(ar,f):
    return abs(signal.freqz([1],ar,worN=np.arange(1,H+1)*f,fs=w.RATE)[1])

def basis(f,n):
    q=2*np.pi*f*np.arange(n,dtype=float)[:,None]*np.arange(1,H+1)/w.RATE
    return np.column_stack([np.cos(q),np.sin(q)])

def profile(x,f):
    q=basis(f,len(x));v=x.astype(float);c=np.linalg.lstsq(q,v,rcond=1e-8)[0];a=np.hypot(c[:H],c[H:]);return a,w.rms(v-q@c)/max(w.rms(v),1e-12)

def paired_profiles(windows,f):
    # Same least-squares design, two independent right hand sides; no concatenation
    # of observations into one shared coefficient vector.
    if len(windows)!=2 or len(windows[0])!=len(windows[1]):raise ValueError('paired geometry')
    q=basis(f,len(windows[0]));v=np.column_stack(windows).astype(float);c=np.linalg.lstsq(q,v,rcond=1e-8)[0];a=np.hypot(c[:H],c[H:]);res=v-q@c
    return [(a[:,i],w.rms(res[:,i])/max(w.rms(v[:,i]),1e-12)) for i in range(2)]

def shape_error(actual,expected):
    if np.min(actual)<1e-6 or np.min(expected)<=0:return None
    d=20*np.log10(actual/expected);return float(np.max(abs(d-d.mean())))

class Lab:
    def __init__(self):
        self.related=w.load_related();self.rows=[]
        self.func={PITCH:w.focused.chirp_correct,TIMBRE:w.focused.harmonic_filter_compensation}
        for k,f in self.func.items():
            r=self.related[k];p=Path(sys.modules[f.__module__].__file__).resolve()
            if p!=(w.ROOT/r['source']['path']).resolve() or w.sha(p.read_bytes())!=r['source']['sha256']:raise ValueError('source drift')
    def call(self,case,span,route,x,*args):
        check(x);before=w.fp(x);params=w.jsonify(args);r=self.func[route](x,*args);y=r.audio;check(y)
        if y.shape!=x.shape or w.fp(x)!=before or params!=w.jsonify(args):raise ValueError('stage identity')
        if r.status!='RENDERED' and not np.array_equal(x,y):raise ValueError('nonrender mutation')
        self.rows.append(dict(case=case,span=span,candidate=route,stage=len(self.rows),source=self.related[route]['source'],catalog_entry_sha256=self.related[route]['catalog_entry_sha256'],input=before,parameters=params,output=w.fp(y),status=r.status,reason=r.reason,detail=w.jsonify(r.detail),execution_authority=False))
        return y,r.status=='RENDERED'

def render(lab,case,x,a,b,src,dst,ar,excitation,max_db=9.):
    w.validate_pcm(x)
    if type(a) is not int or type(b) is not int or not 0<=a<b<=len(x) or not 14400<=b-a<=24000:raise ValueError('span')
    for f in (src,dst):
        if type(f) not in (int,float) or not np.isfinite(f) or not 80<=f<=500:raise ValueError('frequency')
    if type(max_db) not in (int,float) or not 1<=max_db<=18:raise ValueError('gain cap')
    ar=np.asarray(ar,float);excitation=np.asarray(excitation,float)
    if ar.ndim!=1 or not 2<=len(ar)<=13 or not np.isfinite(ar).all() or ar[0]!=1 or np.max(abs(np.roots(ar)))>=.985:raise ValueError('AR')
    if excitation.shape!=(H,) or not np.isfinite(excitation).all() or np.min(excitation)<=0:raise ValueError('excitation')
    # Two observed disjoint windows; model is caller supplied, never inferred from hidden output truth.
    expected=excitation*response(ar,src);held=[]
    positions=(a+960,b-5760)
    for lo,(amp,res) in zip(positions,paired_profiles([x[p:p+4800] for p in positions],src)):
        held.append(dict(span=[lo,lo+4800],shape_db=shape_error(amp,expected),residual=res))
    pitch,ok=lab.call(case,[a,b],PITCH,x,a,b,[src,src],[dst,dst],H,FADE)
    if not np.array_equal(pitch[:a],x[:a]) or not np.array_equal(pitch[b:],x[b:]):raise ValueError("pitch support violation")
    detail=dict(span=[a,b],source_hz=src,target_hz=dst,ar=ar.tolist(),excitation=excitation.tolist(),heldouts=held,pitch=w.fp(pitch),pitch_rendered=ok,compensation_attempted=False,reason='PITCH_REFUSED',selected='unchanged')
    if not ok:return pitch,pitch,detail
    detail.update(selected='pitch-only',reason='MODEL_MISMATCH')
    if any(h['shape_db'] is None or h['shape_db']>.8 or h['residual']>.05 for h in held):return pitch,pitch,detail
    gain=20*np.log10(response(ar,dst)/response(ar,src));detail['requested_gain_db']=gain.tolist()
    if max(abs(gain))>max_db:detail['reason']='GAIN_CAP';return pitch,pitch,detail
    lo,hi=a+FADE,b-FADE;core=pitch[lo:hi].copy();candidate,ok=lab.call(case,[lo,hi],TIMBRE,core,src,dst,ar,H,max_db);detail['compensation_attempted']=True
    if not ok:detail['reason']='COMPENSATION_REFUSED';return pitch,pitch,detail
    # Compensate only stationary interior; exact original beyond the pitch support.
    ramp=np.sin(np.linspace(0,np.pi/2,INNER_FADE))**2;g=np.ones(len(core));g[:INNER_FADE]=ramp;g[-INNER_FADE:]=ramp[::-1]
    out=pitch.copy();out[lo:hi]=(core.astype(float)+g*(candidate.astype(float)-core)).astype('f4');w.validate_pcm(out)
    # Independent observable checks: expected new envelope, residual, finite-grid peak.
    amp,res=profile(out[lo+INNER_FADE:hi-INNER_FADE],dst);se=shape_error(amp,excitation*response(ar,dst));detail.update(post_shape_db=se,post_residual=res,grid16=w.grid(out))
    if se is None or se>.8 or res>.05 or detail['grid16']>.95:detail['reason']='OUTPUT_GUARD';return pitch,pitch,detail
    delta=out.astype(float)-pitch.astype(float)
    detail.update(selected='compensated',reason='OK',compensated_core=w.fp(candidate),core=[lo,hi],compensation_exterior_exact=bool(np.array_equal(out[:lo],pitch[:lo]) and np.array_equal(out[hi:],pitch[hi:])),edge_edit_derivative=w.peak(np.r_[np.diff(delta[lo-1:lo+INNER_FADE+1]),np.diff(delta[hi-INNER_FADE-1:hi+1])]))
    return pitch,out,detail

def fixture(i):
    x=np.zeros(w.N,'f4');truth=x.copy();notes=[];spans=[(2000,20000),(25000,43000)];ar=np.array([1.,-2*.965*np.cos(2*np.pi*(680+45*(i%3))/w.RATE),.965**2]);exc=np.array([1.,.8,.62,.5,.4,.32]);rng=np.random.default_rng(170+i)
    for j,(a,b) in enumerate(spans):
        src=float(180+20*(i%3)+40*j);dst=src*1.12;ph=rng.uniform(-np.pi,np.pi,H);m=exc*response(ar,src);target=exc*response(ar,dst);scale=.32/max(m.sum(),target.sum())
        # evaluator-only exact target; same harmonic phases and excitation, new sampling of known transfer.
        t=np.arange(b-a)/w.RATE
        x[a:b]=(np.cos(2*np.pi*t[:,None]*src*np.arange(1,H+1)+ph)@(m*scale)).astype('f4');truth[a:b]=(np.cos(2*np.pi*t[:,None]*dst*np.arange(1,H+1)+ph)@(target*scale)).astype('f4')
        supplied=ar.copy();cap=9.
        if i==3:supplied=np.array([1.,-2*.965*np.cos(2*np.pi*1300/w.RATE),.965**2])
        if i==4 and j==0:x[a:b]+=(.10*rng.normal(size=b-a)).astype('f4')
        if i==5:cap=1.
        notes.append((a,b,src,dst,supplied,exc,cap))
    x[21500:23500]=(.03*rng.normal(size=2000)).astype('f4');truth[21500:23500]=x[21500:23500];return x,truth,notes

def run():
    lab=Lab();cases=[]
    for i in range(6):
        case=f'vocal-timbre-{i}';x,truth,notes=fixture(i);out=x.copy();prior=x.copy();rows=[];mask=np.ones(len(x),bool)
        for a,b,src,dst,ar,exc,cap in notes:
            pitch,y,d=render(lab,case,out,a,b,src,dst,ar,exc,cap);prior[a:b]=pitch[a:b];out[a:b]=y[a:b];mask[a:b]=False
            q=slice(a+FADE+INNER_FADE,b-FADE-INNER_FADE);amp0,_=profile(pitch[q],dst);amp1,_=profile(y[q],dst);target,_=profile(truth[q],dst)
            d.update(prior_rmse=w.err(pitch[q],truth[q]),output_rmse=w.err(y[q],truth[q]),prior_target_shape_db=shape_error(amp0,target),output_target_shape_db=shape_error(amp1,target),output=w.fp(y));rows.append(d)
        cases.append(dict(case=case,source=w.fp(x),target=w.fp(truth),output=w.fp(out),prior=w.fp(prior),exterior_exact=bool(np.array_equal(x[mask],out[mask])),grid16=w.grid(out),notes=rows))
    return dict(format='audio-kg-r44-vocal-timbre-use/1',base_head=BASE,scope='GENERATED_FIXTURES_ONLY',execution_authority=False,quality='NOT_ASSESSED',source_sha256=w.sha(Path(__file__).read_bytes()),catalog_sha256=w.sha((w.ROOT/'CAPABILITIES.json').read_bytes()),association_sha256=w.sha((w.ROOT/'ASSOCIATIONS.json').read_bytes()),cases=cases,calls=lab.rows)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['run','verify']);a=p.parse_args();r=run()
    if a.action=='verify':
        if r!=json.loads((HERE/'VOCAL-TIMBRE-RESULTS.json').read_text()):raise ValueError('replay mismatch')
        r=dict(exact_replay=True,cases=len(r['cases']),calls=len(r['calls']))
    print(json.dumps(r,indent=2,allow_nan=False))
