"""Actual constructed source publication and legacy downgrade refusal."""
import pathlib,tempfile,unittest,json,sqlite3
import numpy as np
import soundfile as sf
import sap
import s04_publication as pub
import catalog
import shutil
import sap_v2_contract as c
import pipeline_v2_normalize as n
import p08_staged_output as p08
import s03_indexed_successor as s
from source_clock import NativeClock
P=pathlib.Path
class Publication(unittest.TestCase):
    def test_publish_and_reconcile(self):
        contract=P(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets"
        schema=(contract/"records.schema.json").read_bytes()
        with tempfile.TemporaryDirectory(prefix="s03-index-fixture-") as temp:
            root=P(temp);src=root/"source.wav";R=16000
            sf.write(src,np.zeros((R*8,1),np.float32),R,subtype="FLOAT")
            source=c.file_sha(src);native=NativeClock(src,source,keep_pcm=True)
            clock={k:native.timeline[k] for k in ("sample_rate_hz","frame_count","source_channels")}
            beats=[dict(record_type="event",id="b"+str(i),track="mix",kind="beat",start_frame=i*R//2,end_frame=None,
                state="CANDIDATE",provenance_id="fixture-beats",value=dict(index=i,downbeat=None,bar_index=None,bpm=120),quality_flags=[]) for i in range(9)]
            payload=b"".join(c.canonical(x)+b"\n" for x in beats)
            rec=c.canonical(dict(source=source,fixture=True));rh=n.sha(rec);ph=n.sha(payload)
            obs=dict(id="beat-obs",role="beats",source_sha256=source,clock=clock,interval=[0,R*8],status="PARTIAL",reason="fixture",
                receipt_sha256=rh,payload_sha256=ph,method="fixture",correlation_group="fixture")
            plan=c.canonical(dict(format="audio-kg-p08-normalization-plan/2",source_sha256=source,clock=clock,schema_sha256=n.sha(schema),
                observations=[obs],selected={"beats":["beat-obs"]},alignment=None,preseal=None,numeric=[],historical_text=None,acceptedClaims=0))
            anchor=n.sha(plan);kw=dict(authorize=lambda x:x==plan,verify_receipt=lambda row,a,b:row==obs and a==rec and b==payload)
            blobs={rh:rec,ph:payload};report,files=n.normalize(plan,anchor,schema,read_blob=blobs.get,**kw)
            parent=root/"parent";parent.mkdir();dest=root/"successor";dest.mkdir()
            p08producer=c.canonical(dict(format="audio-kg-p08-producer/1",head="a"*40,assets={"fixture":"a"*64},acceptedClaims=0))
            p08.stage(parent,src,native,contract,plan,anchor,report,files,producer_head="a"*40,producer_manifest=p08producer,read_blob=blobs.get,**kw)
            before={p:c.file_sha(parent/p) for p in sap.inventory(parent)}
            producer=c.canonical(dict(format="audio-kg-s03-producer/1",head="b"*40,assets={"fixture":"b"*64},acceptedClaims=0))
            res=s.stage(parent,dest,src,native,contract,anchor,n.sha(report),producer,**kw)
            self.assertEqual(res["interval_parts"],2);self.assertEqual(res["relation_parts"],8)
            def reopen(**over):return s.readback(parent,dest,contract,anchor,n.sha(report),res["bundle_sha256"],n.sha(producer),**dict(kw,**over))
            self.assertEqual(reopen(),res)
            self.assertEqual(before,{p:c.file_sha(parent/p) for p in sap.inventory(parent)})
            with self.assertRaisesRegex(ValueError,"authority"):reopen(authorize=lambda _:False)
            f=dest/"assets/intervals.jsonl";old=f.read_bytes();f.write_bytes(old+b"x")
            with self.assertRaisesRegex(ValueError,"artifact bytes"):reopen()
            f.write_bytes(old);self.assertEqual(reopen(),res)
            destination=root/"published";destination.mkdir()
            pins={x:res[x] for x in ("build_id","manifest_sqlite_sha256","manifest_md_sha256")}
            verify=lambda p,e:p==dest and e==pins and reopen()==res
            with self.assertRaisesRegex(ValueError,"authority"):pub.publish(dest,destination,pins,verify_stage=lambda *a:False)
            final,receipt=pub.publish(dest,destination,pins,verify_stage=verify)
            self.assertEqual(sap.verify(final,expected_seal=receipt["seal_sha256"]),res["build_id"])
            self.assertEqual(pub.publish(dest,destination,pins,verify_stage=verify),(final,receipt))
            db=sqlite3.connect(root/"catalog.sqlite")
            try:
                self.assertEqual(catalog.reconcile(db,destination)[0]["indexed_parts"],2)
                rows=catalog.lookup(db,"MOTIF")
                self.assertEqual(len(rows),2)
                self.assertEqual(catalog.resolve(db,source,res["build_id"],rows[0]["part_id"]),final)
            finally:db.close()
            fake=root/"downgrade";shutil.copytree(final,fake)
            sd=sap.read_json(fake/"seal.json");sd["format"]="audio-kg-sap-seal/1"
            (fake/"seal.json").write_bytes(sap.canonical(sd))
            with self.assertRaisesRegex(ValueError,"markdown mismatch"):sap.verify(fake)
            with self.assertRaisesRegex(ValueError,"seal anchor"):sap.verify(fake,expected_seal=receipt["seal_sha256"])
            self.assertEqual(reopen(),res)
if __name__=="__main__":unittest.main()
