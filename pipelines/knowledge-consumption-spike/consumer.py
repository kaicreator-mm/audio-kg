"""Bounded deterministic *advisory* discovery and method planning. No execution."""
LANG={"my","zh","en","ja"}
# Conservative whole-claim restrictions, not statements about all underlying facts.
SPECIAL={
 "K13-CL-LA02@1":("my","speech",None),
 "K13-CL-LA03@1":("my","singing","my_historical_traditional"),
 "K13-CL-LA11@1":("my",None,None),
 "K13-CL-LA13@1":("my",None,None),
 "K02-CL-CO-36@1":("my","singing","my_historical_traditional"),
 "K16-CL-MU22@1":("my",None,"my_historical_traditional"),
}
# These are curated *method candidates*, not inferred capability or authority.
METHODS={
 "pitch":("vocal_pitch","yin_f0",("separation",),"voicing_pitch_reference"),
 "lyrics":("asr","asr_backend",("separation",),"independent_text_reference"),
 "lyric_pitch":("association","chunk_pitch_association",("vocal_pitch","asr"),"independent_alignment_reference"),
 "harmony":("harmony_structure","chroma_triad",("acoustic",),"chord_reference"),
 "mix":("production","dynamic_proxy",("acoustic",),"calibrated_reference"),
 "stems":("separation","htdemucs",("acoustic",),"clean_stem_reference"),
}
def validate_graph(bundle):
    c=bundle["claims"];done=set();active=set()
    def walk(i):
        if i in active:raise ValueError("dependency cycle")
        if i in done:return
        if i not in c:raise ValueError("dangling dependency")
        active.add(i)
        for e in c[i]["requires"]:
            if e["from"]!=i or e["type"]!="requires":raise ValueError("edge drift")
            walk(e["to"])
        active.remove(i);done.add(i)
    for i in c:walk(i)
def applicable(bundle,rid,facts):
    # All results are about advisory relevance. No predicate here accepts a fact.
    if facts.get("language") not in LANG:return "INSUFFICIENT_EVIDENCE"
    if rid in SPECIAL:
        l,v,t=SPECIAL[rid]
        if facts["language"]!=l:return "OUT_OF_SCOPE"
        for k,w in (("verified_vocal_mode",v),("verified_tradition",t)):
            if w is None:continue
            x=facts.get(k)
            if x is None:return "INSUFFICIENT_EVIDENCE"
            if x!=w:return "OUT_OF_SCOPE"
    return "ADVISORY_ONLY"
def discover(bundle,task,facts):
    validate_graph(bundle)
    if task not in METHODS:raise ValueError("unknown task")
    policy=METHODS[task][0];out={}
    def walk(i):
        if i in out:return out[i]
        own=applicable(bundle,i,facts)
        dep={e["to"]:walk(e["to"]) for e in bundle["claims"][i]["requires"]}
        # Required dependencies never silently skipped or reclassified.
        effective="OUT_OF_SCOPE" if own=="OUT_OF_SCOPE" or "OUT_OF_SCOPE" in dep.values() else "INSUFFICIENT_EVIDENCE" if own=="INSUFFICIENT_EVIDENCE" or "INSUFFICIENT_EVIDENCE" in dep.values() else "ADVISORY_ONLY"
        out[i]=effective;return effective
    roots=bundle["policy"][policy]["roots"]
    for i in roots:walk(i)
    return {"roots":{i:out[i] for i in roots},"closure":out}
def plan(bundle,task,facts,observations,tools,reference_kinds=()):
    discovery=discover(bundle,task,facts)
    stage,tool,prereq,ref=METHODS[task]
    missing=sorted(set(prereq)-set(observations))
    # Restricted roots don't prevent unrelated candidate measurement; they cannot be selected as premises.
    usable=sorted(i for i,s in discovery["roots"].items() if s=="ADVISORY_ONLY")
    if facts.get("language") not in LANG:route="NEED_SCOPE"
    elif not usable:route="NEED_SCOPE"
    elif stage in observations:route="REVIEW_EXISTING_CANDIDATE"
    elif missing:route="NEED_PREREQUISITES"
    elif tool not in tools:route="NEED_TOOL"
    else:route="PROPOSE_CANDIDATE_MEASUREMENT"
    # Caller-provided reference labels are unverified. No elevation from presence.
    return {"route":route,"task":task,"candidate_method":tool if route=="PROPOSE_CANDIDATE_MEASUREMENT" else None,"missing_observations":missing,"reference_needed":ref,"reference_label_present":ref in reference_kinds,"reference_verified":False,"discovery":discovery,"eligible_advisory_roots":usable,"execution_authorized":False,"acceptedClaims":0}
