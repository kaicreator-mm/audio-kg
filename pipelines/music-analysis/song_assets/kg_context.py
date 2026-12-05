"""Select bounded advisory KG context for real SAP evidence, without claim admission.

Reuse the existing pinned 44-claim runtime overlay and its discovery/closure.
Context is separate from song evidence; synthetic examples are not observations.
"""
import sap
from knowledge_consumption import runtime,discovery

MAX_CONTEXT_BYTES=24576
# Priority is tied to evidence actually present and the current review task.
# A whole dependency closure is included or deferred, never silently truncated.
GROUPS=(
 ("production",("quality",),("K09-CL-MP16@1","K09-CL-MP40@1")),
 ("harmony_structure",("chords","accompaniment-harmony"),("K10-CL-EV07@1","K01-CL-05-05-01@1")),
 ("association",("lyrics","vocal-note-runs"),("K13-CL-LA13@1","K05-CL-VS21@1","K10-CL-EV12@1")),
 ("arrangement",("activity","stem-activity"),("K03-CL-AR23@1","K10-CL-EV11@1")),
 ("vocal_pitch",("pitch","notes"),("K09-CL-MP08@1","K10-CL-EV03@1")),
)
RULES=[
 "Keep KG guidance separate from actual song evidence; cite only supplied song cards in schema evidence fields. KG IDs may appear in explanation, not as invented song artifact locators.",
 "Integrated LUFS, sample peak, true peak and LRA are distinct. Positive decoded dBTP is a peak-risk observation, not positive headroom. Crest factor (peak/RMS) is not remaining headroom or transient quality. Do not infer mastering intent, clipping before decoding, or artistic quality from these metrics alone.",
 "Use comparative descriptions with explicit measured quantities and interval; avoid universal aesthetic labels for LRA/dynamics. A processing limitation is not a defect of the composition.",
 "Synthetic examples and comparative speech/language studies are not song observations. Unknown tradition, voicing, lexical tone, lyrics and alignment remain unknown. Use language-specific fit requirements, not a claimed verified translation."
]

def _claim(bundle,i,state):
    x=bundle["claims"][i];c=x["claim"]
    # Preserve exact source identity, grade, version, rights and locator; no
    # source text import. Include only one forward negative witness per claim.
    sources={k:{**{z:v[z] for z in ("id","revision","title","uri","version","grade","rights")},"anchor":{z:v["anchor"][z] for z in ("commit","blob","file","line")}}
             for k,v in sorted(x["sources"].items())}
    neg=next((v["view"] for v in x["cases"] if v["view"]["direction"]=="FORWARD" and v["view"]["polarity"]=="NEGATIVE"),None)
    case=None if neg is None else {k:neg[k] for k in ("id","revision","question","explanation","limits","evidenceKind")}
    return sources,{"id":i,"kind":c["kind"],"statement":c["statement"],"limits":c["limits"],
            "state":state,"scope":x["scope"],"requires":x["requires"],
            "condition":x["context"]["condition"],"reference_conditions":x["semantic"]["reference_conditions"],
            "sources":sorted(sources),"evidence":[{"id":v["id"],"revision":v["revision"],"kind":v["kind"],"anchor":{k:v["anchor"][k] for k in ("commit","blob","file","line")},"sources":v["sources"],"limits":v["limits"]} for v in x["evidence"]],
            "negative_case":case}

def select(evidence,*,max_bytes=MAX_CONTEXT_BYTES):
    sap.need(type(max_bytes) is int and 4096<=max_bytes<=MAX_CONTEXT_BYTES,"knowledge context budget")
    lang=evidence.get("source_language")
    sap.need(lang in ("my","zh","en","ja"),"declared supported source language required")
    bundle=runtime.load()
    cards=evidence["cards"];available={v["artifact_id"] for v in cards}
    context={"format":"sap-kg-advisory-context/1","content_sha256":evidence["content_sha256"],"evidence_sha256":sap.digest(sap.canonical(evidence)),
             "overlay_sha256":bundle["sha256"],"overlay_base":bundle["base"],"overlay_tree":bundle["tree"],"source_language":lang,
             "tradition":None,"scope":"REVIEW_GUIDANCE_ONLY_NOT_SONG_TRUTH","acceptedClaims":0,
             "rules":RULES,"groups":[],"claims":{},"sources":{},"deferred":[]}
    # First attempt one root per relevant group, then second roots. Root order
    # is deliberately stable; use existing discover to reject cross-scope refs.
    for rank in range(max(len(g[2]) for g in GROUPS)):
        for task,artifacts,roots in GROUPS:
            if rank>=len(roots) or not available.intersection(artifacts):continue
            i=roots[rank]
            d=discovery.discover(bundle,task,lang)
            if i not in d["review_refs"]:
                context["deferred"].append({"task":task,"root":i,"reason":"OUT_OF_SCOPE"});continue
            q=discovery.resolve_roots(bundle,[i],lang)
            if i not in q["review_refs"]:
                context["deferred"].append({"task":task,"root":i,"reason":"OUT_OF_SCOPE"});continue
            claims={};sources={}
            for j in q["review_refs"]:
                sc,cl=_claim(bundle,j,q["claim_states"][j]);claims[j]=cl
                for key,value in sc.items():
                    sap.need(key not in sources or sources[key]==value,"source identity drift")
                    sap.need(key not in context["sources"] or context["sources"][key]==value,"source identity drift")
                    sources[key]=value
            group={"task":task,"root":i,"refs":q["review_refs"],"song_artifacts":sorted(available.intersection(artifacts))}
            trial=dict(context,groups=context["groups"]+[group],claims=context["claims"]|claims,sources=context["sources"]|sources)
            # Reserve a small space for the bounded deferred-root accounting.
            if len(sap.canonical(trial))>max_bytes-1024:
                context["deferred"].append({"task":task,"root":i,"reason":"BUDGET"});continue
            context=trial
    sap.need(bool(context["groups"]) and len(sap.canonical(context))<=max_bytes,"no bounded KG context")
    sap.need(all(set(x["requires"])<=set(context["claims"]) for x in context["claims"].values()),"KG closure")
    return context
