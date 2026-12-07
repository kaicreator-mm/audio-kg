"""V01 real six-song consumer-fit evaluation, no new native calls.

Match retained R04 comparisons only when source, clock, interval, feature and
module binding agree. Fixed-only admission is not a negative trigger result.
Keep constructed oracle evidence distinct from actual music truth.
"""
import base64,json,pathlib,sys,fcntl
import sap
import v01_cpu_control as fixed
import k02_corpus_consume as k
import d01_task_manifests as d
from knowledge_consumption import integrity
import pipeline_v2_trial_invoke as inv
import unified
P=pathlib.Path
MATCHED="0ebf0f04afbdecf02c4ba1aea171efca7ca756d1f5311904bb0a5462f0cf32bd"

def evaluate(o,r04=None):
    lo,hi=o["interval"];sap.need(hi>lo,"V01 comparison interval")
    rows=o["chords"];labeled=sum(x["end_frame"]-x["start_frame"] for x in rows if x["label"] is not None)
    if rows:
        sap.need(rows[0]["start_frame"]==lo and rows[-1]["end_frame"]==hi and all(a["end_frame"]==b["start_frame"] for a,b in zip(rows,rows[1:])),"V01 exact chord scope")
    sap.need(0<=labeled<=hi-lo,"V01 labeled duration")
    reason=o["reason"];feature=o.get("feature")
    out=dict(route=o["route"],reason=reason,beat_candidates=len(o["beats"]),chord_windows=len(rows),labeled_windows=sum(x["label"] is not None for x in rows),labeled_native_frames=labeled,total_native_frames=hi-lo,coverage=labeled/(hi-lo),feature_sha256=feature["sha256"] if feature else None,binding_sha256=o["binding_sha256"],independent_accuracy="NOT_ASSESSED",enhanced="NOT_EXECUTED",adaptive="NOT_ASSESSED_NO_MATCHED_REAL_TRIAL")
    if r04 is not None:
        comp=r04["comparison"]
        match=(o["clock"]==r04["clock"] and o["interval"]==r04["interval"] and feature is not None and feature["sha256"]==r04["feature_sha256"] and o["binding_sha256"]==r04["binding_sha256"])
        out["matched_identity"]=match
        if match:
            sap.need(comp["route"]==o["route"]=="FIXED_CQT_CANDIDATE" and comp["supplement_executed"] is False and comp["reused_fixed"] is True and comp["fixed"]==comp["adaptive"],"V01 matched fallback")
            # Time axes differ by factor 2; compare actual native-duration coverage.
            sap.need(labeled*comp["fixed"]["total_frames"]==comp["fixed"]["labeled_frames"]*(hi-lo),"V01 matched coverage drift")
            out.update(adaptive="MATCHED_FIXED_FALLBACK",enhanced=comp["fixed_enhanced_status"],matched_terminal_sha256=r04["terminal_sha256"],adaptive_coverage=comp["adaptive"]["coverage"])
    return out

def native_observation(root,delivery,row,source_path):
    a=row["seal"];s=row["source_sha256"];pkg=delivery/"published"/s/a["build_id"]
    sap.need(sap.file_sha(source_path)==s and sap.verify(pkg,expected_seal=a["seal_sha256"])==a["build_id"],"V01 technical source and seal")
    plan=sap.read_json(pkg/"evidence/p08-plan.json");archive=sap.read_json(pkg/"evidence/p08-originals.json")["objects"]
    obs=next(x for x in plan["observations"] if x["id"]=="native-chords")
    def read(h):
        raw=base64.b64decode(archive[h],validate=True);sap.need(sap.digest(raw)==h,"V01 original archive hash");return raw
    receipt=json.loads(read(obs["receipt_sha256"]));p=receipt["payload"];t=receipt["terminal"];term_pin=sap.digest(sap.canonical(t))
    expected=row.get("mix_terminal_sha256") or row["terminal_sha256"][1]
    sap.need(receipt["stage"]=="mix_cpu" and term_pin==expected and obs["source_sha256"]==s and p["observation"]["source_sha256"]==s,"V01 exact terminal source")
    db=sap.ro(root/"unified.sqlite")
    try:
        rr=db.execute("SELECT identity,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=? AND sequence=2",(row["arm_sha256"],)).fetchone()
        ident,rb,state,terminal=rr
        sap.need(state=="DONE" and sap.digest(terminal)==expected and json.loads(terminal)==t,"V01 mix ledger terminal")
        payload,inp=integrity.read(db,s,inv.NAME,ident,unified.identity);integrity.check_history(db,s,inv.NAME,ident,payload,unified.identity)
        sap.need(payload==p,"V01 actual payload")
        ch=json.loads(rb)["child_sha256"];child=sap.safe(root,"objects/"+ch).read_bytes();sap.need(sap.digest(child)==ch,"V01 actual child")
        recipe_pin=json.loads(child)["recipe_sha256"];raw=sap.safe(root,"objects/"+recipe_pin).read_bytes();sap.need(sap.digest(raw)==recipe_pin,"V01 recipe pin");recipe=json.loads(raw)
        sap.need(recipe["r04_matched_receipt_sha256"]==MATCHED and recipe["binding_sha256"]==p["observation"]["binding_sha256"],"V01 strategy binding")
        br=sap.safe(root,"objects/"+recipe["binding_sha256"]).read_bytes();sap.need(sap.digest(br)==recipe["binding_sha256"],"V01 module bytes")
        ir=sap.safe(root,"objects/"+recipe["r04_index_sha256"]).read_bytes();sap.need(sap.digest(ir)==recipe["r04_index_sha256"],"V01 capability index pin")
        index=json.loads(ir);mods=json.loads(br)["modules"]
        for m in mods:
            sap.need(m["capability"] in index["records"] and m["implementation"] in index["records"],"V01 capability implementation")
        sap.need(index["records"]["COMBO-R04-MATCHED@1"]["state"]=="LIMITED","V01 qualified scope")
    finally:db.close()
    return p["observation"],dict(source_sha256=s,build_id=a["build_id"],seal_sha256=a["seal_sha256"],terminal_sha256=expected,recipe_sha256=recipe_pin,index_sha256=recipe["r04_index_sha256"],modules=[dict(capability=m["capability"],implementation=m["implementation"]) for m in mods])

