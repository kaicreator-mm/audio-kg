"""Optional candidate comparison. No hard dependency on P03 or production selection."""
import hashlib,json
import sap_v2_contract as c
from music_algorithms.accompaniment import estimate,NAMES

def compare(mix,mix_sha,stem,stem_sha,*,authorize,read_region):
    for raw,h in ((mix,mix_sha),(stem,stem_sha)):
        c.need(c.pin(h) and hashlib.sha256(raw).hexdigest()==h,"comparison receipt pin")
    a,b=json.loads(mix),json.loads(stem)
    c.need(c.canonical(a)==mix and c.canonical(b)==stem and
           a["format"]=="audio-kg-v2-mix-adaptation/1" and b["format"]=="audio-kg-v2-local-stem-assets/1"
           and a["acceptedClaims"]==b["acceptedClaims"]==0 and
           a["source_sha256"]==b["source_sha256"] and a["clock"]==b["clock"],"comparison source")
    start,end=a["interval"];clock=a["clock"];R=clock["sample_rate_hz"]
    c.bounds(start,end,clock)
    c.need(end-start<=30*R and callable(authorize) and authorize(mix_sha,stem_sha,a,b) is True,"comparison authority")
    rows=a["chords"]
    if a["status"]!="OBSERVED" or a["route"]!="FIXED_CQT_CANDIDATE" or not rows or sum(z["label"] is None for z in rows)*10<4*len(rows):
        return c.canonical(dict(format="audio-kg-accompaniment-comparison/1",state="NOT_TRIGGERED",mix_sha256=mix_sha,stem_sha256=stem_sha,acceptedClaims=0))
    c.need(rows[0]["start_frame"]==start and rows[-1]["end_frame"]==end and
           all(x["end_frame"]==y["start_frame"] for x,y in zip(rows,rows[1:])) and
           all(0<z["end_frame"]-z["start_frame"]<=2*R for z in rows),"comparison windows")
    samples={}
    for role in ("bass","other"):
        x,m=read_region(role,start,end)
        c.need(m==dict(role=role,asset_sha256=b["assets"][role]["sha256"],receipt_sha256=stem_sha,
                    source_start_frame=start,source_end_frame=end,mapping="NATIVE_GEOMETRY_ONLY")
               and x.shape==(end-start,clock["source_channels"]),"comparison region binding")
        samples[role]=x
    out=[]
    for row in rows:
        lo,hi=row["start_frame"],row["end_frame"];u,v=lo-start,hi-start
        z=estimate(samples["other"][u:v],R,samples["bass"][u:v],R)
        native=None if row["label"] is None else NAMES[row["label"][0]]+":"+row["label"][1]
        label=z["label"]
        relation=("AGREE" if label==native else "CONFLICT") if label and native else "ACCOMPANIMENT_ONLY" if label else "MIX_ONLY" if native else "BOTH_ABSTAIN"
        out.append(dict(start_frame=lo,end_frame=hi,mix_label=native,accompaniment=z,relation=relation))
    return c.canonical(dict(format="audio-kg-accompaniment-comparison/1",state="OBSERVED",source_sha256=a["source_sha256"],
                mix_sha256=mix_sha,stem_sha256=stem_sha,clock=clock,interval=[start,end],windows=out,
                reference_quality="NOT_ASSESSED",alignment="NATIVE_GEOMETRY_ONLY",acceptedClaims=0))
