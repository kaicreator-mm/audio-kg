"""P06: consume an existing sealed Gemini Drive text return, never dispatch."""
import pathlib
import collections
import gemini_drive
import sap
import sap_v2_contract as c

def import_retained(package,seal,task_path,task_sha,response_path,response_sha,contract,
                    *,expected_source_sha,authorize):
    """Reuse the original validator/runner, bind current local consumption authority.
    The original raw file and original review/adaptation bytes remain distinct from
    audio preseal responses. No conversion of text evidence into audio claims.
    """
    root=pathlib.Path(package);task_path=pathlib.Path(task_path);response_path=pathlib.Path(response_path)
    c.need(all(c.pin(x) for x in (seal,task_sha,response_sha,expected_source_sha)),"retained text pins")
    sap.verify(root,expected_seal=seal)
    evidence=sap.read_json(sap.safe(root,"evidence/evidence-brief.json"))
    c.need(evidence["content_sha256"]==expected_source_sha,"retained text source")
    anchor=c.canonical(dict(format="audio-kg-p06-retained-text-anchor/1",
        source_sha256=expected_source_sha,seal_sha256=seal,task_sha256=task_sha,
        response_sha256=response_sha,scope="RETAINED_TEXT_ONLY",acceptedClaims=0))
    c.need(callable(authorize) and authorize(anchor) is True,"retained text current authority")
    runner=gemini_drive.DriveReturnRunner(root,seal,task_path,task_sha,response_path,response_sha)
    pair=runner.execute(evidence,contract)
    review,adapt=pair["review"],pair["adaptation"]
    c.need(runner.llm_calls==0 and review["scope"]["audio_access"]=="NOT_USED" and
        runner.receipt["transport"]["formal_provider_run"] is False and
        review["acceptedClaims"]==adapt["acceptedClaims"]==0,"retained text scope")
    findings,plans=review["findings"],adapt["plans"]
    raw=runner.receipt["raw_response_utf8"].encode("utf-8")
    c.need(sap.digest(raw)==response_sha,"retained raw drift")
    report=c.canonical(dict(format="audio-kg-p06-retained-text-import/1",
        anchor_sha256=sap.digest(anchor),source_sha256=expected_source_sha,seal_sha256=seal,
        task_sha256=task_sha,response_sha256=response_sha,
        review_sha256=sap.digest(c.canonical(review)),adaptation_sha256=sap.digest(c.canonical(adapt)),
        review_status=review["status"],adaptation_status=adapt["status"],
        dimensions={k:v["status"] for k,v in review["dimensions"].items()},
        findings=len(findings),plans=len(plans),
        plans_by_readiness=dict(collections.Counter(v["readiness"] for v in plans)),
        references=sum(len(v["evidence"]) for v in findings+plans),
        audio_access="NOT_USED",provider_attestation="UNRESOLVED",provider_cost="UNKNOWN",
        local_llm_calls=0,quality="NOT_ASSESSED",lyric_accuracy="NOT_ASSESSED",
        acceptedClaims=0))
    return report,{"raw":raw,"review":c.canonical(review),"adaptation":c.canonical(adapt)}

def readback(package,seal,task_path,task_sha,response_path,response_sha,contract,
             report,children,**kwargs):
    c.need(import_retained(package,seal,task_path,task_sha,response_path,response_sha,contract,**kwargs)==
        (report,children),"retained text readback drift")
    return report
