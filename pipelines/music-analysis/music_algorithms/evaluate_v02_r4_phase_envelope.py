"""Bounded paired challenger; source-local only, no new input acquisition."""
import json,pathlib,sys,shutil,time
import numpy as np
from scipy.io import wavfile
from .vocal_phase_epoch_tracking import track_correlated_epochs
from .vocal_reference_envelope import compensate_envelope
from .vocal_note_center_correction import correct_center
from .evaluate_v02_r4_note_center_correction import normalized,RAW
from .evaluate_v02_r4_local_pitch_edit import pitch,sha
from .vocal_swift_f0 import SwiftPitch
from .resampling import resample_pcm
from .vocal_source_filter import describe
from .evaluate_v02_r31_pitch_render import PIN
CENTER="059a1c80a25348fafd5adbdf094ef1cbff4b10f6636ae6e65ba182f9c31ba8cb"
def read(p,h):
    b=p.read_bytes()
    if sha(b)!=h:raise ValueError("receipt pin")
    return json.loads(b)
def pcm(path,h,ph):
    if sha(path.read_bytes())!=h:raise ValueError("WAV pin")
    x=normalized(path)
    if sha(x.tobytes())!=ph:raise ValueError("PCM pin")
    return x
def metrics(y,model,ref,ticks):
    p=dict(pitch(y,model)); common=[t for t in ticks if p.get(t,0)>0]
    if len(common)!=len(ticks):return {"coverage":len(common),"fixed":len(ticks),"median_abs_error_cents":None,"centered_rmse_cents":None}
    e=np.array([1200*np.log2(p[t]/ref[t]) for t in ticks])
    return {"coverage":len(common),"fixed":len(ticks),"median_abs_error_cents":float(np.median(abs(e))),"centered_rmse_cents":float(np.sqrt(np.mean((e-np.median(e))**2)))}
def envelope(y,ref16,ticks):
    yy,_=resample_pcm(y[:,None],48000,16000); yy=yy[:,0]; ds=[]
    for t in ticks:
        k=int(t)
        if k<1024 or k+1024>len(yy):raise ValueError("frame support")
        d=describe(yy[k-1024:k+1024]);r=describe(ref16[k-1024:k+1024])
        if d is None or r is None:return None
        v=np.array(d["log_envelope"])-np.array(r["log_envelope"]);ds.append(np.sqrt(np.mean((v-v.mean())**2)))
    return float(np.median(ds)) if ds else None
