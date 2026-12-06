"""Actual local K01 projection from reproduced authenticated S03 stages."""
import collections,json,pathlib,sys,tempfile,time
import sap
import sap_v2_contract as c
import k01_song_knowledge as k
import k01_professional_view as pv
import k01_indexed_successor as ix
import sqlite3
import s03_retained_interval_control as s03
P=pathlib.Path
def run(w,head,consume_index=None,consume_technical=None):
    rows=[]
    repo=P(__file__).resolve().parents[3]
    paths=["pipelines/music-analysis/song_assets/"+x for x in ("k01_song_knowledge.py","k01_professional_view.py","k01_indexed_successor.py")]+["tools/music-analysis/research/k01_retained_knowledge_control.py"]
    own_producer=c.canonical(dict(format="audio-kg-k01-producer/1",head=head,assets={p:c.file_sha(repo/p) for p in paths},acceptedClaims=0))
    def consume(alias,parent,stage,contract,plan,report,bundle,producer,kw,src,native):
        t=time.monotonic()
        before={p:c.file_sha(stage/p) for p in sap.inventory(stage)}
        args=(parent,stage,contract,plan,report,bundle,producer)
        raw=k.derive(*args,**kw);z=json.loads(raw)
        c.need(z["acceptedClaims"]==0 and z["knowledge_admission"]=="NONE" and z["rights"]=="UNKNOWN","K01 scope")
        view=pv.professional(z);view_raw=c.canonical(view)
        c.need(len(view["plans"])==4 and sum(len(x["findings"]) for x in view["dimensions"].values())==7 and all(x["execution_state"]=="BLOCKED_UNQUALIFIED" for x in view["plans"]),"K01 actual professional view")
        transitions=[x for x in z["records"] if x["kind"]=="musical_label_transition"]
        c.need(all(len(x["evidence"])==2 and x["state"]=="CANDIDATE" and all(v["original"]["observation_id"]==x["value"]["observation_id"] for v in x["evidence"]) for x in transitions),"K01 transition source binding")
        counts=collections.Counter(x["kind"] for x in z["records"]);states=collections.Counter(x["state"] for x in z["records"])
        c.need(counts["historical_finding"]==7 and counts["historical_plan"]==4 and counts["decoded_peak"]==1 and counts["mix_reference"] in (12,24),"K01 actual content")
        c.need(all(l["state"]=="INSUFFICIENT_EVIDENCE" for ll in z["kg_links"].values() for l in ll),"K01 no admission")
        c.need(any(z["kg_links"].values()),"K01 actual KG links")
        c.need("missing_intervals" not in counts and "missing_song_knowledge" not in counts and z["upstream_role_states"]["intervals"]==dict(p08="NOT_RUN",s03="PARTIAL"),"K01 no stale upstream absence")
        c.need(all(v["negative_case"] is None or v["negative_case"]["scope"]=="SYNTHETIC_EXPECTED_NOT_SONG_OBSERVATION" for ll in z["kg_links"].values() for v in ll),"K01 synthetic case boundary")
        refs=sum(len(x["value"]["original_cards"]) for x in z["records"] if x["kind"] in ("historical_finding","historical_plan"))
        neg=[]
        def reject(label,fn):
            try:fn()
            except ValueError:neg.append(label)
            else:raise AssertionError(label)
        with tempfile.TemporaryDirectory(prefix="k01-projection-") as d:
            f=P(d)/"knowledge.json";f.write_bytes(raw)
            vf=P(d)/"professional.json";vf.write_bytes(view_raw)
            c.need(c.canonical(pv.professional(k.readback(f.read_bytes(),*args,**kw)))==vf.read_bytes(),"K01 professional readback")
            c.need(k.readback(f.read_bytes(),*args,**kw)==z,"K01 actual file readback")
            reject("denied_authority",lambda:k.derive(*args,**dict(kw,authorize=lambda _:False)))
            reject("wrong_bundle",lambda:k.derive(parent,stage,contract,plan,report,"0"*64,producer,**kw))
            bad=json.loads(raw);bad["records"][0]["state"]="VERIFIED"
            reject("candidate_promotion",lambda:k.readback(c.canonical(bad),*args,**kw))
            bad=json.loads(raw);plan_row=next(x for x in bad["records"] if x["kind"]=="historical_plan");plan_row["value"]["original"]["review_finding_ids"]=["foreign"]
            reject("foreign_finding",lambda:pv.professional(bad))
            c.need(k.readback(f.read_bytes(),*args,**kw)==z,"K01 restored readback")
            dest=P(d)/"successor";dest.mkdir()
            indexed=ix.stage(parent,stage,dest,src,native,contract,plan,report,bundle,producer,own_producer,**kw)
            def reopen(**over):
                return ix.readback(parent,stage,dest,contract,plan,report,bundle,producer,k.sha(raw),k.sha(own_producer),**dict(kw,**over))
            c.need(reopen()==indexed,"K01 actual successor reopen")
            c.need((dest/"evidence/song-knowledge.json").read_bytes()==raw and (dest/"evidence/k01-professional.json").read_bytes()==view_raw,"K01 indexed canonical bytes")
            reject("indexed_authority",lambda:reopen(authorize=lambda _:False))
            q=dest/"evidence/k01-professional.json";saved=q.read_bytes()
            try:
                q.write_bytes(saved+b"x");reject("indexed_view_tamper",reopen)
            finally:q.write_bytes(saved)
            dbpath=dest/"manifest.sqlite";saved=dbpath.read_bytes()
            try:
                db=sqlite3.connect(dbpath)
                try:
                    db.execute("UPDATE part SET state='MEASURED' WHERE id=?",(next(x["id"] for x in z["records"] if x["state"]=="CANDIDATE"),))
                    db.execute("UPDATE package SET build_id=?",(sap.build_identity(db),));db.commit()
                finally:db.close()
                reject("self_consistent_candidate_promotion",reopen)
            finally:dbpath.write_bytes(saved)
            c.need(reopen()==indexed,"K01 restored successor reopen")
            if consume_index is not None:consume_index(alias,dest,indexed,reopen,src,native)
        c.need(before=={p:c.file_sha(stage/p) for p in sap.inventory(stage)},"K01 immutable S03")
        rows.append(dict(alias=alias,source_sha256=z["source_sha256"],projection_sha256=k.sha(raw),parent_build_id=z["parent_build_id"],
            indexed=indexed,professional_sha256=k.sha(view_raw),professional_dimensions={d:len(v["findings"]) for d,v in view["dimensions"].items()},plan_kinds=dict(collections.Counter(v["kind"] for v in view["plans"])),plans_blocked=len(view["plans"]),transition_kinds=dict(collections.Counter(v["value"]["kind"] for v in transitions)),records=len(z["records"]),kinds=dict(counts),states=dict(states),kg_links=sum(map(len,z["kg_links"].values())),
            distinct_claim_refs=sorted({v["claim_ref"] for ll in z["kg_links"].values() for v in ll}),original_text_refs=refs,
            overlay_sha256=z["kg_overlay_sha256"],knowledge_admission=z["knowledge_admission"],negative_controls=neg,actual_abstention_contrasts=sum(len(x["contrasts"]) for x in z["records"]),synthetic_negative_case_links=sum(v["negative_case"] is not None for ll in z["kg_links"].values() for v in ll),upstream_interval_states=z["upstream_role_states"]["intervals"],
            parent_unchanged=True,elapsed_seconds=time.monotonic()-t,acceptedClaims=0))
    s03.run(w,head,consume_successor=consume,consume_technical=consume_technical)
    c.need(len(rows)==2,"K01 two real sources")
    print("K01_ACTUAL_PROJECTION",json.dumps(dict(rows=rows,provider_calls=0,external_transfer=False,acceptedClaims=0),sort_keys=True),flush=True)
if __name__=="__main__":run(P(sys.argv[1]),sys.argv[2])
