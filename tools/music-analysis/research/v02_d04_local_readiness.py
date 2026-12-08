import json,pathlib,sys
import sap,v02_durable_job as j
from d04_adaptation_readiness import cards
P=pathlib.Path
def pin(p,h):
    sap.need(j.digest(p)==h,"receipt pin");return json.loads(p.read_bytes())
def main(w,out):
    c=pin(w/"v02-r1-e08-d03-successor-data03-315-72f2c858/cumulative-all18.private.json","db35374e0ec7d26f2244f7df6a60ebe450d6e4ea22283998c280f34be6106969")
    sr=w/"v02-r1-e08-k02-structure-supplement-317-ecc708ec-r2";q=pin(sr/"result.private.json","c68ad521251328a6d52b8c68eb430fa663a0f7efb1babaa4e44ba09601fdd0fa")
    roots={1:w/"v02-r1-e08-d03-successor-315-67c9e01a/delivery",4:w/"v02-r1-e08-d03-successor-geometry-315-6e071a97/04",12:w/"v02-r1-e08-d03-successor-recovery-315-012d6381/12"}
    for wave,ns in (("data01-315-3b4d363e",(10,2,8)),("data02-315-72f2c858",(3,7,9,13,18,11)),("data03-315-72f2c858",(16,19,17,14,5,15))):
        for n in ns:roots[n]=w/("v02-r1-e08-d03-successor-"+wave)/("%02d"%n)
    sap.need(c["actual"]==q["actual"]==18 and set(roots)=={x["ordinal"] for x in c["rows"]}=={x["ordinal"] for x in q["rows"]},"fixed cohort")
    rows=[];negative=0
    for row in c["rows"]:
        n=row["ordinal"];p=roots[n];z=pin(p/"result.private.json",row["checkpoint_sha256"]);v=json.loads((p/"profile.json").read_bytes());a=v["anchor"];sap.need(v["profile_sha256"]==row["profile_sha256"] and a["seal_sha256"]==row["seal_sha256"]==z["seal_sha256"],"current anchor")
        root=p/"published"/a["source_sha256"]/a["build_id"];sap.need(sap.verify(root,expected_seal=a["seal_sha256"])==a["build_id"],"current seal")
        db=sap.ro(root/"manifest.sqlite")
        try:path,nh=db.execute("SELECT path,sha256 FROM artifact WHERE id='notes'").fetchone()
        finally:db.close()
        raw=sap.safe(root,path).read_bytes();srow=next(x for x in q["rows"] if x["ordinal"]==n);sh=srow["receipt_sha256"];sraw=(sr/("%02d.json"%n)).read_bytes()
        auth=lambda aa,hh,nn,ss:(aa,hh,nn,ss)==(a,row["profile_sha256"],nh,sh)
        result=cards(v,raw,nh,sraw,sh,authorize=auth)
        f=out/("%02d.json"%n);j.atomic(f,result)
        sap.need(json.loads(f.read_bytes())==cards(v,raw,nh,sraw,sh,authorize=auth),"readback")
        for wrong in (lambda *x:False,lambda aa,hh,nn,ss:aa==a and nn=="0"*64):
            try:cards(v,raw,nh,sraw,sh,authorize=wrong)
            except ValueError:negative+=1
            else:raise ValueError("denied accepted")
        rows.append(dict(ordinal=n,checkpoint_sha256=j.digest(f),view_sha256=result["view_sha256"],kinds=[x["kind"] for x in result["cards"]],count=len(result["cards"]),cross_language=result["cross_language"]["state"],canonical=result["canonical_adaptation"],abstain=result["abstain"]))
        print("D04_MEMBER",n,len(result["cards"]),flush=True)
    result=dict(format="audio-kg-e08-d04-local-readiness-cumulative/1",actual=len(rows),rows=rows,negative_rejections=negative,creative_plans=0,professional_findings=0,source_decode_calls=0,model_calls=0,acceptedClaims=0)
    j.atomic(out/"result.private.json",result);print("D04_RESULT "+json.dumps(dict(checkpoint_sha256=j.digest(out/"result.private.json"),**result),sort_keys=True),flush=True)
if __name__=="__main__":main(P(sys.argv[1]),P(sys.argv[2]))