def main(root,prior,center,out):
    records={r["ordinal"]:r for r in read(root/"manifest.json",PIN)["rows"]}
    ps={r["ordinal"]:r for r in read(prior/"result.json",RAW)["rows"]}
    cs={r["ordinal"]:r for r in read(center/"result.json",CENTER)["rows"]}
    model=SwiftPitch();rows=[];begin=time.monotonic()
    out.mkdir(mode=0o700,exist_ok=False)
    try:
        for i in (1,11,21):
            r,p,c=records[i],ps[i],cs[i]
            if r["split"]!="dev" or p["source_sha256"]!=r["audio_sha256"] or c["source_sha256"]!=r["audio_sha256"]:raise ValueError("source scope")
            src=root/f"pjs{i:03d}.wav"
            if sha(src.read_bytes())!=r["audio_sha256"]:raise ValueError("source pin")
            row={"ordinal":i,"source_sha256":r["audio_sha256"]}
            if c["state"]!="RENDERED_DEV":
                rows.append(dict(row,state="INHERITED_ABSTENTION"));continue
            q=p["receipt"]; cr=c["recipe"]["render"]
            x=pcm(src,r["audio_sha256"],q["input_sha256"])
            z=pcm(prior/f"{i:03d}-local-plus50.wav",p["wav_sha256"],q["output_sha256"])
            old=pcm(center/f"{i:03d}-center-correct.wav",c["wav_sha256"],cr["output_sha256"])
            a,b=q["start"],q["stop"];ref=dict(pitch(x,model)); pp=dict(pitch(z,model))
            ticks=[t for t,h in ref.items() if a+4800<=t*3<b-4800 and h>0]
            if len(ticks)!=41 or any(pp.get(t,0)<=0 for t in ticks):raise ValueError("fixed denominator")
            baseline=metrics(old,model,ref,ticks);before=metrics(z,model,ref,ticks)
            for actual,recorded in ((baseline,c["after"]),(before,c["before"])):
                if actual["coverage"]!=41 or any(abs(actual[k]-recorded[k])>1e-5 for k in recorded):raise ValueError("baseline metric drift")
            ref16,_=resample_pcm(x[:,None],48000,16000);ref16=ref16[:,0]
            # Cepstral envelope frames fully inside fixed X40 support.
            et=[t for t in ticks if cr["start"]+3072<=t*3<cr["stop"]-3072]
            if len(et)<12:raise ValueError("envelope denominator")
            ep0=envelope(old,ref16,et)
            def save(y,input_,receipt,name,metric):
                u,v=receipt["start"],receipt["stop"]
                if len(y)!=len(input_) or not np.array_equal(y[:u],input_[:u]) or not np.array_equal(y[v:],input_[v:]) or y[u]!=input_[u] or y[v-1]!=input_[v-1]:raise ValueError("support invariant")
                path=out/f"{i:03d}-{name}.wav";wavfile.write(path,48000,y)
                rate,check=wavfile.read(path)
                if rate!=48000 or not np.array_equal(y,check):raise ValueError("readback")
                return dict(state="RENDERED_DEV",receipt=receipt,metric=metric,wav_sha256=sha(path.read_bytes()),wav_bytes=path.stat().st_size,outside_exact=True)
            lo=a+2400;hi=b-2400; pr=np.array([(t*3,h) for t,h in pp.items() if lo-1000<=t*3<=hi+1000])
            marks=track_correlated_epochs(z,pr,lo,hi)
            phase={"state":"ABSTAIN_EPOCH"}
            if marks is not None:
                try:
                    y,rec=correct_center(z,marks,np.array([pp[t] for t in ticks]),c["recipe"]["plan"]["target_hz"],explicit_dev=True)
                except ValueError as e:phase={"state":"ABSTAIN_RENDER","reason":str(e)}
                else:
                    rr=rec["render"]
                    if rr["route"]!="NO_CHANGE":
                        if not a<=rr["start"]<rr["stop"]<=b:raise ValueError("nested support")
                        m=metrics(y,model,ref,ticks); phase=save(y,z,rr,"phase",m)
                        phase["gate_pass"]=m["coverage"]==41 and m["median_abs_error_cents"]<=12 and m["centered_rmse_cents"]<=before["centered_rmse_cents"]+.5
            en={"state":"ABSTAIN_RENDER"}
            try:y,rr=compensate_envelope(old,x,cr["start"],cr["stop"],explicit_dev=True)
            except ValueError as e:en["reason"]=str(e)
            else:
                if rr["route"]!="NO_CHANGE":
                    m=metrics(y,model,ref,ticks); ep=envelope(y,ref16,et); en=save(y,old,rr,"envelope",m)
                    en.update(envelope_before=ep0,envelope_after=ep,envelope_frames=len(et),gate_pass=ep0 is not None and ep0>0 and ep is not None and ep<=.9*ep0 and m["coverage"]==41 and m["median_abs_error_cents"]<=baseline["median_abs_error_cents"]+2 and m["centered_rmse_cents"]<=baseline["centered_rmse_cents"]+.5)
            rows.append(dict(row,state="ATTEMPTED",fixed_frames=41,input_metric=before,x40_metric=baseline,phase=phase,envelope=en))
        result=dict(format="audio-kg-r4-phase-envelope-dev/1",scope="FIXED_KNOWN_LOCAL_INJECTION_DEV_ONLY",rows=rows,wall_seconds=time.monotonic()-begin,gpu=False,provider_calls=0,production_adoption=False,acceptedClaims=0)
        b=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode();(out/"result.json").write_bytes(b);print("RESULT",sha(b),len(b),b.decode(),flush=True)
    except BaseException:shutil.rmtree(out);raise
if __name__=="__main__":main(*(pathlib.Path(x) for x in sys.argv[1:5]))
