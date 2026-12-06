"""R04 cross-component limited successor; consume exact actual readback only."""
import json,copy
import technical_registry as reg
import sap_v2_contract as c
import r04_combination_witness as w

def build(fragments,history,receipt_sha,asset,prior_configs,*,read_blob,verify_git):
    opts=dict(verify_git=verify_git,verify_evidence=lambda *a:False,verify_qualification=lambda *a:False)
    old=reg.build(fragments,set(c.ROLES),history,**opts)
    c.need(reg.sha(reg.canonical(old))=="fb2f3695ea05630f6ffffa1294c0863175fa8a699d600a3df5225168aa84f27d","prior R04 index")
    raw=read_blob(receipt_sha);c.need(isinstance(raw,bytes) and w.sha(raw)==receipt_sha,"cross receipt pin")
    doc=json.loads(raw)
    c.need(doc["exit"]==0 and doc["status"]=="PASS_SCOPED_ACTUAL_READ_ONLY_INTEROPERABILITY" and doc["acceptedClaims"]==0,"cross receipt scope")
    data=doc["result"];rows=data["rows"]
    c.need(len(rows)==2 and len(data["negative_controls"])==10 and data["actual_dsp_calls"]==data["provider_calls"]==0 and data["external_transfer"] is False,"cross actual receipt")
    roles=sorted(k for k,v in rows[0]["role_status"].items() if v=="PARTIAL")
    c.need(len(roles)==15 and all(set(x["role_status"])==set(c.ROLES) and {k for k,v in x["role_status"].items() if v=="PARTIAL"}==set(roles) and all(v in ("PARTIAL","NOT_RUN") for v in x["role_status"].values()) and x["common_bounded_interval"]==[0,352800] and x["metrics"]["P06_audio"]=="NOT_USED" for x in rows),"cross role and interval scope")
    cid="CAP-R04-CROSS-COMPONENT@1";iid="IMPL-R04-CROSS-COMPONENT@1";ck="COMBO-R04-CROSS-COMPONENT@1";ev="R04:cross-component-1"
    scope="RETAINED_CROSS_COMPONENT_READ_ONLY"
    summary="Two retained source-local joins; P03 native geometry, P04 20s, P05 8s, P06 text only; no production or truth."
    fragment=dict(format=reg.FORMAT,owner="R04",records=[
        dict(id=iid.split("@")[0],version=1,kind="IMPLEMENTATION",state="PRESENT",title="Cross-component retained consumer",scope=summary,refs={"algorithms":["ALG-CLOCK@1","ALG-SEMANTIC@1"]},assets=[asset],entry="run",license_state="UNRESOLVED",runtime_state="SCOPED_TESTED",evidence=[ev]),
        dict(id=cid.split("@")[0],version=1,kind="CAPABILITY",state="LIMITED",title="Cross-component partial evidence",scope=summary,roles=roles,refs={"implementations":[iid]},evidence=[ev],reason="Partial candidate readback only; not independent availability or dispatch.")
    ],roles={role:dict(capabilities=[cid],gap="") for role in roles},evaluations=[dict(id=ev,receipt_sha256=receipt_sha,scope=summary,result="LIMITED")])
    # Upstream exact registered capabilities bind to their actual declared role.
    # P03 alignment is a quality diagnostic, not an individual stem grant.
    upstream=[("quality","CAP-P03-ALIGNMENT@1","IMPL-P03-ALIGNMENT@1"),("acoustic","CAP-P04-ACOUSTIC-FRAMES@1","IMPL-P04-ACOUSTIC-FRAMES@1"),
              ("beats","CAP-R02AI-FEATURES@1","IMPL-R02AI-FEATURES@1"),("chords","CAP-R02AI-HARMONY@1","IMPL-R02AI-HARMONY@1"),("sections","CAP-P04-RECURRENCE@1","IMPL-P04-RECURRENCE@1")]
    upstream += [(role,"CAP-P05-FEATURE-PAYLOAD@1","IMPL-P05-FEATURE-PAYLOAD@1") for role in ("pitch","notes","timbre","activity")]
    upstream += [(role,"CAP-P06-RETAINED-TEXT@1","IMPL-P06-RETAINED-TEXT@1") for role in ("review","adaptation")]
    lookup={**old["records"],**{reg.key(x):x for x in fragment["records"]}}
    bindings=[dict(role=role,capability=cap,implementation=impl,evaluation_ids=sorted(set(lookup[cap]["evidence"])|set(lookup[impl]["evidence"]))) for role,cap,impl in [*upstream,*[(k,cid,iid) for k in roles]]]
    adapt=dict(format="audio-kg-r04-combination-adaptation/1",combination=ck,scope=scope,state="LIMITED",bindings=bindings,receipts={"cross_component":receipt_sha},acceptedClaims=0)
    adaptation=c.canonical(adapt);h=w.sha(adaptation)
    fragment["records"].append(dict(id=ck.split("@")[0],version=1,kind="COMBINATION",state="LIMITED",title="Retained cross-component partial join",scope=scope,refs={"capabilities":sorted({x["capability"] for x in bindings})},evidence=[ev],adaptation_sha256=h,reason="No independent source quality, no production or external audio permission. Quality diagnostic lineage is not quality role availability."))
    config=dict(format="audio-kg-r04-combination-config/1",combination=ck,scope=scope,state="LIMITED",adaptation_sha256=h,bindings=bindings,production_dispatch=False,acceptedClaims=0)
    allf=[*fragments,fragment];idx=reg.build(allf,set(c.ROLES),history,**opts)
    c.need(reg.canonical(idx)==reg.canonical(reg.build(list(reversed(allf)),set(c.ROLES),history,**opts)),"successor order")
    c.need(all(idx["records"][k]==v for k,v in old["records"].items()) and all(idx["evaluations"][k]==v for k,v in old["evaluations"].items()),"prior identity mutation")
    configs=[*prior_configs,config]
    read=lambda key:adaptation if key==h else read_blob(key)
    report=[w.inspect_config(idx,x,read) for x in configs]
    negative=[]
    def reject(name,fn):
        try:fn()
        except (ValueError,KeyError):negative.append(name)
        else:raise AssertionError(name)
    for cf in configs:
        e=cf["bindings"][-1]
        reject(cf["combination"]+":production",lambda:reg.bind_consumer(idx,reg.sha(reg.canonical(idx)),e["role"],e["capability"],e["implementation"],cf["combination"],cf["adaptation_sha256"],"f"*64,authorize=lambda _:True))
    reject("cross_receipt_tamper",lambda:w.inspect_config(idx,config,lambda key:raw+b"x" if key==receipt_sha else read(key)))
    bad=copy.deepcopy(config);bad["bindings"][0]["role"]="stem_vocals"
    reject("diagnostic_role_promotion",lambda:w.inspect_config(idx,bad,read))
    c.need(not any(x["state"]=="QUALIFIED" for x in idx["records"].values()),"production state")
    return fragment,configs,adaptation,dict(format="audio-kg-r04-combination-index/2",registry_sha256=reg.sha(reg.canonical(idx)),records=len(idx["records"]),roles=len(idx["roles"]),evaluations=len(idx["evaluations"]),history=len(history),configurations=report,production_dispatchable=[],negative_controls=negative,acceptedClaims=0)
