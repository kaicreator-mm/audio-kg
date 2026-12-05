"""Bounded Gemini Drive text-evidence task exchange; no provider attestation.
Existing SAP packages remain immutable. Caller controls Drive transfer and
permission; never send source audio, lyrics or voice embeddings here.
"""
import json
from pathlib import Path
import sap,semantic
SCOPE="GEMINI_DRIVE_ASSISTED_UNATTESTED"
MAX_BYTES=65536

def prepare(package,seal,task_path,contract,run_id,languages=("zh","en")):
    root=Path(package);path=Path(task_path)
    bid=sap.verify(root,expected_seal=seal)
    ep=sap.safe(root,"evidence/evidence-brief.json")
    ev=sap.read_json(ep)
    profile={"format":"sap-gemini-drive-profile/1","scope":SCOPE,"provider":"Gemini via owner Drive workflow","model":"UNATTESTED","audio_access":"NOT_USED","target_languages":list(languages),"prompt_version":semantic.TEXT_PAIR_PROMPT_VERSION,"acceptedClaims":0}
    ph=sap.digest(sap.canonical(profile));captured=[]
    def capture(raw):
        captured.append(json.loads(raw))
        raise RuntimeError("CAPTURE_ONLY")
    try:semantic.request_text_pair(capture,ev,contract,ph,run_id,languages)
    except RuntimeError as ex:
        if str(ex)!="CAPTURE_ONLY":raise
    sap.need(len(captured)==1,"task capture")
    req=captured[0]
    # Bind to the exact immutable source and explicit task. No model invocation.
    task={"format":"sap-gemini-drive-task/1","scope":SCOPE,"build_id":bid,"seal_sha256":seal,"brief_sha256":sap.file_sha(ep),"profile":profile,"request":req,"acceptedClaims":0}
    sap.put_json(path,task)
    return sap.file_sha(path)

def validate_return(package,seal,task_path,expected_task_sha,response_path,contract):
    root=Path(package);tp=Path(task_path);rp=Path(response_path)
    sap.need(sap.pin(expected_task_sha) and sap.file_sha(tp)==expected_task_sha,"task drift")
    bid=sap.verify(root,expected_seal=seal);task=sap.read_json(tp)
    sap.need(task["format"]=="sap-gemini-drive-task/1" and task["scope"]==SCOPE and task["acceptedClaims"]==0 and task["build_id"]==bid and task["seal_sha256"]==seal,"task source binding")
    ep=sap.safe(root,"evidence/evidence-brief.json")
    ev=sap.read_json(ep);req=task["request"];profile=task["profile"]
    ph=sap.digest(sap.canonical(profile))
    sap.need(task["brief_sha256"]==sap.file_sha(ep) and req["evidence"]==ev and req["profile_sha256"]==ph and profile["scope"]==SCOPE and profile["audio_access"]=="NOT_USED" and profile["acceptedClaims"]==0 and req["target_languages"]==profile["target_languages"],"task evidence/profile drift")
    sap.need(req["prompt_version"]==profile["prompt_version"]==semantic.TEXT_PAIR_PROMPT_VERSION,"prompt version")
    sap.need(rp.is_file() and not rp.is_symlink() and 0<rp.stat().st_size<=MAX_BYTES,"response budget")
    pair=sap.read_json(rp)
    semantic.validate_text_pair(pair,ev,contract,ph,req["run_provenance_id"],profile["target_languages"])
    return pair,{"format":"sap-gemini-drive-return/1","scope":SCOPE,"task_sha256":expected_task_sha,"response_sha256":sap.file_sha(rp),"build_id":bid,"seal_sha256":seal,"brief_sha256":task["brief_sha256"],"profile_sha256":ph,"run_id":req["run_provenance_id"],"formal_provider_run":False,"acceptedClaims":0}