def main(w,docs):
    z=fixed.load(w);first=w/"p09-native-batch-255-f0fabd6f";old=w/"v01-cpu-batch-242-884e7f00"
    a=sap.read_json(docs/"V01-ACTUAL-CONTINUATION-RESULT.json");six=sap.read_json(docs/"V01-SIX-SOURCE-CONSUMPTION-RESULT.json");r=w/a["retention"]["corrected_root"];h=w/a["retention"]["historical_root"]
    assert sap.file_sha(first/"batch-result.json")=="fc64eea2cd8d92ffa93b560b3ec0f1c39cde3907314d03ac53650820b540109b"
    assert sap.file_sha(r/"batch-result.json")==a["retention"]["corrected_receipt_sha256"] and sap.read_json(h/"continuation-result.json")==a["historical"]
    assert sap.file_sha(old/"unified.sqlite")==six["result"]["old_ledger_sha256"] and sap.file_sha(r/"unified.sqlite")==six["result"]["corrected_ledger_sha256"]
    first_rows=sap.read_json(first/"batch-result.json")["rows"]
    mf=w/"t05-execution-7408431366/sources/manifest.json";files=sap.read_json(mf)["files"];paths={x["sha256"]:sap.safe(mf.parent,x["file"]) for x in files}
    paths.update({x["source_sha256"]:P(x["input_locator"]) for x in z["fresh"]})
    matched=sap.read_json(docs/"R04-MATCHED-STRATEGY-RESULT.json")
    # Original R04 controller iterated the exact source manifest in this order.
    assert [x["sha256"] for x in files]==[x["source_sha256"] for x in first_rows]
    for p in ("R04-MATCHED-STRATEGY-RESULT.json","R04-TWO-CHILD-CONTROL-RESULT.json","P09-DETACHED-ADAPTIVE-FIRST-RESULT.json"):assert sap.read_json(docs/p)["acceptedClaims"]==0
    allrows=[(first,first/("delivery-"+x["source_sha256"]),x) for x in first_rows]+[(old,h,a["historical"])]+[(r,r/("delivery-"+x["source_sha256"]),x) for x in a["corrected"]["rows"]]
    strategy=[]
    for i,(root,delivery,row) in enumerate(allrows):
        o,pin=native_observation(root,delivery,row,paths[row["source_sha256"]]);ev=evaluate(o,matched["rows"][i] if i<2 else None)
        strategy.append(dict(ordinal=i+1,**ev,provenance=pin))
    assert len({x["provenance"]["source_sha256"] for x in strategy})==6
    # Dataset companion is scoped to each explicit root; no eligible label/right resolver.
    published=w/six["retention"];report=sap.read_json(published/"report.json")
    assert sap.file_sha(published/"report.json")==six["result"]["retained_files"]["report.json"]
    by={x["source_sha256"]:x for x in report["rows"]}
    roots={x["source_sha256"]:delivery/"published" for _,delivery,x in allrows}
    roots.update({x["source_sha256"]:w/"s04-retained-254-1f4b2538/published" for x in z["retained_members"]})
    data=[]
    for i,row in enumerate(report["rows"],1):
        anchor=row["anchor"];s=anchor["source_sha256"];root=roots[s]
        manifest=d.build(root,[anchor],purpose="TRAINING",authorize=lambda s,b,h:(s,b,h)==tuple(anchor[k] for k in ("source_sha256","build_id","seal_sha256")),resolve_group=lambda s:dict(source_sha256=s,work_family=None,receipt_sha256=None),resolve_label=lambda _:None,resolve_rights=lambda _:None)
        assert not manifest["eligible"] and len(manifest["candidates"])==len(manifest["excluded"])
        data.append(dict(ordinal=i,candidates=len(manifest["candidates"]),excluded=len(manifest["excluded"]),eligible=0,missing=sorted(x["task"] for x in manifest["missing"]),manifest_sha256=manifest["manifest_sha256"]))
    result=dict(format="audio-kg-v01-actual-consumer-fit/1",strategy=strategy,dataset_companion=data,constructed_oracle="R04-TWO-CHILD-CONTROL-RESULT.json",constructed_trigger="P09-DETACHED-ADAPTIVE-FIRST-RESULT.json",actual_automatic_enhancement=0,independent_music_truth="NOT_ASSESSED",new_workers=0,acceptedClaims=0)
    print("V01_FIT",json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":
    w,docs=map(P,sys.argv[1:]);cfg=sap.read_json(w/"config-7f8ca05.json")
    with P(cfg["locks"]["akg_manual"]).open("rb") as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);main(w,docs)
