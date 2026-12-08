"""S03 scoped source-master virtual intervals from authenticated P08 stage.

Existing SAP interval schema, native clock and S01 geometric relationships.
No seal mutation, new graph, voice export, or alignment promotion.
"""
import io,json,pathlib
import numpy as np
import soundfile as sf
from jsonschema import Draft202012Validator
import sap
import sap_v2
import sap_v2_contract as c
import p08_staged_output as p08
import vocal_runs
import s03_feature_references as fr
import s03_geometry_join as join
from pipeline_v2_normalize import sha

RECIPE=dict(format="audio-kg-s03-interval-recipe/1",operation="SLICE",coordinates="native-half-open",
    scope="MIX_REFERENCE_ONLY",phrase="existing sap-vocal-note-runs/1",max_render_seconds=30)
RECIPE_SHA=sha(c.canonical(RECIPE))

def interval_capacity(whole,source,plan_sha,receipts):
    # Exact retained-plan exception, #244/7523391638. No blanket cap increase.
    if not whole:return 256
    if (source=="b38f82cd0f4b6ff4628ae6fe8ae58360b4d03b95fb48cb192723d58c6f3b7fed"
        and plan_sha=="72e2c123eabe3e9226732270d21a52a961ca5b8b65b33bb61ceb2807da60f478"
        and receipts=={"eff47a8b176bd6a430ed5861b21276983a3994f7389626bed1a692cdb6b7f0b4"}):
        return 1024
    return 512

