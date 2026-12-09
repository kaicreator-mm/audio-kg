"""D02 bounded full-scale run diagnostics; does not diagnose clipping."""
import hashlib
from pathlib import Path
import numpy as np
from v02_r2_knowledge_context import canonical,sha,require

def runs(samples,rate,*,threshold=1.0):
    """Count absolute amplitude >= threshold independently by channel.
    Half-open source frame windows, continuous runs across window boundaries.
    No assumption about codec, analog overload, hard clipping or artistic intent.
    """
    require(samples.ndim==2 and samples.shape[0]>0 and samples.shape[1] in (1,2),"PCM shape")
    require(type(rate) is int and rate>0 and threshold==1.0,"fixed threshold")
    n,ch=samples.shape
    totals=np.zeros(ch,dtype=np.int64); starts=np.zeros(ch,dtype=np.int64);long=np.zeros(ch,dtype=np.int64)
    maximum=np.zeros(ch,dtype=np.int64);carry=np.zeros(ch,dtype=np.int64)
    windows=[]
    for lo in range(0,n,rate):
        hi=min(lo+rate,n);x=samples[lo:hi];require(np.isfinite(x).all(),"finite PCM")
        mask=np.abs(x)>=threshold;counts=mask.sum(axis=0,dtype=np.int64);totals+=counts
        windows.append({"start_frame":lo,"end_frame":hi,"per_channel_samples_at_or_above_full_scale":[int(v) for v in counts]})
        for k in range(ch):
            q=mask[:,k]
            # Adjacent changes delimit contiguous runs in this chunk; carry is
            # added only to a first run touching frame zero, never across channels.
            edges=np.flatnonzero(np.diff(np.r_[False,q,False].astype(np.int8)))
            if carry[k] and not q[0]:
                maximum[k]=max(maximum[k],carry[k]);long[k]+=carry[k]>=3;carry[k]=0
            for a,b in edges.reshape(-1,2):
                length=int(b-a)
                if a==0 and carry[k]:length+=int(carry[k]);carry[k]=0
                else:starts[k]+=1
                if b==len(q):carry[k]=length
                else:maximum[k]=max(maximum[k],length);long[k]+=length>=3
    for k in range(ch):
        maximum[k]=max(maximum[k],carry[k]);long[k]+=carry[k]>=3
    return {"threshold_abs":1.0,"frame_count":n,"sample_rate_hz":rate,"channels":ch,
        "per_channel_samples":[int(v) for v in totals],"samples_at_or_above_full_scale":int(totals.sum()),
        "per_channel_run_count":[int(v) for v in starts],"per_channel_max_consecutive":[int(v) for v in maximum],
        "per_channel_runs_ge3":[int(v) for v in long],"windows":windows,
        "interpretation":"DECODED_PCM_THRESHOLD_RUNS_NOT_PROOF_OF_CLIPPING","acceptedClaims":0}

def measure(path,*,clock,expected_pcm_sha256,source_sha256,baseline):
    p=Path(path)
    with p.open("rb") as f:require(hashlib.file_digest(f,"sha256").hexdigest()==expected_pcm_sha256,"PCM pin")
    n,r,c=clock["frame_count"],clock["sample_rate_hz"],clock["source_channels"]
    require(p.stat().st_size==n*c*4 and baseline["source_sha256"]==source_sha256
        and baseline["pcm_sha256"]==expected_pcm_sha256 and baseline["clock"]==clock,"baseline source clock")
    x=np.memmap(p,dtype="<f4",mode="r",shape=(n,c));z=runs(x,r)
    require(z["samples_at_or_above_full_scale"]==baseline["samples_at_or_above_full_scale"],"global count nonregression")
    require([(a["start_frame"],a["end_frame"]) for a in z["windows"]]==[(a["start_frame"],a["end_frame"]) for a in baseline["one_second_windows"]],"window geometry")
    return {"format":"audio-kg-r2-acoustic-run-diagnostic/1","source_sha256":source_sha256,"pcm_sha256":expected_pcm_sha256,
        "baseline_sha256":sha(canonical(baseline)),"metrics":z,"production_adoption":"NOT_AUTHORIZED","acceptedClaims":0}
