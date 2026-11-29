"""Bounded pipeline consumer; candidate execution and independent evidence are separate."""
import hashlib,json,math,pathlib,re
from .compile_overlay import BASE,TREE,LANGS,MY
from .discovery import discover
from .conditions import for_rule,claim_conditions
from . import targets, request_plan
from . import integrity, observation, predicates
HERE=pathlib.Path(__file__).resolve().parents[1]
# The actual reference authority is deliberately empty until an independently reviewed
# exact receipt is admitted in a later change. No CLI/profile input can populate it.
APPROVED_REFERENCE_DIGESTS=frozenset()
OVERLAY_SHA="393d18458d389c9b246e64d279051357015080318d40b58b23460ecbf84d8ec4"
HEX=re.compile(r"[a-f0-9]{64}")
METHODS={
 "acoustic":("spectral_and_periodicity_candidates",()),
 "harmony_structure":("chroma_triad_candidates",("acoustic",)),
 "production":("stereo_and_dynamics_proxies",("acoustic",)),
 "separation":("htdemucs_estimated_stems",("acoustic",)),
 "arrangement":("stem_activity_proxy",("separation",)),
 "vocal_pitch":("yin_pitch_candidate",("separation",)),
}
# Method candidates are explicitly tied to reviewed-source identifiers, not arbitrary
# commands or mere existence of any relevant claim. These mappings are proposed.
METHOD_CONTRACTS={
 "acoustic":("K07-CL-AC05@1","K07-CL-AC32@1"),
 "harmony_structure":("K01-CL-05-11-01@1","K10-CL-EV07@1"),
 "production":("K09-CL-MP16@1","K09-CL-MP40@1"),
 "separation":("K08-CL-DA22@1","K08-CL-DA23@1"),
 "arrangement":("K03-CL-AR23@1","K10-CL-EV11@1"),
 "vocal_pitch":("K05-CL-VS08@1","K10-CL-EV03@1"),
 "asr":("K05-CL-VS19@1","K10-CL-EV12@1"),
 "association":("K05-CL-VS21@1","K10-CL-EV12@1"),
}
REFERENCE_KINDS={
 "corpus":"verified_corpus_scope","acoustic":"independent_acoustic_reference",
 "harmony_structure":"independent_chord_and_tuning_reference","production":"calibrated_measurement_reference",
 "separation":"clean_stem_or_authorized_listening_reference","arrangement":"instrument_and_voicing_reference",
 "vocal_pitch":"voicing_and_pitch_reference","asr":"independent_text_reference","association":"independent_syllable_and_time_reference",
}
STATUS={
 "acoustic":{"OBSERVATION_ONLY"},"harmony_structure":{"CANDIDATE","NEAR_SILENCE"},
 "production":{"MEASUREMENT_PROXY"},"separation":{"ESTIMATED_STEMS"},
 "arrangement":{"ESTIMATED_STEM_ACTIVITY"},"vocal_pitch":{"UNVERIFIED_F0_CANDIDATE"},
 "asr":{"UNVERIFIED_SINGING_ASR_CANDIDATE"},
 "association":{"CHUNK_ASSOCIATION_ONLY","DEFERRED_MISSING_CANDIDATE_INPUT"},
}
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(",",":"))
def sha(b):return hashlib.sha256(b).hexdigest()
def kind(stage):
    if stage in ("asr_whisper","asr_omni"):return "asr"
    if stage in ("association_whisper","association_omni"):return "association"
    if stage in METHODS:return stage
    raise ValueError("unknown analysis stage")
