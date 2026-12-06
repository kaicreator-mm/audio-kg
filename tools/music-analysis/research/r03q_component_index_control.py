"""Mixed-validity fixture through actual R03Q import and existing SAP index.
No provider invocation, genuine semantic judgment, full validate or publish.
"""
import copy,io,json,pathlib,struct,sys,tempfile,wave
from jsonschema import ValidationError
import sap
import sap_v2_contract as c
import r03q_combined as r
import r03q_component_import as m
P=pathlib.Path
D="docs/architecture/v020/sap-v2/"
def run(repo):
    schema=(repo/(D+"R03Q-COMBINED-RESPONSE.schema.json")).read_bytes()
    prompt=(repo/(D+"R03Q-COMBINED-AUDIO-PROMPT.md")).read_bytes()
    store={}
    def put(raw):h=r.sha(raw);store[h]=raw;return h
    def wav(n):
        f=io.BytesIO()
        with wave.open(f,"wb") as w:
            w.setparams((1,2,16000,n,"NONE","not compressed"));w.writeframes(struct.pack("<h",100)*n)
        return f.getvalue()
    source_raw=wav(64000);source=put(source_raw);a=wav(32000);clock=dict(sample_rate_hz=16000,frame_count=64000,source_channels=1)
    audio=dict(sha256=put(a),bytes=len(a),start_frame=16000,end_frame=48000,mapping_sha256=put(b"fixture native 1-3 seconds"))
    ev={"clock":dict(sha256=put(c.canonical(clock)),provenance_sha256=put(b"fixture clock"),locator="clock.json")}
    snap=c.snapshot(put(b"fixture intent"),source,clock,put(b"fixture recipe"),audio,ev,{"lyrics":"unavailable"})
    brief=c.canonical(dict(source=source,evidence=ev));perm=put(b"fixture permission no dispatch")
    limits=dict(audio_bytes=len(a),audio_frames=32000,response_bytes=65536,calls=1,timeout_seconds=600)
    req=r.prepare(snap,brief,prompt,schema,"FIXTURE_ONLY_NO_DISPATCH",perm,limits,resolve_blob=store.get,
        permission_resolver=lambda s,u,p,a,route:(s,u,p,a,route)==(source,"external_processing",perm,audio,"FIXTURE_ONLY_NO_DISPATCH"))
    qh=r.sha(req)
    empty=lambda:dict(status="ABSTAIN",reason="not assessed fixture",items=[])
    obs=lambda ref:dict(status="CANDIDATE",reason=None,items=[dict(text="hand-authored fixture only",evidence=[ref])])
    sup=dict(kind="SUPPLIED",evidence_id="clock")
    def plan(kind,lang):return dict(kind=kind,target_language=lang,change="fixture change",expected_effect="fixture effect",constraints="fixture constraint",risk="fixture risk",evidence=[sup])
    z=dict(format="audio-kg-r03q-combined-response/1",request_sha256=qh,source_sha256=source,audio_access="DECLARED",
        components={k:empty() for k in r.ROLES},dimensions={k:empty() for k in r.DIMENSIONS},
        adaptation=dict(status="CANDIDATE",reason=None,plans=[plan("COVER","my"),plan("REARRANGEMENT","my")]),acceptedClaims=0)
    z["components"]["lyrics"]=obs(dict(kind="SUPPLIED",evidence_id="later-not-supplied"))
    z["components"]["sections"]=obs(dict(kind="AUDIO_DECLARED",start_seconds=0,end_seconds=2))
    z["components"]["arrangement"]=obs(sup)
    del z["components"]["expression"]
    z["dimensions"]["overall"]=obs(sup)
    z["dimensions"]["harmony"]={"unexpected":"invalid"}
    del z["dimensions"]["lyric_melody"]
    raw=c.canonical(z);rh=r.sha(raw)
    auth=lambda s,q,r:(s,q,r)==(source,qh,rh)
    opts=dict(expected_request_sha=qh,expected_response_sha=rh,authorize_import=auth)
    report,children=m.inspect(snap,req,raw,schema,**opts)
    state=json.loads(report)["states"]
    assert len(state)==17 and set(children)=={"sections","arrangement","review:overall","adaptation"}
    assert state["lyrics"]["status"]==state["review:harmony"]["status"]=="FAILED"
    assert state["expression"]["status"]==state["review:lyric_melody"]["status"]=="NOT_RUN"
    assert state["song_knowledge"]["reason"]=="DECLARED_ABSTENTION"
    rejects=[]
    def reject(label,f):
        try:f()
        except (ValueError,ValidationError):rejects.append(label)
        else:raise AssertionError(label)
    reject("strict_full_response",lambda:r.inspect_response(snap,req,raw,schema,expected_request_sha=qh,expected_response_sha=rh))
    reject("import_authority",lambda:m.inspect(snap,req,raw,schema,**dict(opts,authorize_import=lambda *a:False)))
    wrong=copy.deepcopy(z);wrong["source_sha256"]="0"*64;wrong_raw=c.canonical(wrong)
    reject("wrong_source",lambda:m.inspect(snap,req,wrong_raw,schema,**dict(opts,expected_response_sha=r.sha(wrong_raw),authorize_import=lambda *a:True)))
    reject("raw_drift",lambda:m.inspect(snap,req,raw+b" ",schema,**opts))
    bad=copy.deepcopy(z);bad["audio_access"]="NOT_ACCESSIBLE";br=c.canonical(bad)
    rr,cc=m.inspect(snap,req,br,schema,**dict(opts,expected_response_sha=r.sha(br),authorize_import=lambda s,q,h:(s,q,h)==(source,qh,r.sha(br))))
    assert json.loads(rr)["states"]["sections"]["status"]=="FAILED" and set(cc)==set(children)-{"sections"}
    with tempfile.TemporaryDirectory(prefix="r03q-component-index-") as tmp:
        root=P(tmp);(root/"evidence").mkdir()
        # Preserve the raw response unchanged, stage candidates only under evidence.
        blobs={"raw":raw,"import":report,**{"child-"+k.replace(":","-"):v for k,v in children.items()}}
        artifacts=[]
        def add(id,rel,data):
            f=root/rel;f.write_bytes(data)
            artifacts.append(dict(id=id,path=rel,bytes=len(data),sha256=r.sha(data),media_type="application/json",provenance_id="r03q-fixture",waveform=None))
        add("metadata","metadata.json",c.canonical(dict(content_sha256=source,title=None,artist=None,language=None)))
        for k,v in blobs.items():add(k,"evidence/"+k+".json",v)
        components={k:dict(status="NOT_RUN",reason="outside fixture scope",artifacts=[]) for k in c.COMPONENTS}
        components["metadata"]=dict(status="PARTIAL",reason="fixture only",artifacts=["metadata"])
        components["evidence"]=dict(status="PARTIAL",reason="candidate import only",artifacts=list(blobs))
        roles={k:dict(status="NOT_RUN",reason="not a canonical SAP role asset",artifact_id=None,witness_sha256=None) for k in c.ROLES}
        for k in ("metadata","sections","activity","review","adaptation"):roles[k].update(status="PARTIAL",reason="candidate evidence only")
        roles["metadata"]["artifact_id"]="metadata"
        roles["lyrics"].update(status="FAILED",reason="fixture rejected child")
        profile=c.profile("generation-assets",source,{})
        desc=dict(format="audio-kg-song-asset/1",source=dict(content_sha256=source,bytes=len(source_raw),source_ref="synthetic-fixture",decode_recipe_sha256=audio["mapping_sha256"]),
            timeline=clock,build=dict(id="0"*64,status="PARTIAL",producer_head="1"*40,producer_manifest_sha256=r.sha(report),plan_sha256=r.sha(req),profile_sha256=r.sha(c.canonical(profile))),
            rights={k:dict(status="UNKNOWN",receipt_sha256=None) for k in sap.USAGES},components=components,
            provenance=[dict(id="r03q-fixture",method="synthetic component import; no provider")],artifacts=artifacts,acceptedClaims=0)
        summary=lambda text:dict(summary_md=text,summary_json={})
        sums=dict(package=dict(summary_md="Synthetic semantic candidate index",summary_json={"sap_v2_output":c.output_descriptor(profile,roles)}),
            components={k:summary(k) for k in components},artifacts={x["id"]:summary(x["path"]) for x in artifacts})
        bid=sap.index(root,desc,sums,[],repo/"docs/architecture/v020/song-assets")
        indexed=c.read_indexed_output(root,None);assert indexed["status"]=="PARTIAL" and all(v["status"]!="AVAILABLE" for v in indexed["roles"].values())
        # Consume actual SQLite artifact locators, then independently recompute imported bytes.
        db=sap.ro(root/"manifest.sqlite")
        try:
            saved={i:sap.safe(root,p).read_bytes() for i,p in db.execute("SELECT id,path FROM artifact") if i!="metadata"}
            assert db.execute("SELECT count(*) FROM part").fetchone()[0]==0
            assert db.execute("SELECT count(*) FROM rights WHERE status='PERMITTED'").fetchone()[0]==0
        finally:db.close()
        saved_children={k:saved["child-"+k.replace(":","-")] for k in children}
        assert m.readback(snap,req,saved["raw"],schema,saved["import"],saved_children,**opts)==json.loads(report)
        md=c.render_indexed_manifest(root,None)
        reject("child_tamper",lambda:m.readback(snap,req,raw,schema,report,dict(children,sections=children["sections"]+b"x"),**opts))
        reject("report_tamper",lambda:m.readback(snap,req,raw,schema,report+b"x",children,**opts))
        f=root/"evidence/child-sections.json";f.write_bytes(f.read_bytes()+b"x")
        reject("indexed_artifact_tamper",lambda:c.read_indexed_output(root,None))
        f.write_bytes(children["sections"]);assert c.read_indexed_output(root,None)==indexed
        assert len(rejects)==7
        print("R03Q_COMPONENT_INDEX",json.dumps(dict(source_sha256=source,request_sha256=qh,response_sha256=rh,report_sha256=r.sha(report),
            states=state,children={k:r.sha(v) for k,v in children.items()},indexed_artifacts=len(artifacts),indexed_roles=len(indexed["roles"]),
            available_roles=0,part_count=0,missing_required=indexed["missing_required"],build_id=bid,markdown_sha256=r.sha(md),
            exact_readback=True,audio_inaccessible_isolated=True,negatives=rejects,scope="synthetic fixture-only; staged SAP index, no full validation or publication",acceptedClaims=0),sort_keys=True),flush=True)
if __name__=="__main__":run(P(sys.argv[1]))
