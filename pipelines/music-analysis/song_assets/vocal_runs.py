"""Note-run and ASR interval overlap candidates; not phrase or lyric alignment truth."""
from collections import Counter
import sap
import numpy as np

def measure(notes,lyrics,N,R):
    if not notes:return None
    def bounds(r):
        a,b=r["start_frame"],r["end_frame"];sap.need(type(a) is int and type(b) is int and 0<=a<b<=N,"vocal interval")
        return a,b
    def union(spans):
        total=end=0
        for a,b in sorted(spans):
            total+=max(0,b-max(a,end));end=max(end,b)
        return total
    selected=sorted((r for r in notes if r["kind"]=="note" and r["state"]=="CANDIDATE" and r["track"]=="vocals"),key=lambda r:(r["start_frame"],r["end_frame"],r["id"]))
    if not selected:return None
    gap=round(.35*R);groups=[];g=[];end=-gap-1
    for r in selected:
        a,b=bounds(r)
        if g and a-end>gap:groups.append(g);g=[]
        g.append(r);end=max(b,end) if len(g)>1 else b
    if g:groups.append(g)
    routes={}
    for r in lyrics:
        if r["kind"]!="lyric" or r["state"]!="CANDIDATE" or r["track"]!="vocals":continue
        bounds(r)
        if r["value"]["alignment"] not in ("INPUT_CHUNK","DECODER_SEGMENT"):continue
        routes.setdefault(r["provenance_id"],[]).append(r)
    rows=[];excluded=0
    for g in groups:
        a=g[0]["start_frame"];b=max(r["end_frame"] for r in g)
        if len(g)<2 or b-a<round(.5*R):
            excluded+=len(g);continue
        support=union([bounds(r) for r in g]);midi=[r["value"]["midi"] for r in g if r["value"]["midi"] is not None]
        if not midi:excluded+=len(g);continue
        associations={}
        for route,events in sorted(routes.items()):
            hits=[r for r in events if r["start_frame"]<b and r["end_frame"]>a]
            if hits:
                associations[route]={"overlap_frames":union([(max(a,r["start_frame"]),min(b,r["end_frame"])) for r in hits]),"record_ids":[r["id"] for r in hits],"alignment_kinds":sorted({r["value"]["alignment"] for r in hits})}
        rows.append({"start_frame":a,"end_frame":b,"note_count":len(g),"note_record_ids":[r["id"] for r in g],"note_candidate_frames":support,"midi_min":min(midi),"midi_max":max(midi),"midi_median":float(np.median(midi)),"first_midi":midi[0],"last_midi":midi[-1],"asr_interval_overlap":associations})
    recipe={"format":"sap-vocal-note-runs/1","numpy":np.__version__,"gap_seconds":.35,"minimum_span_seconds":.5,"minimum_notes":2,"scope":"group existing energy-gated semitone-run candidates; not verified vocal phrases, breath, syllable or word alignment; ASR intervals only, union within each route, no text"}
    route_counts=Counter(k for r in rows for k in r["asr_interval_overlap"])
    return {"format":"sap-vocal-note-runs/1","recipe":recipe,"recipe_sha256":sap.digest(sap.canonical(recipe)),"source_frame_count":N,"sample_rate_hz":R,"summary":{"run_count":len(rows),"included_note_count":sum(r["note_count"] for r in rows),"excluded_note_count":excluded,"note_candidate_frames":sum(r["note_candidate_frames"] for r in rows),"route_overlap_run_counts":dict(sorted(route_counts.items())),"multi_route_overlap_runs":sum(len(r["asr_interval_overlap"])>=2 for r in rows),"no_asr_overlap_runs":sum(not r["asr_interval_overlap"] for r in rows)},"runs":rows,"acceptedClaims":0}