def validate_overlay(d):
    if d.get("format")!="audio-kg-consumption-overlay/2" or d.get("status")!="CANDIDATE_RESEARCH_ONLY" or (d.get("base"),d.get("tree"))!=(BASE,TREE) or d.get("acceptedClaims")!=0:raise ValueError("overlay identity")
    c=d["claims"]
    if len(c)!=44 or len(d["packids"])!=19 or sum(len(x["cases"]) for x in c.values())!=128:raise ValueError("overlay bounds")
    active=set();done=set()
    def visit(i):
        if i in active:raise ValueError("dependency cycle")
        if i in done:return
        if i not in c:raise ValueError("dangling dependency")
        active.add(i);r=c[i]
        if r["claim"]["status"]!="CANDIDATE" or r["claim"]["id"]+"@"+str(r["claim"]["revision"])!=i or r["annotation"]["empirical_admission"]!="NONE":raise ValueError("claim identity")
        if sorted(e["to"] for e in r["required_edges"])!=r["requires"] or any(e["from"]!=i or e["type"]!="requires" for e in r["required_edges"]):raise ValueError("edge drift")
        if any(s["rights"]!="UNKNOWN_NO_IMPORT" for s in r["sources"].values()) or any(v["view"]["evidenceKind"]!="SYNTHETIC_EXPECTED_NOT_OBSERVED" for v in r["cases"]):raise ValueError("evidence boundary")
        for j in r["requires"]:visit(j)
        active.remove(i);done.add(i)
    for i in c:visit(i)
    for roots in d["policies"].values():
        if not roots or not set(roots)<=set(c):raise ValueError("invalid root")
    return d
def load():
    b=(HERE/"knowledge-consumption-overlay.json").read_bytes()
    if len(b)>8*1024**2 or sha(b)!=OVERLAY_SHA:raise ValueError("unapproved overlay bytes")
    d=validate_overlay(json.loads(b));d["sha256"]=sha(b);return d
def verified_reference(raw,reference_bytes,content_sha,language,stage,stage_identity):
    """An independent receipt must be explicitly pinned and bind actual reference bytes.
    No approved receipt exists in this preparation; no user-supplied verified label works.
    """
    if not isinstance(raw,bytes) or len(raw)>1024*1024 or sha(raw) not in APPROVED_REFERENCE_DIGESTS:return None
    if not isinstance(reference_bytes,bytes) or len(reference_bytes)>8*1024**2:return None
    try:
        r=json.loads(raw)
        fields={"format","status","content_sha","language","stage","stage_identity","reference_kind","reference_sha256","review_receipt","claim_refs","verified_vocal_mode","verified_tradition"}
        if set(r)!=fields or r["format"]!="audio-kg-independent-reference/1" or r["status"]!="INDEPENDENT_VERIFIED":return None
        if not all(isinstance(r[k],str) and HEX.fullmatch(r[k]) for k in ("content_sha","stage_identity","reference_sha256")):return None
        if (r["content_sha"],r["language"],r["stage"],r["stage_identity"],r["reference_kind"],r["reference_sha256"])!=(content_sha,language,stage,stage_identity,REFERENCE_KINDS[kind(stage)],sha(reference_bytes)):return None
        if not isinstance(r["review_receipt"],str) or not r["review_receipt"].strip():return None
        refs=r["claim_refs"]
        if not isinstance(refs,list) or not refs or not all(isinstance(i,str) for i in refs) or len(set(refs))!=len(refs):return None
        if r["verified_vocal_mode"] not in (None,"speech","singing") or r["verified_tradition"] not in (None,"MYANMAR_TRADITION_VERIFIED","OTHER_VERIFIED"):return None
        return r
    except (ValueError,KeyError,TypeError):return None
def reference_for(root,h,language,stage,identity):
    """Read only a local, bounded, independently approved receipt and its exact reference."""
    directory=root/"approved-references";stem=h+"."+stage+"."+identity
    p=directory/(stem+".json");q=directory/(stem+".reference")
    if not p.is_file() or p.is_symlink() or p.stat().st_size>1024*1024:return None
    b=p.read_bytes()
    if sha(b) not in APPROVED_REFERENCE_DIGESTS:return None
    if not q.is_file() or q.is_symlink() or q.stat().st_size>8*1024**2:return None
    data=q.read_bytes()
    r=verified_reference(b,data,h,language,stage,identity)
    return {"receipt_sha256":sha(b),"raw":b,"reference_bytes":data} if r else None
