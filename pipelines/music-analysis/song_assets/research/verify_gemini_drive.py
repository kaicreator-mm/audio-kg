"""Actual two-song task preparation; historical pair replay is NOT Gemini."""
import pathlib,sys,json,tempfile,copy
import sap,gemini_drive
root,aux,out,contract=map(pathlib.Path,sys.argv[1:5])
receipt=sap.read_json(aux/"receipt.private.json")
rows=[]
for r in receipt["rows"]:
    name=r["song"];p=next(x for x in root.glob("*/*") if x.name==r["build"])
    task=out/"inputs"/(name+".task.json");run="gemini-drive-b0001-"+name
    pin=gemini_drive.prepare(p,r["seal"],task,contract,run)
    q=sap.read_json(task)["request"]
    with tempfile.TemporaryDirectory() as td:
        f=pathlib.Path(td)/"historical-replay-fixture.json"
        rev=sap.read_json(aux/name/"song-review.json")
        ad=sap.read_json(aux/name/"creative-adaptation.json")
        rev.update(review_profile_sha256=q["profile_sha256"],run_provenance_id=run)
        ad.update(profile_sha256=q["profile_sha256"],run_provenance_id=run)
        pair=dict(review=rev,adaptation=ad);sap.put_json(f,pair)
        _,z=gemini_drive.validate_return(p,r["seal"],task,pin,f,contract)
        assert z["formal_provider_run"] is False
        def rejects(fn):
            try:fn()
            except (ValueError,KeyError,OSError):return
            raise AssertionError("invalid return accepted")
        rejects(lambda:gemini_drive.validate_return(p,r["seal"],task,"0"*64,f,contract))
        bad=copy.deepcopy(pair);bad["review"]["findings"][0]["evidence"][0]["locator"]="invented"
        g=pathlib.Path(td)/"bad.json";sap.put_json(g,bad)
        rejects(lambda:gemini_drive.validate_return(p,r["seal"],task,pin,g,contract))
        bad=copy.deepcopy(pair);bad["review"]["run_provenance_id"]="another-run"
        g=pathlib.Path(td)/"bad-run.json";sap.put_json(g,bad)
        rejects(lambda:gemini_drive.validate_return(p,r["seal"],task,pin,g,contract))
    assert sap.verify(p,expected_seal=r["seal"])==p.name
    rows.append({"song":name,"task":"inputs/"+task.name,"task_sha256":pin,"return":"results/"+name+".json","build":r["build"],"seal":r["seal"],"cards":len(q["evidence"]["cards"]),"historical_fixture_replay":True,"negative_checks":3})
sap.put_json(out/"manifest.json",{"format":"sap-gemini-drive-batch/1","batch":"sap-g01-g02-v1","scope":gemini_drive.SCOPE,"status":"AWAITING_GEMINI_RETURN","rows":rows,"acceptedClaims":0})
print(json.dumps(rows,ensure_ascii=False));print("MANIFEST",sap.file_sha(out/"manifest.json"))
