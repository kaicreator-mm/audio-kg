"""Matched R6 pitch observations on actual retained mix and estimated vocal.
Cross-stem correlation is only a diagnostic, never a leakage/accuracy score.
"""
import json,pathlib,sys,unittest
import numpy as np
import v02_durable_job as j
import r6_pitch_pair as r6
from music_algorithms.resampling import resample_pcm
P=pathlib.Path
def pin(p,h):
    j.need(j.digest(p)==h,"receipt drift")
    return json.loads(p.read_bytes())
def diagnostic(x,y):
    j.need(x.shape==y.shape and x.ndim==1 and len(x)==20*r6.RATE and np.isfinite(x).all() and np.isfinite(y).all(),"diagnostic geometry")
    a=x.astype(np.float64);b=y.astype(np.float64)
    rows=[]
    for start in range(0,len(a),r6.RATE):
        v=a[start:start+r6.RATE];u=b[start:start+r6.RATE]
        p=float(np.mean(v*v));q=float(np.mean(u*u))
        v=v-v.mean();u=u-u.mean()
        d=float(np.linalg.norm(v)*np.linalg.norm(u))
        rows.append(dict(second=start//r6.RATE,vocal_rms=p**.5,accompaniment_rms=q**.5,correlation=float(np.clip(np.dot(v,u)/d,-1,1)) if d>1e-15 else None))
    return rows
def low_energy(x,frames):
    windows=np.lib.stride_tricks.sliding_window_view(x,r6.FRAME)[::r6.HOP]
    j.need(len(windows)==len(frames),"frame support")
    low=np.sqrt(np.mean(windows.astype(np.float64)**2,axis=1))<1e-4
    return dict(low_energy_frames=int(low.sum()),pyin_candidates=int(sum(bool(a) and row[1] is not None for a,row in zip(low,frames))),spectral_candidates=int(sum(bool(a) and row[2] is not None for a,row in zip(low,frames))),threshold_linear_rms=1e-4)
def mono(x,rate):
    y,_=resample_pcm(np.ascontiguousarray(x,dtype="<f4"),rate,r6.RATE)
    return np.mean(y,axis=1,dtype=np.float32)
def compare(a,ah,wave,wh,freeze,fh,out):
    ac=pin(a/"result.private.json",ah);fr=pin(freeze,fh);g=pin(wave/"result.private.json",wh)
    j.need(fr["membership_sha256"]==g["membership_sha256"]==ac["membership_sha256"] and fr["a02_sha256"]==ah and g["pitch_freeze_sha256"]==fh and fr["truth"]=="NOT_ASSESSED","fixed control binding")
    f={x["ordinal"]:x for x in fr["members"]};j.need(len(f)==6,"fixed six controls")
    todo=[(z["ordinal"],wave/("job-%02d"%z["ordinal"]),z) for z in g["rows"] if z["ordinal"] in f and z["state"]=="DONE"]
    j.need(bool(todo) and len({x[0] for x in todo})==len(todo),"admitted matched successes")
    rows=[]
    for n,job,z in todo:
        key="d03-full-%02d"%n;j.need(j.status(job,z["plan_sha256"])["states"]=={key:"DONE"},"original DONE")
        p=job/key/"1";t=pin(p/"terminal.json",z["terminal_sha256"]);v=pin(p/"outputs/result.json",z["result_sha256"])
        j.need(t["worker_exit"]==t["validator_exit"]==v["acceptedClaims"]==0 and v["ordinal"]==n,"original receipt")
        ar=next(x for x in ac["rows"] if x["ordinal"]==n);d=a/"job"/("clock-%02d"%n)/"1";at=pin(d/"terminal.json",ar["terminal_sha256"]);cl=pin(d/"outputs/clock.json",ar["clock_sha256"])
        r=cl["receipt"];clock=r["timeline"];R=clock["sample_rate_hz"];N=clock["frame_count"];ch=clock["source_channels"]
        j.need({k:clock[k] for k in ("frame_count","sample_rate_hz","source_channels")}==v["clock"] and clock["kind"]=="DECODED_SOURCE_FRAME" and clock["interval_semantics"]=="HALF_OPEN" and cl["source_sha256"]==v["source_sha256"] and j.digest(d/"outputs/native.f32")==r["decoded_pcm_sha256"],"native identity")
        sec=N//(3*R);start=sec*R;end=start+20*R;j.need(end<=N and f[n]["native_interval"]==[start,end] and f[n]["source_sha256"]==cl["source_sha256"] and f[n]["clock_sha256"]==ar["clock_sha256"],"frozen 20s native")
        x=np.memmap(d/"outputs/native.f32",dtype="<f4",mode="r",shape=(N,ch))
        mix=mono(x[start:end],R);tracks={}
        for k in ("vocals","bass","drums","other"):
            name=k+".model.npy";q=p/"outputs"/name
            j.need(j.digest(q)==t["artifacts"][name]["sha256"] and q.stat().st_size==t["artifacts"][name]["bytes"],"stem exact pin")
            y=np.load(q,mmap_mode="r",allow_pickle=False);j.need(y.shape==(v["stem_model_interval"][1],2),"stem geometry")
            tracks[k]=mono(y[sec*44100:(sec+20)*44100],44100)
        vocal=tracks["vocals"];acc=tracks["bass"]+tracks["drums"]+tracks["other"]
        m=r6.observe(mix);s=r6.observe(vocal)
        diag=diagnostic(vocal,acc)
        row=dict(ordinal=n,native_interval=[start,end],clock=clock,source_terminal_sha256=ar["terminal_sha256"],stem_terminal_sha256=z["terminal_sha256"],stem_result_sha256=z["result_sha256"],analysis_rate=22050,model_excerpt_rate=44100,filter_context="20s excerpt, not whole-stream resample equivalence",mix=m,vocal=s,mix_low_energy=low_energy(mix,m["frames"]),vocal_low_energy=low_energy(vocal,s["frames"]),estimated_stem_diagnostics=diag,truth="NOT_ASSESSED",acceptedClaims=0)
        j.atomic(out/("%02d.json"%n),row)
        rows.append(dict(ordinal=n,receipt_sha256=j.digest(out/("%02d.json"%n)),mix=m["summary"],vocal=s["summary"],mix_low_energy=row["mix_low_energy"],vocal_low_energy=row["vocal_low_energy"],high_abs_correlation_seconds=sum(q["correlation"] is not None and abs(q["correlation"])>=.5 for q in diag),estimated_vocal_low_rms_seconds=sum(q["vocal_rms"]<1e-4 for q in diag),seconds=dict(mix=m["seconds"],vocal=s["seconds"])))
    result=dict(format="audio-kg-d03-retained-r6-control/1",rows=rows,actual=len(rows),pitch_freeze_sha256=fh,wave_sha256=wh,model_calls=0,new_decode_calls=0,provider_calls=0,acceptedClaims=0,truth="NOT_ASSESSED")
    p=out/"result.private.json";j.atomic(p,result)
    return dict(checkpoint_sha256=j.digest(p),**result)
class Tests(unittest.TestCase):
    def test_silent(self):
        x=np.zeros(20*r6.RATE,dtype=np.float32);self.assertTrue(all(y["correlation"] is None for y in diagnostic(x,x)))
    def test_correlation(self):
        x=np.tile(np.arange(r6.RATE,dtype=np.float32),20);self.assertTrue(all(abs(y["correlation"]+1)<1e-12 for y in diagnostic(x,-x)))
    def test_low_energy(self):
        x=np.zeros(20*r6.RATE,dtype=np.float32);n=1+(len(x)-r6.FRAME)//r6.HOP
        self.assertEqual(low_energy(x,[[i,220.,None] for i in range(n)])["pyin_candidates"],n)
if __name__=="__main__":print("D03_R6_RESULT "+json.dumps(compare(P(sys.argv[1]),sys.argv[2],P(sys.argv[3]),sys.argv[4],P(sys.argv[5]),sys.argv[6],P(sys.argv[7])),sort_keys=True),flush=True)
