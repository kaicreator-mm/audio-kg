"""Private C01 replay; only a summary is emitted. No SAP write or transfer."""
import pathlib,sys,json
from r03q_combined import load,sha
from v02_r2_semantic_exchange import migrate_legacy
P=pathlib.Path(sys.argv[1])
mh="821ee40f1b9ebdb050e9511d6518bc3b4debf93088a17405dfbca3aecaabbe52"
rh="a0d1cb78af919496456dc0f65089fdf0c1dd285f585d4757bf701d28156fdba6"
manifest=(P/"05_INPUT_MANIFEST.json").read_bytes();assert sha(manifest)==mh
m=load(manifest);blobs={}
for x in m["files"]:
    assert pathlib.Path(x["name"]).name==x["name"] and x["name"] not in blobs
    b=(P/x["name"]).read_bytes();assert sha(b)==x["sha256"] and len(b)==x["bytes"];blobs[x["name"]]=b
assert set(blobs)=={"00_PROMPT.txt","01_EVIDENCE.json","02_TIMELINE.json","03_DOMAIN_GUIDE.txt","04_OUTPUT_SCHEMA.json"}
e=load(blobs["01_EVIDENCE.json"]);t=load(blobs["02_TIMELINE.json"]);i=e["identity"]
assert i==m["pilot"] and t["pilot_id"]==i["pilot_id"] and t["clock"]==i["native_clock"]
ids=list(e["summary"])+[x["id"] for x in e["windows"]]+[x["id"] for rows in t["event_streams"].values() for x in rows]+[x["id"] for x in t["interval_candidates"]]
raw=(P/"result-review-01/GEMINI_RESULT.json").read_bytes()
out=migrate_legacy(raw,blobs["04_OUTPUT_SCHEMA.json"],task_id=i["pilot_id"],source_sha=i["source_sha256"],manifest_sha=mh,clock=t["clock"],evidence_ids=ids,expected_sha=rh,expected_schema_sha=sha(blobs["04_OUTPUT_SCHEMA.json"]),max_bytes=100000)
q=out["inspection"];assert q["findings"]==37 and q["dimensions"]==11 and q["legacy_feedback"]==6 and q["relations"]==14 and q["lyrics"]==28
assert out["normalized_candidate"]["feedback"]["FeatureRequest"]["status"]=="NOT_ASSESSED"
assert out["origin"]=="LOCAL_MIGRATED_NO_PROVIDER_ECHO"
print(json.dumps({"status":"PASS_PRIVATE_CANDIDATE_REPLAY","manifest":mh,"original":rh,"verified_inputs":len(blobs),"inspection":q,"origin":out["origin"]},sort_keys=True))
