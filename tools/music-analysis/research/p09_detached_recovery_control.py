"""Actual independent-process readback of the completed aggregate source run."""
import pathlib,sys,json,hashlib
import sap
import sap_v2_contract as c
import p09_detached_recovery as recovery
from music_algorithms import rhythm
P=pathlib.Path;ROOT=P(__file__).resolve().parents[3]
SOURCE="8db8c65d6ab0da941ee0072e2a9d0599c3a1bb88464cc239d207475e0cc129e7"
def run(w):
    doc=sap.read_json(ROOT/"docs/architecture/v020/sap-v2/P09-AGGREGATE-FOUR-NATIVE-FIRST-RESULT.json")
    expected=c.canonical(doc["result"]);pin=recovery.sha(expected);z=doc["result"]
    root=w/doc["retention"]["relative_root"];old=w/"t05-execution-7408431366"
    c.need(c.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895","P09 original admission")
    mf=w/"t05-live-candidate-7f8ca05.private.json"
    c.need(c.file_sha(mf)=="6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5","P09 manifest")
    c.need(SOURCE in {x["sha256"] for x in sap.read_json(mf)["sources"]},"P09 admitted source")
    f=next(x for x in sap.read_json(old/"sources/manifest.json")["files"] if x["sha256"]==SOURCE);src=sap.safe(old/"sources",f["file"])
    def auth(s,a,h):return (s,a,h)==(SOURCE,z["arm_sha256"],pin) and c.file_sha(src)==SOURCE
    # Read-only actual ledger/receipt snapshots before and after detached use.
    files=(root/"unified.sqlite",root/"aggregate-result.json",root/"delivery/catalog.sqlite")
    before={p.name:c.file_sha(p) for p in files}
    result,payloads=recovery.recover(root,src,expected,pin,authorize=auth)
    neg=[]
    for label,raw,h,a in (("wrong_anchor",expected,"0"*64,auth),("denied_authority",expected,pin,lambda *a:False),("altered_receipt",c.canonical(dict(z,same_arm_all_stages=False)),pin,auth)):
        try:recovery.recover(root,src,raw,h,authorize=a)
        except ValueError:neg.append(label)
        else:raise AssertionError(label)
    c.need(before=={p.name:c.file_sha(p) for p in files},"P09 detached read-only ledger")
    # Evaluate actual observed pulse evidence, not independent oracle beats.
    o=payloads["mix_cpu"]["observation"];lo,hi=o["interval"];clock=o["clock"];rate=o["resampling_mapping"]["target_rate_hz"]
    a,b=o["resampling_mapping"]["target_start_frame"],o["resampling_mapping"]["target_end_frame"]
    c.need(clock["sample_rate_hz"]==2*rate and lo==2*a and hi==2*b and all((v-lo)%2==0 for v in o["beats"]),"P09 exact observed beat coordinate conversion")
    beats=[(v-lo)//2 for v in o["beats"]]
    route=rhythm.choose(dict(sample_rate_hz=rate,frame_count=b-a,source_channels=1),beats,o["periodicity"])
    result.update(negative_controls=neg,immutable_ledger=True,actual_detector_gate=dict(route=route["route"],reason=route["reason"],observed_beats=len(beats),periodicity=o["periodicity"],supplement_state="NOT_ADMITTED_REAL_ROUTE" if route["route"]=="BEAT_SYNC_CQT" else "NOT_TRIGGERED",qualification="LIMITED_NO_AUTOMATIC_ENHANCEMENT"))
    print("P09_DETACHED_ACTUAL",json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":run(P(sys.argv[1]))
