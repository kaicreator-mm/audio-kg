"""R04 finite configuration witness, not an SMT solver or execution grant.

Pure checks on a finite capability policy. Actual native solver availability
is separate; enumeration is the documented fallback. Scope is one matched
mix arm, no full SAP graph or external dispatch.
"""
import itertools,json,hashlib
import sap_v2_contract as c
import technical_registry as reg
BASE="FIXED_CQT_CANDIDATE"
ADAPT="BEAT_SYNC_CQT"
SCOPES=("RETAINED_LOCAL","CONSTRUCTED_ORACLE","PRODUCTION")
COSTS=("wall_seconds","host_bytes","gpu_bytes","output_bytes","provider_calls")
def sha(raw):return hashlib.sha256(raw).hexdigest()

def check(cfg,policy):
    """Fail closed on exact recipe, dependency, trigger and cumulative scope."""
    c.need(set(cfg)=={"scope","baseline","supplement","gate","oracle","shared","source_match","current_authority","budget","external_calls"},"config fields")
    c.need(cfg["scope"] in SCOPES and cfg["baseline"] in (False,True) and cfg["supplement"] in (False,True)
           and cfg["gate"] in ("CONSISTENT_PULSE","AMBIGUOUS") and cfg["budget"] in ("FIT","EXCEEDED")
           and all(type(cfg[k]) is bool for k in ("baseline","supplement","oracle","shared","source_match","current_authority"))
           and type(cfg["external_calls"]) is int and cfg["external_calls"] in (0,1),"config domains")
    if cfg["scope"]=="PRODUCTION":return "PRODUCTION_BLOCKED"
    if not cfg["current_authority"]:return "AUTHORITY"
    if not cfg["source_match"]:return "SOURCE_CLOCK"
    if cfg["external_calls"]:return "EXTERNAL_CALL"
    if cfg["budget"]!="FIT":return "BUDGET"
    if not cfg["baseline"]:return "BASELINE_REQUIRED"
    if cfg["scope"]=="RETAINED_LOCAL" and cfg["oracle"]:return "ORACLE_FORBIDDEN"
    if cfg["supplement"]:
        if not cfg["shared"]:return "STATIC_FEATURE_REQUIRED"
        if cfg["scope"]=="RETAINED_LOCAL" and not policy["actual_enhancement_qualified"]:return "ENHANCEMENT_UNQUALIFIED"
        if cfg["scope"]=="CONSTRUCTED_ORACLE" and not cfg["oracle"]:return "ORACLE_SCOPE_REQUIRED"
        if cfg["gate"]!="CONSISTENT_PULSE":return "TRIGGER"
    return "ALLOWED_EVALUATION_ONLY"

def enumerate_witness(policy):
    c.need(policy=={"actual_enhancement_qualified":False,"production_qualified":False},"frozen limited policy")
    fields=("scope","baseline","supplement","gate","oracle","shared","source_match","current_authority","budget","external_calls")
    domains=(SCOPES,(False,True),(False,True),("CONSISTENT_PULSE","AMBIGUOUS"),(False,True),(False,True),
             (False,True),(False,True),("FIT","EXCEEDED"),(0,1))
    counts={};allowed=[];n=0
    for vals in itertools.product(*domains):
        z=dict(zip(fields,vals));status=check(z,policy);n+=1;counts[status]=counts.get(status,0)+1
        if status=="ALLOWED_EVALUATION_ONLY":allowed.append(z)
    # Independent constructive oracle for the allowed set. It does not call check.
    expected=[]
    for scope in SCOPES[:2]:
        for gate,shared,oracle in itertools.product(domains[3],domains[5],(False,True) if scope=="CONSTRUCTED_ORACLE" else (False,)):
            expected.append(dict(scope=scope,baseline=True,supplement=False,gate=gate,oracle=oracle,shared=shared,
                source_match=True,current_authority=True,budget="FIT",external_calls=0))
    expected.append(dict(scope="CONSTRUCTED_ORACLE",baseline=True,supplement=True,gate="CONSISTENT_PULSE",oracle=True,
        shared=True,source_match=True,current_authority=True,budget="FIT",external_calls=0))
    c.need(sorted(map(c.canonical,allowed))==sorted(map(c.canonical,expected)),"finite policy mismatch")
    c.need(n==1536 and len(allowed)==13,"finite domain size")
    return dict(format="audio-kg-r04-finite-witness/1",scope="ONE_MIX_ARM_EVALUATION_ONLY",engine="DETERMINISTIC_ENUMERATION",
        checked=n,allowed_count=len(allowed),rejected_count=n-len(allowed),reason_counts=counts,
        allowed=allowed,independent_constructive_set_match=True,production_allowed=0,acceptedClaims=0)

def inspect_config(idx,config,read_blob):
    """Resolve actual exact implementation -> capability -> adaptation -> combination -> role.
    Limited research scopes are explicit and never call the production authorizer.
    """
    c.need(config["format"]=="audio-kg-r04-combination-config/1" and config["acceptedClaims"]==0,"config identity")
    c.need(config["state"]=="LIMITED" and config["production_dispatch"] is False,"config production prohibited")
    rows=idx["records"];combo=rows[config["combination"]]
    c.need(combo["kind"]=="COMBINATION" and combo["state"]=="LIMITED","combination scope")
    adapt_raw=read_blob(config["adaptation_sha256"])
    c.need(isinstance(adapt_raw,bytes) and sha(adapt_raw)==config["adaptation_sha256"],"adaptation evidence pin")
    adapt=json.loads(adapt_raw)
    c.need(adapt["format"]=="audio-kg-r04-combination-adaptation/1" and adapt["combination"]==config["combination"]
           and adapt["state"]=="LIMITED" and adapt["acceptedClaims"]==0,"adaptation identity")
    c.need(combo["adaptation_sha256"]==config["adaptation_sha256"],"combination adaptation drift")
    c.need(adapt["bindings"]==config["bindings"] and adapt["scope"]==config["scope"],"adaptation binding")
    c.need(set(combo["refs"]["capabilities"])=={x["capability"] for x in config["bindings"]},"combination closure")
    for entry in config["bindings"]:
        role,cap,impl=entry["role"],entry["capability"],entry["implementation"]
        c.need(role in idx["roles"] and cap in idx["roles"][role]["capabilities"],"SAP role binding")
        cp,ip=rows[cap],rows[impl]
        c.need(cp["kind"]=="CAPABILITY" and cp["state"] in ("LIMITED","DISCOVERED") and ip["kind"]=="IMPLEMENTATION"
               and ip["state"]=="PRESENT" and impl in cp["refs"]["implementations"] and ip["assets"],"exact limited implementation")
        ev=entry["evaluation_ids"]
        c.need(ev and set(ev)==set(cp["evidence"])|set(ip["evidence"]),"evaluation coverage")
        for name in ev:
            e=idx["evaluations"][name]
            raw=read_blob(e["receipt_sha256"])
            c.need(isinstance(raw,bytes) and sha(raw)==e["receipt_sha256"] and e["result"] in ("PASS","LIMITED"),"actual evaluation evidence")
    for name,h in adapt["receipts"].items():
        raw=read_blob(h)
        c.need(isinstance(raw,bytes) and sha(raw)==h,"combination receipt pin")
        obj=json.loads(raw)
        c.need(obj["acceptedClaims"]==0 and obj["exit"]==0,"combination receipt scope")
    return dict(combination=config["combination"],scope=config["scope"],bindings=len(config["bindings"]),
                roles=sorted({x["role"] for x in config["bindings"]}),production_dispatch=False,adaptation_sha256=config["adaptation_sha256"])
