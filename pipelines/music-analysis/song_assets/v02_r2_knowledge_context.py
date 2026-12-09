"""R2 B02: evidence-conditioned advisory KG retrieval, never song truth."""
import hashlib
import json
import math
from knowledge_consumption import runtime, discovery
from kg_context import _claim, RULES
from r03q_combined import DIMENSIONS

# Each tuple: any eligible evidence keys, then specific existing KG roots.
# Missing dimensions remain explicit. Technical candidates only permit guidance.
POLICY={
    "composition": (("notes","chords","relations"),("K02-CL-CO-04@1","K01-CL-02-06-01@1")),
    "harmony": (("chords",),("K10-CL-EV07@1","K01-CL-05-11-01@1","K01-CL-05-05-01@1")),
    "rhythm": (("beats",),("K07-CL-AC32@1","K10-CL-EV10@1")),
    "lyrics": (("lyrics",),("K10-CL-EV12@1","K05-CL-VS19@1","K13-CL-LA11@1")),
    "lyric_melody": (("lyric_alignment",),("K13-CL-LA13@1","K05-CL-VS21@1","K02-CL-CO-35@1")),
    "vocal": (("notes","stems"),("K10-CL-EV03@1","K05-CL-VS20@1","K09-CL-MP08@1")),
    "arrangement": (("stems","chords"),("K03-CL-AR23@1","K10-CL-EV11@1","K08-CL-DA22@1")),
    "structure": (("relations",),("K07-CL-AC32@1","K02-CL-CO-04@1")),
    "production": (("acoustics",),("K09-CL-MP16@1","K09-CL-MP40@1")),
    "style": (("relations","stems"),("K16-CL-MU03@1","K16-CL-MU16@1","K17-CL-MC22@1")),
    "overall": (("clock",),("K15-CL-GV21@1","K09-CL-MP25@1")),
}
KNOWN_KEYS={k for keys,_ in POLICY.values() for k in keys}
ALLOWED={"MEASURED","CANDIDATE","CANDIDATE_OR_ABSTAIN","TECHNICAL_ESTIMATES_ONLY"}
LANGS=("my","zh","en","ja")
MAX_BYTES=24576
def canonical(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def sha(b):
    return hashlib.sha256(b).hexdigest()
def hex64(x):
    return isinstance(x,str) and len(x)==64 and all(c in "0123456789abcdef" for c in x)
def require(ok,message):
    if not ok: raise ValueError(message)

def select(*,source_sha256,evidence_sha256,evidence_states,language=None,tradition=None,max_bytes=MAX_BYTES,supplement_pins=None):
    require(hex64(source_sha256) and hex64(evidence_sha256),"source/evidence identity")
    require(type(max_bytes) is int and 4096<=max_bytes<=MAX_BYTES,"context budget")
    require(language is None or language in LANGS,"unsupported language")
    require(tradition is None or tradition in ("MYANMAR_TRADITION_VERIFIED","OTHER_VERIFIED"),"unknown tradition")
    require(set(evidence_states)<=KNOWN_KEYS and all(v in ALLOWED|{"ABSTAIN","NOT_RUN","UNKNOWN"} for v in evidence_states.values()),"evidence states")
    require(set(POLICY)==set(DIMENSIONS),"dimension drift")
    pins={} if supplement_pins is None else supplement_pins
    require(isinstance(pins,dict) and (not pins or set(pins)=={"acoustics_sha256","acoustics_receipt_sha256"}) and all(hex64(v) for v in pins.values()),"supplement pins")
    require(not pins or evidence_states.get("acoustics")=="MEASURED","supplement state")
    d=runtime.load()
    context={"format":"audio-kg-v02-r2-advisory-context/1","source_sha256":source_sha256,
             "evidence_sha256":evidence_sha256,"supplement_pins":pins,"overlay_sha256":d["sha256"],"language":language,
             "tradition":tradition,"scope":"REVIEW_GUIDANCE_ONLY_NOT_SONG_TRUTH","rules":RULES,
             "dimensions":{},"claims":{},"sources":{},"acceptedClaims":0,"dispatch_authorized":False}
    for dim in DIMENSIONS:
        keys,roots=POLICY[dim]
        actual=[k for k in keys if evidence_states.get(k) in ALLOWED]
        context["dimensions"][dim]={"state":"NO_ELIGIBLE_EVIDENCE" if not actual else "NO_APPLICABLE_CONTEXT",
                                    "evidence":actual,"roots":[],"deferred":[]}
    # Pre-register all root dispositions; reserve their actual bytes, not a guessed buffer.
    candidates={}
    for dim in DIMENSIONS:
        row=context["dimensions"][dim]
        if not row["evidence"]: continue
        for rank,root in enumerate(POLICY[dim][1]):
            results=[discovery.resolve_roots(d,[root],lang,tradition) for lang in ([language] if language else LANGS)]
            refs=results[0]["review_refs"]
            if not refs or any(r["review_refs"]!=refs for r in results):
                row["deferred"].append({"root":root,"reason":"LANGUAGE_OR_SCOPE"});continue
            if any(d["claims"][i]["scope"]["tradition"] is not None and tradition is None for i in refs):
                row["deferred"].append({"root":root,"reason":"TRADITION_UNKNOWN"});continue
            claims={};sources={}
            for i in refs:
                sc,cl=_claim(d,i,results[0]["claim_states"][i]);claims[i]=cl
                for k,v in sc.items():
                    require(k not in sources or sources[k]==v,"source drift")
                    sources[k]=v
            row["deferred"].append({"root":root,"reason":"BUDGET"})
            row["state"]="DEFERRED_BUDGET"
            candidates[dim,root]=(rank,refs,claims,sources)
    require(len(canonical(context))<=max_bytes,"context budget exhausted")
    # Coverage first. Favor measured production evidence for one root, then choose
    # the least additional bytes per currently uncovered dimension; reuse roots
    # already included by other dimensions, before spending on redundant depth.
    def proposed(dim,root,entry):
        _,refs,claims,sources=entry
        for k,v in sources.items():
            require(k not in context["sources"] or context["sources"][k]==v,"source drift")
        row=context["dimensions"][dim]
        newrow=dict(row,state="ADVISORY",roots=row["roots"]+[{"root":root,"refs":refs}],
                    deferred=[x for x in row["deferred"] if x["root"]!=root])
        return dict(context,dimensions=context["dimensions"]|{dim:newrow},
                    claims=context["claims"]|claims,sources=context["sources"]|sources)
    while candidates:
        choices=[]
        size=len(canonical(context))
        for (dim,root),entry in candidates.items():
            trial=proposed(dim,root,entry)
            n=len(canonical(trial))
            if n>max_bytes:continue
            covered=context["dimensions"][dim]["state"]=="ADVISORY"
            priority=0 if dim=="production" and not covered and evidence_states.get("acoustics")=="MEASURED" else 1
            choices.append(((covered,priority,n-size,entry[0],DIMENSIONS.index(dim),root),dim,root,trial))
        if not choices:break
        _,dim,root,context=min(choices,key=lambda x:x[0])
        del candidates[dim,root]
    for row in context["dimensions"].values():
        if row["state"]=="NO_APPLICABLE_CONTEXT" and any(x["reason"]=="BUDGET" for x in row["deferred"]):
            row["state"]="DEFERRED_BUDGET"
    require(len(canonical(context))<=max_bytes,"context budget exhausted")
    require(all(set(x["requires"])<=set(context["claims"]) for x in context["claims"].values()),"closure")
    return context

def pilot_context(evidence_raw,manifest_raw,*,expected_manifest_sha256,max_bytes=MAX_BYTES,
                  acoustics_raw=None,acoustics_receipt_raw=None,expected_acoustics_receipt_sha256=None):
    """Retained staging input only. No access to Gemini's return or new audio."""
    require(sha(manifest_raw)==expected_manifest_sha256,"manifest drift")
    e=json.loads(evidence_raw);m=json.loads(manifest_raw)
    files=[f for f in m["files"] if f["name"]=="01_EVIDENCE.json"]
    require(len(files)==1 and files[0]["sha256"]==sha(evidence_raw) and files[0]["bytes"]==len(evidence_raw),"evidence drift")
    identity=e["identity"];source=identity["source_sha256"]
    require(identity==m["pilot"] and source==m["source_match"]["local_sha256"] and m["acceptedClaims"]==0,"pilot identity")
    s=e["summary"]
    states={}
    for key,field in (("beats","E_BEATS"),("chords","E_CHORDS"),("notes","E_NOTES"),("stems","E_STEM"),("clock","E_CLOCK")):
        state=s.get(field,{}).get("state")
        if state in ALLOWED:states[key]=state
    if s.get("E_REL",{}).get("intervals",0)>0:states["relations"]="CANDIDATE"
    pins={}
    supplied=(acoustics_raw,acoustics_receipt_raw,expected_acoustics_receipt_sha256)
    if any(x is not None for x in supplied):
        require(all(x is not None for x in supplied),"incomplete acoustics binding")
        require(sha(acoustics_receipt_raw)==expected_acoustics_receipt_sha256,"acoustics receipt drift")
        a=json.loads(acoustics_raw);r=json.loads(acoustics_receipt_raw)
        require(r["format"]=="audio-kg-pilot01-local-evaluation/1" and r["pilot_id"]==identity["pilot_id"] and
                r["acceptedClaims"]==0 and r["canonical_sap_modified"] is False and
                r["independent_accuracy"]=="NOT_ASSESSED","acoustics receipt scope")
        require(r["files"]["06_MEASURED_ACOUSTICS.json"]==sha(acoustics_raw),"acoustics bytes drift")
        require(a["format"]=="audio-kg-pilot-measured-acoustics/1" and a["source_sha256"]==source and
                a["clock"]==identity["native_clock"] and hex64(a["pcm_sha256"]),"acoustics source/clock")
        metrics=("integrated_lufs","true_peak_dbtp","sample_peak_dbfs","lra_lu","crest_db","rms_dbfs")
        require(all(type(a.get(k)) in (int,float) and math.isfinite(a[k]) and k in r["measurements"] for k in metrics)
                and all(k in a and a[k]==v for k,v in r["measurements"].items()),"acoustics measurements")
        pins={"acoustics_sha256":sha(acoustics_raw),"acoustics_receipt_sha256":sha(acoustics_receipt_raw)}
        states["acoustics"]="MEASURED"
    # Source language is absent from this frozen manifest. Do not infer from path or return.
    return select(source_sha256=source,evidence_sha256=sha(evidence_raw),evidence_states=states,
                  language=None,max_bytes=max_bytes,supplement_pins=pins)
