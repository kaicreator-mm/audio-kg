"""R04 task-owned successor fragment and scoped configurations.

Keep existing 44 EXP and original registry records immutable. Actual Git
pins and receipt bytes are supplied by the owning exact-readback controller.
No production state promotion or new catalog format.
"""
import copy,json
import technical_registry as reg
import r04_combination_witness as w
import sap_v2_contract as c
D="docs/architecture/v020/sap-v2/"
Q="tools/music-analysis/research/"
ROWS=(
    ("beats","CAP-R02AI-FEATURES@1","IMPL-R02AI-FEATURES@1"),
    ("chords","CAP-R02AI-FEATURES@1","IMPL-R02AI-FEATURES@1"),
    ("beats","CAP-R02AI-PERIODICITY@1","IMPL-R02AI-PERIODICITY@1"),
    ("chords","CAP-R02AI-RHYTHM@1","IMPL-R02AI-RHYTHM@1"),
    ("chords","CAP-R02AI-HARMONY@1","IMPL-R02AI-HARMONY@1"),
    ("acoustic","CAP-P04-CHANNEL@1","IMPL-P04-CHANNEL@1"),
)
def build(fragments,history,actual,assets,*,read_blob,verify_git):
    """Construct limited R04 records and exact config/adaptation receipts."""
    opts=dict(verify_git=verify_git,verify_evidence=lambda *a:False,verify_qualification=lambda *a:False)
    base=reg.build(fragments,set(c.ROLES),history,**opts)
    c.need(len(base["records"])==122 and len(history)==44 and len(base["evaluations"])==22,"baseline index")
    c.need(reg.sha(reg.canonical(base))=="7b0a051af197e653964d4363062eb5b06048dbc59bd08c39633351035eb8accf","baseline index pin")
    r=base["records"]
    receipts={}
    for name,h in actual.items():
        raw=read_blob(h);c.need(isinstance(raw,bytes) and w.sha(raw)==h,"actual R04 evidence")
        z=json.loads(raw);c.need(z["exit"]==0 and z["acceptedClaims"]==0,"actual R04 scope")
        receipts[name]=z
    c.need(set(actual)=={"matched","two_child"},"R04 actual receipt set")
    c.need(receipts["matched"]["status"]=="PASS_SCOPED_LIMITED_BASELINE"
           and receipts["matched"]["aggregate"]["supplement_executed"]==0
           and receipts["two_child"]["status"]=="PASS_SCOPED_CONSTRUCTED_ORACLE_MECHANISM"
           and receipts["two_child"]["result"]["actual_process_calls"]==2,"R04 receipt disposition")
    fragment=dict(format=reg.FORMAT,owner="R04",records=[],roles={},evaluations=[])
    for name,tag,scope,entry in [
        ("matched","MATCHED","Two retained local 20-second source intervals; fixed fallback; no accuracy reference","analyze"),
        ("two_child","TWO-CHILD","One constructed 8-second reference; oracle supplement mechanism only","run"),
    ]:
        ev="R04:"+name+"-1";iid="IMPL-R04-"+tag;cid="CAP-R04-"+tag
        fragment["evaluations"].append(dict(id=ev,receipt_sha256=actual[name],scope=scope,result="LIMITED"))
        fragment["records"] += [
            dict(id=iid,version=1,kind="IMPLEMENTATION",state="PRESENT",title="R04 "+tag+" scoped implementation",scope=scope,
                refs={"algorithms":["ALG-HARMONY@1","ALG-BEATS@1"]},assets=assets[name],entry=entry,
                license_state="UNRESOLVED",runtime_state="SCOPED_TESTED",evidence=[ev]),
            dict(id=cid,version=1,kind="CAPABILITY",state="LIMITED",title="R04 "+tag+" scoped capability",scope=scope,
                roles=["beats","chords"],refs={"implementations":[iid+"@1"]},evidence=[ev],
                reason="Actual bounded experimental witness, not production qualification or general accuracy.")
        ]
        for role in ("beats","chords"):
            fragment["roles"].setdefault(role,dict(capabilities=[],gap=""))["capabilities"].append(cid+"@1")
    lookup={**r,**{reg.key(x):x for x in fragment["records"]}}
    configs=[];adaptations={}
    for name,tag,scope in [("matched","MATCHED","RETAINED_LOCAL"),("two_child","TWO-CHILD","CONSTRUCTED_ORACLE")]:
        ck="COMBO-R04-"+tag+"@1";cid="CAP-R04-"+tag+"@1";iid="IMPL-R04-"+tag+"@1"
        bindings=[]
        for role,cap,impl in (*ROWS,("beats",cid,iid),("chords",cid,iid)):
            bindings.append(dict(role=role,capability=cap,implementation=impl,
                evaluation_ids=sorted(set(lookup[cap]["evidence"])|set(lookup[impl]["evidence"]))))
        adapt=dict(format="audio-kg-r04-combination-adaptation/1",combination=ck,scope=scope,state="LIMITED",
            bindings=bindings,receipts={name:actual[name]},acceptedClaims=0)
        raw=c.canonical(adapt);h=w.sha(raw);adaptations[h]=raw
        fragment["records"].append(dict(id=ck.split("@")[0],version=1,kind="COMBINATION",state="LIMITED",
            title="R04 "+tag+" limited combination",scope=scope,refs={"capabilities":sorted({x["capability"] for x in bindings})},
            evidence=["R04:"+name+"-1"],adaptation_sha256=h,
            reason="No production qualification; actual automatic enhancement unavailable." if name=="matched" else "Independent constructed oracle only; not automatic enhancement."))
        configs.append(dict(format="audio-kg-r04-combination-config/1",combination=ck,scope=scope,state="LIMITED",
            adaptation_sha256=h,bindings=bindings,production_dispatch=False,acceptedClaims=0))
    def read(h):return adaptations[h] if h in adaptations else read_blob(h)
    allf=[*fragments,fragment]
    index=reg.build(allf,set(c.ROLES),history,**opts)
    c.need(reg.canonical(index)==reg.canonical(reg.build(list(reversed(allf)),set(c.ROLES),history,**opts)),"successor deterministic index")
    verified=[w.inspect_config(index,z,read) for z in configs]
    c.need(all(index["records"][k]==v for k,v in r.items()),"historical record mutation")
    c.need(all(index["evaluations"][k]==v for k,v in base["evaluations"].items()),"historical evaluation mutation")
    c.need(not any(x["state"]=="QUALIFIED" for x in index["records"].values()),"unexpected production grant")
    # Actual negative controls against assembled real registry.
    rejected=[]
    def reject(label,fn):
        try:fn()
        except (ValueError,KeyError):rejected.append(label)
        else:raise AssertionError(label)
    z=configs[0];e=z["bindings"][-1]
    reject("production_consumer",lambda:reg.bind_consumer(index,reg.sha(reg.canonical(index)),e["role"],e["capability"],e["implementation"],
        z["combination"],z["adaptation_sha256"],"f"*64,authorize=lambda _:True))
    reject("missing_adaptation",lambda:w.inspect_config(index,z,lambda h:None if h==z["adaptation_sha256"] else read(h)))
    reject("tampered_receipt",lambda:w.inspect_config(index,z,lambda h:read(h)+b"x" if h==actual["matched"] else read(h)))
    bad=copy.deepcopy(z);bad["bindings"][0]["implementation"]="IMPL-R02AI-HARMONY@1"
    reject("wrong_exact_implementation",lambda:w.inspect_config(index,bad,read))
    bad=copy.deepcopy(z);bad["production_dispatch"]=True
    reject("production_flag",lambda:w.inspect_config(index,bad,read))
    conflict=copy.deepcopy(fragment);conflict["evaluations"]=[]
    reject("duplicate_fragment",lambda:reg.build([*allf,conflict],set(c.ROLES),history,**opts))
    report=dict(format="audio-kg-r04-combination-index/1",registry_sha256=reg.sha(reg.canonical(index)),
        records=len(index["records"]),roles=len(index["roles"]),evaluations=len(index["evaluations"]),history=len(history),
        configurations=verified,production_dispatchable=[],negative_controls=rejected,acceptedClaims=0)
    return fragment,configs,adaptations,report
