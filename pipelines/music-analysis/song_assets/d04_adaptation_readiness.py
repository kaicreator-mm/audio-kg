"""Conditional audition/readiness cards, not canonical creative plans."""
import json,math
import sap

def bounds(iv,N):
    return isinstance(iv,list) and len(iv)==2 and all(type(x)is int for x in iv) and 0<=iv[0]<iv[1]<=N

def note_summary(notes,N):
    good=[]
    for x in notes:
        iv=[x["start_frame"],x["end_frame"]]
        sap.need(bounds(iv,N) and x["track"]=="vocals" and x["state"]=="CANDIDATE","note candidate support")
        m=x["value"]["midi"]
        sap.need(type(m) is int and 0<=m<=127,"MIDI candidate")
        good.append((m,iv[1]-iv[0],x))
    if not good:return None
    ordered=sorted(good,key=lambda x:x[0]);total=sum(x[1] for x in ordered)
    def q(p):
        acc=0
        for m,d,_ in ordered:
            acc+=d
            if acc>=p*total:return m
    lo,hi=q(.05),q(.95)
    # A concrete candidate for checking the upper tessitura, not a phrase label.
    witness=max((x for x in good if x[0]>=hi),key=lambda x:(x[1],-x[2]["start_frame"]))[2]
    return dict(note_count=len(good),duration_weighted_midi_p05=lo,duration_weighted_midi_p95=hi,observed_min=ordered[0][0],observed_max=ordered[-1][0],candidate_duration_frames=total,witness_event_id=witness["id"],witness_interval=[witness["start_frame"],witness["end_frame"]])

def cards(profile,notes_raw,notes_sha,supp_raw,supp_sha,*,authorize):
    p=dict(profile);h=p.pop("profile_sha256")
    sap.need(h==sap.digest(sap.canonical(p)) and p["acceptedClaims"]==0 and p["rights"]=="UNKNOWN","profile pin")
    a=p["anchor"];N=p["clock"]["frame_count"]
    sap.need(sap.digest(notes_raw)==notes_sha and sap.digest(supp_raw)==supp_sha and authorize(a,h,notes_sha,supp_sha) is True,"evidence authority")
    s=json.loads(supp_raw);v=dict(s);sh=v.pop("view_sha256")
    sap.need(sh==sap.digest(sap.canonical(v)) and s["anchor"]==a and s["base_profile_sha256"]==h and s["clock"]==p["clock"] and s["canonical_sections"]=="NOT_RUN" and s["acceptedClaims"]==0,"supplement binding")
    sap.need(p["roles"]["notes"]["status"]=="PARTIAL" and p["roles"]["adaptation"]["status"]=="NOT_RUN","role scope")
    out=[]
    ns=note_summary([json.loads(x) for x in notes_raw.splitlines()],N)
    if ns:
        out.append(dict(kind="VOCAL_RANGE_AUDITION",state="NEEDS_TARGET_SINGER_AND_LISTENING",evidence_sha256=notes_sha,observation=ns,native_intervals=[ns["witness_interval"]],action="Check candidate upper register against actual singer comfortable range; compare unchanged key and feasible alternatives only after listening.",preserve="Intended melody and phrasing after verification",risk="Estimated vocals may contain bleed/octave errors; quantiles are duration-weighted candidate notes, not verified singer range.",target_transposition_semitones=None))
    pairs=s["recurrence_pairs"]
    for x in pairs:
        sap.need(bounds(x["a"],N) and bounds(x["b"],N) and x["a"][1]<=x["b"][0] and x["state"] in ("TWO_ROUTE_AGREEMENT_NOT_TRUTH","SINGLE_ROUTE_CANDIDATE"),"pair support")
    if pairs:
        # Prefer corroborated pair, then earliest support. No cross-route score ranking.
        x=min(pairs,key=lambda v:(v["state"]!="TWO_ROUTE_AGREEMENT_NOT_TRUTH",v["a"][0],v["b"][0]))
        out.append(dict(kind="ARRANGEMENT_CONTRAST_AUDITION",state="NEEDS_LISTENING",evidence_sha256=supp_sha,observation=x,native_intervals=[x["a"],x["b"]],action="Audition both intervals in original mix; if recurring material is verified, compare retaining vs varying instrumentation.",preserve="Verified recurring motif and timing",risk="Similarity may reflect energy or chroma rather than the same motif; no verse/chorus label or edit asserted."))
    peaks=[x for x in p["dimensions"]["production"]["technical_evidence"] if x["kind"]=="decoded_peak"]
    for x in peaks:
        val=x["value"]["peak_linear"]
        sap.need(math.isfinite(val) and val>=0 and bounds(x["native_interval"],N),"peak evidence")
        if val>1:
            out.append(dict(kind="PCM_CONVERSION_PREFLIGHT",state="NEEDS_EXPORT_TARGET",evidence_sha256=h,record=x["record"],observation=x["value"],native_intervals=[x["native_interval"]],action="Before PCM16 export, verify non-amplifying gain and clipping count against the actual conversion recipe.",risk="Decoded peak is not true peak or mastering quality; no claim of source clipping or artistic improvement."));break
    result=dict(format="audio-kg-d04-local-adaptation-readiness/1",anchor=a,profile_sha256=h,notes_sha256=notes_sha,supplement_sha256=supp_sha,cards=out,abstain=[] if len(out)>=2 else ["INSUFFICIENT_LOCAL_EVIDENCE_FOR_TWO_AUDITION_CARDS"],cross_language=dict(state="NEEDS_INPUT",source_text=None,target_language=None,syllable_count=None,note_slots=None,target_budget=None,reason="Verified lyrics, target language and qualified phrase alignment required"),canonical_adaptation="NOT_RUN",professional_findings=0,creative_plans=0,rights_check="REQUIRED_BEFORE_EXECUTION",acceptedClaims=0)
    return dict(result,view_sha256=sap.digest(sap.canonical(result)))
