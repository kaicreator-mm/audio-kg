"""Actual E08 supplement consumption from independently pinned current roots."""
import json,pathlib,sys
import sap
import k02_evidence_profile as base
import k02_structure_supplement as s
import v02_durable_job as j
P=pathlib.Path
CUM="db35374e0ec7d26f2244f7df6a60ebe450d6e4ea22283998c280f34be6106969"
BRIDGE="fdbfa9c2330b244a4c62dc00956c06dbb1174b6a4ab021438948eb6b41210c2d"
CHALL="054883b940202616a35fbeebcea7652bee3ce8c2b74e904cd017935052a2a10e"
def pin(p,h):
    sap.need(p.is_file() and not p.is_symlink() and j.digest(p)==h,"exact receipt")
    return json.loads(p.read_bytes())
def main(w,out):
    c=pin(w/"v02-r1-e08-d03-successor-data03-315-72f2c858/cumulative-all18.private.json",CUM)
    br=w/"v02-r1-e08-role-bridge-315-72f2c858";b=pin(br/"result.private.json",BRIDGE)
    ch=w/"v02-r1-e08-structure-challenger-315-3da11ae0";q=pin(ch/"result.private.json",CHALL)
    sap.need(c["actual"]==b["actual"]==q["actual"]==18,"fixed members")
    roots={1:w/"v02-r1-e08-d03-successor-315-67c9e01a/delivery",4:w/"v02-r1-e08-d03-successor-geometry-315-6e071a97/04",12:w/"v02-r1-e08-d03-successor-recovery-315-012d6381/12"}
    for wave,ns in (("data01-315-3b4d363e",(10,2,8)),("data02-315-72f2c858",(3,7,9,13,18,11)),("data03-315-72f2c858",(16,19,17,14,5,15))):
        for n in ns:roots[n]=w/("v02-r1-e08-d03-successor-"+wave)/("%02d"%n)
    sap.need(set(roots)=={x["ordinal"] for x in c["rows"]}=={x["ordinal"] for x in b["rows"]}=={x["ordinal"] for x in q["rows"]},"source set")
    rows=[];negative=0
    for row in c["rows"]:
        n=row["ordinal"];p=roots[n];v=pin(p/"result.private.json",row["checkpoint_sha256"])
        bb=next(x for x in b["rows"] if x["ordinal"]==n);qq=next(x for x in q["rows"] if x["ordinal"]==n)
        bh=bb["receipt_sha256"];qh=qq["receipt_sha256"];rb=(br/("%02d.json"%n)).read_bytes();rq=(ch/("%02d.json"%n)).read_bytes()
        a=json.loads(rb)["anchor"]
        sap.need(a["seal_sha256"]==row["seal_sha256"]==v["seal_sha256"] and a["build_id"]==v["build_id"],"exact successor anchor")
        authorize=lambda source,build,seal:(source,build,seal)==(a["source_sha256"],a["build_id"],a["seal_sha256"])
        auth=lambda anchor,x,y:anchor==a and x==bh and y==qh
        # Reuse exact previously verified profile and recheck current seal; do not replay entire index.
        profile=json.loads((p/"profile.json").read_bytes())
        proof=dict(profile);vh=proof.pop("profile_sha256")
        sap.need(vh==row["profile_sha256"]==sap.digest(sap.canonical(proof)) and profile["anchor"]==a and authorize(a["source_sha256"],a["build_id"],a["seal_sha256"]),"pinned verified profile")
        sap.need(sap.verify(p/"published"/a["source_sha256"]/a["build_id"],expected_seal=a["seal_sha256"])==a["build_id"],"current exact seal")
        sap.need(profile["profile_sha256"]==row["profile_sha256"] and all(x["professional_state"]=="NO_RETAINED_FINDING" for x in profile["dimensions"].values()),"base profile current")
        vnew=s.combine(profile,rb,bh,rq,qh,authorize_evidence=auth)
        f=out/("%02d.json"%n)
        old=w/"v02-r1-e08-k02-structure-supplement-317-ecc708ec-r1"/("%02d.json"%n)
        prior=n in (1,2,3,4,5,7,8,9)
        if prior:
            sap.need(old.is_file() and json.loads(old.read_bytes())==vnew,"prior completed view drift")
        j.atomic(f,vnew)
        stored=json.loads(f.read_bytes())
        sap.need(s.readback(profile,rb,bh,rq,qh,stored,authorize_evidence=auth)==vnew,"exact readback")
        for rb0,bh0,rq0,qh0,auth0 in ((rb,"0"*64,rq,qh,auth),(rb,bh,rq,"0"*64,auth),(rb,bh,rq,qh,lambda *a:False)):
            try:s.combine(profile,rb0,bh0,rq0,qh0,authorize_evidence=auth0)
            except ValueError:negative+=1
            else:raise ValueError("negative control accepted")
        row0=dict(ordinal=n,view_sha256=vnew["view_sha256"],receipt_sha256=j.digest(f),boundary_route=vnew["boundary_route"],recurrence_route=vnew["recurrence_route"],counts=vnew["counts"],missing=len(vnew["original_missing_kinds"]),prior_full_profile_replay=prior,original_seal_unchanged=True)
        rows.append(row0);print("SUPPLEMENT_MEMBER",n,vnew["counts"],flush=True)
    result=dict(format="audio-kg-e08-k02-structure-supplement-cumulative/1",actual=len(rows),rows=rows,prior_full_profile_replay=8,new_supplements=10,negative_rejections=negative,model_calls=0,source_decode_calls=0,canonical_promotions=0,acceptedClaims=0)
    j.atomic(out/"result.private.json",result);print("SUPPLEMENT_RESULT "+json.dumps(dict(checkpoint_sha256=j.digest(out/"result.private.json"),**result),sort_keys=True),flush=True)
if __name__=="__main__":main(P(sys.argv[1]),P(sys.argv[2]))
