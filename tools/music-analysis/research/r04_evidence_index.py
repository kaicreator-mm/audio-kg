"""R04 immutable registry/evidence consumption, not production qualification.

Historical receipt bytes may be Markdown or JSON and need not equal the
current working-tree file. Resolve exact reachable Git revisions; preserve
all historical states. No new database or dispatcher.
"""
import hashlib,json,subprocess,pathlib
import technical_registry as registry
import sap_v2_contract as contract

D="docs/architecture/v020/sap-v2/"
HISTORY=D+"R00-EVALUATION-REGISTRY.json"
SEED=D+"R00A-TECHNICAL-SEED.json"

def sha(raw):return hashlib.sha256(raw).hexdigest()
def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args],stderr=subprocess.DEVNULL)
def oid(raw):return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def read_at(root,commit,path,blob):
    raw=git(root,"show",commit+":"+path)
    contract.need(oid(raw)==blob and git(root,"rev-parse",commit+":"+path).decode().strip()==blob,"R04 Git byte pin")
    return raw

def assemble(root,base,locators):
    """Actual exact readback; an evaluation locator is not a quality grant."""
    contract.need(git(root,"rev-parse",base+"^{commit}").decode().strip()==base,"R04 base anchor")
    paths=git(root,"ls-tree","-r","--name-only",base,"--",D).decode().splitlines()
    fragments=[p for p in paths if p==SEED or ("MODULE-REGISTRY" in p and p.endswith(".json"))]
    blobs={}
    def read(p):
        h=git(root,"rev-parse",base+":"+p).decode().strip()
        raw=read_at(root,base,p,h);blobs[p]=h;return raw
    old_raw=read(HISTORY);old=json.loads(old_raw)
    history={r["id"]:r for r in old["evidence"]}
    fs=[json.loads(read(p)) for p in fragments]
    seed=next(f for f in fs if f["owner"]=="R00A")
    contract.need(len(history)==44 and len(old["cards"])==12 and oid(old_raw)==seed["source"]["r00_registry_blob"],"R04 historical baseline")
    pins={}
    def verify(a):
        k=(a["commit"],a["path"],a["blob"])
        if k not in pins:
            try:read_at(root,*k);pins[k]=True
            except (ValueError,subprocess.CalledProcessError):pins[k]=False
        return pins[k]
    args=dict(verify_git=verify,verify_evidence=lambda *a:False,verify_qualification=lambda *a:False)
    idx=registry.build(fs,set(contract.ROLES),history,**args)
    contract.need(registry.canonical(idx)==registry.canonical(registry.build(list(reversed(fs)),set(contract.ROLES),history,**args)),"R04 deterministic registry")
    expected={e["receipt_sha256"] for e in idx["evaluations"].values()}
    contract.need(set(locators)==expected,"R04 receipt coverage")
    receipts={}
    for h,loc in sorted(locators.items()):
        contract.need(set(loc)=={"commit","path","blob"} and loc["path"].startswith(D),"R04 receipt locator")
        contract.need(subprocess.run(["git","-C",str(root),"merge-base","--is-ancestor",loc["commit"],base],capture_output=True).returncode==0,"R04 receipt revision not reachable")
        raw=read_at(root,loc["commit"],loc["path"],loc["blob"])
        contract.need(sha(raw)==h,"R04 receipt digest")
        receipts[h]=raw
    report=dict(format="audio-kg-r04-evidence-index/1",base=base,fragment_blobs=blobs,
        registry_sha256=registry.sha(registry.canonical(idx)),records=len(idx["records"]),roles=len(idx["roles"]),
        evaluations={k:dict(receipt_sha256=e["receipt_sha256"],locator=locators[e["receipt_sha256"]],result=e["result"])
                     for k,e in sorted(idx["evaluations"].items())},
        unique_receipts=len(receipts),exact_asset_tuples=len(pins),historical_experiences=len(history),historical_cards=len(old["cards"]),
        production_qualified=sum(r["state"]=="QUALIFIED" for r in idx["records"].values()),acceptedClaims=0)
    contract.need(report["production_qualified"]==0,"R04 premature qualification")
    return idx,report,receipts

def locate(root,base,paths_by_digest):
    """Find revision for already identified immutable receipt path/blob pairs."""
    out={}
    for h,(blob,path) in sorted(paths_by_digest.items()):
        contract.need(sha(git(root,"cat-file","blob",blob))==h,"R04 located receipt digest")
        for revision in git(root,"log","--format=%H",base,"--",path).decode().splitlines():
            try:raw=read_at(root,revision,path,blob)
            except (ValueError,subprocess.CalledProcessError):continue
            contract.need(sha(raw)==h,"R04 located path digest")
            out[h]=dict(commit=revision,path=path,blob=blob);break
        contract.need(h in out,"R04 receipt revision unresolved")
    return out
