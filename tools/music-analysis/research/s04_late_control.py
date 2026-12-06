"""Actual technical-first sealed result, late retained-text successor and crash recovery.

Source-local research only. The original text task already exists; delaying
its import into the technical result tests delivery ordering, not a live call.
"""
import os,sys,time,json,pathlib,tempfile,sqlite3
import sap
import sap_v2_contract as c
import pipeline_v2_normalize as n
import p08_staged_output as p08
import s04_publication as pub
import s04_late_successor as late
import catalog
import k01_retained_knowledge_control as k01
P=pathlib.Path
def pins(x):return {k:x[k] for k in ("build_id","manifest_sqlite_sha256","manifest_md_sha256")}
def run(w,head,retain=None):
    if retain is not None:
        retain=P(retain)
        c.need(retain.parent.resolve()==w.resolve() and not retain.exists() and not retain.is_symlink(),"S04 fresh private retained root")
        retain.mkdir(mode=0o700)
    repo=P(__file__).resolve().parents[3];contract=repo/"docs/architecture/v020/song-assets"
    schema=(contract/"records.schema.json").read_bytes()
    producer=c.canonical(dict(format="audio-kg-s04-producer/1",head=head,assets={p:c.file_sha(repo/p) for p in ("pipelines/music-analysis/song_assets/s04_late_successor.py","pipelines/music-analysis/song_assets/s04_publication.py","tools/music-analysis/research/s04_late_control.py")},acceptedClaims=0))
    rows=[];parents={}
    with tempfile.TemporaryDirectory(prefix="s04-late-") as tmp:
        root=P(tmp);delivery=retain if retain is not None else root
        out=delivery/"published";out.mkdir(mode=0o700);dbpath=delivery/"catalog.sqlite"
        db=sqlite3.connect(dbpath);catalog.create(db);db.close()
        def technical(alias,src,native,contract,full,read_blob,verify,pm):
            t=time.monotonic();raw=late.technical_plan(full);h=n.sha(raw)
            kw=dict(authorize=lambda p:p==raw,verify_receipt=verify)
            report,files=n.normalize(raw,h,schema,read_blob=read_blob,**kw)
            stage=root/("tech-"+str(alias));stage.mkdir()
            res=p08.stage(stage,src,native,contract,raw,h,report,files,producer_head=head,producer_manifest=pm,read_blob=read_blob,**kw)
            anchor=pins(res)
            def authorized(p,e):return p==stage and e==anchor and p08.read_staged(stage,h,n.sha(report),schema,**kw)==res
            # Actual separate child exits after durable publish, before opening catalog.
            receipt_path=root/("child-"+str(alias)+".json")
            pid=os.fork()
            if pid==0:
                try:
                    final,receipt=pub.publish(stage,out,anchor,verify_stage=authorized)
                    with receipt_path.open("xb") as f:f.write(c.canonical(receipt));f.flush();os.fsync(f.fileno())
                    os._exit(73)
                except BaseException:
                    import traceback;traceback.print_exc();os._exit(74)
            _,status=os.waitpid(pid,0)
            c.need(os.WIFEXITED(status) and os.WEXITSTATUS(status)==73,"S04 actual child boundary")
            receipt=sap.read_json(receipt_path);final=out/receipt["source_sha256"]/receipt["build_id"]
            c.need(receipt["build_id"]==anchor["build_id"] and sap.verify(final,receipt["seal_sha256"])==anchor["build_id"],"S04 recovered actual parent")
            db=sqlite3.connect(dbpath)
            try:
                c.need(db.execute("SELECT 1 FROM sap_build WHERE content_sha256=? AND build_id=?",(receipt["source_sha256"],receipt["build_id"])).fetchone() is None,"S04 child did not register")
                recovered=catalog.reconcile(db,out)
                c.need(any(x.get("build_id")==receipt["build_id"] and x["status"]=="PARTIAL" for x in recovered),"S04 actual crash recovery")
            finally:db.close()
            parents[alias]=(final,receipt,{p:c.file_sha(final/p) for p in sap.inventory(final)},time.monotonic()-t)
        def consume(alias,full,indexed,reopen,src,native):
            t=time.monotonic();parent,receipt,before,technical_seconds=parents[alias]
            seal=receipt["seal_sha256"];auth=lambda p,h:p==parent and h==seal and sap.verify(p,h)==receipt["build_id"]
            verify=lambda p:p==full and reopen()==indexed
            dest=root/("late-"+str(alias));dest.mkdir()
            kw=dict(authorize_parent=auth,verify_full=verify)
            res=late.stage(parent,full,dest,src,native,contract,seal,producer,**kw)
            anchor=pins(res)
            def readback(**over):return late.readback(parent,full,dest,contract,seal,producer,**dict(kw,**over))
            c.need(readback()==res,"S04 actual late reopen")
            rejects=[]
            def reject(label,fn):
                try:fn()
                except ValueError:rejects.append(label)
                else:raise AssertionError(label)
            reject("denied_parent",lambda:readback(authorize_parent=lambda *a:False))
            reject("denied_full",lambda:readback(verify_full=lambda *a:False))
            reject("wrong_parent_seal",lambda:late.binding(parent,full,"0"*64,authorize_parent=lambda *a:True))
            f=dest/"evidence/s04-late-binding.json";saved=f.read_bytes()
            try:
                f.write_bytes(saved+b"x");reject("binding_tamper",readback)
            finally:f.write_bytes(saved)
            final,new=pub.publish(dest,out,anchor,verify_stage=lambda p,e:p==dest and e==anchor and readback()==res)
            c.need(new["build_id"]!=receipt["build_id"] and sap.verify(final,new["seal_sha256"])==new["build_id"],"S04 distinct successor")
            db=sqlite3.connect(dbpath)
            try:
                old=db.execute("SELECT seal_sha256 FROM sap_build WHERE content_sha256=? AND build_id=?",(receipt["source_sha256"],receipt["build_id"])).fetchone()
                c.need(old==(seal,),"S04 prior catalog identity")
                catalog.register(db,final);hits=[x for x in catalog.lookup(db,"song_knowledge",limit=200) if x["build_id"]==new["build_id"]]
                c.need(len(hits)==indexed["knowledge_parts"] and all(catalog.resolve(db,new["source_sha256"],new["build_id"],x["part_id"])==final for x in hits),"S04 successor knowledge queries")
                c.need(db.execute("SELECT seal_sha256 FROM sap_build WHERE content_sha256=? AND build_id=?",(receipt["source_sha256"],receipt["build_id"])).fetchone()==old,"S04 prior catalog immutable")
            finally:db.close()
            c.need(before=={p:c.file_sha(parent/p) for p in sap.inventory(parent)} and sap.verify(parent,seal)==receipt["build_id"],"S04 prior package immutable")
            rows.append(dict(alias=alias,parent=receipt,successor=new,retained_assets=res["retained_assets"],retained_parts=res["retained_parts"],
                original_objects=res["original_objects"],added_objects=res["added_objects"],binding_sha256=res["binding_sha256"],knowledge_queries=len(hits),
                actual_child_exit=73,registration_recovered=True,parent_unchanged=True,negative_controls=rejects,technical_seconds=technical_seconds,late_seconds=time.monotonic()-t))
        k01.run(w,head,consume_index=consume,consume_technical=technical)
        db=sqlite3.connect(dbpath)
        try:c.need(len(rows)==2 and db.execute("SELECT count(*) FROM sap_build").fetchone()[0]==4,"S04 four immutable builds")
        finally:db.close()
    result=dict(rows=rows,scope="RETAINED_TEXT_DELAYED_DELIVERY_PRIVATE_CONTROL",native_analysis_calls_in_late=0,provider_calls=0,acceptedClaims=0)
    if retain is not None:
        f=retain/"delivery-receipt.json"
        sap.put_json(f,result);pub._sync(f);pub._sync(retain);pub._sync(w)
        print("S04_RETAINED_RECEIPT",c.file_sha(f),flush=True)
    print("S04_LATE_ACTUAL",json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":run(P(sys.argv[1]),sys.argv[2],P(sys.argv[3]) if len(sys.argv)>3 else None)
