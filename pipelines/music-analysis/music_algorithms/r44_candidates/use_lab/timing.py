"""Explicit nonuniform timing composition, generated-fixture research only.
Reuse existing WSOLA gap and phase-vocoder implementations. No automatic event
inference, real-source dispatch, or quality qualification.
"""
import argparse,json,sys,platform
from pathlib import Path
import numpy as np
import scipy
from scipy import signal
import workflows as w
HERE=Path(__file__).resolve().parent
BASE='73d01a3095401e2d680b15734780546aea8ccaf6'
for d in ('p03_anchored_wsola','p03_anchored_pv'):
    sys.path.insert(0,str(w.ROOT/d))
import anchored_wsola as ws
import anchored_pv as pv
H=480
FADES=(120,240,480)
PV='p03.phase_vocoder'; WS='p03.anchored_wsola'; APV='p03.anchored_phase_vocoder'

def check(x):
    if type(x) is not np.ndarray or x.dtype!=np.float32 or x.ndim!=1 or not 12000<=len(x)<=480000 or not np.isfinite(x).all() or w.peak(x)>1:raise ValueError('bounded mono PCM')

def geometry(x,src,dst,nout,h=H):
    check(x)
    if type(nout) is not int or not 12000<=nout<=480000 or type(h) is not int or not 240<=h<=960 or not isinstance(src,(list,tuple)) or not isinstance(dst,(list,tuple)) or not 1<=len(src)==len(dst)<=4:raise ValueError('geometry')
    for centers,n in ((src,len(x)),(dst,nout)):
        if any(type(a) is not int or not h<=a<n-h for a in centers) or list(centers)!=sorted(set(centers)) or any(b-a<2*h+1 for a,b in zip(centers,centers[1:])):raise ValueError('anchor geometry')
    gaps=[];a=c=0
    for s,t in zip((*src,len(x)+h),(*dst,nout+h)):
        gaps.append((a,s-h,c,t-h));a=s+h+1;c=t+h+1
    return gaps

class Lab:
    def __init__(self):
        self.related=w.load_related();self.calls=[]
        self.func={WS:ws.render,APV:pv.render,PV:pv._pv.phase_vocoder}
        for k,f in self.func.items():
            p=Path(sys.modules[f.__module__].__file__).resolve();row=self.related[k]['source']
            if p!=(w.ROOT/row['path']).resolve() or w.sha(p.read_bytes())!=row['sha256']:raise ValueError('source drift')
    def call(self,case,k,x,nout=None,anchors=None):
        check(x);before=w.fp(x);src=self.related[k]['source'];helper=k==WS and anchors is None
        if helper:
            # Exact helper in the registered anchored WSOLA source, not a new registry candidate.
            y=ws.gap(x,nout);state='ABSTAIN' if y is None else 'RENDERED';reason='GAP_SUPPORT' if y is None else 'OK';mapped=None
            if y is None:y=x.copy()
        elif anchors is not None:
            r=self.func[k](x,nout/len(x),anchors);y=r.audio;state=r.status;reason=r.reason;mapped=list(r.anchors)
        else:
            r=self.func[k](x,nout/len(x));y=r.audio;state=r.status;reason=r.reason;mapped=None
        if w.fp(x)!=before or type(y) is not np.ndarray or y.dtype!=np.float32 or not np.isfinite(y).all() or w.peak(y)>1:raise ValueError('invalid stage')
        if state not in ('RENDERED','IDENTITY','ABSTAIN'):raise ValueError('state')
        if state=='ABSTAIN' and not np.array_equal(x,y):raise ValueError('non-atomic refusal')
        if state!='ABSTAIN' and len(y)!=nout:raise ValueError('geometry drift')
        self.calls.append(dict(case=case,stage=len(self.calls),candidate=k,entrypoint='anchored_wsola.gap' if helper else self.func[k].__module__+'.'+self.func[k].__name__,helper=helper,source=src,catalog_entry_sha256=self.related[k]['catalog_entry_sha256'],input=before,target_frames=nout,anchors=anchors,output=w.fp(y),status=state,reason=reason,mapped=mapped,execution_authority=False))
        return y,state!='ABSTAIN',mapped

def profile(x):
    # Fixed center window, same FFT clock, not a waveform/phase similarity measure.
    n=8192;a=(len(x)-n)//2;z=x[a:a+n].astype(float);win=signal.windows.hann(n,sym=False)
    v=abs(np.fft.rfft(z*win));return v,w.rms(z)

