"""Read-only scoped concept discovery / replay. Does not invoke models or write a DB."""
import argparse,json,sqlite3,contextlib,pathlib
import language_profile as lp
from . import runtime as kr,semantic,replay,predicates
def main():
    a=argparse.ArgumentParser();sub=a.add_subparsers(dest="command",required=True)
    q=sub.add_parser("query");q.add_argument("--language",required=True);q.add_argument("--match",choices=["all","any"],default="all");q.add_argument("concepts",nargs="+")
    calc=sub.add_parser("symbolic-cents");calc.add_argument("--reference",type=float,required=True);calc.add_argument("--unit",required=True)
    group=calc.add_mutually_exclusive_group(required=True);group.add_argument("--target",type=float);group.add_argument("--offset",type=float)
    for n in ("snapshot","replay"):
        p=sub.add_parser(n);p.add_argument("--db",type=pathlib.Path,required=True);p.add_argument("--profile",type=pathlib.Path,required=True);p.add_argument("--content",required=True);p.add_argument("--context",required=True)
        if n=="replay":p.add_argument("--snapshot",required=True)
    x=a.parse_args();bundle=kr.load()
    if x.command=="symbolic-cents":
        claim="K01-CL-02-04-01@1" if x.target is not None else "K01-CL-02-04-02@1"
        inputs={"f1":x.reference,"unit":x.unit}|({"f2":x.target} if x.target is not None else {"cents":x.offset})
        out=predicates.compute_cents(claim,inputs)|{"claim_ref":claim,"overlay_sha256":bundle["sha256"]}
    elif x.command=="query":
        out=semantic.query(bundle,x.concepts,x.language,x.match)
        out["overlay_sha256"]=bundle["sha256"]
    else:
        profile=lp.load(x.profile)
        with contextlib.closing(sqlite3.connect(x.db.resolve(strict=True).as_uri()+"?mode=ro",uri=True)) as db:
            db.execute("PRAGMA query_only=ON");db.execute("BEGIN")
            if x.command=="snapshot":
                b,_,_=replay.snapshot(db,bundle,profile,x.content,x.context);out={"snapshot":b,"snapshot_sha256":replay.digest(b)}
            else:out=replay.assess(db,bundle,profile,x.content,x.context,x.snapshot)
    print(json.dumps(out,ensure_ascii=False,sort_keys=True,allow_nan=False))
if __name__=="__main__":main()
