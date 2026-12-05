"""Bounded Gemini Drive text-evidence task exchange; no provider attestation.
Existing SAP packages remain immutable. Caller controls Drive transfer and
permission; never send source audio, lyrics or voice embeddings here.
"""
import json
from pathlib import Path
import sap,semantic
SCOPE="GEMINI_DRIVE_ASSISTED_UNATTESTED"
MAX_BYTES=65536

def prepare(package,seal,task_path,contract,run_id,languages=("zh","en"),*,knowledge=False):
    root=Path(package);path=Path(task_path)
    bid=sap.verify(root,expected_seal=seal)
    ep=sap.safe(root,"evidence/evidence-brief.json")
    ev=sap.read_json(ep)
    profile={"format":"sap-gemini-drive-profile/1","scope":SCOPE,"provider":"Gemini via owner Drive workflow","model":"UNATTESTED","audio_access":"NOT_USED","target_languages":list(languages),"prompt_version":semantic.TEXT_PAIR_PROMPT_VERSION,"acceptedClaims":0}
    context=None
    if knowledge:
        import kg_context
        context=kg_context.select(ev)
        profile["knowledge_context_sha256"]=sap.digest(sap.canonical(context))
        profile["knowledge_context_format"]=context["format"]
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
    if context is not None:task["knowledge_context"]=context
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
    if "knowledge_context_sha256" in profile:
        c=task["knowledge_context"]
        sap.need(profile["knowledge_context_format"]==c["format"]=="sap-kg-advisory-context/1" and profile["knowledge_context_sha256"]==sap.digest(sap.canonical(c)) and len(sap.canonical(c))<=24576,"KG context pin")
        sap.need(c["content_sha256"]==ev["content_sha256"] and c["evidence_sha256"]==sap.digest(sap.canonical(ev)) and c["source_language"]==ev["source_language"] and c["scope"]=="REVIEW_GUIDANCE_ONLY_NOT_SONG_TRUTH" and c["acceptedClaims"]==0,"KG source/scope binding")
    else:sap.need("knowledge_context" not in task and "knowledge_context_format" not in profile,"unbound KG context")
    sap.need(rp.is_file() and not rp.is_symlink() and 0<rp.stat().st_size<=MAX_BYTES,"response budget")
    pair=sap.read_json(rp)
    semantic.validate_text_pair(pair,ev,contract,ph,req["run_provenance_id"],profile["target_languages"])
    return pair,{"format":"sap-gemini-drive-return/1","scope":SCOPE,"task_sha256":expected_task_sha,"response_sha256":sap.file_sha(rp),"build_id":bid,"seal_sha256":seal,"brief_sha256":task["brief_sha256"],"profile_sha256":ph,"run_id":req["run_provenance_id"],"formal_provider_run":False,"acceptedClaims":0}


class DriveReturnRunner:
    """Import one actual file return, not an authenticated provider call."""
    llm_calls=0

    def __init__(self,package,seal,task_path,task_sha,response_path,response_sha):
        self.package=Path(package);self.seal=seal
        self.task_path=Path(task_path);self.task_sha=task_sha
        self.response_path=Path(response_path);self.response_sha=response_sha
        sap.need(sap.pin(task_sha) and sap.pin(response_sha) and sap.file_sha(self.task_path)==task_sha,"Drive input pins")
        task=sap.read_json(self.task_path)
        self.profile=task["profile"]
        self.profile_sha=sap.digest(sap.canonical(self.profile))
        self.run_id=task["request"]["run_provenance_id"]
        self.result=None;self.receipt=None;self.used=False

    def reuse_quality(self,current):
        """Retain exact historical QA; separate fresh replay timing.
        Reject every non-timing change, including unknown fields.
        """
        sap.verify(self.package,expected_seal=self.seal)
        prior=sap.read_json(sap.safe(self.package,"quality.json"))
        key="runtime_measurements"
        sap.need(key in prior and key in current,"runtime measurement presence")
        sap.need({k:v for k,v in prior.items() if k!=key}=={k:v for k,v in current.items() if k!=key},"non-timing quality drift")
        self.replay_runtime_measurements=current[key]
        return prior

    def execute(self,evidence,contract):
        sap.need(not self.used,"one return per runner");self.used=True
        sap.need(sap.file_sha(self.response_path)==self.response_sha,"Drive response pin")
        pair,receipt=validate_return(self.package,self.seal,self.task_path,self.task_sha,self.response_path,contract)
        req=sap.read_json(self.task_path)["request"]
        sap.need(evidence==req["evidence"],"regenerated evidence drift")
        raw=self.response_path.read_bytes()
        sap.need(sap.digest(raw)==self.response_sha and json.loads(raw)==pair,"Drive response drift")
        self.result=pair
        self.receipt={"format":"sap-text-run/1","profile":self.profile,"profile_sha256":self.profile_sha,"run_id":self.run_id,"request_sha256":sap.digest(sap.canonical(req)),"response_sha256":self.response_sha,"evidence_sha256":sap.digest(sap.canonical(evidence)),"transport":{"kind":"GEMINI_DRIVE_FILE_IMPORT","formal_provider_run":False,"local_llm_calls":0,"return_receipt":receipt,"qualification":"STRUCTURE_AND_BINDING_ONLY_CONTENT_REMAINS_CANDIDATE","quality_reuse":{"scope":"EXACT_HISTORICAL_QUALITY_ARTIFACT","replay_runtime_measurements":getattr(self,"replay_runtime_measurements",None)}},"raw_response_utf8":raw.decode("utf-8")}
        task=sap.read_json(self.task_path)
        if "knowledge_context" in task:
            self.receipt["transport"]["knowledge_context"]=task["knowledge_context"]
            self.receipt["transport"]["knowledge_context_sha256"]=self.profile["knowledge_context_sha256"]
        return pair

    def resolve(self,root,desc,plan,parts,contract):
        return semantic.TextRunner.resolve(self,root,desc,plan,parts,contract)