def measure(source,y,left,right,fade,profiles=None):
    z=y.copy();ramp=np.sin(np.linspace(0,np.pi/2,fade))**2
    if left:z[:fade]=(source[:fade]*(1-ramp)+z[:fade]*ramp).astype('f4')
    if right:z[-fade:]=(z[-fade:]*ramp[::-1]+source[-fade:]*(1-ramp[::-1])).astype('f4')
    # Derivative change in observed seam neighborhoods; interior timing may differ.
    edits=[]
    if left:edits.append(np.diff(z[:fade].astype(float)-source[:fade]))
    if right:edits.append(np.diff(z[-fade:].astype(float)-source[-fade:]))
    seam=max((w.peak(e) for e in edits),default=0.)
    a,ar,b,br=(*profile(source),*profile(z)) if profiles is None else profiles
    shape=float(np.linalg.norm(a-b)/max(np.linalg.norm(a),1e-12));level=abs(float(20*np.log10(max(br,1e-12)/max(ar,1e-12))))
    return z,dict(shape=shape,level_db=level,seam_edit_step=seam,fade=fade,center_source_rms=ar,center_output_rms=br)

def prepare(lab,case,x,src,dst,nout,shared=True):
    gaps=geometry(x,src,dst,nout);prepared=[]
    # Preflight every gap before rendering. Explicit stationary support only, no guessed anchors.
    if any(b-a<12000 or d-c<12000 or not .8<=(d-c)/(b-a)<=1.25 for a,b,c,d in gaps):return 'GAP_SUPPORT'
    # Explicit source-only abrupt step guard for this bounded research recipe.
    # Not a general onset detector; natural high-frequency content may trigger it.
    if any(b-a!=d-c and w.peak(np.diff(x[a:b].astype(float)))>.35 for a,b,c,d in gaps):return 'UNMARKED_ABRUPT_EVENT'
    for i,(a,b,c,d) in enumerate(gaps):
        v=x[a:b];row=dict(source=[a,b],target=[c,d],options=[]);source_profile=profile(v) if shared else None
        if b-a==d-c:
            row['options'].append(('identity',v.copy(),dict(shape=0.,level_db=0.,seam_edit_step=0.,fade=0,center_source_rms=profile(v)[1],center_output_rms=profile(v)[1])))
        else:
            for k in (WS,PV):
                y,ok,_=lab.call(case,k,v,d-c)
                if not ok:continue
                # Center 8192 window is disjoint from both <=480-frame fades
                # at minimum 12000-frame gap length. Reuse its exact profile.
                profiles=(*source_profile,*profile(y)) if shared else None
                for f in FADES:
                    z,m=measure(v,y,i>0,i<len(gaps)-1,f,profiles);row['options'].append((k,z,m))
        prepared.append(row)
    return prepared

def compose(x,src,dst,nout,prepared,route=None,shape_cap=.25,seam_cap=.04,level_cap=2.):
    for v in (shape_cap,seam_cap,level_cap):
        if isinstance(v,bool) or not np.isfinite(v) or v<0:raise ValueError('constraint')
    if isinstance(prepared,str):return x.copy(),dict(status='ABSTAIN',reason=prepared,gaps=[])
    out=np.empty(nout,'f4');rows=[]
    for row in prepared:
        a,b=row['source'];c,d=row['target'];options=[]
        for k,z,m in row['options']:
            feasible=m['shape']<=shape_cap and m['level_db']<=level_cap and m['seam_edit_step']<=seam_cap
            options.append(dict(route=k,**m,feasible=feasible,output=w.fp(z)))
        # Matched fixed route uses exactly the historical 240-frame fade; constrained adaptive may choose other fade.
        valid=[(i,k,z,m) for i,(k,z,m) in enumerate(row['options']) if (route is None or (k==route and m['fade']==240) or k=='identity') and options[i]['feasible']]
        if not valid:return x.copy(),dict(status='ABSTAIN',reason='NO_FEASIBLE_GAP',gaps=rows+[dict(source=[a,b],target=[c,d],options=options,selected=None)])
        i,k,z,m=min(valid,key=lambda q:(q[3]['shape']+.5*q[3]['seam_edit_step']+.01*q[3]['level_db'],q[3]['fade'],q[1]));out[c:d]=z
        rows.append(dict(source=[a,b],target=[c,d],options=options,selected=i))
    for a,b in zip(src,dst):out[b-H:b+H+1]=x[a-H:a+H+1]
    exact=all(np.array_equal(out[b-H:b+H+1],x[a-H:a+H+1]) for a,b in zip(src,dst))
    seam_exact=all(out[b-H-1]==x[a-H-1] and out[b+H+1]==x[a+H+1] for a,b in zip(src,dst))
    peak=w.grid(out)
    if not exact or not seam_exact or peak>.95:return x.copy(),dict(status='ABSTAIN',reason='FINAL_GUARD',gaps=rows)
    return out,dict(status='IDENTITY' if np.array_equal(out,x) else 'RENDERED',reason='NEUTRAL' if np.array_equal(out,x) else 'OK',gaps=rows,core_exact=exact,seam_neighbor_exact=seam_exact,grid16=peak,output=w.fp(out))

