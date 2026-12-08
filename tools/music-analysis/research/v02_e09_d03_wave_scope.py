import json
import v02_durable_job as j
def check_members(members,valid,attempted):
    j.need(type(members) is list and 1<=len(members)<=2 and all(type(n) is int for n in members) and len(set(members))==len(members) and set(members)<=set(valid) and not set(members)&set(attempted),"fixed wave membership")
def read_descriptor(path,expected):
    raw=path.read_bytes()
    j.need(j.sha(raw)==expected,"descriptor pin")
    z=json.loads(raw);j.need(j.canonical(z)==raw and z["format"]=="audio-kg-e09-d03-wave-descriptor/1" and z["acceptedClaims"]==0 and z["batch"]=="E09" and z["execution_authorized"] is True,"descriptor scope")
    return z
