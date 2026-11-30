"""Prospective plans and private reference-worklist projection; no inference."""
import collections,json,hashlib,pathlib,sys
from paired_contracts import check,digest
P=pathlib.Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p,h):
    check(sha(p)==h,'pin drift');return json.loads(p.read_text())
def main():
    r=P(sys.argv[1]);out=P(sys.argv[2]);freeze=r/'operator/research-203/reference-freeze'
    m=read(freeze/'mapping.private.json','633d81325eb96a188468ef338bb7e2989c89b8fe6499a8d3c4d4f659fcc7522e')
    q=read(r/'operator/research-contracts-r2/knowledge-tasks.private.json','728249b08ab9782dbaf1495ed744ee5c34eb10ba7d3978f93e0cdbed57c6bde4')
    check(len(m)==44 and len(q['tasks'])==110 and q['acceptedClaims']==0,'scope')
    by=collections.defaultdict(list)
    for x in m:by[x['content_sha']].append(x['unit'])
    check(len(by)==11 and all(len(v)==4 for v in by.values()),'tracks')
    tasks=[]
    for t in q['tasks']:
        check(t['authority']=='NOT_ADMITTED' and t['reference_receipt'] is None and t['acceptedClaims']==0,'candidate only')
        # These are reference planning associations, not proof the whole-track observation was verified.
        tasks.append({'content_sha':t['content_sha'],'stage':t['stage'],'stage_identity':t['stage_identity'],'payload_sha256':t['payload_sha256'],'reference_requirement':t['reference_requirement'],'candidate_units':sorted(by[t['content_sha']]),'status':'UNANNOTATED_NOT_VERIFIED'})
    check(len(tasks)==110,'complete task set')
    result={'status':'PROSPECTIVE_EXPERIMENT_DRAFT_NOT_ADMITTED','freeze_sha256':'8fe57f0ecebc338d696bf4e71ffb9802d711dde18d421eb037aa472b29f6cafc','partitions':dict(collections.Counter(x['partition'] for x in m)),'R01':{'comparison':['omni_clip','whisper_clip','conditional_route_clip'],'thresholds':{'target_script_min':.8,'nonempty_span_min':.65,'repeat_max':.25},'dual_baseline_selection':'must define deterministic selection without reference labels','margin':'INDEPENDENT_PREDECLARE_BEFORE_REVEAL','empty_reference':'separate false output','no_singing':'not inferred from empty ASR'},'R02':{'comparison':['stft_fixed','cqt_fixed','cqt_estimated_beat','hpss_cqt_estimated_beat','estimated_stem_cqt_estimated_beat'],'metrics':'exact time intersection; negative, abstain, excluded separate','oracle':'synthetic upper bound only'},'R03':{'comparison':['existing isolated stage processes','one model resident bounded stage batch'],'track_order':'freeze explicitly before run','inflight_max':2,'gpu_owner_count':1,'actual_gpu':'HOLD_EXACT_ASSET_PLAN_ADMISSION'},'R04':{'tasks':tasks,'whole_track_claim':'not authorized by 20s samples'},'acceptedClaims':0}
    with out.open('x') as f:json.dump(result,f,sort_keys=True)
    print(json.dumps({'tracks':len(by),'units':len(m),'tasks':len(tasks),'partitions':result['partitions'],'receipt_sha256':sha(out),'status':result['status']},sort_keys=True))
if __name__=='__main__':main()
