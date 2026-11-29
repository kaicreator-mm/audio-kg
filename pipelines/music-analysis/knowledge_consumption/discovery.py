"""Read-only experimental selector. No fact admission, executable dispatch, or self-attested evidence."""
from .compile_overlay import LANGS
METHODS={
 "corpus":("inventory_and_identity","verified_corpus_scope"),
 "acoustic":("spectral_and_periodicity_candidates","independent_acoustic_reference"),
 "harmony_structure":("chroma_triad_candidates","independent_chord_and_tuning_reference"),
 "production":("stereo_and_dynamics_proxies","calibrated_measurement_reference"),
 "separation":("htdemucs_estimated_stems","clean_stem_or_authorized_listening_reference"),
 "arrangement":("stem_activity_proxy","instrument_and_voicing_reference"),
 "vocal_pitch":("yin_pitch_candidate","voicing_and_pitch_reference"),
 "asr":("compare_pretrained_asr_candidates","independent_text_reference"),
 "association":("text_chunk_pitch_association","independent_syllable_and_time_reference"),
}
def discover(d,task,language,tradition=None):
    if d["format"]!="audio-kg-consumption-overlay/2" or d["acceptedClaims"]!=0:raise ValueError("overlay identity")
    if task not in METHODS or language not in LANGS:raise ValueError("unsupported task or language")
    if tradition not in (None,"MYANMAR_TRADITION_VERIFIED","OTHER_VERIFIED"):raise ValueError("unknown tradition")
    c=d["claims"];roots=list(d["policies"][task])
    if task=="association" and language=="my":roots+=d["policies"]["association_my"]
    out=resolve_roots(d,roots,language,tradition)
    method,need=METHODS[task]
    return out|{"task":task,"language":language,"status":"REVIEW_REQUIRED","method_candidate":method,
            "missing_evidence":[need],"next_action":"REQUEST_INDEPENDENT_REFERENCE",
            "dispatch_authorized":False,"acceptedClaims":0}

def resolve_roots(d,roots,language,tradition=None):
    if d["format"]!="audio-kg-consumption-overlay/2" or d["acceptedClaims"]!=0 or language not in LANGS:raise ValueError("overlay or language")
    if tradition not in (None,"MYANMAR_TRADITION_VERIFIED","OTHER_VERIFIED"):raise ValueError("unknown tradition")
    c=d["claims"]
    # Evaluate all dependencies including those of rejected roots, with explicit cycle detection.
    results={};active=set()
    def walk(i):
        if i in active:raise ValueError("dependency cycle")
        if i in results:return results[i]
        if i not in c:raise ValueError("dangling dependency")
        active.add(i);s=c[i]["scope"];deps=[walk(j) for j in c[i]["requires"]]
        if language not in s["languages"] or any(x=="NOT_APPLICABLE" for x in deps):
            result="NOT_APPLICABLE"
        elif s["tradition"] is not None and tradition not in (None,s["tradition"]):
            result="NOT_APPLICABLE"
        else:
            # No trusted independent observation/admission interface in this spike.
            # Explicitly never upgrades caller assertions or candidate cases to facts.
            result="INSUFFICIENT_EVIDENCE"
        active.remove(i);results[i]=result;return result
    for i in roots:walk(i)
    visible=set()
    def retain(i):
        if i in visible or results[i]=="NOT_APPLICABLE":return
        visible.add(i)
        for j in c[i]["requires"]:retain(j)
    for i in roots:retain(i)
    visible=sorted(visible)
    blocked=sorted(i for i in roots if results[i]=="NOT_APPLICABLE")
    return {"claim_states":results,"review_refs":visible,"rejected_roots":blocked}
