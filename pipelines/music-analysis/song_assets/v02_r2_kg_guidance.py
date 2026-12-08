"""R2 B02: bounded candidate KG guidance, never song facts or permissions."""
from knowledge_consumption import runtime,discovery
from knowledge_consumption.compile_overlay import LANGS

# Narrow explicit roots, not an entire KG dump. Coverage gaps are intentional.
ROOTS={
 "composition":("K02-CL-CO-04@1","K16-CL-MU03@1"),
 "harmony":("K01-CL-05-11-01@1","K01-CL-05-05-01@1","K10-CL-EV07@1"),
 "rhythm":("K07-CL-AC32@1",),
 "lyrics":("K05-CL-VS19@1","K10-CL-EV12@1","K10-CL-EV17@1"),
 "lyric_melody":("K05-CL-VS21@1","K02-CL-CO-35@1","K10-CL-EV12@1"),
 "vocal":("K05-CL-VS20@1","K10-CL-EV03@1","K09-CL-MP08@1"),
 "arrangement":("K03-CL-AR23@1","K10-CL-EV11@1","K08-CL-DA22@1"),
 "structure":("K07-CL-AC32@1","K16-CL-MU03@1"),
 "production":("K09-CL-MP16@1","K09-CL-MP40@1"),
 "style":("K16-CL-MU16@1","K17-CL-MC22@1"),
 "overall":("K02-CL-CO-04@1","K17-CL-MC22@1")}
MY_EXTRA={"harmony":("K16-CL-MU22@1",),"lyric_melody":("K13-CL-LA03@1","K13-CL-LA13@1","K02-CL-CO-36@1"),"lyrics":("K13-CL-LA11@1",)}
GAPS={"composition":"No verified compositional merit or influence.",
 "harmony":"No independent chord/key/function truth.","rhythm":"Only windowing caution; no meter/beat-specific qualified rule in this selection.",
 "lyrics":"No independent transcription or pronunciation truth.","lyric_melody":"No independently aligned syllables or lexical-tone truth.",
 "vocal":"No performer identity or physiological inference.","arrangement":"No independent instruments/voicings or clean-stem truth.",
 "structure":"Only context/window/similarity cautions, not verified sections or form.",
 "production":"No mastering compliance or aesthetic quality truth.","style":"No confirmed cultural identity, period, or genre.",
 "overall":"No universal aesthetics or objective quality ranking."}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def retrieve(dimension,language=None,*,max_claims=12,focus_roots=None):
    need(dimension in ROOTS and language in [None]+LANGS,"unsupported dimension/language")
    need(type(max_claims) is int and 1<=max_claims<=12,"claim budget")
    bundle=runtime.load()
    roots=list(ROOTS[dimension])+list(MY_EXTRA.get(dimension,())) if language=="my" else list(ROOTS[dimension])
    if focus_roots is not None:
        allowed=set(ROOTS[dimension])|set(MY_EXTRA.get(dimension,()))
        need(isinstance(focus_roots,(tuple,list)) and bool(focus_roots) and all(isinstance(k,str) for k in focus_roots) and len(set(focus_roots))==len(focus_roots) and set(focus_roots)<=allowed,"focus roots outside dimension")
        roots=list(focus_roots)
    claims=bundle["claims"];visible=None
    for lang in ([language] if language is not None else LANGS):
        x=discovery.resolve_roots(bundle,roots,lang)
        v=set(x["review_refs"])
        need(all(x["claim_states"][k]=="INSUFFICIENT_EVIDENCE" for k in v),"unexpected claim qualification")
        visible=v if visible is None else visible&v
    # No inferred tradition or vocal mode. Preserve scope and explicit missing conditions.
    def closure(k):return {k}|set().union(*(closure(p) for p in claims[k]["requires"]))
    chosen=set();skipped=[]
    for root in roots:
        s=closure(root)
        if not s<=visible:skipped.append({"root":root,"reason":"LANGUAGE_OR_DEPENDENCY_NOT_APPLICABLE"});continue
        if len(chosen|s)>max_claims:skipped.append({"root":root,"reason":"BUDGET_WHOLE_CLOSURE"});continue
        chosen|=s
    rows=[]
    for k in sorted(chosen):
        c=claims[k]
        need(c["claim"]["status"]=="CANDIDATE" and set(c["requires"])<=chosen,"closure/state")
        examples=[]
        for pol in ("POSITIVE","NEGATIVE"):
            v=next((a["view"] for a in c["cases"] if a["view"]["direction"]=="FORWARD" and a["view"]["polarity"]==pol),None)
            if v is not None:
                need(v["evidenceKind"]=="SYNTHETIC_EXPECTED_NOT_OBSERVED","case provenance")
                examples.append({"case_ref":v["id"]+"@"+str(v["revision"]),"polarity":pol,
                   "question":v["question"],"explanation":v["explanation"],"limits":v["limits"],"evidence_kind":v["evidenceKind"]})
        rows.append({"claim_ref":k,"statement":c["claim"]["statement"],"condition":c["context"]["condition"],
           "limits":c["claim"]["limits"],"scope":c["scope"],"requires":c["requires"],"state":"INSUFFICIENT_EVIDENCE",
           "source_refs":[{"ref":s,"title":v["title"],"locator":v["locator"],"grade":v["grade"],"rights":v["rights"]} for s,v in sorted(c["sources"].items())],
           "cases":examples})
    return {"format":"audio-kg-r2-kg-guidance/1","dimension":dimension,"language":language,
       "overlay_sha256":bundle["sha256"],"status":"ADVISORY_CANDIDATE" if rows else "NO_APPLICABLE_GUIDANCE",
       "claims":rows,"skipped":skipped,"gap":GAPS[dimension],"dispatch_authorized":False,"acceptedClaims":0}
