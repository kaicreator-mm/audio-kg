"""Recover only ordinal3's existing sealed candidate after catalog truncation.
Read original upstream receipts and immutable stage bytes; no publication,
audio decode or features. New derived catalog is written to separate root.
"""
import json,os,pathlib,sqlite3,sys
import sap
import sap_v2_contract as c
import v02_e08_sap_witness as s
import p09_native_delivery as delivery
import k01_indexed_successor as k01
import k02_evidence_profile as profile
import catalog
P=pathlib.Path
FAIL="99f488ca36b09974d179aff16ff32f30b6dd0733993f3d24386e27f899ecb465"
REQUEST="76c9d670d073d4f80e684d7c871b3bff921f3b5f2063b9eccf02b497661143fb"
SEAL="c6cd1f193c569d512349d4f11c75501a7cf42e85bc6b0056470ebe66c38644ad"
BUILD="9161ac1bf5db4cf20a024f03d20790100ee68cab3223e857fa266fd1e9260ace"
def main(action,request,h,folder):
    req=s.pin(request,h)
    c.need(req["format"]=="audio-kg-e08-catalog-recovery/1" and req["admission_comment"]==7518890505 and req["membership_sha256"]==s.MEM,"recovery scope")
    w=P(req["runtime"]);old=w/"v02-r1-e08-sap-batch-315-eede806c";a=old/"job/sap-03/1";root=a/"outputs/delivery"
    f=s.pin(a/"terminal.json",FAIL);c.need(f["state"]=="FAILED" and f["worker_exit"]==1,"failed terminal")
    original=s.pin(old/"requests/03.json",REQUEST);src,source,native,x,pp,mm,pt,mt=s.inputs(original)
    sealed=root/"published"/source["content_sha256"]/BUILD
    c.need(sap.verify(sealed,expected_seal=SEAL)==BUILD,"original seal")
    contract=P(req["contract"])
    def verify(stage,payload,terminal):
        return (stage=="prepare" and payload==pp and terminal==pt) or (stage=="mix_cpu" and payload==mm and terminal==mt)
    raw,kw=delivery.plan(source,pp,mm,pt,mt,(contract/"records.schema.json").read_bytes(),verify_attempt=verify,method_prefix="E08-RETAINED-")
    p=root/"p08";q=root/"s03";k=root/"k01"
    c.need((p/"evidence/p08-plan.json").read_bytes()==raw,"original plan")
    result=k01.readback(p,q,k,contract,sap.digest(raw),sap.file_sha(p/"quality.json"),sap.file_sha(q/"evidence/s03-relations.json"),sap.file_sha(q/"evidence/s03-producer.json"),sap.file_sha(k/"evidence/song-knowledge.json"),sap.file_sha(k/"evidence/k01-producer.json"),authorize=kw["authorize"],verify_receipt=kw["verify_receipt"])
    c.need(result["build_id"]==BUILD and result["manifest_sqlite_sha256"]==sap.file_sha(sealed/"manifest.sqlite") and result["manifest_md_sha256"]==sap.file_sha(sealed/"manifest.md"),"original K01 projection")
    anchor=dict(source_sha256=source["content_sha256"],build_id=BUILD,seal_sha256=SEAL)
    auth=lambda a,b,h:(a,b,h)==(anchor["source_sha256"],BUILD,SEAL)
    v=profile.profile(root/"published",anchor,authorize=auth)
    c.need(v["rights"]=="UNKNOWN" and v["acceptedClaims"]==0 and not v["plans"] and all(d["professional_state"]=="NO_RETAINED_FINDING" for d in v["dimensions"].values()),"recovery scope")
    dbpath=folder/"catalog.sqlite"
    if action=="run":
        c.need(not dbpath.exists(),"fresh derived catalog")
        db=sqlite3.connect(dbpath)
        try:
            reg=catalog.register(db,sealed,max_parts=4096,require_complete=True)
            # Demonstrate complete-mode rejection before it can replace rows.
            try:catalog.register(db,sealed,max_parts=256,require_complete=True);raise AssertionError("capacity not rejected")
            except ValueError as ex:c.need("capacity" in str(ex),"capacity rejection")
            count=catalog.verify_complete_kind(db,sealed,"song_knowledge",max_parts=4096)
            c.need(count==result["knowledge_parts"]==190 and reg["indexed_parts"]==343,"recovery complete catalog")
            # Actual indexed metadata tamper must fail closed.
            with db:
                db.execute("update sap_part set state='AMBIGUOUS' where kind='song_knowledge' and state='MEASURED'")
                try:catalog.verify_complete_kind(db,sealed,"song_knowledge");raise AssertionError("state drift not rejected")
                except ValueError as ex:c.need("drift" in str(ex),"state drift")
            catalog.register(db,sealed,max_parts=4096,require_complete=True)
            c.need(catalog.verify_complete_kind(db,sealed,"song_knowledge")==190,"corrected exact catalog")
        finally:db.close()
        (folder/"profile.json").write_bytes(c.canonical(v))
    else:
        c.need(action=="verify","recovery action")
        db=sqlite3.connect(dbpath.as_uri()+"?mode=ro",uri=True)
        try:
            # Existing lookup calls CREATE IF NOT EXISTS; no writes to existing tables.
            count=catalog.verify_complete_kind(db,sealed,"song_knowledge")
            c.need(db.execute("pragma integrity_check").fetchone()==("ok",) and count==190 and db.execute("select count(*) from sap_part").fetchone()==(343,),"recovery catalog")
        finally:db.close()
        c.need(json.loads((folder/"profile.json").read_bytes())==v,"recovery profile")
    out=dict(format="audio-kg-e08-catalog-recovery-result/1",ordinal=3,original_failed_terminal_sha256=FAIL,seal_sha256=SEAL,build_id=BUILD,knowledge_queries=190,indexed_parts=343,profile_sha256=v["profile_sha256"],technical_evidence=sum(len(y["technical_evidence"]) for y in v["dimensions"].values()),listening_references=len(v["listening_references"]),missing_records=len(v["missing_records"]),professional_findings=0,plans=0,new_decode_calls=0,new_feature_calls=0,new_publications=0,acceptedClaims=0,final_access=0)
    if action=="run":(folder/"result.json").write_bytes(c.canonical(out))
    else:c.need(json.loads((folder/"result.json").read_bytes())==out,"recovery result")
if __name__=="__main__":main(sys.argv[1],P(sys.argv[2]),sys.argv[3],P(os.environ["AUDIO_KG_ATTEMPT_DIR"]))

