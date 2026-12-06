"""P06 local request/import adapter. Fixture-only; no provider dispatch or truth grant."""
import pathlib
import sap
import scoped_module_binding as scoped
import pipeline_v2_intent as intent
import pipeline_v2_encoded_audio as encoded
import pipeline_v2_prepare as prep
import r03q_combined as combined
import r03q_component_import as components
import sap_v2_contract as contract

ROUTE = "FIXTURE_ONLY_NO_DISPATCH"
ROLE_MAP = {"lyrics":"lyrics", "sections":"sections", "arrangement":"activity",
            "expression":"expression", "song_knowledge":"song_knowledge",
            "adaptation":"adaptation"}

SELECTIONS = [
    ("CAP-R03Q-PRESEAL@1","IMPL-R03Q-PRESEAL@1"),
    ("CAP-R03Q-COMPONENT-IMPORT@1","IMPL-R03Q-COMPONENT-IMPORT@1"),
]

def bind_r03q(registry_raw, registry_sha, *, read_asset, read_evidence, authorize):
    return scoped.bind([(registry_raw,registry_sha)],SELECTIONS,
            read_asset=read_asset,read_evidence=read_evidence,authorize=authorize)

def prepare_request(path, intent_bytes, expected_intent_sha, prepared, samples,
                    expected_prepared_sha, start, end, prompt, schema, permission,
                    limits, *, authorize_local, authorize_fixture, registry_args):
    """Bind actual P02 source/recipe/encoded bytes and a deterministic preseal brief.
    The fixture permission resolver is separate from local source authorization.
    No callable provider transport and no externally authorized route in this slice.
    """
    binding = bind_r03q(**registry_args)
    plan = intent.load_intent(intent_bytes)
    contract.need(combined.sha(intent_bytes)==expected_intent_sha, "P06 intent anchor")
    source = plan["source"]
    actual = intent.source_identity(path,source["content_sha256"],source["source_ref"],source["group"])
    contract.need(actual==source and authorize_local(actual) is True,"P06 current source authority")
    contract.need(isinstance(permission,bytes) and bool(permission),"P06 fixture permission bytes")
    obj = prep.verify_pcm(prepared,samples,expected_prepared_sha,source)
    verify = lambda i,s,h: (i,s,h)==(expected_intent_sha,source,expected_prepared_sha)
    audio,mapping,snapshot = encoded.make(prepared,samples,expected_prepared_sha,source,
                    expected_intent_sha,start,end,authorize_local=authorize_local,
                    verify_intent=verify,max_bytes=limits["audio_bytes"])
    snap = contract.load_snapshot(snapshot)
    brief = contract.canonical(dict(format="audio-kg-p06-preseal-brief/1",
                source_sha256=source["content_sha256"],snapshot_sha256=combined.sha(snapshot),
                clock=snap["clock"],audio=snap["audio"],evidence=snap["evidence"],
                unavailable=snap["unavailable"],module_binding_sha256=combined.sha(binding),acceptedClaims=0))
    blobs = {combined.sha(b):b for b in (intent_bytes,prepared,audio,mapping,permission,
                contract.canonical(obj["native"]),contract.canonical(obj["quality"]),
                contract.canonical(obj["native"]["recipe"]),brief,prompt,schema)}
    request = combined.prepare(snapshot,brief,prompt,schema,ROUTE,combined.sha(permission),limits,
                resolve_blob=blobs.get,permission_resolver=authorize_fixture)
    return dict(snapshot=snapshot,brief=brief,audio=audio,mapping=mapping,request=request,
                permission=permission,prompt=prompt,schema=schema,binding=binding)

def role_states(report):
    """Map evidence candidates to SAP roles; never fabricate canonical event assets."""
    states=combined.load(report)["states"]
    def row(items):
        if any(x["reason"]=="CANDIDATE_ONLY" for x in items):
            status,reason="PARTIAL","semantic candidate evidence only"
        elif any(x["status"]=="FAILED" for x in items):
            status,reason="FAILED","semantic child rejected"
        elif any(x["status"]=="PARTIAL" for x in items):
            status,reason="PARTIAL","semantic abstention"
        else:
            status,reason="NOT_RUN","semantic child missing"
        return dict(status=status,reason=reason,artifact_id=None,witness_sha256=None)
    result={v:row([states[k]]) for k,v in ROLE_MAP.items()}
    result["review"]=row([states["review:"+k] for k in combined.DIMENSIONS])
    return result

