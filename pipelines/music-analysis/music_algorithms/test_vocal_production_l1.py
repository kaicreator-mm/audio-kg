"""C01 predeclared source-free actual controls; independent analytic scoring."""
import copy,json,os,time,resource,unittest
from pathlib import Path
import numpy as np
from scipy import signal as s
from . import vocal_production_l1 as m
from . import vocal_production_dsp as old
A=m.ALIASES;CLAIM="C01:claim:7598600946"
def db(v):return float(20*np.log10(max(float(v),1e-15)))
def rms(v):return float(np.sqrt(np.mean(v.astype(float)**2)))
def amp(x,f):
    t=np.arange(len(x));return float(abs(np.dot(x.astype(float),np.exp(-2j*np.pi*f*t/48000)))*2/len(x))
def peak8(x):return db(np.max(abs(s.resample_poly(x.astype(float),8,1,window=("kaiser",12.0)))))
def f32(x):return x.astype("<f4")
def t(n=96000):return np.arange(n)/48000
def rows(cap):
    for i in range(6):
        explicit=i!=0;role=["CLEAN_NO_REQUEST","CLEAN_EXPLICIT","POSITIVE_A","POSITIVE_B","ADVERSE_A","ADVERSE_B"][i]
        if cap==A[0]:
            bs=[[[1000,1,0]],[[1000,1,0]],[[1000,1,3]],[[2000,1,-6]],[[500,.5,3],[4000,2,-4]],[[250,4,-6],[8000,.5,6]]][i]
            x=f32(sum(.025*np.sin(2*np.pi*f*t()) for f in [250,500,1000,2000,4000,8000]));p={"bands":bs};truth={}
        elif cap in A[1:3]:
            lo,hi=[(.02,.02),(.03,.03),(.02,.35),(.03,.5),(.01,.7),(.04,.25)][i]
            tt=t(144000);env=np.where((tt>=.8)&(tt<1.8),hi,lo)
            f=7000 if cap==A[1] else (4000 if i==5 else 1000)
            x=f32(env*np.sin(2*np.pi*f*tt)+(.06*np.sin(2*np.pi*500*tt) if cap==A[1] else (.04*np.sin(2*np.pi*500*tt) if i==5 else 0)))
            p=dict(threshold_db=-18,attack_ms=100,release_ms=200)
            if cap==A[1]:p.update(gain_db=-6)
            else:p.update(ratio=3,knee_db=6 if i==4 else 0,multiband=i==5)
            truth=dict(f=f,lo=lo,hi=hi)
        elif cap==A[4]:
            tt=t();f=[1000,12000,1000,12000,18000,1000][i];ph=[0,np.pi/4,0,np.pi/4,np.pi/8,0][i];av=[.2,.2,.95,.95,.95,.95][i]
            x=f32(av*np.sin(2*np.pi*f*tt+ph)*(np.exp(-.5*((tt-.8)/.006)**2) if i==5 else 1))
            p=dict(ceiling_dbtp=-3);truth={}
        else:
            rng=np.random.default_rng(42500+i);tt=t(9600);out=[];labels=[]
            edge=np.ones(9600);edge[:240]=np.linspace(0,1,240);edge[-240:]=edge[:240][::-1]
            for k in range(10):
                pos=i>=2 and k%2==0;labels.append(pos);phase=.2*i+.15*k
                if cap==A[3]:
                    z=(.12+.02*i)*np.sin(2*np.pi*7000*tt+phase)+.025*np.sin(2*np.pi*500*tt) if pos else .10*np.sin(2*np.pi*500*tt)+.025*np.sin(2*np.pi*(7000 if k%3==0 else 3000)*tt+phase)
                elif cap==A[5]:
                    z=(.38+.035*i)*np.exp(-.5*((tt-.045)/.012)**2)*np.sin(2*np.pi*60*tt+phase)+.025*np.sin(2*np.pi*500*tt) if pos else .09*np.sin(2*np.pi*(60 if k%3==0 else 500)*tt+phase)+.02*np.sin(2*np.pi*500*tt)
                else:
                    if pos:
                        v=s.fftconvolve(rng.normal(size=9600),s.firwin(257,[2000,9000],pass_zero=False,fs=48000),mode="same");z=v/rms(v)*(.055+.007*i)
                    else:z=.10*np.sin(2*np.pi*(7000 if k%3==0 else 500)*tt+phase)+.025*np.sin(2*np.pi*2000*tt)
                out.append(z*edge)
            x=f32(np.concatenate(out));p=dict(gain_db=-6,event_frames=9600);truth=dict(labels=labels)
        yield i+1,role,x,p,explicit,truth
def baseline(cap,x,p):
    if cap==A[0]:return old.highpass(x)[0]
    if cap in [A[1],A[3]]:return old.deesser(x)[0]
    if cap==A[2]:return old.compressor(x)[0]
    if cap==A[4]:return old.limiter(x)[0]
    if cap==A[5]:return old.highpass(x)[0]
    return f32(x*10**(p["gain_db"]/20))
