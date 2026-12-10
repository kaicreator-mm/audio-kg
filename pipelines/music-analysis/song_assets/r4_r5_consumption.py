"""R4->R5 historical DEV evaluation seam. No render, activation or publication."""
import hashlib,json
import sap_v2_contract as c

PINS={
 "COMPOSITION-DEV-ACTUAL-RESULT.json":"4bd5998e8690c6537a3a3c9b119cb1c43aebffbf",
 "TEMPORAL-COMPOSITION-DEV-ACTUAL-RESULT.json":"94c4798068a6504a566bcae450582b73d2974a87",
 "EXPANDED-TIMING-BASELINE-DEV-ACTUAL-RESULT.json":"2b2df3790b3caf8b20ef32b9ba9cb011175d001e",
 "P0-SCOPED-CONSUMPTION-INVENTORY.json":"ad2eedadf5c342414adb5e752db178d82eb92fc0",
}
SCOPE="PRIVATE_HISTORICAL_DEV_EVALUATION"
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def catalog(raw):
    c.need(type(raw) is dict and set(raw)==set(PINS),"evidence set")
    docs={}
    for name,pin in PINS.items():
        b=raw[name];c.need(type(b) is bytes and blob(b)==pin,"evidence pin")
        docs[name]=json.loads(b)
    out={}
    def add(route,row,evidence,consumers,state,inp=None,candidate=None,wav=None):
        k=(route,row["source_sha256"]);c.need(k not in out,"duplicate route")
        out[k]=dict(route=route,ordinal=row["ordinal"],source_sha256=k[1],input_pcm_sha256=inp,candidate_pcm_sha256=candidate,wav_sha256=wav,consumers=consumers,state=state,evidence_blob=PINS[evidence])
    name="COMPOSITION-DEV-ACTUAL-RESULT.json"
    for row in docs[name]["actual"]["rows"]:
        q=row["receipt"];c.need(row["gate_pass"] is True and q["publishable_candidate"] is False,"composition state")
        add("repair_production",row,name,["B02","B03"],"CANDIDATE",q["input_sha256"],q["output_sha256"],row["final"]["sha256"])
    name="TEMPORAL-COMPOSITION-DEV-ACTUAL-RESULT.json"
    for row in docs[name]["actual"]["rows"]:
        q=row.get("receipt",{});state=row["state"]
        if state=="RENDERED_DEV_CANDIDATE":
            c.need(row["gate_pass"] is False,"negative temporal gate")
            state="QUALITY_FAIL"
        c.need(state in ("INHERITED_ABSTENTION","BLOCKED_UPSTREAM_CONTOUR","QUALITY_FAIL"),"temporal state")
        add("pitch_envelope_timing",row,name,["B01"],state,q.get("input_sha256"),q.get("output_sha256"),row.get("wav_sha256"))
    name="EXPANDED-TIMING-BASELINE-DEV-ACTUAL-RESULT.json"
    for row in docs[name]["actual"]["rows"]:
        for route in ("wsola","atempo"):
            q=row["routes"][route];c.need(q["gate_pass"] is True,"timing state")
            add("timing_"+route,row,name,["B01"],"CANDIDATE",q["receipt"]["input_sha256"],q["receipt"]["output_sha256"],q["wav_sha256"])
    c.need(len(out)==14,"fixed route count")
    return out
def decide(raw,request=None,*,authorize=None,verify_artifact=None):
    # Resolve from immutable pinned evidence each time, not a mutable catalog passed by caller.
    entries=catalog(raw)
    def result(state,reason,entry=None):
        return dict(format="audio-kg-r4-r5-consumption-decision/1",state=state,reason=reason,entry=entry,request_sha256=hashlib.sha256(c.canonical(request)).hexdigest() if type(request) is dict else None,execution_authority=False,publication=False,production_adoption=False,r5_activation=False,acceptedClaims=0)
    if request is None:return result("NO_CHANGE","no explicit request")
    required={"consumer","route","source_sha256","input_pcm_sha256","candidate_pcm_sha256","scope","rights_receipt_sha256"}
    if type(request) is not dict or set(request)!=required or not all(type(request[k]) is str for k in ("consumer","route","scope")) or not c.pin(request["source_sha256"]) or any(request[k] is not None and not c.pin(request[k]) for k in ("input_pcm_sha256","candidate_pcm_sha256","rights_receipt_sha256")):
        # Do not canonicalize malformed input (may not be JSON).
        return dict(format="audio-kg-r4-r5-consumption-decision/1",state="REJECTED",reason="malformed request",entry=None,request_sha256=None,execution_authority=False,publication=False,production_adoption=False,r5_activation=False,acceptedClaims=0)
    if request["scope"]!=SCOPE:return result("BLOCKED","scope not admitted")
    if request["consumer"]=="B04":return result("BLOCKED","mastering not qualified")
    entry=entries.get((request["route"],request["source_sha256"]))
    if entry is None or request["consumer"] not in entry["consumers"]:return result("REJECTED","unqualified route/source/consumer")
    if any(request[k]!=entry[k] for k in ("input_pcm_sha256","candidate_pcm_sha256")):return result("REJECTED","input/candidate pin mismatch")
    if not c.pin(request["rights_receipt_sha256"]) or not callable(authorize):return result("BLOCKED","rights unresolved")
    try:
        if authorize(request["source_sha256"],SCOPE,request["rights_receipt_sha256"]) is not True:return result("BLOCKED","rights unresolved")
        if entry["state"]!="CANDIDATE":return result(entry["state"],"historical non-adoption",entry)
        if not callable(verify_artifact) or verify_artifact(dict(entry,consumers=list(entry["consumers"]))) is not True:return result("BLOCKED","artifact unresolved")
    except Exception:return result("BLOCKED","resolver failure")
    return result("EVALUATION_ONLY","exact retained candidate; no selection or dispatch",entry)
