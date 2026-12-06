"""S04 scoped local publication of authenticated, already indexed v2 stages.

Controller owns source authority, exact anchors, exclusive destination writer
and private storage. No permissions or truth promotion. Existing SAP catalog.
"""
import os,pathlib,shutil,tempfile
import sap
import sap_v2_contract as c
P=pathlib.Path

def _sync(path):
    fd=os.open(path,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)

def publish(stage,destination,expected,*,verify_stage):
    """Verify current upstream evidence then publish immutable exact bytes.
    Stage is never modified. Rename a fresh private sibling; recovery uses
    the existing catalog on the controller-owned publication root.
    """
    stage,destination=map(P,(stage,destination))
    c.need(stage.is_dir() and not stage.is_symlink() and destination.is_dir() and not destination.is_symlink() and stage.resolve()!=destination.resolve() and stage.resolve() not in destination.resolve().parents and destination.resolve() not in stage.resolve().parents,"S04 separate private roots")
    c.need(set(expected)=={"build_id","manifest_sqlite_sha256","manifest_md_sha256"} and all(c.pin(x) for x in expected.values()),"S04 exact stage anchors")
    c.need(callable(verify_stage) and verify_stage(stage,expected) is True,"S04 current stage authority")
    c.need(c.file_sha(stage/"manifest.sqlite")==expected["manifest_sqlite_sha256"] and c.file_sha(stage/"manifest.md")==expected["manifest_md_sha256"],"S04 stage pins")
    report=c.read_indexed_output(stage,None)
    c.need(report["status"]=="PARTIAL" and all(v["status"]!="AVAILABLE" for v in report["roles"].values()),"S04 scoped partial only")
    db=sap.ro(stage/"manifest.sqlite")
    try:
        source,bid,status=db.execute("SELECT content_sha256,build_id,status FROM package").fetchone()
        c.need(bid==expected["build_id"]==sap.build_identity(db) and status=="PARTIAL","S04 stage identity")
        c.need(all(s=="UNKNOWN" for (s,) in db.execute("SELECT status FROM rights")),"S04 no rights grant")
        paths={p for (p,) in db.execute("SELECT path FROM artifact")}
    finally:db.close()
    c.need(sap.inventory(stage)==paths|{"manifest.sqlite","manifest.md"},"S04 stage inventory")
    c.need((stage/"manifest.md").read_bytes()==c.render_indexed_manifest(stage,None),"S04 stage Markdown")
    parent=destination/source;parent.mkdir(mode=0o700,exist_ok=True)
    c.need(not parent.is_symlink() and parent.resolve().parent==destination.resolve(),"S04 publication directory")
    final=parent/bid
    with tempfile.TemporaryDirectory(prefix=".s04-",dir=parent) as tmp:
        private=P(tmp)/"package";private.mkdir(mode=0o700)
        for name in sorted(paths|{"manifest.sqlite","manifest.md"}):
            src=sap.safe(stage,name);target=private/name;target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            shutil.copyfile(src,target)
        c.need(c.file_sha(private/"manifest.sqlite")==expected["manifest_sqlite_sha256"] and c.file_sha(private/"manifest.md")==expected["manifest_md_sha256"],"S04 copied anchors")
        db=sap.ro(private/"manifest.sqlite")
        try:sap.put_json(private/"seal.json",sap.seal_value(private,db,version=2))
        finally:db.close()
        seal=c.file_sha(private/"seal.json")
        c.need(sap.verify(private,expected_seal=seal)==bid,"S04 private verify")
        if final.exists():
            c.need(not final.is_symlink() and sap.verify(final,expected_seal=seal)==bid,"S04 immutable existing result")
        else:
            for p in private.rglob("*"):
                if p.is_file():_sync(p)
            for p in sorted([p for p in private.rglob("*") if p.is_dir()]+[private],key=lambda p:-len(p.parts)):_sync(p)
            # Caller serializes same-source publication. Never replace a nonempty result.
            os.rename(private,final);_sync(parent);_sync(destination)
        c.need(sap.verify(final,expected_seal=seal)==bid,"S04 final readback")
    return final,dict(source_sha256=source,build_id=bid,seal_sha256=seal,status="PARTIAL",acceptedClaims=0)
