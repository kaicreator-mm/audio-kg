"""E08 bounded retained P02 qualification via existing P01/unified ledger.
No mix, model, upload, B5, or new source decode. Per-member private outputs.
"""
import os,pathlib,json,sys,hashlib
import numpy as np
import sap
import sap_v2_contract as c
import pipeline_v2_prepare as prep
import pipeline_v2_intent as intent
import pipeline_v2_ledger as ledger
import unified
P=pathlib.Path
A02="2965ba62431ce962f256015790a6b63e2ac05a260e81a46982778cb9373722c2"
MEMBERSHIP="43398fbf2bc1603a9450356de443cda61522a6959d47910432224d82cf664398"
def pinned(p,h):
    raw=p.read_bytes();c.need(sap.digest(raw)==h,"retained input pin");return json.loads(raw)
def main(action,request,pin,folder):
    z=pinned(request,pin)
    c.need(z["format"]=="audio-kg-e08-retained-prepare-request/1" and z["membership_sha256"]==MEMBERSHIP and z["admission_comment"]==7517520220,"scope")
    n=z["ordinal"];c.need(type(n)is int and 1<=n<=20 and n not in (6,20),"member")
    root=P(z["a02_root"]);r=pinned(root/"result.private.json",A02)
    c.need(r["membership_sha256"]==MEMBERSHIP and r["final_access"]==0,"A02 membership")
    row=r["rows"][n-1];c.need(row["ordinal"]==n and row["status"]=="DONE","A02 valid member")
    a=root/"job"/("clock-%02d"%n)/"1";t=pinned(a/"terminal.json",row["terminal_sha256"]);v=pinned(a/"outputs/clock.json",row["clock_sha256"])
    old=pinned(root/"requests"/("%02d.json"%n),v["request_sha256"])
    c.need(t["state"]=="DONE" and t["worker_exit"]==t["validator_exit"]==0 and v["status"]=="DONE" and old["ordinal"]==n and old["membership_sha256"]==MEMBERSHIP,"A02 terminal")
    srcroot=P("/mnt/e/Music/MM");src=srcroot/old["row"]["path"]
    c.need(src.resolve().is_relative_to(srcroot.resolve()) and not src.is_symlink(),"source scope")
    source=intent.source_identity(src,v["source_sha256"],"v02-r1-e08-%02d"%n,{})
    receipt=v["receipt"];nativepin=sap.digest(c.canonical(receipt));pcmfile=a/"outputs/native.f32"
    c.need(sap.file_sha(pcmfile)==receipt["decoded_pcm_sha256"]==t["artifacts"]["native.f32"]["sha256"] and pcmfile.stat().st_size==receipt["decoded_pcm_bytes"],"A02 PCM identity")
    clock=receipt["timeline"];pcm=np.memmap(pcmfile,mode="r",dtype="<f4",shape=(clock["frame_count"],clock["source_channels"]))
    rights=z["admission_sha256"];recipe=z["prepare_recipe_sha256"]
    # Exact source, retained input and admitted local-only decision. Mix is
    # selected in the existing intent topology but remains pending, NOT admitted.
    draft=intent.draft(source,"analysis",dict(cpu_seconds=240,gpu_seconds=0,storage_bytes=2*1024**2,provider_calls=0,provider_timeout_seconds=0),semantic=False,separation=False,duration="long-360")
    rp={"prepare":recipe,"mix_cpu":sap.digest(b"V02-R1-MIX-PENDING-NOT-ADMITTED")}
    dp={"prepare":rights,"mix_cpu":sap.digest(b"NO-MIX-EXECUTION-AUTHORITY")}
    raw=intent.freeze(draft,rp,dp,{"analysis":rights},lambda s,r,d:rp.get(s)==r and dp.get(s)==d,lambda s,u,h:(s,u,h)==(source["content_sha256"],"analysis",rights))
    ih=sap.digest(raw)
    def auth(pl,stage,p):
        return pl==intent.load_intent(raw) and stage=="prepare" and p==ih
    def valid(payload):
        c.need(set(payload)=={"prepared","native_receipt_sha256","a02_clock_sha256","a02_terminal_sha256","decode_calls"} and payload["native_receipt_sha256"]==nativepin and payload["a02_clock_sha256"]==row["clock_sha256"] and payload["a02_terminal_sha256"]==row["terminal_sha256"] and payload["decode_calls"]==0,"P02 retained binding")
        prepared=c.canonical(payload["prepared"])
        obj=prep.verify_pcm(prepared,pcm,sap.digest(prepared),source)
        return obj["native"]==receipt
    dbpath=folder/"unified.sqlite"
    if action=="verify":
        import sqlite3
        db=sqlite3.connect(dbpath.as_uri()+"?mode=ro&immutable=1",uri=True)
        try:
            result=json.loads((folder/"result.json").read_bytes())
            term,payload=ledger.read_receipt(db,raw,"prepare",{},ih,validate=valid)
            c.need(result==dict(format="audio-kg-e08-retained-prepare-result/1",ordinal=n,intent_sha256=ih,stage_receipt=term,payload_sha256=sap.digest(c.canonical(payload)),quality_status=payload["prepared"]["quality"]["status"],new_source_decode_calls=0,cache_reopens=1,final_access=0,acceptedClaims=0) and (folder/"intent.json").read_bytes()==raw and db.execute("pragma integrity_check").fetchone()==("ok",) and db.execute("SELECT count(*) FROM stage").fetchone()==(1,),"P02 actual ledger reopen")
        finally:db.close()
        return
    c.need(action=="run" and not dbpath.exists(),"fresh P02")
    calls=0
    def execute():
        nonlocal calls
        calls+=1
        from unittest.mock import patch
        # Reject accidental decoder use; quality FFmpeg operates on retained PCM.
        with patch.object(prep.NativeClock,"__init__",side_effect=AssertionError("unexpected new decode")):
            prepared,_=prep.prepare_retained(src,source,receipt,pcm,nativepin,duration="long-360",authorize=lambda s:s==source,authorize_receipt=lambda r,h,s:(r,h,s)==(receipt,nativepin,source))
        return dict(prepared=json.loads(prepared),native_receipt_sha256=nativepin,a02_clock_sha256=row["clock_sha256"],a02_terminal_sha256=row["terminal_sha256"],decode_calls=0)
    db=unified.open_db(dbpath)
    try:
        term,payload=ledger.execute(db,raw,"prepare",{},ih,verify_prior=lambda _:False,authorize=auth,run=execute,validate=valid)
        second,other=ledger.execute(db,raw,"prepare",{},ih,verify_prior=lambda _:False,authorize=auth,run=lambda:(_ for _ in ()).throw(AssertionError("stage replay")),validate=valid)
        c.need(calls==1 and second==term and other==payload,"P02 cache reuse")
        c.need(db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]==0,"ledger checkpoint")
    finally:db.close()
    result=dict(format="audio-kg-e08-retained-prepare-result/1",ordinal=n,intent_sha256=ih,stage_receipt=term,payload_sha256=sap.digest(c.canonical(payload)),quality_status=payload["prepared"]["quality"]["status"],new_source_decode_calls=0,cache_reopens=1,final_access=0,acceptedClaims=0)
    (folder/"intent.json").write_bytes(raw);(folder/"result.json").write_bytes(c.canonical(result))
if __name__=="__main__":
    main(sys.argv[1],P(sys.argv[2]),sys.argv[3],P(os.environ["AUDIO_KG_ATTEMPT_DIR"]))

