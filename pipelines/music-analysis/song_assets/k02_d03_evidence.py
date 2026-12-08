"""Read-only supplemental D03 candidate evidence on an existing K02 member.

No canonical SAP role transition or professional claim. Both the seal and
the actual terminal/result must have current, separate owner authorization.
"""
import pathlib,json,io
import numpy as np
import sap
import k02_evidence_profile as base
P=pathlib.Path

def view(root,anchor,attempt,terminal_sha,result_sha,*,authorize,authorize_attempt):
    attempt=P(attempt)
    sap.need(not attempt.is_symlink() and attempt.is_dir(),"D03 attempt root")
    t=sap.safe(attempt,"terminal.json").read_bytes()
    raw=sap.safe(attempt,"outputs/result.json").read_bytes()
    sap.need(sap.digest(t)==terminal_sha and sap.digest(raw)==result_sha,"D03 exact receipt")
    terminal=json.loads(t);z=json.loads(raw)
    sap.need(terminal["state"]=="DONE" and terminal["worker_exit"]==terminal["validator_exit"]==0
             and terminal["artifacts"]["result.json"]["sha256"]==result_sha
             and callable(authorize_attempt) and authorize_attempt(anchor,terminal_sha,result_sha,z) is True,"D03 attempt authority")
    original=base.profile(root,anchor,authorize=authorize)
    sap.need(z["source_sha256"]==anchor["source_sha256"] and z["clock"]==original["clock"]
             and z["acceptedClaims"]==z["final_access"]==z["gpu_calls"]==z["provider_calls"]==0
             and z["rights"]=="UNKNOWN" and z["reference_quality"]=="NOT_ASSESSED"
             and z["individual_stem_alignment"]=="NOT_ASSESSED","D03 source/clock/scope")
    full=z["format"]=="audio-kg-d03-full-cpu-result/1"
    sap.need(full or z["format"]=="audio-kg-d03-cpu-comparison-result/1","D03 receipt format")
    clock=z["clock"];N=clock["frame_count"];R=clock["sample_rate_hz"]
    rows=z["blocks"] if full else [dict(interval=z["interval"],feature_sha256=z["feature_sha256"],
             frames=z["paired_frames"],valid_frames=z["estimated_vocal_valid"],notes=z["note_candidates"],activity=z["activity_events"])]
    prefix=lambda a:"blocks/%09d/"%a if full else ""
    def asset(rel):
        x=terminal["artifacts"][rel];f=sap.safe(attempt,"outputs/"+rel);data=f.read_bytes()
        sap.need(len(data)==x["bytes"] and sap.digest(data)==x["sha256"],"D03 feature asset")
        return data,dict(path=rel,sha256=x["sha256"])
    observed=[];last=0 if full else rows[0]["interval"][0]
    for row in rows:
        a,b=row["interval"];sap.need(a==last and a<b<=N and (b-a)%R==0 and b-a<=8*R,"D03 interval coverage");last=b
        p=prefix(a);raw,ref=asset(p+"evidence/p05-payload.json");q=json.loads(raw)
        sap.need(sap.digest(raw)==row["feature_sha256"] and q["native_interval"]==[a,b] and q["native_rate"]==R
                 and q["status"]=="PARTIAL" and q["production_eligible"] is False and q["acceptedClaims"]==0,"D03 P05 binding")
        f,fr=asset(p+"features/pitch-frames.npz")
        with np.load(io.BytesIO(f),allow_pickle=False) as v:
            mask=v["valid"];hz=v["f0_hz"];iv=v["native_interval"]
            sap.need(mask.dtype==np.bool_ and len(mask)==row["frames"]==len(q["frames"]) and int(mask.sum())==row["valid_frames"]
                and np.array_equal(mask,[x["valid"] for x in q["frames"]]) and np.array_equal(iv,[x["native_interval"] for x in q["frames"]])
                and np.array_equal(hz,np.asarray([x["f0_hz"] or 0 for x in q["frames"]],dtype="<f4"))
                and np.all(iv[:,0]>=a) and np.all(iv[:,1]<=b),"D03 pitch frames")
        eventrefs={}
        for kind,name,count in (("note","notes",row["notes"]),("activity","activity",row["activity"])):
            path=p+"events/"+name+".jsonl"
            if count==0 and path not in terminal["artifacts"]:
                eventrefs[kind]=dict(count=0,asset=None);continue
            data,ar=asset(path);events=[json.loads(l) for l in data.splitlines()]
            sap.need(len(events)==count and len({e["id"] for e in events})==count and all(e["kind"]==kind and a<=e["start_frame"]<e["end_frame"]<=b and e["state"]==("CANDIDATE" if kind=="note" else "MEASURED") for e in events),"D03 event evidence")
            eventrefs[kind]=dict(count=count,asset=ar)
        observed.append(dict(native_interval=[a,b],payload=ref,pitch_frames=fr,frames=row["frames"],valid_frames=row["valid_frames"],events=eventrefs))
    interval=[rows[0]["interval"][0],last]
    sap.need(interval==(z["feature_interval"] if full else z["interval"]) and sum(x["frames"] for x in observed)==z["paired_frames"] and sum(x["valid_frames"] for x in observed)==(z["valid_frames"] if full else z["estimated_vocal_valid"]),"D03 coverage total")
    sap.need(sum(x["events"]["note"]["count"] for x in observed)==z["note_candidates"] and sum(x["events"]["activity"]["count"] for x in observed)==z["activity_events"],"D03 event total")
    evidence=dict(format="audio-kg-k02-d03-candidate-view/1",anchor=anchor,base_profile_sha256=original["profile_sha256"],clock=clock,terminal_sha256=terminal_sha,result_sha256=result_sha,observed_interval=interval,unobserved_source_frames=N-(last-interval[0]),mode="WHOLE_SONG_ESTIMATED_STEM" if full else z["mode"],
        dimensions=dict(vocal=dict(state="TECHNICAL_CANDIDATE_ONLY",observations=observed),lyric_melody=dict(state="MELODY_CANDIDATE_NO_LYRIC_ALIGNMENT",observations=observed),arrangement=dict(state="ESTIMATED_STEM_ACTIVITY_ONLY",observations=observed)),
        professional_states={k:v["professional_state"] for k,v in original["dimensions"].items()},original_roles=original["roles"],rights="UNKNOWN",independent_accuracy="NOT_ASSESSED",acceptedClaims=0)
    return dict(evidence,view_sha256=sap.digest(sap.canonical(evidence)))

def readback(root,anchor,attempt,terminal_sha,result_sha,expected,*,authorize,authorize_attempt):
    v=view(root,anchor,attempt,terminal_sha,result_sha,authorize=authorize,authorize_attempt=authorize_attempt)
    sap.need(v==expected,"D03 view drift");return v