def import_return(bundle, raw, *, expected_request_sha, expected_response_sha,
                  authorize_import, authorize_fixture, registry_args):
    """Recheck request-bound byte pins and current fixture/import authority."""
    q=combined.load(bundle["request"]);s=contract.load_snapshot(bundle["snapshot"])
    contract.need(q["route"]==ROUTE and q["snapshot_sha256"]==combined.sha(bundle["snapshot"]),
                  "P06 fixture route")
    for key in ("brief","prompt","schema","permission"):
        contract.need(combined.sha(bundle[key])==q[key+"_sha256"],"P06 request object drift")
    contract.need(combined.sha(bundle["audio"])==s["audio"]["sha256"] and
                  len(bundle["audio"])==s["audio"]["bytes"] and
                  combined.sha(bundle["mapping"])==s["audio"]["mapping_sha256"],"P06 audio mapping drift")
    contract.need(bind_r03q(**registry_args)==bundle["binding"] and
                  combined.load(bundle["brief"])["module_binding_sha256"]==combined.sha(bundle["binding"]),
                  "P06 current module binding")
    contract.need(authorize_fixture(s["source_sha256"],"external_processing",
                    q["permission_sha256"],s["audio"],ROUTE) is True,"P06 current fixture authority")
    report,children=components.inspect(bundle["snapshot"],bundle["request"],raw,bundle["schema"],
                  expected_request_sha=expected_request_sha,expected_response_sha=expected_response_sha,
                  authorize_import=authorize_import)
    return report,children,role_states(report)

def readback(bundle, raw, report, children, roles, **kwargs):
    actual=import_return(bundle,raw,**kwargs)
    contract.need(actual==(report,children,roles),"P06 candidate readback drift")
    return combined.load(report)

def _payloads(bundle, raw, report, children):
    """All outputs remain evidence, not canonical SAP musical role files."""
    data = {"p06-raw": raw, "p06-report": report,
            "p06-snapshot":bundle["snapshot"],"p06-brief":bundle["brief"],
            "p06-request":bundle["request"],"p06-mapping":bundle["mapping"],
            "p06-binding":bundle["binding"]}
    data.update({"p06-child-"+k.replace(":","-"):v for k,v in children.items()})
    return data

def stage_candidates(root,bundle,raw,*,provenance_id,**kwargs):
    """Fresh, trusted local SAP staging only; S04 owns publish/seal, P09 ledger.
    Return artifact descriptors and role delta for the existing SAP index.
    A partially written stage is never a published result.
    """
    report,children,roles=import_return(bundle,raw,**kwargs)
    return _stage_payloads(root,_payloads(bundle,raw,report,children),provenance_id),roles

def _stage_payloads(root,data,provenance_id):
    """Internal writer; only called after route-specific verified import."""
    root=pathlib.Path(root)
    contract.need(root.is_dir() and not root.is_symlink() and
                  not (root/"manifest.sqlite").exists(),"P06 fresh staging")
    evidence=root/"evidence"
    contract.need(not evidence.is_symlink(),"P06 evidence symlink")
    evidence.mkdir(exist_ok=True)
    artifacts=[]
    for key,value in sorted(data.items()):
        rel="evidence/"+key+".json"
        target=root/rel
        contract.need(not target.exists() and not target.is_symlink(),"P06 artifact collision")
        artifacts.append(dict(id=key,path=rel,bytes=len(value),sha256=combined.sha(value),
                    media_type="application/json",provenance_id=provenance_id,waveform=None))
    for a in artifacts:
        with (root/a["path"]).open("xb") as f:
            f.write(data[a["id"]])
    return artifacts

def read_indexed_candidates(root,bundle,raw,**kwargs):
    """Read actual indexed artifact bytes, membership and source/clock.
    This validates the candidate evidence set; not a substitute for S04 or
    the whole SAP contract readback.
    """
    report,children,roles=import_return(bundle,raw,**kwargs)
    _read_indexed_payloads(root,bundle["snapshot"],_payloads(bundle,raw,report,children))
    return report,roles

def _read_indexed_payloads(root,snapshot,expected):
    """Internal actual index consumer; not a new index or publication path."""
    root=pathlib.Path(root)
    snap=contract.load_snapshot(snapshot)
    db=sap.ro(sap.safe(root,"manifest.sqlite"))
    try:
        package=db.execute("SELECT content_sha256,sample_rate_hz,frame_count,source_channels FROM package").fetchone()
        clock=snap["clock"]
        contract.need(package==(snap["source_sha256"],clock["sample_rate_hz"],clock["frame_count"],clock["source_channels"]),
                      "P06 indexed source clock")
        rows={i:(p,n,h) for i,p,n,h in db.execute("SELECT id,path,bytes,sha256 FROM artifact WHERE id LIKE 'p06-%'")}
        contract.need(set(rows)==set(expected),"P06 indexed candidate set")
        members={a for a, in db.execute("SELECT artifact_id FROM component_artifact WHERE component_key='evidence'")}
        contract.need(set(expected)<=members,"P06 indexed evidence membership")
        for key,value in expected.items():
            path,size,pin=rows[key]
            contract.need(path=="evidence/"+key+".json" and size==len(value) and
                          pin==combined.sha(value) and sap.safe(root,path).read_bytes()==value,
                          "P06 indexed candidate drift")
    finally:db.close()