def fixture(i):
    n=144000;src=[36000,72000,108000];dst=[38400,68400,111600];nout=n
    # Four stationary harmonic gaps; exact percussive cores supplied as anchors.
    x=np.zeros(n,'f4');edges=[0]+src+[n];rng=np.random.default_rng(620+i)
    for j,(a,b) in enumerate(zip(edges,edges[1:])):
        t=np.arange(b-a)/w.RATE;f=[196.,220.,261.63][i%3]*(1+.125*j)
        z=.17*np.sin(2*np.pi*f*t+.3*j)+.055*np.cos(4*np.pi*f*t)+.021*np.sin(6*np.pi*f*t+.6)
        if i==3:z*=0 # stationary silence between transient cores
        x[a:b]=z.astype('f4')
    for a in src:
        x[a-H:a+H+1]+=(rng.normal(0,.055,2*H+1)*np.hanning(2*H+1)).astype('f4');x[a]=.75
    if i==4:dst=[17000,68400,111600] # unsupported local ratio
    if i==5:dst=src.copy() # zero edit, neutral gap skip
    if i==6: # unmarked extra impulse, deliberate out-of-contract event
        x[18000]=.8
    return x,src,dst,nout

def run():
    lab=Lab();cases=[]
    for i in range(7):
        x,s,d,n=fixture(i);case=f'timing-{i}';rows=dict(case=case,input=w.fp(x),source=s,target=d,frames=n)
        # Baseline old uniform renderer cannot express nonuniform destination map.
        if i<4:
            y,ok,m=lab.call(case,WS,x,n,s);rows['uniform']={'output':w.fp(y),'status':ok,'mapped':m,'max_target_error_frames':max(abs(a-b) for a,b in zip(m,d))}
        p=prepare(lab,case,x,s,d,n)
        for label,route,sc,ec,lc in [('fixed-wsola',WS,.25,.04,2.),('fixed-pv',PV,.25,.04,2.),('adaptive',None,.25,.04,2.),('strict',None,0.,0.,0.)]:
            y,info=compose(x,s,d,n,p,route,sc,ec,lc);info.update(output=w.fp(y),input_exact=bool(np.array_equal(x,y)));rows[label]=info
            if i==6 and label=='adaptive' and info['status']=='RENDERED':
                # Independent marker is evaluator-only, not used by selection.
                nominal=round(18000*(d[0]-H)/(s[0]-H));v=y[max(0,nominal-960):nominal+961];info['unmarked_event']={'source_peak':float(x[18000]),'expected_linear_map':nominal,'local_abs_peak':w.peak(v),'offset_from_linear_map':int(np.argmax(abs(v))-960)}
        cases.append(rows)
    return dict(format='audio-kg-r44-timing-composition/1',base_head=BASE,scope='GENERATED_FIXTURES_ONLY',quality='NOT_ASSESSED',execution_authority=False,source_sha256=w.sha(Path(__file__).read_bytes()),catalog_sha256=w.sha((w.ROOT/'CAPABILITIES.json').read_bytes()),association_sha256=w.sha((w.ROOT/'ASSOCIATIONS.json').read_bytes()),runtime=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__),cases=cases,calls=lab.calls)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['run','verify']);a=p.parse_args();r=run()
    if a.action=='verify':
        assert r==json.loads((HERE/'TIMING-RESULTS.json').read_text());print(json.dumps(dict(exact_replay=True,cases=len(r['cases']),calls=len(r['calls']))))
    else:print(json.dumps(r,indent=2,allow_nan=False))
