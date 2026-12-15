"""R4.8 E01: read-only successor over the existing EXP/EX evidence.

No alternate canonical ledger, automatic route selection, render or grant.
"""
import hashlib,json,re
from pathlib import Path
import argparse

FORMAT="audio-kg-r48-experience-successor/1"
MAX_ASSET=8*1024*1024
MAX_FEEDBACK=100

def need(ok,msg):
    if not ok:raise ValueError(msg)

def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def seal(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def pin(x):
    return type(x) is str and re.fullmatch(r"[a-f0-9]{64}",x) is not None

def read(root,path):
    p=(root/path).resolve()
    need(p.is_relative_to(root) and p.is_file() and p.stat().st_size<=MAX_ASSET,"ASSET_BOUND")
    return p.read_bytes()

def resolve(value,selector):
    for token in selector.split("/"):
        value=value[int(token)] if isinstance(value,list) else value[token]
    return value

def load(root,manifest_path="docs/architecture/v020/v02/r4.8/implementation/E01-EXPERIENCE-SUCCESSOR.json"):
    root=Path(root).resolve()
    m=json.loads(read(root,manifest_path))
    need(m["format"]==FORMAT and m["execution_authority"] is False and m["quality"]=="NOT_ASSESSED","SCOPE")
    raw={}
    for name,p in m["pins"].items():
        b=read(root,p["path"])
        need(blob(b)==p["git_blob"],"STALE_EVIDENCE:"+name)
        raw[name]=b
    canon=json.loads(raw["canonical"])
    base=json.loads(raw["baseline"])
    succ=json.loads(raw["successor"])
    receipt=json.loads(raw["receipt"])
    need(len(canon["entries"])==m["canonical_exp_count"] and len(base["nodes"])==m["legacy_candidate_count"]
         and len(base["rules"])==m["legacy_rule_count"] and len(succ["reviewed_local_supplements"])==m["legacy_supplement_count"],"INHERITANCE")
    need(canon["acceptedClaims"]==0 and receipt["execution_authority"] is False,"LEGACY_SCOPE")
    need(succ["baseline_sha256"]==hashlib.sha256(raw["baseline"]).hexdigest()
         and succ["receipt_sha256"]==hashlib.sha256(raw["receipt"]).hexdigest(),"LEGACY_BINDING")
    ids=set()
    for row in m["attempts"]:
        need(row["id"] not in ids and row["execution_authority"] is False and row["quality"]=="NOT_ASSESSED","ATTEMPT_SCOPE")
        ids.add(row["id"]);e=row["evidence"]
        if e["asset"]=="receipt":
            r=resolve(receipt,e["selector"]);n=base["nodes"][r["candidate"]]
            need(row["route"]==r["candidate"] and row["source_sha256"]==r["input"]["sha256"]
                 and row["implementation_sha256"]==r["source_sha256"]==n["source"]["sha256"]
                 and row["parameters"]==r["parameters"] and row["result"]==r["status"]
                 and row["negative"]==r.get("control") and row["facts"]==r["facts_before_call"],"ATTEMPT_BINDING")
        else:
            need(e["selector"].encode() in raw[e["asset"]],"ATTEMPT_LOCATOR")
    exp={e["id"] for e in canon["entries"]}
    for r in m["rules"]:
        need(r["id"] not in ids and set(r["canonical_refs"])<=exp and r["evidence"]["asset"] in raw
             and r["execution_authority"] is False and r["quality"]=="NOT_ASSESSED","RULE_BINDING")
        ids.add(r["id"])
    return m,base,succ

def query(m,base,succ,unit,facts,route=None):
    need(type(facts) is dict and all(type(v) is bool for v in facts.values()),"EXPLICIT_BOOL_FACTS")
    local=[]
    for r in m["rules"]:
        if r["unit"]!=unit or (route is not None and r["route"]!=route):continue
        unknown=[k for k in r["required"] if k not in facts]
        false=[k for k in r["required"] if facts.get(k) is False]
        local.append(dict(r,context="CONTRADICTED" if false else "MISSING" if unknown else "CONTEXT_PRESENT_NOT_QUALIFIED",unknown=unknown,contradicted=false))
    legacy=[]
    for ident in base["unit_groups"].get(unit,[]):
        if route is not None and ident!=route:continue
        n=base["nodes"][ident]
        # Historical navigation, not live implementation qualification.
        legacy.append(dict(candidate=ident,source=n["source"],disposition=n["disposition"],
                           limitations=n["limitations"],rules=[r["id"] for r in base["rules"] if ident in r["subjects"]],
                           feedback=[r["id"] for r in succ["reviewed_local_supplements"] if ident in r["subjects"]],
                           status="HISTORICAL_REFERENCE_ONLY"))
    return dict(unit=unit,route=route,rules=local,legacy=legacy,
                attempts=[r for r in m["attempts"] if r["unit"]==unit and (route is None or r["route"]==route)],
                execution_authority=False,quality="NOT_ASSESSED",automatic_selection=False)

def preview(events):
    """D01 event shape only. Caller must verify actual receipt and persist reviewed delta."""
    need(type(events) is list and len(events)<=MAX_FEEDBACK,"FEEDBACK_BOUND")
    seen={}
    for e in events:
        need(type(e) is dict and set(e)==set("slot route source_sha256 implementation_sha256 recipe_sha256 receipt_sha256 version parameters cost_seconds result negative scope".split()),"FEEDBACK_FIELDS")
        need(type(e["slot"]) is str and re.fullmatch(r"R48-DEV-0[1-5]-[HGER]",e["slot"]) is not None,"DEV_SLOT")
        need(type(e["route"]) is str and 0<len(e["route"])<=128 and type(e["version"]) is str and re.fullmatch(r"[a-f0-9]{40}",e["version"]) is not None,"ROUTE_VERSION")
        need(e["scope"]=="DEV_UNREVIEWED" and e["result"] in ("RENDERED","FAILED","HOLD","NO_CHANGE","ROLLED_BACK"),"FEEDBACK_SCOPE")
        # Missing-source/refused slots have no invented source, route or recipe hash.
        # Every event still needs a real terminal receipt digest for later resolution.
        missing_ok=e["result"] in ("FAILED","HOLD")
        need(pin(e["receipt_sha256"]) and all(pin(e[k]) or (missing_ok and e[k] is None)
             for k in ("source_sha256","implementation_sha256","recipe_sha256")),"FEEDBACK_PINS")
        need(e["negative"] is None or (type(e["negative"]) is str and 0<len(e["negative"])<=512),"NEGATIVE")
        need(e["result"] not in ("FAILED","HOLD","ROLLED_BACK") or e["negative"] is not None,"NEGATIVE_REQUIRED")
        need(e["cost_seconds"] is None or (type(e["cost_seconds"]) in (int,float) and 0<=e["cost_seconds"]<=86400),"COST")
        need(e["parameters"] is None or type(e["parameters"]) is dict,"PARAMETERS")
        key=(e["slot"],e["route"],e["recipe_sha256"],e["receipt_sha256"])
        fingerprint=seal(e)
        if key in seen:need(seen[key]["fingerprint"]==fingerprint,"FEEDBACK_CONFLICT")
        else:seen[key]={"event":json.loads(json.dumps(e,allow_nan=False)),"fingerprint":fingerprint}
    return dict(state="PENDING_REVIEW_NOT_INGESTED",events=list(seen.values()),execution_authority=False,quality="NOT_ASSESSED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True)
    p.add_argument("unit");p.add_argument("--route");p.add_argument("--facts",default="{}")
    a=p.parse_args()
    m,b,s=load(a.root)
    print(json.dumps(query(m,b,s,a.unit,json.loads(a.facts),a.route),ensure_ascii=False,indent=2))

if __name__=="__main__":main()
