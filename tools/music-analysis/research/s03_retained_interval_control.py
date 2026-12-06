"""S03 actual retained source control: use P08's authorized reproduction."""
import pathlib,tempfile,json,sys,time
import sap_v2_contract as c
import s03_interval_assets as s
import p08_retained_normalization_control as p08
import s03_indexed_successor as successor
import sap
P=pathlib.Path
def run(w,head,consume_successor=None,consume_technical=None):
    results=[]
    repo=P(__file__).resolve().parents[3];contract=repo/"docs/architecture/v020/song-assets"
    codepaths=["pipelines/music-analysis/song_assets/"+x for x in ("s03_interval_assets.py","s03_feature_references.py","s03_indexed_successor.py")]+["tools/music-analysis/research/s03_retained_interval_control.py"]
    producer=c.canonical(dict(format="audio-kg-s03-producer/1",head=head,assets={k:c.file_sha(repo/k) for k in codepaths},acceptedClaims=0))
    def consume(alias,root,src,native,plan,report,schema,kw):
        t=time.monotonic();raw=s.derive(root,plan,report,schema,**kw);h=s.sha(raw);z=json.loads(raw)
        c.need(z["technical_alignment"] is not None and z["technical_alignment"]["receipt"]["source_sha256"]==z["source_sha256"],"S03 actual technical receipt")
        rejects=[]
        def reject(label,fn):
            try:fn()
            except ValueError:rejects.append(label)
            else:raise AssertionError(label)
        with tempfile.TemporaryDirectory(prefix="s03-retained-") as d:
            d=P(d);(d/"intervals.json").write_bytes(raw)
            c.need(s.derive(root,plan,report,schema,**kw)==(d/"intervals.json").read_bytes(),"S03 exact rederive")
            counts={};rendered=[]
            for x in z["intervals"]:
                ident=x["id"];wav,receipt=s.render(raw,h,ident,src,native,authorize=lambda a,i:a==raw and i==ident)
                # Actual file playback decode already checked by render; verify persisted bytes.
                f=d/(ident+".wav");f.write_bytes(wav);c.need(c.file_sha(f)==receipt["wav_sha256"],"S03 rendered bytes")
                counts[x["kind"]]=counts.get(x["kind"],0)+1;rendered.append(receipt)
            c.need(rendered,"actual rendered intervals")
            refs=[v for rr in z["feature_references"].values() for v in rr]
            c.need(refs and all(v["intersection"][0]<v["intersection"][1] for v in refs),"S03 actual typed window references")
            # Restore actual staged numeric file after a deliberate corruption.
            import sap
            feat=sap.safe(root,"features/pitch.npz");saved=feat.read_bytes()
            try:
                feat.write_bytes(saved+b"x")
                reject("numeric_payload_tamper",lambda:s.derive(root,plan,report,schema,**kw))
            finally:feat.write_bytes(saved)
            c.need(s.derive(root,plan,report,schema,**kw)==raw,"S03 restored feature readback")
            reject("wrong_bundle_pin",lambda:s.render(raw,"0"*64,z["intervals"][0]["id"],src,native,authorize=lambda *a:True))
            reject("denied_render",lambda:s.render(raw,h,z["intervals"][0]["id"],src,native,authorize=lambda *a:False))
            reject("unknown_interval",lambda:s.render(raw,h,"not-present",src,native,authorize=lambda *a:True))
            reject("upstream_authority",lambda:s.derive(root,plan,report,schema,authorize=lambda _:False,verify_receipt=kw["verify_receipt"]))
            c.need(all(x["scope"]=="TEMPORAL_ONLY_NOT_MUSICAL_ALIGNMENT" for x in z["relations"]),"S03 relation scope")
            before={k:c.file_sha(root/k) for k in sap.inventory(root)}
            dest=d/"successor";dest.mkdir()
            indexed=successor.stage(root,dest,src,native,contract,plan,report,producer,**kw)
            def reopen(**over):
                return successor.readback(root,dest,contract,plan,report,h,s.sha(producer),**dict(kw,**over))
            c.need(reopen()==indexed,"S03 fresh indexed readback")
            f=dest/"evidence/s03-locators.json";saved=f.read_bytes()
            try:
                f.write_bytes(saved+b"x");reject("indexed_locator_tamper",reopen)
            finally:f.write_bytes(saved)
            reject("indexed_upstream_authority",lambda:reopen(authorize=lambda _:False))
            c.need(reopen()==indexed and before=={k:c.file_sha(root/k) for k in sap.inventory(root)},"S03 immutable parent and restored successor")
            if consume_successor is not None:consume_successor(alias,root,dest,contract,plan,report,h,s.sha(producer),kw,src,native)
        results.append(dict(alias=alias,clock=z["clock"],bundle_sha256=h,staged_build_id=z["staged_build_id"],p08_plan_sha256=plan,p08_report_sha256=report,intervals=counts,
            relations=len(z["relations"]),contains=sum(x["predicate"]=="contains" for x in z["relations"]),overlaps=sum(x["predicate"]=="overlaps" for x in z["relations"]),
            note_run_summary=z["note_run_summary"],rhythm_groups=len(z["rhythm_groups"]),rhythm_irregular_groups=z["omissions"]["rhythm_irregular_groups"],structure_candidates=len(z["structure_candidates"]),feature_refs=len(refs),feature_states={k:sum(v["state"]==k for v in refs) for k in ("MEASURED_WINDOW","CANDIDATE_VALID","ABSTAINED")},feature_role_counts={k:sum(v["role"]==k for v in refs) for k in ("acoustic","pitch","timbre")},feature_reference_sha256=s.sha(c.canonical(z["feature_references"])),indexed=indexed,parent_unchanged=True,rendered=rendered,negative_controls=rejects,unavailable=z["unavailable"],elapsed_seconds=time.monotonic()-t,acceptedClaims=0))
    p08.run(w,head,consume=consume,consume_technical=consume_technical)
    c.need(len(results)==2,"two real sources")
    print("S03_ACTUAL_INTERVALS",json.dumps(dict(rows=results,provider_calls=0,external_transfer=False,acceptedClaims=0),sort_keys=True),flush=True)
if __name__=="__main__":run(P(sys.argv[1]),sys.argv[2])