def score(cap,x,y,p,truth,explicit,receipt):
    same=bool(np.array_equal(x,y));z=dict(identity=same,frames_exact=len(x)==len(y),finite=bool(np.isfinite(y).all()),peak=float(np.max(abs(y))),input_rms=rms(x),output_rms=rms(y),rms_change_db=db(rms(y)/max(rms(x),1e-15)))
    if cap==A[0]:
        errors=[];response=[]
        for f in [250,500,1000,2000,4000,8000]:
            target=0.
            if explicit:
                for fc,q,g in p["bands"]:
                    r=np.tan(np.pi*f/48000)/np.tan(np.pi*fc/48000);a=10**(g/40)
                    target+=10*np.log10(((1-r*r)**2+(a*r/q)**2)/((1-r*r)**2+(r/(a*q))**2))
            actual=db(amp(y[48000:],f)/amp(x[48000:],f));errors.append(abs(actual-target));response.append([f,float(target),actual])
        z.update(max_error_db=float(max(errors)),response=response)
        ok=z["max_error_db"]<=1
    elif cap in A[1:3]:
        f=truth["f"];hi=truth["hi"];lo=truth["lo"];lev=db(hi/np.sqrt(2));over=lev-p["threshold_db"]
        if cap==A[1]:target=p["gain_db"] if over>0 else 0.
        else:
            knee=p["knee_db"];v=max(over,0.)
            if knee and -knee/2<over<knee/2:v=(over+knee/2)**2/(2*knee)
            target=-(1-1/p["ratio"])*v
        if not explicit:target=0.
        gains=[db(amp(y[k:k+480],f)/amp(x[k:k+480],f)) for k in range(0,len(x),480)]
        settled=float(np.median(gains[150:175]));inactive=abs(db(amp(y[72000:84000],500)/max(amp(x[72000:84000],500),1e-15))) if cap==A[1] or p.get("multiband") else None
        times=[]
        if target<-.1:
            for st,end,tau,attack in [(80,180,p["attack_ms"],True),(180,300,p["release_ms"],False)]:
                crossing=next((k for k in range(st,end) if (gains[k]<=target*(1-np.exp(-1)) if attack else gains[k]>=target*np.exp(-1))),None)
                times.append(None if crossing is None else (crossing-st+.5)*10)
        err=[abs(v-w)/w*100 if v is not None else 1e6 for v,w in zip(times,[p["attack_ms"],p["release_ms"]])]
        z.update(target_gain_db=float(target),settled_gain_db=settled,settled_error_db=abs(settled-target),time_ms=times,time_error_percent=err,inactive_change_db=inactive,first_step_gain_db=gains[80])
        ok=z["settled_error_db"]<=1 and all(v<=20 for v in err) and (inactive is None or inactive<=.5) and abs(gains[80])<=1
    elif cap==A[4]:
        before=peak8(x);after=peak8(y);z.update(input_dbtp=before,output_dbtp=after,actual_changed_samples=int(np.count_nonzero(x!=y)))
        ok=(same if not explicit or before<=p["ceiling_dbtp"] else (after<=p["ceiling_dbtp"]+.1 and not same))
    else:
        labels=truth["labels"];selected=[] if receipt is None else receipt.get("detail",{}).get("selected_events",[])
        # Actual signal change is necessary for an edited event, never just label report.
        changed=[];losses=[];gain_errors=[]
        for k,label in enumerate(labels):
            a=x[k*9600:(k+1)*9600];b=y[k*9600:(k+1)*9600];delta=not np.array_equal(a,b)
            if delta:changed.append(k)
            if not label:losses.append(abs(db(rms(b)/max(rms(a),1e-15))))
            elif cap==A[6]:gain_errors.append(abs(db(rms(b[480:-480])/max(rms(a[480:-480]),1e-15))-p["gain_db"]))
        tp=sum(labels[k] for k in changed);fp=len(changed)-tp;fn=sum(labels)-tp;tn=len(labels)-sum(labels)-fp
        z.update(tp=tp,fp=fp,fn=fn,tn=tn,changed_events=changed,reported_selected=selected,negative_max_loss_db=max(losses,default=0),gain_error_db=max(gain_errors,default=0))
        ok=(changed==selected and fp==0 and fn==0 and z["negative_max_loss_db"]<=1 and z["gain_error_db"]<=1)
    z["engineering_pass"]=bool(ok and z["finite"] and z["frames_exact"] and z["peak"]<=1)
    return z
def timed(x,cap,p,explicit):
    q=m.binding(x,cap,p,CLAIM);start=time.monotonic();cpu=time.process_time()
    y,r=m.render(x,cap if explicit else None,p if explicit else None,authority_ref=CLAIM,authorize=lambda a:a==q)
    dt=time.monotonic()-start;ct=time.process_time()-cpu;rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    assert dt<=120 and rss<=1073741824
    return y,dict(render=r,wall_seconds=dt,cpu_seconds=ct,peak_rss_bytes=rss,input_duration_seconds=len(x)/48000,real_time_factor=dt/(len(x)/48000),cleanup="IN_MEMORY_NO_ARTIFACT_WRITES")
