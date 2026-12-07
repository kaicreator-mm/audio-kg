"""Actual retained V01 corpus preflight; zero new DSP or worker invocation."""
import pathlib,sys,json
import sap
import v01_cpu_control as fixed
import v01_corpus_consumer as v
import k02_corpus_consume as k
P=pathlib.Path
def refuse(fn,why):
    try:fn()
    except ValueError as e:assert why in str(e),(why,str(e))
    else:raise AssertionError("expected "+why)
def main(w):
    z=fixed.load(w);d=w/"s04-retained-254-1f4b2538";s04=d/"published"
    r=w/"p09-native-batch-255-f0fabd6f"
    assert sap.file_sha(r/"batch-result.json")=="fc64eea2cd8d92ffa93b560b3ec0f1c39cde3907314d03ac53650820b540109b"
    q=sap.read_json(r/"batch-result.json")
    cohort=[x["source_sha256"] for x in q["rows"]]+[x["source_sha256"] for x in z["fresh"]]
    historical=[dict(anchor=a,root=s04) for a in z["retained_members"]]
    alternate=[dict(anchor={key:x["seal"][key] for key in ("source_sha256","build_id","seal_sha256")},root=r/("delivery-"+x["source_sha256"])/"published") for x in q["rows"]]
    allowed={(sap.canonical(e["anchor"]),e["root"]) for e in historical+alternate}
    auth=lambda a,root:(sap.canonical(a),root) in allowed
    result=v.report(cohort,historical,authorize=auth)
    assert result["delivered_count"]==2 and result["missing_count"]==4 and sum(x["knowledge_records"] or 0 for x in result["rows"])==83
    assert result["query_sha256"]=="c541624a3ba97c29b6e42d7b5528167533fe31cb23f99796203c2c3705ef84e7"
    assert result["library_sha256"]=="0aa1428bcfd97d48b5ccf677509f4f103c4097194fd3f82457a3f232a0b8753c"
    mixed=[alternate[0],next(e for e in historical if e["anchor"]["source_sha256"]==cohort[1])]
    cross=v.report(cohort,mixed,authorize=auth)
    assert cross["delivered_count"]==2 and cross["missing_count"]==4 and cross["rows"][0]["plans"]==0 and cross["rows"][1]["plans"]==4
    assert all(x=="NO_RETAINED_FINDING" for x in cross["rows"][0]["professional"].values())
    assert cross==v.report(cohort,list(reversed(mixed)),authorize=auth)
    assert v.readback(cohort,mixed,cross,authorize=auth)==cross
    refuse(lambda:v.report(cohort,historical+[alternate[0]],authorize=auth),"membership")
    refuse(lambda:v.report(cohort,mixed,authorize=lambda a,r:False),"authority")
    refuse(lambda:v.report(cohort,[dict(mixed[0],root=s04),mixed[1]],authorize=auth),"authority")
    refuse(lambda:v.readback(cohort,mixed,dict(cross,delivered_count=6),authorize=auth),"drift")
    out=dict(retained=dict(report_sha256=result["report_sha256"],records=83,delivered=2,missing=4),mixed=dict(report_sha256=cross["report_sha256"],records=sum(x["knowledge_records"] or 0 for x in cross["rows"]),delivered=2,missing=4,plans=[x["plans"] for x in cross["rows"][:2]],no_retained_findings=11,roots=2),controls=6,new_dsp=0,actual_new_sources=0,acceptedClaims=0)
    print("V01_CONSUMPTION_ACTUAL",json.dumps(out,sort_keys=True),flush=True)
if __name__=="__main__":main(P(sys.argv[1]))
