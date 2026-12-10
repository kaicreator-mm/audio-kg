"""Bounded local role-to-vocal-evidence consumer. Caller must pin receipt and source.
No independent source identity, transport or production adoption.
"""
import numpy as np
from music_algorithms.resampling import resample_pcm
from music_algorithms.vocal_professional_evidence import build
from v02_r3_vocal_sidecar import canonical,sha,need,pin,compile_clip
from v02_r3_vocal_overlay import compile_overlay,condition
from v02_r31_local_handoff import compose,readback

def prepare_role(row,role,raw,witness,receipt_sha256):
    c=row["clip"];cid=c["id"];src=c["source_sha256"];a,b=c["native_frames"];r=witness["native_rate"]
    need(role in ("vocals","residual") and pin(receipt_sha256) and pin(src) and witness["source_sha256"]==src,"source/role")
    need(all(type(v)==int for v in (a,b,r,witness["source_frames"])) and 0<=a<b<=witness["source_frames"] and r>0,"source clock")
    need(pin(witness["clock_receipt_sha256"]) and pin(witness["request_sha256"]),"clock witness")
    n,rem=divmod((b-a)*44100,r)
    need(rem==0 and 0<n<=44100*30 and len(raw)==n*8,"role geometry")
    h=row["separation"][role+"_sha256"]
    need(pin(h) and sha(raw)==h,"role digest")
    x=np.frombuffer(raw,dtype="<f4").reshape(n,2)
    need(np.isfinite(x).all(),"finite role")
    # Same 44.1k stereo mean -> 16k mono recipe as earlier R3 evaluator.
    y,method=resample_pcm(x.mean(axis=1,keepdims=True),44100,16000)
    y=y[:,0];scale=max(1.,float(np.max(abs(y))));y=(y/scale).astype("<f4")
    need(len(y)*r==(b-a)*16000,"sample mapping")
    binding={"clip_id":cid,"role":"estimated_"+role,"source_sha256":src,"role_sha256":h,"pcm_sha256":sha(y.tobytes()),"role_rate":44100,"role_channels":2,"scale_divisor":scale,"source_record_sha256":receipt_sha256,"declared_native_frames":[a,b]}
    return y,binding,method

def extract_pair(row,raw_roles,witness,receipt_sha256,model):
    need(set(raw_roles)=={"vocals","residual"},"paired roles")
    out=[];methods=[]
    for role in ("vocals","residual"):
        y,b,m=prepare_role(row,role,raw_roles[role],witness,receipt_sha256)
        out.append(build(y,b,model));methods.append(m)
    need(methods[0]==methods[1],"role recipe")
    return out,methods[0]

def make_handoff(parent,base,groups,*,witness,history,historical_raw,parent_sha256,batch_sha256):
    sides=[compile_clip(v,batch_sha256=batch_sha256,clock_witness=witness) for v in groups]
    o=compile_overlay(parent,base,sides,expected_parent_sha256=parent_sha256,expected_sidecar_batch_sha256=batch_sha256)
    need(o["anchor"]["source_sha256"]==history["overlay"]["anchor"]["source_sha256"] and o["anchor"]["parent_request_sha256"]==history["overlay"]["anchor"]["parent_request_sha256"],"history identity")
    h=history["historical_return_sha256"]
    hist={"overlay":o,"historical_return_sha256":h,"historical_intervals":history["historical_intervals"],"rows":[{"clip_id":s["anchor"]["clip_id"],"conditioning":condition(s,history["historical_intervals"],kind="PROVIDER_LYRIC_INTERVAL_CANDIDATE",provenance_sha256=h)} for s in sides]}
    m,ext=compose(parent,base,sides,hist,historical_raw,parent_sha256=parent_sha256,batch_sha256=batch_sha256)
    b=canonical(m);q=readback(b,parent,base,ext,expected_manifest_sha256=sha(b))
    return m,ext,sides,q
