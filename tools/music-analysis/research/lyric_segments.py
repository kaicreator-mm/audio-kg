"""Deterministic overlapping segmentation, deduplication and concatenation (#206).

Offline research candidate. Consumes validated decoder segments (clip time)
from one clip and one backend, possibly from overlapping analysis windows,
and produces one deterministic text for CER plus coverage/repetition/
overlap diagnostics. It never repairs, selects or re-ranks text, never uses a
reference, and never infers NO_SINGING: an empty result is an empty result.
"""
import math,unicodedata
from paired_contracts import check
def key(text):
    """NFC letters/marks only (same eligibility rule as lyric_diagnostics)."""
    return ''.join(c for c in unicodedata.normalize('NFC',text) if unicodedata.category(c)[0] in ('L','M'))
def plan(duration,window=10.0,hop=5.0,min_tail=2.0):
    """Exact window plan over [0,duration]: starts every hop, last window
    clipped to duration. A final window shorter than min_tail is merged into
    the previous one so no sliver window is analysed alone (cannot happen while
    hop <= window-min_tail; guarded anyway)."""
    check(all(type(x) in (int,float) and math.isfinite(x) and x>0 for x in (duration,window,hop,min_tail)) and window<=duration and hop<=window,'window plan')
    out=[];start=0.0
    while True:
        end=min(start+window,duration)
        if end-start<min_tail and out:out[-1]=(out[-1][0],duration);break
        out.append((start,end))
        if end>=duration:break
        start=start+hop
    return [(round(a,6),round(b,6)) for a,b in out]
def _validated(segments,duration):
    check(type(duration) in (int,float) and math.isfinite(duration) and 0<duration<=600 and isinstance(segments,list) and len(segments)<=5000,'segments')
    prev=0.0
    for s in segments:
        check(isinstance(s,dict) and {'start','end','text'}<=set(s) and isinstance(s['text'],str) and len(s['text'])<=20000,'segment')
        a,b=s['start'],s['end']
        check(type(a) in (int,float) and type(b) in (int,float) and math.isfinite(a) and math.isfinite(b) and 0<=a<=b<=duration and a>=prev-1e-9,'segment order/time')
        prev=a
def stitch(segments,duration,iou=0.5):
    """Drop a segment when an earlier-kept segment has the same letters/marks
    key and overlaps it by >= iou (the same words heard twice in two windows).
    Everything else is kept in time order; ``text`` joins the letter/mark-bearing
    (eligible) segments only, the same population the #215 diagnostics use;
    raw kept segments are returned separately and never rewritten."""
    _validated(segments,duration);check(0<iou<=1,'iou')
    kept=[];removed=0
    for s in sorted(segments,key=lambda x:(x['start'],x['end'],x['text'])):
        k=key(s['text'])
        if k:
            dup=False
            for t in kept:
                if key(t['text'])!=k or t['end']<=s['start'] or s['end']<=t['start']:continue
                inter=min(t['end'],s['end'])-max(t['start'],s['start']);union=max(t['end'],s['end'])-min(t['start'],s['start'])
                if union>0 and inter/union>=iou:dup=True;break
            if dup:removed+=1;continue
        kept.append(s)
    kept.sort(key=lambda x:(x['start'],x['end']))
    eligible=[s for s in kept if s['end']>s['start'] and key(s['text'])]
    total=0.;end=0.
    for s in eligible:total+=max(0.,s['end']-max(s['start'],end));end=max(end,s['end'])
    return {'text':' '.join(unicodedata.normalize('NFC',s['text']).strip() for s in eligible if unicodedata.normalize('NFC',s['text']).strip()),
            'segments':[{'start':s['start'],'end':s['end'],'text':s['text']} for s in kept],
            'input_segments':len(segments),'kept_segments':len(kept),'removed_overlap_duplicates':removed,
            'eligible_segments':len(eligible),'time_coverage_s':round(total,6),'duration_s':duration,
            'no_singing_inferred':False,'status':'STITCHED_CANDIDATE'}
def diagnostics(stitched):
    """Route/coverage inputs over the stitched text (existing lyric_diagnostics)."""
    from lyric_diagnostics import derive
    return derive(stitched['segments'],stitched['duration_s'])
def concat(parts,duration):
    """Deterministic concatenation of backend segments in clip time; rejects
    overlap between consecutive parts rather than silently merging them."""
    check(isinstance(parts,list),'parts')
    out=[];end=0.
    for p in parts:
        _validated(p,duration)
        if not p:continue
        check(p[0]['start']>=end,'overlap between consecutive parts')
        end=max(s['end'] for s in p);out.extend(p)
    return stitch(out,duration)
