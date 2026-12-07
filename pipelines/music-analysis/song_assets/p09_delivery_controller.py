"""P09 shared source-local native delivery and late semantic continuation.
Existing S04 publisher and catalog remain owners of immutable publication.
The caller serializes writes to one private delivery root and supplies current
authority and actual P06 consumption. No dispatch, DSP, service or new ledger.
"""
import pathlib,tempfile,sqlite3
import sap
import sap_v2_contract as c
import s04_final_evidence as evidence
import s04_publication as pub
import p09_semantic_late as late
import catalog
P=pathlib.Path

def package(root,receipt):
    root=P(root)
    c.need(set(receipt)=={"source_sha256","build_id","seal_sha256","status","acceptedClaims"} and receipt["status"]=="PARTIAL" and receipt["acceptedClaims"]==0 and all(c.pin(receipt[k]) for k in ("source_sha256","build_id","seal_sha256")),"P09 delivery receipt")
    return sap.safe(root,"published/"+receipt["source_sha256"]+"/"+receipt["build_id"]+"/seal.json").parent

def open_native(root,receipt,*,authorize):
    """Read-only exact native result; no catalog discovery or optional wait."""
    p=package(root,receipt)
    return evidence.open_result(p,receipt["source_sha256"],receipt["build_id"],receipt["seal_sha256"],authorize=authorize)

def continue_late(root,receipt,source,native,contract,producer,*,authorize,consume_current):
    """Rebuild only derived staging/index on replay, never native computation.
    Publish before catalog registration; rerunning after a crash in this
    interval reuses the exact seal and registers both exact builds.
    """
    root=P(root);parent=package(root,receipt)
    open_native(root,receipt,authorize=authorize)
    seal=receipt["seal_sha256"]
    auth=lambda p,h:p==parent and h==seal and authorize(receipt["source_sha256"],receipt["build_id"],h) is True
    first=consume_current()
    def current():
        actual=consume_current()
        c.need(actual==first,"P09 continuation response drift")
        return actual
    args=dict(authorize_parent=auth,consume_current=current)
    # Scratch is private and outside the immutable published tree.
    with tempfile.TemporaryDirectory(prefix=".p09-late-",dir=root) as tmp:
        stage=P(tmp)
        pins=late.stage(parent,seal,stage,source,native,contract,producer,**args)
        def verify(p,e):return p==stage and e==pins and late.readback(parent,seal,stage,contract,producer,**args)==pins
        final,successor=pub.publish(stage,root/"published",pins,verify_stage=verify)
        c.need(successor["build_id"]!=receipt["build_id"] and successor["source_sha256"]==receipt["source_sha256"],"P09 continuation successor identity")
        # Verify the exact actual published result against the reconstructed
        # candidate before allowing it to become discoverable.
        c.need(late.readback(parent,seal,final,contract,producer,**args)==pins and sap.verify(final,successor["seal_sha256"])==successor["build_id"],"P09 continuation published readback")
        c.need(auth(parent,seal),"P09 continuation current parent authority")
        db=sqlite3.connect(root/"catalog.sqlite")
        try:
            catalog.register(db,parent);catalog.register(db,final)
        finally:db.close()
    return successor
