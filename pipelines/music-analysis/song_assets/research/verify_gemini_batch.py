"""Actual historical KG task/response batch readback, no fresh model call."""
from pathlib import Path
import sys,tempfile,shutil
import sap,gemini_batch
d,guide,contract=map(Path,sys.argv[1:]);old=d/"kg-context-dev-v2/sap-g01-g02-kg-v1"
returns=d/"kg-context-dev-v2/actual-return-v1";manifest=old/"manifest.json"
pin="af1f9c91235733d7e7cae6bc30247bd0e5cc9c17cef7951ccdb05252764c3fac"
m=sap.read_json(manifest)
sources={r["song"]:(next((d/"sap-successor-23804e2/published").glob("*/"+r["build"])),r["seal"]) for r in m["rows"]}
def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("unexpected acceptance")
report=gemini_batch.validate_batch(old,pin,sources,returns,contract)
assert report["counts"]=={"VALIDATED_CANDIDATE":2,"MISSING":0,"REJECTED":0}
for r in report["rows"]:
    assert r["receipt"]==sap.read_json(returns/(r["song"]+".validated-receipt.json"))
print("ACTUAL",report["counts"],flush=True)
with tempfile.TemporaryDirectory() as td:
    p=Path(td);r=p/"returns";r.mkdir()
    shutil.copyfile(returns/"G01.json",r/"G01.json")
    a=gemini_batch.validate_batch(old,pin,sources,r,contract)
    assert a["counts"]=={"VALIDATED_CANDIDATE":1,"MISSING":1,"REJECTED":0}
    (r/"G02.json").write_text("{}")
    b=gemini_batch.validate_batch(old,pin,sources,r,contract)
    assert b["counts"]=={"VALIDATED_CANDIDATE":1,"MISSING":0,"REJECTED":1}
    assert a["rows"][0]==b["rows"][0]==report["rows"][0]
    reject(lambda:gemini_batch.validate_batch(old,"0"*64,sources,r,contract))
    fresh=p/"fresh"
    newpin=gemini_batch.prepare_batch(fresh,"local-batch-test",sources,contract,guide)
    fresh_report=gemini_batch.validate_batch(fresh,newpin,sources,fresh/"results",contract)
    assert fresh_report["counts"]=={"VALIDATED_CANDIDATE":0,"MISSING":2,"REJECTED":0}
    assert all(x["task_sha256"]!=y["task_sha256"] for x,y in zip(m["rows"],sap.read_json(fresh/"manifest.json")["rows"]))
    (fresh/"TASK.md").write_bytes((fresh/"TASK.md").read_bytes()+b" ")
    reject(lambda:gemini_batch.validate_batch(fresh,newpin,sources,fresh/"results",contract))
    first=next(iter(sources.values()))
    reject(lambda:gemini_batch.prepare_batch(p/"dup","duplicate",{"G01":first,"G02":first},contract,guide))
    print("PARTIAL",a["counts"],"INVALID",b["counts"],"NEW",fresh_report["counts"],"negative_checks=3",flush=True)
assert sap.file_sha(manifest)==pin
for r in report["rows"]:
    package,seal=sources[r["song"]]
    assert sap.verify(package,expected_seal=seal)==r["build"]
    assert sap.file_sha(returns/(r["song"]+".json"))==r["receipt"]["response_sha256"]
print("SOURCE_AND_RETURN_PINS_UNCHANGED")
