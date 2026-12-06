"""Actual local K01 projection from reproduced authenticated S03 stages."""
import collections,json,pathlib,sys,tempfile,time
import sap
import sap_v2_contract as c
import k01_song_knowledge as k
import s03_retained_interval_control as s03
P=pathlib.Path
def run(w,head):
    rows=[]
    def consume(alias,parent,stage,contract,plan,report,bundle,producer,kw):
        t=time.monotonic()
        before={p:c.file_sha(stage/p) for p in sap.inventory(stage)}
        args=(parent,stage,contract,plan,report,bundle,producer)
        raw=k.derive(*args,**kw);z=json.loads(raw)
        c.need(z["acceptedClaims"]==0 and z["knowledge_admission"]=="NONE" and z["rights"]=="UNKNOWN","K01 scope")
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
            c.need(k.readback(f.read_bytes(),*args,**kw)==z,"K01 actual file readback")
            reject("denied_authority",lambda:k.derive(*args,**dict(kw,authorize=lambda _:False)))
            reject("wrong_bundle",lambda:k.derive(parent,stage,contract,plan,report,"0"*64,producer,**kw))
            bad=json.loads(raw);bad["records"][0]["state"]="VERIFIED"
            reject("candidate_promotion",lambda:k.readback(c.canonical(bad),*args,**kw))
            c.need(k.readback(f.read_bytes(),*args,**kw)==z,"K01 restored readback")
        c.need(before=={p:c.file_sha(stage/p) for p in sap.inventory(stage)},"K01 immutable S03")
        rows.append(dict(alias=alias,source_sha256=z["source_sha256"],projection_sha256=k.sha(raw),parent_build_id=z["parent_build_id"],
            records=len(z["records"]),kinds=dict(counts),states=dict(states),kg_links=sum(map(len,z["kg_links"].values())),
            distinct_claim_refs=sorted({v["claim_ref"] for ll in z["kg_links"].values() for v in ll}),original_text_refs=refs,
            overlay_sha256=z["kg_overlay_sha256"],knowledge_admission=z["knowledge_admission"],negative_controls=neg,actual_abstention_contrasts=sum(len(x["contrasts"]) for x in z["records"]),synthetic_negative_case_links=sum(v["negative_case"] is not None for ll in z["kg_links"].values() for v in ll),upstream_interval_states=z["upstream_role_states"]["intervals"],
            parent_unchanged=True,elapsed_seconds=time.monotonic()-t,acceptedClaims=0))
    s03.run(w,head,consume_successor=consume)
    c.need(len(rows)==2,"K01 two real sources")
    print("K01_ACTUAL_PROJECTION",json.dumps(dict(rows=rows,provider_calls=0,external_transfer=False,acceptedClaims=0),sort_keys=True),flush=True)
if __name__=="__main__":run(P(sys.argv[1]),sys.argv[2])
