"""D01 receipt integrity and current authority gate; no grant or training."""
import json
import sap

def checked(kind,pin,expected,*,read_receipt,verify_receipt,context):
    if not sap.pin(pin):return False
    raw=read_receipt(pin)
    if not isinstance(raw,bytes) or len(raw)>65536 or sap.digest(raw)!=pin:return False
    if expected is not None:
        try:actual=json.loads(raw)
        except (ValueError,UnicodeError):return False
        if actual!=expected or sap.canonical(actual)!=raw:return False
    return verify_receipt(kind,pin,raw,context) is True

def qualify(row,label,rights_receipt,package_grant,*,read_receipt,verify_receipt):
    sap.need(callable(read_receipt) and callable(verify_receipt),"D01 receipt authority")
    m=row["member"];s=m["source_sha256"];purpose=row["purpose"];ident=row["id"];g=row["group"]
    sap.need(sap.digest(sap.canonical({k:v for k,v in row.items() if k!="id"}))==ident and g["source_sha256"]==s,"D01 candidate identity")
    context=dict(candidate_id=ident,member=m,task=row["task"],purpose=purpose)
    opts=dict(read_receipt=read_receipt,verify_receipt=verify_receipt,context=context)
    reasons=[];gp=g["receipt_sha256"]
    if not g["work_family"] or not checked("GROUP",gp,dict(format="audio-kg-d01-group-receipt/1",source_sha256=s,work_family=g["work_family"]),**opts):
        reasons.append("WORK_FAMILY_UNVERIFIED")
    label_fields=dict(format="audio-kg-d01-label-receipt/1",candidate_id=ident,source_sha256=s,purpose=purpose,state="INDEPENDENT_VERIFIED")
    lp=label.get("receipt_sha256") if isinstance(label,dict) else None
    label_ok=isinstance(label,dict) and label==dict({k:v for k,v in label_fields.items() if k!="format"},receipt_sha256=lp) and checked("LABEL",lp,label_fields,**opts)
    if not label_ok:reasons.append("INDEPENDENT_LABEL_UNVERIFIED")
    rp=rights_receipt.get("receipt_sha256") if isinstance(rights_receipt,dict) else None
    grant=package_grant.get("receipt_sha256") if isinstance(package_grant,dict) else None
    rights_fields=dict(format="audio-kg-d01-purpose-receipt/1",candidate_id=ident,source_sha256=s,purpose=purpose,source_permission="ALLOWED",label_permission="ALLOWED",label_receipt_sha256=lp,package_receipt_sha256=grant)
    rights_ok=isinstance(rights_receipt,dict) and rights_receipt==dict({k:v for k,v in rights_fields.items() if k!="format"},receipt_sha256=rp) and label_ok and checked("PURPOSE",rp,rights_fields,**opts)
    if not rights_ok:reasons.append("CURRENT_SOURCE_LABEL_RIGHTS_UNVERIFIED")
    # SAP uses PERMITTED, not ALLOWED. No evaluation permission in current schema.
    if purpose!="TRAINING":reasons.append("PACKAGE_PURPOSE_NOT_SUPPORTED")
    elif not isinstance(package_grant,dict) or package_grant.get("status")!="PERMITTED" or row["package_rights"].get("training")!="PERMITTED" or not checked("PACKAGE_TRAINING",grant,None,**opts):
        reasons.append("PACKAGE_PURPOSE_RIGHTS_NOT_ALLOWED")
    return (None,reasons) if reasons else (dict(id=ident,label_receipt_sha256=lp,rights_receipt_sha256=rp,group_receipt_sha256=gp,package_receipt_sha256=grant),[])
