"""Bounded retained multitrack structure controls; no truth or semantic labels."""
import collections,itertools,json,pathlib,sys,unittest
import numpy as np
import sap
import v02_durable_job as j
from music_algorithms.structure import boundary_candidates
P=pathlib.Path
BRIDGE="fdbfa9c2330b244a4c62dc00956c06dbb1174b6a4ab021438948eb6b41210c2d"
CUM="db35374e0ec7d26f2244f7df6a60ebe450d6e4ea22283998c280f34be6106969"
TRACKS=("bass","drums","other","vocals")
def pin(p,h):
    j.need(p.is_file() and not p.is_symlink() and j.digest(p)==h,"exact receipt")
    return json.loads(p.read_bytes())
def block_energy(events,blocks,N,R):
    j.need(0<len(blocks)<=256 and 0<len(events)<=4*600,"bounded evidence")
    by={k:{} for k in TRACKS}
    for v in events:
        a,b=v["start_frame"],v["end_frame"];k=v["track"];r=v["value"]["rms"]
        j.need(k in by and v["state"]=="MEASURED" and a%R==0 and b==a+R<=N and a not in by[k] and np.isfinite(r) and r>=0,"activity geometry")
        by[k][a]=r*r
    j.need(all(set(v)==set(range(0,N//R*R,R)) for v in by.values()),"complete observed seconds")
    out=[]
    for blk in blocks:
        a,b=blk["interval"];j.need(0<=a<b<=N,"block scope")
        weights=[(t,max(0,min(b,t+R)-max(a,t))) for t in range(a//R*R,min(b,N//R*R),R)]
        total=sum(x[1] for x in weights)
        if not blk["usable"] or total!=b-a or total<2*R:out.append(None);continue
        values=[10*np.log10(max(1e-10,sum(by[k][t]*v for t,v in weights)/total)) for k in TRACKS]
        out.append(np.array(values))
    return out
def changes(blocks,values,R):
    by={}
    for i in range(1,len(blocks)):
        if values[i] is None or values[i-1] is None:continue
        f=blocks[i]["interval"][0]
        if blocks[i-1]["interval"][1]!=f or f<2*R or f+2*R>blocks[-1]["interval"][1]:continue
        d=values[i]-values[i-1]
        by[f]=[dict(track=k,delta_db=float(x),direction="UP" if x>0 else "DOWN") for k,x in zip(TRACKS,d) if abs(x)>=6.]
    return boundary_candidates(by,R)
def match_boundaries(a,b,R):
    # Ordered greedy matching by increasing distance; at most one use per endpoint.
    hits=[];useda=set();usedb=set()
    for d,i,k in sorted((abs(x-y),i,k) for i,x in enumerate(a) for k,y in enumerate(b) if abs(x-y)<=2*R):
        if i in useda or k in usedb:continue
        useda.add(i);usedb.add(k);hits.append([a[i],b[k],d])
    return hits
def pool(blocks,values):
    out=[]
    for a,b in itertools.combinations(range(len(blocks)),2):
        if b-a<2 or values[a] is None or values[b] is None:continue
        distance=float(np.sqrt(np.mean((values[a]-values[b])**2)))
        if distance<=6.:out.append((distance,a,b))
    return sorted(out)
def pick(rows,cap=40,degree=None):
    out=[];d=collections.Counter()
    for dist,a,b in rows:
        if degree is not None and (d[a]>=degree or d[b]>=degree):continue
        out.append((dist,a,b));d[a]+=1;d[b]+=1
        if len(out)==cap:break
    return out
def metrics(pairs):
    d=collections.Counter(x for a,b in pairs for x in (a,b))
    return dict(pairs=len(pairs),unique_blocks=len(d),max_degree=max(d.values(),default=0))
def main(w,out):
    br=w/"v02-r1-e08-role-bridge-315-72f2c858";z=pin(br/"result.private.json",BRIDGE)
    cum=pin(w/"v02-r1-e08-d03-successor-data03-315-72f2c858/cumulative-all18.private.json",CUM)
    j.need(z["actual"]==cum["actual"]==18,"fixed corpus")
    roots={1:w/"v02-r1-e08-d03-successor-315-67c9e01a/delivery",4:w/"v02-r1-e08-d03-successor-geometry-315-6e071a97/04",12:w/"v02-r1-e08-d03-successor-recovery-315-012d6381/12"}
    for wave,ns in (("data01-315-3b4d363e",(10,2,8)),("data02-315-72f2c858",(3,7,9,13,18,11)),("data03-315-72f2c858",(16,19,17,14,5,15))):
        for n in ns:roots[n]=w/("v02-r1-e08-d03-successor-"+wave)/("%02d"%n)
    rows=[]
    for item in z["rows"]:
        n=item["ordinal"];r=pin(br/("%02d.json"%n),item["receipt_sha256"]);prior=next(x for x in cum["rows"] if x["ordinal"]==n)
        p=roots[n];v=pin(p/"result.private.json",prior["checkpoint_sha256"]);anchor=r["anchor"];source=anchor["source_sha256"]
        j.need(anchor["seal_sha256"]==prior["seal_sha256"]==v["seal_sha256"] and r["profile_sha256"]==prior["profile_sha256"] and r["acceptedClaims"]==0,"source anchor")
        root=p/"published"/source/v["build_id"];j.need(sap.verify(root,expected_seal=v["seal_sha256"])==v["build_id"],"sealed source")
        db=sap.ro(root/"manifest.sqlite")
        try:
            path,h=db.execute("SELECT path,sha256 FROM artifact WHERE id='activity'").fetchone()
        finally:db.close()
        f=sap.safe(root,path);raw=f.read_bytes();j.need(j.sha(raw)==h,"sealed activity")
        ev=[json.loads(x) for x in raw.splitlines()];R=r["clock"]["sample_rate_hz"];N=r["clock"]["frame_count"];s=r["structure"];blocks=s["blocks"]
        values=block_energy(ev,blocks,N,R)
        j.need(sum(x is not None for x in values)>=2,"usable blocks")
        baseline=[x["frame"] for x in s["boundaries"]];challenger=changes(blocks,values,R)
        hits=match_boundaries(baseline,[x["boundary_frame"] for x in challenger],R)
        index={tuple(x["interval"]):i for i,x in enumerate(blocks)};orig=[(index[tuple(x["a"])],index[tuple(x["b"])]) for x in s["repetition_pairs"]]
        candidates=pool(blocks,values);top=pick(candidates);div=pick(candidates,degree=2)
        top_pairs=[(a,b) for _,a,b in top];div_pairs=[(a,b) for _,a,b in div]
        result=dict(format="audio-kg-e08-retained-structure-challenger/1",ordinal=n,source_anchor=anchor,bridge_sha256=item["receipt_sha256"],activity_sha256=h,baseline_boundaries=baseline,energy_boundaries=challenger,matched_boundaries=hits,baseline_pair_metrics=metrics(orig),energy_pool=len(candidates),energy_top_pairs=top,energy_diverse_pairs=div,energy_top_metrics=metrics(top_pairs),energy_diverse_metrics=metrics(div_pairs),baseline_top_overlap=len(set(orig)&set(top_pairs)),baseline_diverse_overlap=len(set(orig)&set(div_pairs)),usable_blocks=sum(x is not None for x in values),blocks=len(blocks),boundary_truth="NOT_ASSESSED",repetition_truth="NOT_ASSESSED",acceptedClaims=0)
        f=out/("%02d.json"%n);j.atomic(f,result)
        row={k:result[k] for k in ("ordinal","baseline_pair_metrics","energy_pool","energy_top_metrics","energy_diverse_metrics","baseline_top_overlap","baseline_diverse_overlap","usable_blocks","blocks")}
        row.update(baseline_boundaries=len(baseline),energy_boundaries=len(challenger),matched_boundaries=len(hits),receipt_sha256=j.digest(f))
        rows.append(row);print("STRUCTURE_MEMBER",n,len(baseline),len(challenger),len(hits),len(candidates),len(div),flush=True)
    result=dict(format="audio-kg-e08-retained-structure-challenger-cumulative/1",actual=len(rows),rows=rows,source_decode_calls=0,model_calls=0,acceptedClaims=0)
    j.atomic(out/"result.private.json",result);print("STRUCTURE_RESULT "+json.dumps(dict(checkpoint_sha256=j.digest(out/"result.private.json"),**result),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_boundary_match(self):
        self.assertEqual(len(match_boundaries([0,10],[1],10)),1)
    def test_energy_step(self):
        b=[dict(interval=[0,40]),dict(interval=[40,80]),dict(interval=[80,120])]
        a=[np.array([-30.,-30.,-30.,-30.]),np.array([-20.,-20.,-30.,-30.]),np.array([-20.,-20.,-30.,-30.])]
        self.assertEqual([x["boundary_frame"] for x in changes(b,a,10)],[40])
    def test_diversity(self):
        rows=[(float(i),0,i+2) for i in range(8)]
        self.assertEqual(metrics([(a,b) for _,a,b in pick(rows,degree=2)])["max_degree"],2)
    def test_pool(self):
        v=[np.zeros(4),np.zeros(4),np.ones(4),np.ones(4)*20]
        self.assertEqual(pool([None]*4,v),[(1.,0,2)])
if __name__=="__main__":main(P(sys.argv[1]),P(sys.argv[2]))