def applicability(bundle,profile,stage,h,identity,reference=None):
    """APPLICABLE is advisory suitability only, never truth or admission.
    Independently pinned evidence must name each claim and its required closure.
    """
    k=kind(stage);d=discover(bundle,k,profile["language"])
    r=verified_reference(reference.get("raw"),reference.get("reference_bytes"),h,profile["language"],stage,identity) if isinstance(reference,dict) else None
    states={};c=bundle["claims"]
    def walk(i):
        if i in states:return states[i]
        deps=[walk(j) for j in c[i]["requires"]]
        scope=c[i]["scope"]
        mode=scope["vocal_mode"]
        if d["claim_states"][i]=="NOT_APPLICABLE" or "NOT_APPLICABLE" in deps:state="NOT_APPLICABLE"
        elif r and ((mode is not None and r["verified_vocal_mode"] not in (None,mode)) or (scope["tradition"] is not None and r["verified_tradition"] not in (None,scope["tradition"]))):state="NOT_APPLICABLE"
        elif not r or i not in r["claim_refs"] or scope["usage"]=="COMPARATIVE_REFERENCE_ONLY" or (mode and r["verified_vocal_mode"]!=mode) or (scope["tradition"] and r["verified_tradition"]!=scope["tradition"]) or any(x!="APPLICABLE" for x in deps):state="INSUFFICIENT_EVIDENCE"
        else:state="APPLICABLE"
        states[i]=state;return state
    for i in d["claim_states"]:walk(i)
    return states
def validate_observation(name,payload,profile=None,duration=None,plan=None,source_meta=None):
    if not isinstance(payload,dict) or payload.get("status") not in STATUS[kind(name)]:raise ValueError("unexpected observation status")
    canonical(payload)
    return observation.validate(name,payload,profile,duration,plan,source_meta)
def from_db(db,h,measurements,profile=None,duration=None):
    """Rebind current in-process receipts to stored candidate observations, never independent truth."""
    if not isinstance(h,str) or not HEX.fullmatch(h):raise ValueError("invalid content identity")
    result={};meta=None
    for name,r in measurements.items():
        k=kind(name);i=r["identity"]
        if not isinstance(i,str) or not HEX.fullmatch(i):raise ValueError("invalid stage identity")
        from unified import identity
        p,inputs=integrity.read(db,h,name,i,identity)
        if canonical(p)!=canonical(r["payload"]):raise ValueError("measurement binding drift")
        if profile is not None and (inputs.get("knowledge_profile")!=profile or inputs.get("duration_s")!=duration):raise ValueError("measurement profile drift")
        if profile is not None or "knowledge_method" in inputs:
            current=observation.validate_source_meta(inputs.get("source_meta"),inputs.get("duration_s"))
            if meta is not None and meta!=current:raise ValueError("measurement source metadata drift")
            meta=current
        validate_observation(name,p,profile,duration,inputs.get("knowledge_method"),meta)
        observation.validate_cross(name,p,result)
        result[name]={"identity":i,"payload":p}
    return result
