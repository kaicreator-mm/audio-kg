"""Canonical candidate measurement envelope; NOT knowledge admission."""
import hashlib,json,math
from paired_contracts import check,digest
def canon(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def hash_json(x):return hashlib.sha256(canon(x)).hexdigest()
def build(binding,recipe,payload):
    keys={'content_sha','plan','context_identity','stage_identity','profile_sha256','runtime_sha256','tool_sha256'}
    check(isinstance(binding,dict) and set(binding)==keys and all(digest(x) for x in binding.values()),'exact evidence binding')
    check(isinstance(recipe,dict) and set(recipe)=={'tool','stream','start_ms','end_ms','source_duration_ms','parameters'} and recipe['tool']=='ffmpeg-loudnorm','recipe shape')
    a,b,d,s=(recipe[k] for k in ('start_ms','end_ms','source_duration_ms','stream'))
    check(all(type(x) is int for x in (a,b,d,s)) and s==0 and 0<=a<b<=d<=600000 and b-a<=600000,'source interval')
    check(recipe['parameters']=={'I':-23,'TP':-2,'LRA':7,'print_format':'json'},'exact measurement settings')
    fields={'source_sha256','ffmpeg_sha256','status','integrated_lufs','true_peak_dbtp','loudness_range_lu','gate_threshold_lufs','acceptedClaims','scope'}
    check(isinstance(payload,dict) and set(payload)==fields and payload['source_sha256']==binding['content_sha'] and payload['ffmpeg_sha256']==binding['tool_sha256'] and type(payload['acceptedClaims']) is int and payload['acceptedClaims']==0 and payload['scope']=='CANDIDATE_NOT_CALIBRATED','candidate binding')
    for k in ('integrated_lufs','true_peak_dbtp','loudness_range_lu','gate_threshold_lufs'):
        v=payload[k];check(v is None or type(v) in (float,int) and math.isfinite(v),'metric')
    check(payload['loudness_range_lu'] is None or payload['loudness_range_lu']>=0,'range')
    expected='INTEGRATED_LEVEL_UNAVAILABLE' if payload['integrated_lufs'] is None else 'CANDIDATE_MEASUREMENT'
    check(payload['status']==expected,'availability state')
    # Current adapter processes the first stream from zero, up to 600s.
    check(a==0 and b==d,'current adapter whole bounded source only')
    return {'format':'research-measurement-evidence/1','binding':binding.copy(),'recipe_sha256':hash_json(recipe),'payload_sha256':hash_json(payload),'reference_receipt':None,'proposition':None,'authority':'NOT_ADMITTED','acceptedClaims':0}
