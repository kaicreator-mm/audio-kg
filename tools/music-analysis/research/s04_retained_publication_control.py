"""Actual retained K01 indexed packages -> private v2 sealed catalog."""
import json,pathlib,sqlite3,tempfile,sys,time,shutil
import sap
import sap_v2_contract as c
import catalog
import s04_publication as pub
import s03_interval_assets as s03
import k01_retained_knowledge_control as k01
P=pathlib.Path
def run(w,head):
    rows=[]
    with tempfile.TemporaryDirectory(prefix="s04-private-publication-") as d:
        root=P(d);out=root/"published";out.mkdir(mode=0o700)
        db=sqlite3.connect(root/"catalog.sqlite")
        try:
            catalog.create(db)
            def consume(alias,stage,indexed,reopen,src,native):
                t=time.monotonic()
                pins={x:indexed[x] for x in ("build_id","manifest_sqlite_sha256","manifest_md_sha256")}
                verify=lambda p,e:p==stage and e==pins and reopen()==indexed
                before={p:c.file_sha(stage/p) for p in sap.inventory(stage)}
                neg=[]
                def reject(label,fn):
                    try:fn()
                    except ValueError:neg.append(label)
                    else:raise AssertionError(label)
                reject("denied_stage_authority",lambda:pub.publish(stage,out,pins,verify_stage=lambda *a:False))
                final,receipt=pub.publish(stage,out,pins,verify_stage=verify)
                c.need(pub.publish(stage,out,pins,verify_stage=verify)==(final,receipt),"S04 idempotent publish")
                sid,bid,seal=(receipt[k] for k in ("source_sha256","build_id","seal_sha256"))
                c.need(db.execute("SELECT 1 FROM sap_build WHERE content_sha256=? AND build_id=?",(sid,bid)).fetchone() is None,"S04 simulated missing catalog registration")
                recovered=catalog.reconcile(db,out)
                reg=next(x for x in recovered if x["content_sha256"]==sid and x["build_id"]==bid)
                knowledge=sap.read_json(final/"evidence/song-knowledge.json")
                hits=[x for x in catalog.lookup(db,"song_knowledge",limit=200) if x["build_id"]==bid]
                c.need(len(hits)==len(knowledge["records"]),"S04 actual knowledge discovery")
                ix=sap.ro(final/"manifest.sqlite")
                try:
                    for x in hits:
                        ident=x["part_id"]
                        c.need(catalog.resolve(db,sid,bid,ident)==final,"S04 catalog part")
                        a,loc,state=ix.execute("SELECT artifact_id,locator_json,state FROM part WHERE id=?",(ident,)).fetchone()
                        i=int(json.loads(loc)["pointer"].split("/")[-1]);r=knowledge["records"][i]
                        c.need(a=="song-knowledge" and r["id"]==ident and state=={"MISSING":"AMBIGUOUS","MEASURED_SCOPE":"MEASURED","CANDIDATE":"CANDIDATE"}[r["state"]],"S04 final knowledge locator")
                finally:ix.close()
                raw=(final/"evidence/s03-relations.json").read_bytes();bundle=json.loads(raw)
                # Current source authority from authenticated local reproduction.
                item=bundle["intervals"][0];iid=item["id"]
                c.need(catalog.resolve(db,sid,bid,iid)==final,"S04 interval discovery")
                wav,render=s03.render(raw,s03.sha(raw),iid,src,native,authorize=lambda a,i:a==raw and i==iid)
                c.need(render["sample_equal"],"S04 actual local playback decode")
                reject("wrong_seal",lambda:sap.verify(final,expected_seal="0"*64))
                reject("foreign_part",lambda:catalog.resolve(db,sid,bid,"foreign"))
                fake=root/"downgrade";shutil.copytree(final,fake)
                try:
                    sd=sap.read_json(fake/"seal.json");sd["format"]="audio-kg-sap-seal/1";(fake/"seal.json").write_bytes(sap.canonical(sd))
                    reject("version_downgrade",lambda:sap.verify(fake))
                finally:shutil.rmtree(fake)
                c.need(sap.verify(final,expected_seal=seal)==bid and before=={p:c.file_sha(stage/p) for p in sap.inventory(stage)},"S04 immutable stage/final")
                rows.append(dict(alias=alias,receipt=receipt,assets=indexed["assets"],parts=indexed["parts"],catalog_parts=reg["indexed_parts"],knowledge_queries=len(hits),render=render,negative_controls=neg,stage_unchanged=True,elapsed_seconds=time.monotonic()-t))
            k01.run(w,head,consume_index=consume)
            c.need(len(rows)==2 and db.execute("SELECT count(*) FROM sap_build").fetchone()[0]==2,"S04 actual two packages")
        finally:db.close()
    print("S04_ACTUAL_PUBLICATION",json.dumps(dict(rows=rows,scope="PRIVATE_TEMPORARY_PUBLICATION_CONTROL",provider_calls=0,acceptedClaims=0),sort_keys=True),flush=True)
if __name__=="__main__":run(P(sys.argv[1]),sys.argv[2])
