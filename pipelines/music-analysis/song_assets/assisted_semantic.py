"""Internal read-only consumption of explicitly pinned assisted semantic candidates.
No provider attestation, additional catalog, rights grant or execution.
"""
from pathlib import Path
import sap,semantic
SCOPE="UNATTESTED_CONVERSATION_EVIDENCE_REVIEW_NOT_PROVIDER_RUN"

def read_candidates(package,expected_seal,candidate_root,expected_receipt_sha,contract,*,kind=None,target_language=None):
    root=Path(package);aux=Path(candidate_root)
    sap.need(sap.pin(expected_seal) and sap.pin(expected_receipt_sha),"explicit seal and receipt pins")
    bid=sap.verify(root,expected_seal=expected_seal)
    p=sap.safe(aux,"receipt.private.json")
    sap.need(sap.file_sha(p)==expected_receipt_sha,"assisted receipt drift")
    receipt=sap.read_json(p)
    sap.need(receipt["scope"]==SCOPE and receipt["acceptedClaims"]==0,"assisted scope")
    profile=sap.read_json(sap.safe(aux,"profile.json"))
    ph=sap.digest(sap.canonical(profile))
    sap.need(ph==receipt["profile_sha256"] and profile["scope"]==SCOPE and profile["audio_access"]=="NOT_USED" and profile["acceptedClaims"]==0,"assisted profile")
    rows=[r for r in receipt["rows"] if r["build"]==bid and r["seal"]==expected_seal]
    sap.need(len(rows)==1,"assisted source binding")
    row=rows[0]
    sap.need(row["validated"] is True and row["formal_provider_run"] is False and row["acceptedClaims"]==0,"assisted receipt semantics")
    p=sap.safe(root,"evidence/evidence-brief.json")
    sap.need(sap.file_sha(p)==row["brief_sha256"],"assisted evidence drift")
    ev=sap.read_json(p);pair={}
    for k,name,pin in (("review","song-review.json","review_sha256"),("adaptation","creative-adaptation.json","adaptation_sha256")):
        p=sap.safe(aux,row["song"]+"/"+name)
        sap.need(sap.file_sha(p)==row[pin],"assisted pair drift")
        pair[k]=sap.read_json(p)
    semantic.validate_text_pair(pair,ev,contract,ph,pair["review"]["run_provenance_id"],profile["target_languages"])
    findings=pair["review"]["findings"];plans=pair["adaptation"]["plans"]
    sap.need(len(findings)==row["findings"] and len(plans)==row["plans"] and sum(len(v["evidence"]) for v in findings+plans)==row["references"],"assisted counts")
    return {"format":"sap-assisted-semantic-view/1","content_sha256":ev["content_sha256"],"build_id":bid,"seal_sha256":expected_seal,"receipt_sha256":expected_receipt_sha,"profile_sha256":ph,"scope":SCOPE,"formal_provider_run":False,"use_scope":"INTERNAL_CANDIDATE_ANALYSIS_ONLY","review":pair["review"],"plans":[p for p in plans if (kind is None or p["kind"]==kind) and (target_language is None or p["target_language"]==target_language)],"acceptedClaims":0}
