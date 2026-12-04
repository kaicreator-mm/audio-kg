"""On-demand, exact-seal-bound internal symbolic analysis view.
No second store, model-specific encoding, generator authorization, or lyrics/
voice export. A generation/export adapter must independently resolve rights.
Source-frame coordinates remain authoritative; events are candidates.
"""
import json
from pathlib import Path
import sap

EVENTS={"beats":"beat","chords":"chord","notes":"note","sections":"section","activity":"activity"}
def read_controls(package,expected_seal,*,start_frame=0,end_frame=None,max_events=12000,stem_window_seconds=None):
    root=Path(package)
    sap.need(sap.pin(expected_seal),"catalog seal required")
    bid=sap.verify(root,expected_seal=expected_seal)
    db=sap.ro(root/"manifest.sqlite")
    try:
        content,N,R,status,claims=db.execute("select content_sha256,frame_count,sample_rate_hz,status,accepted_claims from package").fetchone()
        sap.need(claims==0,"candidate analysis scope")
        end=N if end_frame is None else end_frame
        sap.interval(start_frame,end,N)
        sap.need(type(max_events) is int and 1<=max_events<=50000,"control budget")
        result={"format":"sap-symbolic-analysis-view/1","content_sha256":content,"build_id":bid,"seal_sha256":expected_seal,
            "sample_rate_hz":R,"source_frame_count":N,"start_frame":start_frame,"end_frame":end,"package_status":status,
            "use_scope":"INTERNAL_ANALYSIS_ONLY_NOT_GENERATION_EXPORT","acceptedClaims":0,"events":{},"availability":{}}
        total=0
        for aid,kind in EVENTS.items():
            row=db.execute("select path,sha256 from artifact where id=?",(aid,)).fetchone()
            if row is None:
                result["availability"][kind]="NOT_PRESENT";continue
            rel,pin=row;path=sap.safe(root,rel)
            sap.need(rel=="events/"+aid+".jsonl" and sap.file_sha(path)==pin,"control artifact binding")
            records=[]
            for line in path.read_text(encoding="utf-8").splitlines():
                z=json.loads(line)
                sap.need(z["record_type"]=="event" and z["kind"]==kind and z["state"] in ("CANDIDATE","AMBIGUOUS","MEASURED","NOT_APPLICABLE"),"control record kind/state")
                a,b=z["start_frame"],z["end_frame"];sap.interval(a,b,N)
                if not (start_frame<=a<end if b is None else a<end and b>start_frame):continue
                # Overlapping events retain original boundaries (not clipped
                # to the requested range), including null/ambiguous labels.
                total+=1;sap.need(total<=max_events,"control event budget exceeded; request a smaller interval")
                records.append({"id":z["id"],"track":z["track"],"start_frame":a,"end_frame":b,"state":z["state"],
                    "value":z["value"],"quality_flags":z["quality_flags"],"provenance_id":z["provenance_id"]})
            records.sort(key=lambda z:(z["start_frame"],z["track"],z["id"]))
            result["events"][kind]={"artifact_id":aid,"artifact_sha256":pin,"records":records}
            result["availability"][kind]="PRESENT" if records else "NO_EVENTS_IN_RANGE"
        result["event_count"]=total
        if stem_window_seconds is not None:
            sap.need(type(stem_window_seconds) is int and stem_window_seconds in (1,4),"stem activity resolution")
            row=db.execute("select path,sha256 from artifact where id='stem-activity'").fetchone()
            if row is None:
                result["stem_activity"]={"availability":"NOT_PRESENT","window_seconds":stem_window_seconds,"tracks":{},"window_count":0}
            else:
                rel,pin=row;path=sap.safe(root,rel)
                sap.need(rel=="evidence/stem-activity.json" and sap.file_sha(path)==pin,"stem activity binding")
                q=sap.read_json(path)
                sap.need(q["format"]=="sap-stem-activity/1" and q["acceptedClaims"]==0 and (q["source_frame_count"],q["sample_rate_hz"])==(N,R),"stem activity contract")
                selected={};count=0;change_count=0
                key="one_second" if stem_window_seconds==1 else "four_second"
                for track,v in sorted(q["tracks"].items()):
                    records=[];changes=[]
                    for z in v[key]:
                        a,b=z["start_frame"],z["end_frame"];sap.interval(a,b,N)
                        if a<end and b>start_frame:
                            count+=1;sap.need(total+count+change_count<=max_events,"control record budget exceeded; request a smaller interval")
                            records.append(z)
                    for z in v["selected_changes"]:
                        a,b=z["start_frame"],z["end_frame"];sap.interval(a,b,N)
                        if a<end and b>start_frame:
                            change_count+=1;sap.need(total+count+change_count<=max_events,"control record budget exceeded; request a smaller interval")
                            changes.append(z)
                    selected[track]={"windows":records,"selected_changes":changes}
                boundaries=[]
                for z in q.get("boundary_candidates",[]):
                    a,b=z["start_frame"],z["end_frame"];sap.interval(a,b,N)
                    if a<end and b>start_frame:
                        sap.need(total+count+change_count+len(boundaries)+1<=max_events,"control record budget exceeded; request a smaller interval")
                        boundaries.append(z)
                result["stem_activity"]={"boundary_candidates":boundaries,"availability":"PRESENT" if count else "NO_EVENTS_IN_RANGE","artifact_id":"stem-activity","artifact_sha256":pin,"window_seconds":stem_window_seconds,"tracks":selected,"window_count":count,"change_count":change_count,"scope":"ESTIMATED_STEM_RMS_NOT_INSTRUMENT_OR_SECTION_TRUTH"}
        return result
    finally:db.close()
