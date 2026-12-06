"""S03 actual retained source control: use P08's authorized reproduction."""
import pathlib,tempfile,json,sys,time
import sap_v2_contract as c
import s03_interval_assets as s
import p08_retained_normalization_control as p08
P=pathlib.Path
def run(w,head):
    results=[]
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
        results.append(dict(alias=alias,clock=z["clock"],bundle_sha256=h,staged_build_id=z["staged_build_id"],p08_plan_sha256=plan,p08_report_sha256=report,intervals=counts,
            relations=len(z["relations"]),contains=sum(x["predicate"]=="contains" for x in z["relations"]),overlaps=sum(x["predicate"]=="overlaps" for x in z["relations"]),
            note_run_summary=z["note_run_summary"],rhythm_groups=len(z["rhythm_groups"]),rhythm_irregular_groups=z["omissions"]["rhythm_irregular_groups"],structure_candidates=len(z["structure_candidates"]),feature_refs=len(refs),feature_states={k:sum(v["state"]==k for v in refs) for k in ("MEASURED_WINDOW","CANDIDATE_VALID","ABSTAINED")},feature_role_counts={k:sum(v["role"]==k for v in refs) for k in ("acoustic","pitch","timbre")},feature_reference_sha256=s.sha(c.canonical(z["feature_references"])),rendered=rendered,negative_controls=rejects,unavailable=z["unavailable"],elapsed_seconds=time.monotonic()-t,acceptedClaims=0))
    p08.run(w,head,consume=consume)
    c.need(len(results)==2,"two real sources")
    print("S03_ACTUAL_INTERVALS",json.dumps(dict(rows=results,provider_calls=0,external_transfer=False,acceptedClaims=0),sort_keys=True),flush=True)
if __name__=="__main__":run(P(sys.argv[1]),sys.argv[2])