def finite(x):return type(x) in (float,int) and math.isfinite(x)
def association_inputs(pitch,asr):
    """Strict candidate evidence availability, not a voiced/lyric accuracy judgment."""
    f=pitch.get("frames");s=asr.get("segments")
    if not isinstance(f,list) or not isinstance(s,list):raise ValueError("missing candidate arrays")
    times=[]
    for v in f:
        if not isinstance(v,list) or len(v)!=3 or not all(finite(n) for n in v) or v[0]<0 or not 65<=v[1]<=1200 or v[2]<.005:raise ValueError("invalid pitch frame")
        times.append(v[0])
    spans=[]
    for v in s:
        if not isinstance(v,dict) or not isinstance(v.get("text"),str) or not finite(v.get("start")) or not finite(v.get("end")) or not 0<=v["start"]<=v["end"]:raise ValueError("invalid ASR segment")
        if v["text"].strip() and v["end"]>v["start"]:spans.append((v["start"],v["end"]))
    if not spans:return "NO_NONEMPTY_TRANSCRIPT"
    if not times:return "NO_PITCH_CANDIDATE_FRAMES"
    # Bounded sweep: sorted frames and segments, avoid quadratic scan.
    import bisect
    times.sort()
    if not any((i:=bisect.bisect_left(times,a))<len(times) and times[i]<b for a,b in spans):return "NO_TEXT_PITCH_OVERLAP"
    return None
def method_plan(bundle,profile,stage,mode,backends,observations):
    k=kind(stage);language=profile["language"]
    if language not in LANGS:raise ValueError("unsupported language")
    if mode not in ("cpu","gpu") or any(x not in ("omni","whisper") for x in backends) or not set(backends)<=set(profile["asr_backends"]):raise ValueError("unsupported plan")
    if k in ("asr","association"):
        backend=stage.split("_",1)[1]
        method,prereq=("pretrained_"+backend+"_candidate",("separation",)) if k=="asr" else ("text_chunk_pitch_association",("vocal_pitch","asr_"+backend))
        permitted=mode=="gpu" and backend in backends
    else:
        method,prereq=METHODS[k]
        permitted=k in ("acoustic","harmony_structure","production") or mode=="gpu"
    prior={}
    for name,r in observations.items():
        validate_observation(name,r['payload'],profile)
        observation.validate_cross(name,r['payload'],prior)
        prior[name]=r
    disc=discover(bundle,k,language)
    missing=[s for s in prereq if s not in observations]
    reason=None
    basis=METHOD_CONTRACTS[k]
    basis_available=all(i in disc["review_refs"] and bundle["claims"][i]["scope"]["usage"]=="REVIEW_GUIDANCE_ONLY" for i in basis)
    import language_profile as lp
    requested=profile.get('analysis_targets',{}).get(k,lp.ANALYSIS_TARGETS[k][0] if k in lp.ANALYSIS_TARGETS else 'bounded_candidate')
    supported=k not in lp.ANALYSIS_TARGETS or requested==lp.ANALYSIS_TARGETS[k][0]
    requested_plan=request_plan.plan(bundle,profile,mode,backends)
    explicit=requested_plan.get(k)
    if explicit and explicit['status']!='READY':route=explicit['status']
    elif not permitted:route="METHOD_NOT_ENABLED"
    elif not basis_available:route="NEED_SCOPE"
    elif not supported:route="NEED_UNSUPPORTED_TARGET"
    elif missing:route="NEED_PREREQUISITES"
    elif k=="harmony_structure" and observations["acoustic"]["payload"]["signal_quality"]=="NEAR_SILENCE":route="SKIP_KNOWN_SILENCE";reason="ACOUSTIC_NEAR_SILENCE"
    elif k=="association" and (reason:=association_inputs(observations["vocal_pitch"]["payload"],observations["asr_"+backend]["payload"])):route="DEFERRED_MISSING_CANDIDATE_INPUT"
    else:route="RUN_BOUNDED_CANDIDATE"
    found=for_rule(observations,stage,None,profile)
    requirements=[]
    for i in basis:
        contract=bundle['claims'][i]['semantic']['typed_contract']
        requirements.append({'claim':i,'role':contract['role'],'verification_route':'INDEPENDENT_REFERENCE_REQUIRED',
            'supplemental_actions':predicates.advice(contract,found,mode,backends,observations,language),'target_decisions':{g:targets.evaluate(bundle['claims'][i],g,found,language,disc['claim_states'].get(i,'NOT_APPLICABLE'),mode,backends) for g in ('COLLECT_CANDIDATE','VERIFY_TARGET')}})
    return {"stage":stage,"route":route,"requested_target":requested,"target_supported":supported,"candidate_collection_only":True,"knowledge_verification":"INSUFFICIENT_EVIDENCE","typed_requirements":requirements,"method_model":"WESTERN_12TET_TRIAD_CANDIDATE_ONLY" if k=="harmony_structure" else None,"method":method if route=="RUN_BOUNDED_CANDIDATE" else None,"missing_observations":missing,"reason":reason,
            "knowledge_basis":list(basis),"required_observations":list(prereq),"output_statuses":sorted(STATUS[k]),"reference_needed":REFERENCE_KINDS[k],"reference_verified":False,"acceptedClaims":0,
            "execution_authorized_by_knowledge":False,"discovery":disc}
