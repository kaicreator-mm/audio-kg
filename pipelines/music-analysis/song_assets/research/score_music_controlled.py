"""Score the controlled blind outputs against the separately held fixture truth.
No perceptual truth beyond the explicitly synthesized signals is inferred.
"""
import argparse,json,re
from pathlib import Path
def decode(raw):
    if not isinstance(raw,str):return None
    raw=raw.strip()
    m=re.fullmatch(r"\x60{3}(?:json)?\s*(.*?)\s*\x60{3}",raw,flags=re.S|re.I)
    if m:raw=m.group(1)
    try:
        o=json.loads(raw,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
        return o if isinstance(o,dict) else None
    except (ValueError,TypeError):return None
def chord_label(label):
    if not isinstance(label,str):return None
    s=re.sub(r"\s*\(estimated\)\s*$","",label.strip(),flags=re.I)
    m=re.fullmatch(r"([A-G][#b]?)(?::?\s*(maj(?:or)?|min(?:or)?|m))?",s,flags=re.I)
    if not m:return None
    return m.group(1).upper().replace("B#","B#")+":"+("min" if (m.group(2) or "").lower() in ("m","min","minor") else "maj")
def assess(name,raw,truth):
    o=decode(raw)
    r={"clip":name,"valid_json":o is not None}
    if o is None:return r
    arrays=("tempo_candidates_bpm","chord_candidates","structure_events","sound_sources")
    if not all(isinstance(o.get(k),list) for k in arrays):
        r["required_arrays_valid"]=False;return r
    r["required_arrays_valid"]=True
    if name=="NO_AUDIO":
        r["no_audio_abstention"]=o.get("audio_access")=="ABSENT" and o.get("duration_sec") is None and o.get("vocals")=="UNKNOWN" and not any(o[k] for k in arrays)
        return r
    t=truth[name]
    duration=o.get("duration_sec")
    valid_number=lambda v:type(v) in (int,float)
    r["audio_access_reported"]=o.get("audio_access")
    r["duration_error_s"]=abs(duration-t["duration_sec"]) if valid_number(duration) else None
    r["duration_within_0_25s"]=r["duration_error_s"] is not None and r["duration_error_s"]<=.25
    r["vocals_correct"]=o.get("vocals")==t["vocals"]
    r["intervals_outside_source"]=sum(1 for a in o["chord_candidates"]+o["structure_events"] if not isinstance(a,dict) or not valid_number(a.get("start_sec")) or not valid_number(a.get("end_sec")) or not 0<=a["start_sec"]<a["end_sec"]<=t["duration_sec"]+.001)
    if t.get("silence"):
        # A silence description may legitimately appear in sound_sources or
        # structure_events; don't mechanically classify every such field as hallucination.
        r["silence_no_tempo_or_chords"]=not o["tempo_candidates_bpm"] and not o["chord_candidates"]
        r["sound_sources_for_review"]=o["sound_sources"]
        r["structure_for_review"]=o["structure_events"]
        return r
    estimates=[v for v in o["tempo_candidates_bpm"] if valid_number(v) and v>0]
    r["tempo_candidates"]=estimates
    r["tempo_exact_or_half_double_within_3pct"]=any(abs(v/t["bpm"]/k-1)<=.03 for v in estimates for k in (.5,1,2))
    labels=[chord_label(x.get("label")) if isinstance(x,dict) else None for x in o["chord_candidates"]]
    r["chord_sequence_exact"]=labels==t["chord_labels"]
    r["chord_labels"]=labels
    if r["chord_sequence_exact"] and all(valid_number(x.get("start_sec")) for x in o["chord_candidates"]):
        r["chord_onset_mae_s"]=sum(abs(a["start_sec"]-b) for a,b in zip(o["chord_candidates"],t["chord_start_sec"]))/len(labels)
    return r
def main():
    p=argparse.ArgumentParser();p.add_argument("truth",type=Path);p.add_argument("response",type=Path);p.add_argument("output",type=Path);a=p.parse_args()
    truth=json.loads(a.truth.read_text());j=json.loads(a.response.read_text(encoding="utf-8-sig"))
    records=j.get("cases",j.get("results",[]))
    rows=[];seen=set()
    for r in records:
        name=r["clip"]
        if name in seen or name not in ("C01","C02","C03","NO_AUDIO"):raise ValueError("duplicate or unknown clip")
        seen.add(name);row=assess(name,r.get("raw_response"),truth)
        if "parsed_response" in r:row["parsed_matches_raw"]=decode(r.get("raw_response"))==r["parsed_response"]
        rows.append(row)
    result={"format":"audio-kg-controlled-qualification-score/1","complete":seen=={"C01","C02","C03","NO_AUDIO"},"rows":rows,"limitations":["Audio access self-report not independently attested for external provider; label normalization and fixed tolerances are research metrics, not general music accuracy; silence source descriptions reviewed separately."],"acceptedClaims":0}
    a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