def panel():
    data=[];failed=[];gaps=0
    for cap in A:
        entries=[]
        for fid,role,x,p,explicit,truth in rows(cap):
            inp=m.sha(x)
            st=time.monotonic();c=time.process_time()
            b=baseline(cap,x,p);bt=time.monotonic()-st;bc=time.process_time()-c
            bs=score(cap,x,b,p,truth,explicit,None);bp=score(cap,x,x,p,truth,explicit,None)
            if cap==A[4] and explicit and bs["input_dbtp"]>-2.9 and bs["output_dbtp"]>-2.9:gaps+=1
            y,rr=timed(x,cap,p,explicit);cs=score(cap,x,y,p,truth,explicit,rr["render"])
            assert m.sha(x)==inp and rr["render"]["input_sha256"]==inp and rr["render"]["output_sha256"]==m.sha(y)
            if fid<=2 and not cs["identity"]:cs["engineering_pass"]=False
            if fid>2 and cs["identity"]:cs["engineering_pass"]=False
            if not cs["engineering_pass"]:failed.append([cap,fid,cs])
            entries.append(dict(id=fid,role=role,input_sha256=inp,recipe=p,explicit=explicit,truth=truth,bypass=bp,
                                baseline=dict(output_sha256=m.sha(b),score=bs,wall_seconds=bt,cpu_seconds=bc),
                                candidate=dict(receipt=rr,score=cs)))
        agg={}
        if cap in (A[3],A[5],A[6]):
            for key in ("tp","fp","tn","fn"):agg[key]=sum(q["candidate"]["score"][key] for q in entries)
            agg["precision"]=agg["tp"]/max(agg["tp"]+agg["fp"],1);agg["recall"]=agg["tp"]/max(agg["tp"]+agg["fn"],1)
            assert agg["tp"]+agg["fn"]==20 and agg["tn"]+agg["fp"]==40
        data.append(dict(capability=cap,rows=entries,aggregate=agg))
    print("C01_PANEL",json.dumps(dict(failures=failed,old_sample_clamp_overshoot_cases=gaps,units=[[q["capability"],sum(r["candidate"]["score"]["engineering_pass"] for r in q["rows"]),q["aggregate"]] for q in data])),flush=True)
    return dict(format="audio-kg-r42-c01-l1/1",scope=m.SCOPE,task_pack="#425@7598588749",claim="#425@7598600946",required_units=A,
                fixture_rows=42,units=data,failed=failed,old_sample_clamp_overshoot_cases=gaps,baseline_pin="f58e88485acfb30880c2b5a2d4279ff881e91559",
                actual_repair="sample clamp blind spot -> oversampled measured lookahead + bounded output correction",
                comparator_scope="legacy fixed routes or whole-clip gain, not identical target/feature law; bypass same input",
                numpy=np.__version__,scipy=__import__("scipy").__version__,professional_quality="NOT_ASSESSED",listening="NOT_ASSESSED",L2="NOT_CLAIMED",L3="NOT_CLAIMED",
                F11="DEFERRED",production_adoption=False,execution_authority=False,source_free=True,cleanup="temporary CPU sandbox removed by enclosing job")
class Tests(unittest.TestCase):
    def test_panel(self):
        q=panel()
        if os.environ.get("C01_EVIDENCE"):Path(os.environ["C01_EVIDENCE"]).write_text(json.dumps(q,sort_keys=True,indent=2,allow_nan=False)+"\n")
        self.assertGreater(q["old_sample_clamp_overshoot_cases"],0)
        self.assertEqual(q["failed"],[])
    def test_authority_and_bad(self):
        _,_,x,p,_,_=list(rows(A[0]))[2];q=m.binding(x,A[0],p,CLAIM)
        for f in [None,lambda _:False,lambda _:1,lambda _:(_ for _ in ()).throw(RuntimeError()),lambda a:a=={**q,"pcm_sha256":"0"*64},lambda a:a=={**q,"resources":{**q["resources"],"gpu_bytes":1}}]:
            with self.assertRaises(ValueError):m.render(x,A[0],p,authority_ref=CLAIM,authorize=f)
        for bad in [x.astype(float),x.reshape(2,-1),np.full(len(x),np.nan,dtype="<f4"),np.full(len(x),1.1,dtype="<f4")]:
            with self.assertRaises(ValueError):m.render(bad)
        for bad in [{"bands":[[1000,0,3]]},{"bands":[[1000,1,7]]},{"bands":[[1000,True,3]]},{"bands":[]},{"bands":[[1000,1,3]],"extra":0}]:
            with self.assertRaises(ValueError):m.render(x,A[0],bad,authority_ref=CLAIM,authorize=lambda _:True)
        y,r=m.render(x);self.assertTrue(np.array_equal(x,y));self.assertIsNot(x,y);self.assertEqual(r["run_status"],"NOT_RUN")
if __name__=="__main__":unittest.main(verbosity=2)
