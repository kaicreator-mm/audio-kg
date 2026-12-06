"""Actual constructed preseal to final sealed index mapping (no external call)."""
import pathlib,tempfile,sys,json
import sap
import sap_v2_contract as c
import p08_staged_output as p08
import p08_constructed_conflict_control as fixture
import s04_publication as pub
import s04_final_evidence as ev
from pipeline_v2_normalize import sha
P=pathlib.Path
def run(head):
    rows=[]
    def consume(root,stage,res,plan,verify,snap):
        contract=fixture.CONTRACT;schema=(contract/"records.schema.json").read_bytes()
        report=(stage/"quality.json").read_bytes();h=sha(plan);rh=sha(report)
        pins={k:res[k] for k in ("build_id","manifest_sqlite_sha256","manifest_md_sha256")}
        kw=dict(authorize=lambda x:x==plan,verify_receipt=verify)
        out=root/"published";out.mkdir()
        final,receipt=pub.publish(stage,out,pins,verify_stage=lambda p,e:p==stage and e==pins and p08.read_staged(p,h,rh,schema,**kw)==res)
        args=(final,receipt["source_sha256"],receipt["build_id"],receipt["seal_sha256"],contract)
        auth=lambda s,b,h:(s,b,h)==(receipt["source_sha256"],receipt["build_id"],receipt["seal_sha256"])
        kw=dict(authorize=auth,authorize_plan=lambda p:p==plan,verify_receipt=verify)
        z=ev.evidence(*args,**kw);m=z["preseal"]
        c.need(len(m["supplied"])==2 and len(m["later"])==2 and len(m["unavailable"])==3,"S04 final coverage")
        c.need(all(v["original"]==snap["evidence"][k] and not v["final"]["selected_parts"] for k,v in m["supplied"].items()),"S04 supplied identity")
        c.need(len(m["later"]["fixed-chords"]["selected_parts"])==4 and not m["later"]["oracle-chords"]["selected_parts"] and len(z["selected_parts"])==4,"S04 selected versus alternative")
        rejects=[]
        def reject(label,fn):
            try:fn()
            except ValueError:rejects.append(label)
            else:raise AssertionError(label)
        reject("result_authority",lambda:ev.evidence(*args,**dict(kw,authorize=lambda *a:False)))
        reject("plan_authority",lambda:ev.evidence(*args,**dict(kw,authorize_plan=lambda *a:False)))
        reject("snapshot_authority",lambda:ev.evidence(*args,**dict(kw,verify_receipt=lambda r,*a:r["role"]!="preseal_snapshot" and verify(r,*a))))
        reject("original_locator_authority",lambda:ev.evidence(*args,**dict(kw,verify_receipt=lambda r,*a:r["role"]!="preseal_locator" and verify(r,*a))))
        reject("wrong_seal",lambda:ev.evidence(final,args[1],args[2],"0"*64,contract,**dict(kw,authorize=lambda *a:True)))
        c.need(ev.evidence(*args,**kw)==z,"S04 final deterministic mapping")
        rows.append(dict(receipt=receipt,mapping_sha256=sha(c.canonical(z)),snapshot_sha256=m["snapshot_sha256"],supplied=len(m["supplied"]),later=len(m["later"]),unavailable=len(m["unavailable"]),selected_parts=len(z["selected_parts"]),unselected_oracle_parts=0,negative_controls=rejects,acceptedClaims=0))
    with tempfile.TemporaryDirectory(prefix="s04-preseal-") as d:fixture.run(P(d),head,consume)
    print("S04_PRESEAL_ACTUAL",json.dumps(rows[0],sort_keys=True),flush=True)
if __name__=="__main__":run(sys.argv[1])
