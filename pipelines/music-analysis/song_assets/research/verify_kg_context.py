"""Verify actual scoped KG task preparation, historical fixture replay only."""
import pathlib,sys,copy,tempfile,json
import sap,gemini_drive,kg_context
d,j,c=map(pathlib.Path,sys.argv[1:]);b=d/"gemini-drive-dev-v1";old=b/"sap-g01-g02-v1";a=b/"actual-return-v1";q=j/"sap-g01-g02-kg-v1"
(q/"inputs").mkdir(parents=True);(q/"results").mkdir()
rows=[]
for row in sap.read_json(old/"manifest.json")["rows"]:
 n=row["song"];p=next(x for x in (d/"sap-successor-23804e2/published").glob("*/*") if x.name==row["build"])
 ev=sap.read_json(p/"evidence/evidence-brief.json")
 task=q/"inputs"/(n+".task.json");run="gemini-drive-kg-v1-"+n
 pin=gemini_drive.prepare(p,row["seal"],task,c,run,knowledge=True)
 z=sap.read_json(task);ctx=z["knowledge_context"];prof=z["profile"];req=z["request"]
 assert ctx==kg_context.select(ev) and prof["knowledge_context_sha256"]==sap.digest(sap.canonical(ctx))
 assert len(ctx["claims"])==8 and len(ctx["sources"])==13 and len(ctx["groups"])==5
 assert all(v["state"]=="INSUFFICIENT_EVIDENCE" for v in ctx["claims"].values())
 assert "K13-CL-LA13@1" in ctx["claims"] and "K13-CL-LA03@1" in ctx["claims"]
 assert all(set(v["requires"])<=set(ctx["claims"]) and set(v["sources"])<=set(ctx["sources"]) for v in ctx["claims"].values())
 assert len(sap.canonical(req))<=65536 and len(sap.canonical(ctx))<=24576 and task.stat().st_size<=98304
 raw=sap.read_json(a/(n+".json"))
 # Old results are validation fixtures, not fresh KG-enhanced Gemini output.
 raw["review"].update(review_profile_sha256=req["profile_sha256"],run_provenance_id=run)
 raw["adaptation"].update(profile_sha256=req["profile_sha256"],run_provenance_id=run)
 with tempfile.TemporaryDirectory() as td:
  f=pathlib.Path(td)/"fixture.json";sap.put_json(f,raw)
  runner=gemini_drive.DriveReturnRunner(p,row["seal"],task,pin,f,sap.file_sha(f))
  assert runner.execute(ev,c)==raw
  assert runner.receipt["transport"]["knowledge_context"]==ctx
  assert runner.receipt["transport"]["formal_provider_run"] is False
  def reject(fn):
   try:fn()
   except (ValueError,KeyError):return
   raise AssertionError("invalid KG accepted")
  # Even an externally repinned task may not carry context that fails its
  # internal profile pin. The original response's profile remains unchanged.
  bad=copy.deepcopy(z);bad["knowledge_context"]["rules"].append("drift")
  g=pathlib.Path(td)/"bad.json";sap.put_json(g,bad)
  reject(lambda:gemini_drive.validate_return(p,row["seal"],g,sap.file_sha(g),f,c))
  bad=copy.deepcopy(z);del bad["knowledge_context"]
  g=pathlib.Path(td)/"missing.json";sap.put_json(g,bad)
  reject(lambda:gemini_drive.validate_return(p,row["seal"],g,sap.file_sha(g),f,c))
  alt=copy.deepcopy(ev);alt["source_language"]="en";other=kg_context.select(alt)
  assert "K13-CL-LA13@1" not in other["claims"]
  alt["source_language"]="unknown";reject(lambda:kg_context.select(alt))
  oldtask=old/row["task"];oldrr=sap.read_json(a/(n+".validated-receipt.json"))
  oldpair,_=gemini_drive.validate_return(p,row["seal"],oldtask,row["task_sha256"],a/(n+".json"),c)
  assert oldpair==sap.read_json(a/(n+".json"))
  assert oldrr["response_sha256"]==sap.file_sha(a/(n+".json"))
 assert sap.verify(p,expected_seal=row["seal"])==p.name
 rows.append({"song":n,"task":"inputs/"+task.name,"task_sha256":pin,"return":"results/"+n+".json","build":row["build"],"seal":row["seal"],"task_bytes":task.stat().st_size,"context_bytes":len(sap.canonical(ctx)),"context_sha256":prof["knowledge_context_sha256"],"claims":len(ctx["claims"]),"negative_cases":sum(v["negative_case"] is not None for v in ctx["claims"].values()),"historical_fixture_only":True,"rejected_cases":3})
 print(json.dumps(rows[-1],ensure_ascii=False))
sap.put_json(q/"manifest.json",{"format":"sap-gemini-drive-batch/1","batch":"sap-g01-g02-kg-v1","scope":gemini_drive.SCOPE,"status":"AWAITING_GEMINI_RETURN","rows":rows,"acceptedClaims":0,"purpose":"KG_CONTEXT_AND_QUALITY_BOUNDARY_DELTA_NOT_REPEAT_AUDIO_PERCEPTION"})
print("MANIFEST",sap.file_sha(q/"manifest.json"))
