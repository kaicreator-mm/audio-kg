"""Pinned scope for reusable retained batch stages."""
import json,pathlib
import sap
def validate(z,stage):
    a=pathlib.Path(z["admission_path"])
    raw=a.read_bytes()
    sap.need(not a.is_symlink() and sap.digest(raw)==z["admission_sha256"],"stage admission pin")
    v=json.loads(raw)
    sap.need(v["scope"]=="RETAINED_P02_FULL_MIX_LOCAL" and v["execution_authorized"] is True and v["batch"]==z["batch"] and v["membership_sha256"]==z["membership_sha256"] and v["a02_sha256"]==z["a02_sha256"] and v["comment_id"]==z["admission_comment"] and v["acceptedClaims"]==0 and stage in v["stages"] and z["ordinal"] in v["members"],"stage scope")
    sap.need(type(z["ordinal"]) is int and 1<=z["ordinal"]<=20 and len(set(v["members"]))==len(v["members"])<=20,"stage member")
    if stage=="mix":sap.need(z["p02_sha256"]==v["p02_sha256"] and z["binding_sha256"]==v["binding_sha256"],"mix dependency scope")
    return v
