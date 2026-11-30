"""Offline research metric and evidence contract primitives, never admission."""
import collections, math, re
HEX=re.compile(r'[0-9a-f]{64}\Z')
def check(ok,msg):
    if not ok:raise ValueError(msg)
def digest(x):return isinstance(x,str) and HEX.fullmatch(x) is not None
def exact_pairs(units,refs,predictions,backends):
    """Verify exact expected unit/clip identity before invoking accepted CER."""
    check(isinstance(units,dict) and 1<=len(units)<=50 and all(digest(k) and digest(v) for k,v in units.items()),'frozen units')
    check(bool(backends) and len(set(backends))==len(backends),'backend set')
    check(set(refs)==set(predictions)==set(units),'exact pair units')
    rows=[];excluded=collections.Counter()
    for u,h in sorted(units.items()):
        r=refs[u];p=predictions[u]
        check(set(r)=={'clip_sha256','state','text'} and r['clip_sha256']==h and set(p)==set(backends),'reference binding')
        check(all(set(v)=={'clip_sha256','text'} and v['clip_sha256']==h and isinstance(v['text'],str) for v in p.values()),'prediction binding')
        state=r['state'];text=r['text']
        check(state in ('TEXT','NO_SINGING','UNINTELLIGIBLE','UNANNOTATED','MIXED_LANGUAGE'),'reference state')
        if state not in ('TEXT','NO_SINGING'):
            check(text is None,'excluded reference text');excluded[state]+=1;continue
        check(isinstance(text,str) and (bool(text.strip()) if state=='TEXT' else text==''),'text state')
        rows.append({'unit':u,'reference':text,'predictions':{b:p[b]['text'] for b in backends}})
    return {'pairs':rows,'excluded':dict(excluded),'expected_units':len(units),'acceptedClaims':0}
def chord_time(reference,prediction,duration,labels):
    """Exact interval intersections with full coverage, separate negative/excluded time."""
    check(type(duration) is int and duration>0 and len(labels)==24 and len(set(labels))==24,'duration/vocabulary')
    labels=set(labels)
    for seq,ref in ((reference,True),(prediction,False)):
        pos=0
        for row in seq:
            check(set(row)==({'start_ms','end_ms','label','state'} if ref else {'start_ms','end_ms','label'}),'interval shape')
            a,b,l=row['start_ms'],row['end_ms'],row['label']
            check(type(a) is int and type(b) is int and a==pos and a<b<=duration,'nonpartition interval')
            if ref:
                st=row['state'];check(st in ('TRIAD','NO_CHORD','OUTSIDE_VOCAB','AMBIGUOUS','NOT_APPLICABLE','UNANNOTATED') and (l in labels if st=='TRIAD' else l is None),'applicability')
            else:check(l is None or l in labels,'prediction label')
            pos=b
        check(pos==duration,'incomplete coverage')
    i=j=0;c=collections.Counter()
    while i<len(reference) and j<len(prediction):
        r,p=reference[i],prediction[j];ms=min(r['end_ms'],p['end_ms'])-max(r['start_ms'],p['start_ms'])
        check(ms>0,'intersection')
        st,l=r['state'],p['label']
        if st=='TRIAD':key='triad_abstain_ms' if l is None else 'triad_correct_ms' if l==r['label'] else 'triad_wrong_ms'
        elif st in ('NO_CHORD','OUTSIDE_VOCAB'):key='negative_abstain_ms' if l is None else 'negative_false_label_ms'
        else:key='excluded_'+st.lower()+'_ms'
        c[key]+=ms
        if r['end_ms']<=p['end_ms']:i+=1
        if p['end_ms']<=r['end_ms']:j+=1
    check(sum(c.values())==duration,'time accounting')
    return dict(c)
def compare_telemetry(baseline,candidate):
    """Same input/output digest and explicit wall/phase times; synthetic contracts only."""
    for r in (baseline,candidate):
        check(set(r)=={'input_sha256','output_sha256','wall_ns','phases_ns','peak_gpu_bytes'} and digest(r['input_sha256']) and digest(r['output_sha256']),'telemetry binding')
        check(type(r['wall_ns']) is int and r['wall_ns']>0 and type(r['peak_gpu_bytes']) is int and r['peak_gpu_bytes']>=0,'telemetry values')
        check(isinstance(r['phases_ns'],dict) and bool(r['phases_ns']) and all(isinstance(k,str) and type(v) is int and 0<=v<=r['wall_ns'] for k,v in r['phases_ns'].items()),'phase values')
    check(baseline['input_sha256']==candidate['input_sha256'] and baseline['output_sha256']==candidate['output_sha256'],'not equivalent')
    check(set(baseline['phases_ns'])==set(candidate['phases_ns']),'phase set')
    return {'wall_ratio':baseline['wall_ns']/candidate['wall_ns'],'peak_gpu_delta_bytes':candidate['peak_gpu_bytes']-baseline['peak_gpu_bytes'],'adoption_authorized':False}
def candidate_task(binding,method):
    """Read-only candidate reference task, not a new knowledge fact."""
    keys={'content_sha','plan','context_identity','stage_identity','payload_sha256','profile_sha256'}
    check(set(binding)==keys and all(digest(x) for x in binding.values()),'exact evidence binding')
    check(method['acceptedClaims']==0 and method['reference_verified'] is False and method['execution_authorized_by_knowledge'] is False,'candidate only')
    check(method['route'] in ('RUN_BOUNDED_CANDIDATE','DEFERRED_MISSING_CANDIDATE_INPUT') and isinstance(method['knowledge_basis'],list) and bool(method['knowledge_basis']) and all(isinstance(x,str) and x for x in method['knowledge_basis']),'method basis')
    check(isinstance(method['stage'],str) and bool(method['stage']) and isinstance(method['reference_needed'],str) and bool(method['reference_needed']),'method fields')
    return binding|{'stage':method['stage'],'existing_claim_refs':method['knowledge_basis'],'reference_requirement':method['reference_needed'],'candidate_route':method['route'],'reference_receipt':None,'proposition':None,'authority':'NOT_ADMITTED','acceptedClaims':0}
