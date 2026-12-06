"""Separate-process retained package readback, using controller receipt pin.

This verifies local retained results, not an external usage grant. No source
analysis, staging dependency, or provider is needed.
"""
import pathlib,json,sys,sqlite3
import sap
import sap_v2_contract as c
import catalog
import s04_final_evidence as ev
P=pathlib.Path
def run(w,root,expected):
    c.need(root.parent.resolve()==w.resolve() and not root.is_symlink() and root.stat().st_mode&0o077==0,"S04 retained root")
    old=w/"t05-execution-7408431366"
    c.need(c.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895","S04 source admission")
    f=w/"t05-live-candidate-7f8ca05.private.json"
    c.need(c.file_sha(f)=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5","S04 source manifest")
    allowed={x["sha256"] for x in sap.read_json(f)["sources"]}
    receipt=root/"delivery-receipt.json";c.need(c.file_sha(receipt)==expected,"S04 controller delivery receipt")
    rows=sap.read_json(receipt)["rows"];c.need(len(rows)==2 and {x["parent"]["source_sha256"] for x in rows}==allowed,"S04 source set")
    files=sap.read_json(old/"sources/manifest.json")["files"]
    for x in files:
        c.need(x["sha256"] in allowed and c.file_sha(sap.safe(old/"sources",x["file"]))==x["sha256"],"S04 current source bytes")
    anchors={(v["source_sha256"],v["build_id"],v["seal_sha256"]) for x in rows for v in (x["parent"],x["successor"])}
    auth=lambda s,b,h:(s,b,h) in anchors and s in allowed
    db=sqlite3.connect(root/"catalog.sqlite");results=[]
    try:
        c.need(db.execute("SELECT count(*) FROM sap_build").fetchone()[0]==4,"S04 four retained catalog builds")
        for x in rows:
            a,b=x["parent"],x["successor"];s=a["source_sha256"];c.need(s==b["source_sha256"],"S04 same source")
            p=root/"published"/s/a["build_id"];q=root/"published"/s/b["build_id"]
            for v,d in ((a,p),(b,q)):
                ev.open_result(d,s,v["build_id"],v["seal_sha256"],authorize=auth)
                c.need(db.execute("SELECT seal_sha256 FROM sap_build WHERE content_sha256=? AND build_id=?",(s,v["build_id"])).fetchone()==(v["seal_sha256"],),"S04 catalog anchor")
            binding=sap.read_json(q/"evidence/s04-late-binding.json")
            c.need(c.file_sha(q/"evidence/s04-late-binding.json")==x["binding_sha256"] and binding["parent_build_id"]==a["build_id"] and binding["parent_seal_sha256"]==a["seal_sha256"],"S04 final parent binding")
            knowledge=sap.read_json(q/"evidence/song-knowledge.json")
            hits=[h for h in catalog.lookup(db,"song_knowledge",limit=200) if h["build_id"]==b["build_id"]]
            c.need(len(hits)==len(knowledge["records"]) and all(h["seal_sha256"]==b["seal_sha256"] and catalog.resolve(db,s,b["build_id"],h["part_id"])==q for h in hits),"S04 detached queries")
            try:ev.open_result(q,s,b["build_id"],b["seal_sha256"],authorize=lambda *a:False)
            except ValueError:pass
            else:raise AssertionError("denied authority")
            results.append(dict(source_sha256=s,parent_build_id=a["build_id"],successor_build_id=b["build_id"],knowledge_queries=len(hits),denied_authority=True))
    finally:db.close()
    print("S04_DETACHED_ACTUAL",json.dumps(dict(receipt_sha256=expected,rows=results,builds=4,provider_calls=0,acceptedClaims=0),sort_keys=True),flush=True)
if __name__=="__main__":run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