def review(bundle,profile,observations,plans,content_sha=None,references=None,mode="cpu",backends=()):
    references=references or {}
    if references or APPROVED_REFERENCE_DIGESTS:raise RuntimeError("R3_FINE_GRAINED_REFERENCE_ADMISSION_REQUIRED")
    prior={}
    for n,r in observations.items():
        validate_observation(n,r['payload'],profile)
        observation.validate_cross(n,r['payload'],prior)
        prior[n]=r
    rules=[]
    for task in ["corpus",*observations]:
        found=for_rule(observations,task,content_sha,profile)
        k="corpus" if task=="corpus" else kind(task);d=discover(bundle,k,profile["language"])
        refs=d["review_refs"]
        ref=references.get(task)
        verified=bool(ref and task!="corpus" and verified_reference(ref.get("raw"),ref.get("reference_bytes"),content_sha,profile["language"],task,observations[task]["identity"]))
        states=d["claim_states"] if task=="corpus" else applicability(bundle,profile,task,content_sha,observations[task]["identity"],ref)
        refs=[i for i in refs if states[i]!="NOT_APPLICABLE"]
        rules.append({"policy":k,"observation_stage":None if task=="corpus" else task,
          "stage_identity":None if task=="corpus" else observations[task]["identity"],
          "claim_states":states,"rejected_roots":d["rejected_roots"],
          "review_refs":refs,"claim_conditions":[{"ref":i,"condition":bundle["claims"][i]["context"]["condition"],"limits":bundle["claims"][i]["claim"]["limits"],"source_refs":sorted(bundle["claims"][i]["sources"]),"usage":bundle["claims"][i]["scope"]["usage"],"structured":claim_conditions(bundle["claims"][i],found),"decision":predicates.decide(bundle["claims"][i],found,mode,backends,states[i], [n for n in observations if not task.startswith(("asr_","association_")) or not n.startswith(("asr_","association_")) or n.split("_",1)[1]==task.split("_",1)[1]],profile["language"])} for i in refs],
          "reference_needed":REFERENCE_KINDS[k],"reference_verified":verified,"reference_receipt_sha256":sha(ref["raw"]) if verified else None})
    return {"status":"CANDIDATE_KG_GUIDED_REVIEW_REQUIRED","requested_targets":request_plan.results(bundle,profile,mode,backends,observations,plans,content_sha),"language":profile["language"],"namespace":profile["namespace"],"culture_declared":profile["culture"],"kg_sha256":bundle["sha256"],"kg_base":bundle["base"],"review_rules":rules,"method_plans":plans,"acceptedClaims":0,"unresolved":(["NO_INDEPENDENT_REFERENCE"] if not any(r["reference_verified"] for r in rules) else ["REFERENCE_COVERAGE_PARTIAL_OR_UNASSESSED"])+["NO_FORCED_ALIGNMENT","CULTURE_AND_RIGHTS_UNVERIFIED"],"prohibited_inference":["NO_AUTOMATIC_KNOWLEDGE_ADMISSION","NO_TRAINING_OR_PUBLIC_EXPORT_AUTHORIZATION"]}
