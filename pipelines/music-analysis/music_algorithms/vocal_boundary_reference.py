"""Strict timed-phone ingest and one-to-one boundary scoring, not recognition."""
from fractions import Fraction
from statistics import median

HTK_HZ=10_000_000

def parse_htk(raw, *, sample_rate, frames):
    """Keep original integer 100ns timestamps, never round or fill gaps.
    Partial annotation coverage is allowed and explicit; overlap/gaps inside
    the annotated span are rejected rather than silently treated as silence.
    """
    if type(sample_rate)!=int or not 8000<=sample_rate<=192000 or type(frames)!=int or frames<=0 or len(raw)>262144:
        raise ValueError("source geometry")
    rows=[];limit=Fraction(frames*HTK_HZ,sample_rate)
    for line in raw.decode("utf-8-sig").splitlines():
        if not line.strip():continue
        s=line.split()
        if len(s)!=3 or not all(t.isascii() and t.isdecimal() and len(t)<=16 for t in s[:2]) or not 1<=len(s[2])<=64:
            raise ValueError("HTK mono interval")
        a,b=map(int,s[:2])
        if not 0<=a<b<=limit or (rows and rows[-1][1]!=a):
            raise ValueError("overlap, gap or out of range")
        rows.append((a,b,s[2]))
        if len(rows)>1024:raise ValueError("bounded interval count")
    if not rows:raise ValueError("empty reference")
    return {"clock_hz":HTK_HZ,"sample_rate":sample_rate,"frames":frames,
            "intervals":rows,"covered_ticks":[rows[0][0],rows[-1][1]],
            "coverage":"FULL" if rows[0][0]==0 and rows[-1][1]==limit else "PARTIAL",
            "internal_boundaries":[r[0] for r in rows[1:]],
            "label_scope":"AS_SUPPLIED_NOT_VERIFIED"}

def boundary_score(reference,prediction,tolerance):
    """Max-cardinality, then min total absolute error ordered matching.
    Integers in a common declared clock. No endpoint invention or label scoring.
    """
    if type(tolerance)!=int or tolerance<0:raise ValueError("tolerance")
    def validate(xs):
        if len(xs)>1024 or any(type(x)!=int or x<0 for x in xs) or any(a>=b for a,b in zip(xs,xs[1:])):
            raise ValueError("ordered bounded clock")
    validate(reference);validate(prediction)
    n,m=len(reference),len(prediction)
    # tuple: count, negative error. Deterministic ties favor match, then skip ref.
    prev=[(0,0)]*(m+1);trace=[bytearray(m+1) for _ in range(n+1)]
    for i,a in enumerate(reference,1):
        curr=[(0,0)]
        for j,b in enumerate(prediction,1):
            best,op=prev[j],1
            if curr[j-1]>best:best,op=curr[j-1],2
            d=abs(a-b)
            if d<=tolerance:
                x=(prev[j-1][0]+1,prev[j-1][1]-d)
                if x>=best:best,op=x,3
            curr.append(best);trace[i][j]=op
        prev=curr
    pairs=[];i,j=n,m
    while i and j:
        op=trace[i][j]
        if op==3:pairs.append([reference[i-1],prediction[j-1]]);i-=1;j-=1
        elif op==1:i-=1
        else:j-=1
    pairs.reverse();tp=len(pairs);err=[abs(a-b) for a,b in pairs]
    return {"tp":tp,"fp":m-tp,"fn":n-tp,"reference":n,"predicted":m,
            "precision":tp/m if m else None,"recall":tp/n if n else None,
            "f1":2*tp/(n+m) if n+m else None,"matched_mae_ticks":sum(err)/tp if tp else None,
            "matched_median_ticks":median(err) if tp else None,"pairs":pairs,
            "scope":"UNLABELED_INTERNAL_BOUNDARY_ONLY"}