def derive(root,plan_sha,report_sha,schema,*,authorize,verify_receipt):
    """Read actual P08 stage; return canonical sidecar, never mutate its index."""
    root=pathlib.Path(root)
    checked=p08.read_staged(root,plan_sha,report_sha,schema,authorize=authorize,verify_receipt=verify_receipt)
    report=sap.read_json(sap.safe(root,"quality.json"));clock=report["clock"];source=report["source_sha256"]
    N,R=clock["frame_count"],clock["sample_rate_hz"]
    validator=Draft202012Validator(json.loads(schema));events=[];pins={}
    db=sap.ro(root/"manifest.sqlite")
    try:
        for role,item in sorted(report["normalized_files"].items()):
            path,h=db.execute("SELECT path,sha256 FROM artifact WHERE id=?",(role,)).fetchone()
            raw=sap.safe(root,path).read_bytes()
            c.need(h==item["sha256"]==sha(raw),"S03 event artifact")
            pins[role]=h
            for line in raw.splitlines():
                x=json.loads(line);validator.validate(x);events.append((role,x))
    finally:db.close()
    c.need(len(events)<=12000,"S03 event budget")
    byid={x["id"]:(role,x) for role,x in events}
    c.need(len(byid)==len(events),"S03 duplicate event")
    rows=[];evidence={};omissions={}
    def add(kind,a,b,ids,flag):
        c.bounds(a,b,clock);c.need(b is not None and ids and all(i in byid for i in ids),"S03 source interval evidence")
        if b-a>30*R:
            omissions["over_render_bound"]=omissions.get("over_render_bound",0)+1;return
        ident="s03-"+sha(c.canonical([source,report_sha,kind,a,b,ids,RECIPE_SHA]))[:48]
        z=dict(record_type="interval_asset",id=ident,kind=kind,track="mix",source_artifact_ids=["source-master"],
            start_frame=a,end_frame=b,recipe=dict(operation="SLICE",recipe_sha256=RECIPE_SHA),state="CANDIDATE",
            provenance_id="s03-"+report_sha[:24],quality=dict(status="UNASSESSED",flags=[flag,"MIX_REFERENCE_ONLY"],
                scores=dict(voiced_fraction=None,clip_fraction=None,residual_accompaniment=None)))
        validator.validate(z);rows.append(z)
        evidence[ident]=[dict(artifact_id=byid[i][0],artifact_sha256=pins[byid[i][0]],record_id=i,
            original=report["event_refs"][i]) for i in ids]
    for role,x in events:
        if role=="sections" and x["state"]=="CANDIDATE":
            add("SECTION",x["start_frame"],x["end_frame"],[x["id"]],"UNLABELED_SECTION_CANDIDATE")
    notes=[x for role,x in events if role=="notes"]
    runs=vocal_runs.measure(notes,[],N,R)
    for run in (runs or {}).get("runs",[]):
        add("VOCAL_REFERENCE",run["start_frame"],run["end_frame"],run["note_record_ids"],"NOTE_RUN_CANDIDATE_NOT_ISOLATED_VOICE")
    # Bounded note references; never claim the mix is a clean note sample.
    for x in notes:
        if x["state"]=="CANDIDATE":
            add("VOCAL_REFERENCE",x["start_frame"],x["end_frame"],[x["id"]],"NOTE_CANDIDATE_NOT_ISOLATED_VOICE")
    # Candidate rhythmic mix excerpts, not qualified drum or accompaniment loops.
    beat_groups,rejected=fr.beat_spans([x for role,x in events if role=="beats"],clock)
    for g in beat_groups:
        add("MOTIF",g["start_frame"],g["end_frame"],g["record_ids"],"FOUR_BEAT_GAP_REFERENCE_NOT_METER_OR_LOOP")
    omissions["rhythm_irregular_groups"]=rejected
    rows.sort(key=lambda x:(x["start_frame"],x["end_frame"],x["id"]))
    # Only exact authenticated D03 aggregate plans enter the larger bounded path.
    d03={i:v for i,v in report["observations"].items() if v["method"] in ("E08-D03-RETAINED-AGGREGATE","E09-D03-RETAINED-AGGREGATE")}
    whole=bool(d03)
    methods={v["method"] for v in d03.values()}
    c.need(len(methods)<=1,"mixed D03 batch methods")
    if "E09-D03-RETAINED-AGGREGATE" in methods:
        c.need(callable(getattr(authorize,"capacity_scope",None)),"E09 exact capacity authorization required")
    if whole:
        c.need(set(d03)=={"d03-retained-"+k for k in ("pitch","timbre","notes","activity")}
               and all(v["role"]==i.removeprefix("d03-retained-") and v["status"]=="PARTIAL" for i,v in d03.items())
               and len({v["receipt_sha256"] for v in d03.values()})==1
               and all(v["interval"]==[0,N//R*R] for v in d03.values()),"S03 D03 aggregate scope")
    receipts={v["receipt_sha256"] for v in d03.values()}
    limit=interval_capacity(whole,source,plan_sha,receipts)
    policy=None
    if whole and callable(getattr(authorize,"capacity_scope",None)):
        policy=authorize.capacity_scope(source,plan_sha,receipts)
        c.need(type(policy) is dict and set(policy)=={"limit","admission_sha256","binding_sha256"} and policy["limit"] in (512,1024) and c.pin(policy["admission_sha256"]) and c.pin(policy["binding_sha256"]),"S03 capacity policy")
        limit=policy["limit"]
    c.need(len(rows)<=limit and len({x["id"] for x in rows})==len(rows),"S03 interval budget")
    # Reuse S01 relation algebra for stage-local endpoints. No invented seal.
    build=checked["build_id"];anchor=dict(build_id=build)
    targets=[sap_v2._endpoint(anchor,pins[role],x["id"],x["kind"],x["start_frame"],x["end_frame"],x["state"]) for role,x in events]
    origins=[sap_v2._endpoint(anchor,report_sha,z["id"],z["kind"],z["start_frame"],z["end_frame"],z["state"]) for z in rows]
    if whole:
        matches,checks=join.pairs([(x["start_frame"],x["end_frame"]) for x in origins],[(x["start_frame"],x["end_frame"]) for x in targets],max_checks=5_000_000)
        c.need(len(matches)<=sap_v2.MAX_RELATIONS,"S03 relation budget")
        relations=[sap_v2._relation(origins[i],targets[k]) for i,k in matches]
        c.need(all(v is not None for v in relations),"S03 join relation drift")
    else:
        c.need(len(rows)*len(targets)<=1000000,"S03 pair budget")
        relations=[]
        for ep in origins:
            for target in targets:
                rel=sap_v2._relation(ep,target)
                if rel is not None:
                    c.need(len(relations)<sap_v2.MAX_RELATIONS,"S03 relation budget")
                    relations.append(rel)
    features=fr.feature_windows(root,report,rows)
    structure=fr.structure_candidates([x for role,x in events if role=="sections" and x["state"]=="CANDIDATE"])
    for v in structure:
        v["evidence"]=[dict(artifact_id="sections",artifact_sha256=pins["sections"],record_id=i,original=report["event_refs"][i]) for i in (v["from_record"],v["to_record"])]
    result=dict(format="audio-kg-s03-virtual-intervals/1",source_sha256=source,clock=clock,
        staged_build_id=build,p08_plan_sha256=plan_sha,p08_report_sha256=report_sha,recipe=RECIPE,recipe_sha256=RECIPE_SHA,
        technical_alignment=report["alignment"],intervals=rows,evidence=evidence,relations=relations,
        note_run_summary=None if runs is None else runs["summary"],omissions=omissions,
        rhythm_recipe=fr.RHYTHM_RECIPE,rhythm_groups=beat_groups,feature_references=features,structure_candidates=structure,
        unavailable=dict(aligned_vocal="NOT_QUALIFIED_NATIVE_GEOMETRY_ONLY",accompaniment="NOT_QUALIFIED_NO_ALIGNED_STEMS",
            musical_repeat="CANDIDATE_UPSTREAM_GROUP_ONLY" if structure else "NOT_ASSESSED",lyric_alignment="NOT_ASSESSED"),
        status="PARTIAL",acceptedClaims=0)
    if whole:result["capacity"]=dict(scope="D03_RETAINED_FULL_FEATURE_CANDIDATE",interval_limit=limit,join_check_limit=5_000_000,join_checks=checks,relation_limit=sap_v2.MAX_RELATIONS)
    if policy is not None:result["capacity"]["policy"]=policy
    return c.canonical(result)

def render(raw,anchor,record_id,source,native,*,authorize):
    """Bounded internal FLOAT WAV render with actual decoded sample equality."""
    c.need(sha(raw)==anchor and callable(authorize) and authorize(raw,record_id) is True,"S03 render authority")
    z=json.loads(raw);c.need(c.canonical(z)==raw and z["format"]=="audio-kg-s03-virtual-intervals/1" and z["acceptedClaims"]==0,"S03 interval bundle")
    native.check_source(source);clock=z["clock"]
    c.need(native.receipt["source_sha256"]==z["source_sha256"] and {k:native.timeline[k] for k in clock}==clock and native.pcm is not None,"S03 source clock")
    hits=[x for x in z["intervals"] if x["id"]==record_id];c.need(len(hits)==1,"S03 interval identity")
    x=hits[0];a,b=x["start_frame"],x["end_frame"];R=clock["sample_rate_hz"];c.bounds(a,b,clock)
    c.need(b is not None and b-a<=30*R and x["track"]=="mix" and x["source_artifact_ids"]==["source-master"] and x["recipe"]==dict(operation="SLICE",recipe_sha256=RECIPE_SHA) and x["quality"]["status"]!="REJECTED","S03 render scope")
    pcm=native.pcm[a:b];c.need(pcm.shape==(b-a,clock["source_channels"]) and np.isfinite(pcm).all(),"S03 PCM shape")
    out=io.BytesIO();sf.write(out,pcm,R,format="WAV",subtype="FLOAT");wav=out.getvalue()
    decoded,rate=sf.read(io.BytesIO(wav),dtype="float32",always_2d=True)
    c.need(rate==R and decoded.shape==pcm.shape and np.array_equal(decoded,pcm),"S03 actual playback decode")
    return wav,dict(interval_id=record_id,source_sha256=z["source_sha256"],interval=[a,b],clock=clock,
        wav_sha256=sha(wav),pcm_sha256=sha(pcm.astype("<f4",copy=False).tobytes()),bytes=len(wav),
        frames=len(decoded),channels=decoded.shape[1],sample_equal=True,scope="INTERNAL_DECODED_MIX_REFERENCE_ONLY",acceptedClaims=0)
