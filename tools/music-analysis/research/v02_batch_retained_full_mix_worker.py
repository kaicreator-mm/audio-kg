"""E08 whole-song retained mix observation using existing algorithms/ledger.
An adaptation trial, not a qualified production P09 arm or SAP publication.
"""
import os,sys,pathlib,json,sqlite3,base64,io
import numpy as np
import sap
import sap_v2_contract as c
import pipeline_v2_prepare as prep
import pipeline_v2_ledger as ledger
import pipeline_v2_pcm as pcm
import pipeline_v2_mix_features as mix
import pipeline_v2_normalization_quality as quality
from music_algorithms.acoustic_frames import measure
import unified
from v02_retained_stage_scope import validate as scope
P=pathlib.Path
STAGE="v02-r1:retained-full-mix-candidate"
def pinned(p,h):
    b=p.read_bytes();c.need(sap.digest(b)==h,"retained input pin");return json.loads(b)
def main(action,request,pin,folder):
    z=pinned(request,pin)
    c.need(z["format"]=="audio-kg-retained-full-mix-request/2","request format")
    scope(z,"mix")
    n=z["ordinal"];MEM=z["membership_sha256"]
    a02=P(z["a02_root"]);p02=P(z["p02_root"])
    a=pinned(a02/"result.private.json",z["a02_sha256"]);p=pinned(p02/"result.private.json",z["p02_sha256"])
    c.need(a["membership_sha256"]==p["membership_sha256"]==MEM and a["final_access"]==p["final_access"]==0,"fixed members")
    ar=a["rows"][n-1];pr=next(x for x in p["rows"] if x["ordinal"]==n)
    c.need(ar["ordinal"]==n and ar["status"]=="DONE" and pr["quality_status"]=="MEASURED","prior stage")
    d=a02/"job"/("clock-%02d"%n)/"1";q=p02/"job"/("prepare-%02d"%n)/"1"
    at=pinned(d/"terminal.json",ar["terminal_sha256"]);pt=pinned(q/"terminal.json",pr["terminal_sha256"])
    c.need(at["state"]==pt["state"]=="DONE" and at["validator_exit"]==pt["validator_exit"]==0,"terminal evidence")
    clockrow=pinned(d/"outputs/clock.json",ar["clock_sha256"]);prior=pinned(q/"outputs/result.json",pr["result_sha256"])
    old=pinned(a02/"requests"/("%02d.json"%n),clockrow["request_sha256"])
    srcroot=P("/mnt/e/Music/MM");src=srcroot/old["row"]["path"];c.need(src.resolve().is_relative_to(srcroot.resolve()) and not src.is_symlink(),"source scope")
    native=clockrow["receipt"];h=native["decoded_pcm_sha256"];f=d/"outputs/native.f32"
    c.need(sap.file_sha(f)==h==at["artifacts"]["native.f32"]["sha256"],"native PCM")
    clock={k:native["timeline"][k] for k in ("sample_rate_hz","frame_count","source_channels")}
    x=np.memmap(f,dtype="<f4",mode="r",shape=(clock["frame_count"],clock["source_channels"]))
    rawintent=(q/"outputs/intent.json").read_bytes();ih=prior["intent_sha256"];c.need(sap.digest(rawintent)==ih,"P02 intent pin")
    ip=json.loads(rawintent);source=ip["source"];c.need(sap.file_sha(src)==source["content_sha256"]==clockrow["source_sha256"],"source identity")
    def pv(v):
        b=c.canonical(v["prepared"])
        return prep.verify_pcm(b,x,sap.digest(b),source)["native"]==native and v["decode_calls"]==0 and v["a02_clock_sha256"]==ar["clock_sha256"] and v["a02_terminal_sha256"]==ar["terminal_sha256"]
    pdb=sqlite3.connect((q/"outputs/unified.sqlite").as_uri()+"?mode=ro&immutable=1",uri=True)
    try:term,payload=ledger.read_receipt(pdb,rawintent,"prepare",{},ih,validate=pv)
    finally:pdb.close()
    c.need(term==prior["stage_receipt"] and term["receipt_sha256"]==pr["stage_receipt_sha256"] and sap.digest(c.canonical(payload))==prior["payload_sha256"],"P02 ledger")
    prepared=c.canonical(payload["prepared"]);ph=sap.digest(prepared)
    b=P(z["binding_path"]).read_bytes();bh=z["binding_sha256"];c.need(sap.digest(b)==bh,"module binding")
    resroot=folder/"pcm"
    end=clock["frame_count"];c.bounds(0,end,clock)
    c.need(end<=360*clock["sample_rate_hz"],"whole song duration")
    inputs=dict(format="audio-kg-retained-full-mix-input/2",source_sha256=source["content_sha256"],p02_receipt_sha256=term["receipt_sha256"],p02_payload_sha256=prior["payload_sha256"],a02_terminal_sha256=ar["terminal_sha256"],pcm_sha256=h,binding_sha256=bh,recipe_sha256=z["recipe_sha256"],admission_sha256=z["admission_sha256"],interval=[0,end])
    dbpath=folder/"unified.sqlite";auth=lambda s:s==source
    def validate(v):
        rr=c.canonical(v["resampled"]);rh=sap.digest(rr);o=v["observation"]
        c.need(v["resampled"]["target_rate_hz"]==22050,"whole mix resample")
        pcm.region(resroot,rr,rh,prepared,ph,source,src,0,end,authorize=auth)
        c.need(v["input"]==inputs and v["acceptedClaims"]==0 and o["source_sha256"]==source["content_sha256"] and o["prepared_sha256"]==ph and o["resampled_sha256"]==rh and o["binding_sha256"]==bh and o["clock"]==clock and o["interval"]==[0,end] and o["acceptedClaims"]==0,"mix bindings")
        if o["status"]=="OBSERVED":
            rows=o["chords"];c.need(o["route"]=="FIXED_CQT_CANDIDATE" and o["beat_truth"]==o["chord_truth"]=="NOT_ASSESSED" and rows and rows[0]["start_frame"]==0 and rows[-1]["end_frame"]==end and all(a["end_frame"]==b["start_frame"] for a,b in zip(rows,rows[1:])) and all(0<=a<end for a in o["beats"]),"mix coverage")
        else:c.need(o["status"]=="PARTIAL" and o["reason"]=="MONO_CANCELLATION" and not o["chords"] and not o["beats"],"explicit abstention")
        asset=base64.b64decode(v["acoustic_base64"],validate=True);c.need(sap.digest(asset)==v["acoustic_sha256"],"acoustic pin")
        quality.numeric("acoustic",asset,[0,end],clock)
        return True
    def result(v,key):
        o=v["observation"];return dict(format="audio-kg-retained-full-mix-result/2",ordinal=n,stage_identity=key,payload_sha256=sap.digest(c.canonical(v)),source_sha256=source["content_sha256"],p02_receipt_sha256=term["receipt_sha256"],status=o["status"],route=o["route"],beats=len(o["beats"]),chords=len(o["chords"]),labeled_chords=sum(x["state"]=="CANDIDATE" for x in o["chords"]),resampled_bytes=v["resampled"]["pcm_bytes"],acoustic_windows=(end+clock["sample_rate_hz"]-1)//clock["sample_rate_hz"],duration_seconds=end/clock["sample_rate_hz"],structure_boundaries=len(o["structure"].get("boundaries",[])),repetition_pairs=len(o["structure"].get("repetition_pairs",[])),new_resample_calls=1,new_decode_calls=0,new_prepare_calls=0,cache_reopens=1,acceptedClaims=0,final_access=0)
    if action=="verify":
        from knowledge_consumption import integrity
        db=sqlite3.connect(dbpath.as_uri()+"?mode=ro&immutable=1",uri=True)
        try:
            key=unified.identity(STAGE,inputs);v,i=integrity.read(db,inputs["source_sha256"],STAGE,key,unified.identity);integrity.check_history(db,inputs["source_sha256"],STAGE,key,v,unified.identity)
            c.need(i==inputs and validate(v) and result(v,key)==json.loads((folder/"result.json").read_bytes()) and db.execute("pragma integrity_check").fetchone()==("ok",),"mix actual readback")
        finally:db.close()
        return
    c.need(action=="run" and not dbpath.exists(),"fresh full mix");resroot.mkdir(mode=0o700)
    calls=0
    def run():
        nonlocal calls
        calls+=1
        rr,_=pcm.resample(resroot,prepared,x,ph,source,22050,authorize=auth)
        obs=json.loads(mix.analyze(resroot,src,prepared,ph,rr,sap.digest(rr),source,0,end,b,bh,authorize_source=auth,authorize_adaptation=lambda v,s,a,z:v==b and s==source and (a,z)==(0,end),allowed_route="FIXED_CQT_CANDIDATE",whole_song=True))
        rate=clock["sample_rate_hz"];chunks=[]
        for start in range(0,end,30*rate):
            v=measure(x[start:min(start+30*rate,end)],rate)
            v["start_frame"]+=start;v["end_frame"]+=start;chunks.append(v)
        arrays={k:np.concatenate([q[k] for q in chunks]) for k in chunks[0]}
        out=io.BytesIO();np.savez_compressed(out,**arrays);asset=out.getvalue()
        return dict(input=inputs,resampled=json.loads(rr),observation=obs,acoustic_base64=base64.b64encode(asset).decode(),acoustic_sha256=sap.digest(asset),acceptedClaims=0)
    db=unified.open_db(dbpath)
    try:
        v,key=unified.stage(db,source["source_ref"],inputs["source_sha256"],STAGE,inputs,run,validator=validate)
        vv,kk=unified.stage(db,source["source_ref"],inputs["source_sha256"],STAGE,inputs,lambda:(_ for _ in ()).throw(AssertionError("mix replay")),validator=validate)
        c.need(calls==1 and v==vv and key==kk and db.execute("pragma wal_checkpoint(TRUNCATE)").fetchone()[0]==0,"mix cache")
    finally:db.close()
    (folder/"result.json").write_bytes(c.canonical(result(v,key)))
if __name__=="__main__":
    main(sys.argv[1],P(sys.argv[2]),sys.argv[3],P(os.environ["AUDIO_KG_ATTEMPT_DIR"]))

