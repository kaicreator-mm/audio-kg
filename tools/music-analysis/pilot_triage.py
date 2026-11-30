"""Evidence-bound, read-only candidate triage; not a music/accuracy classifier."""
import argparse,collections,contextlib,hashlib,json,math,os,pathlib,re,sqlite3
P=pathlib.Path
HEX=re.compile(r'[0-9a-f]{64}\Z')
def check(ok,reason):
    if not ok:raise ValueError(reason)
def hashid(x):return isinstance(x,str) and HEX.fullmatch(x) is not None
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def unique(pairs):
    out={}
    for k,v in pairs:
        check(k not in out,'duplicate JSON key');out[k]=v
    return out
def parse(raw):return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:check(False,'nonfinite JSON'))
def pinned(p,h):
    check(hashid(h),'missing exact artifact pin');raw=p.read_bytes()
    check(hashlib.sha256(raw).hexdigest()==h,'artifact SHA drift');return parse(raw)
def count(x):return type(x) is int and x>=0
def ratio(n,d):return n/d if d else None

def route(a,h,frames,notes):
    """Operational review queues only; thresholds prioritize inspection, not truth."""
    check(count(frames) and count(notes) and (frames>0 or notes==0),'pitch counts')
    check(set(a)=={'whisper','omni'},'paired ASR required')
    for d in a.values():
        for key in ('segments','nonempty_segments','letter_mark_codepoints','repeated_normalized_segments','association_segments_with_pitch'):
            check(count(d[key]),'ASR counts')
        check(d['repeated_normalized_segments']<=d['nonempty_segments']<=d['segments'] and d['association_segments_with_pitch']<=d['nonempty_segments'],'ASR count bounds')
        check(isinstance(d['script_counts'],dict) and all(count(v) for v in d['script_counts'].values()) and sum(d['script_counts'].values())==d['letter_mark_codepoints'],'script counts')
        check(d['reference_status']=='NO_PAIRED_REFERENCE' and d['cer'] is None and d['acceptedClaims']==0,'not an unverified candidate')
    w,o=a['whisper'],a['omni'];n=h['windows'];reasons=h['unknown_reasons']
    check(count(n) and isinstance(reasons,dict) and set(reasons)<={'both','low_similarity','narrow_margin','unexplained'} and all(count(v) for v in reasons.values()),'harmony counts')
    unknown=sum(reasons.values());check(unknown<=n,'unknown windows')
    aw=w.get('decoder_abstention');rejected=0
    if aw is not None:
        rejected=aw['rejected_segment_count']
        check(count(rejected) and rejected>0 and aw['policy']=='whisper-duration-abstention/1' and aw['raw_segment_count']==w['segments']+rejected and aw['reasons']=={'DECODER_TIME_OUTSIDE_SOURCE_BOUND':rejected},'abstention counts')
    flags=[]
    if frames==0 and o['nonempty_segments']==0:flags.append('REVIEW_VOCAL_PRESENCE_INDEPENDENTLY')
    elif frames==0 or o['nonempty_segments']==0:flags.append('REVIEW_PITCH_ASR_DISAGREEMENT')
    if o['nonempty_segments'] and o['script_counts'].get('MYANMAR',0)==0:flags.append('REVIEW_OMNI_TARGET_SCRIPT_ABSENT')
    if o['script_counts'].get('MYANMAR',0)>w['script_counts'].get('MYANMAR',0) and o['letter_mark_codepoints'] and (not w['letter_mark_codepoints'] or ratio(o['script_counts'].get('MYANMAR',0),o['letter_mark_codepoints'])>ratio(w['script_counts'].get('MYANMAR',0),w['letter_mark_codepoints'])):
        flags.append('COMPARE_OMNI_FIRST_ON_PAIRED_REFERENCE')
    if w['repeated_normalized_segments'] and 2*w['repeated_normalized_segments']>=w['nonempty_segments']:flags.append('REVIEW_WHISPER_REPETITION')
    if rejected:flags.append('REVIEW_WHISPER_ABSTENTION')
    if n and 2*unknown>=n:flags.append('BENCHMARK_HARMONY_HIGH_UNKNOWN')
    return {'review_queues':flags,'pitch_frames':frames,'note_candidates':notes,'chord_windows':n,'unknown_windows':unknown,'whisper_rejected_segments':rejected,'reference_required':True}

def summarize(asr,agg,measurements,plan,expected_count):
    check(hashid(plan) and type(expected_count) is int and 1<=expected_count<=50,'bounded plan')
    for r,fmt in ((asr,'private-asr-candidate-diagnostic/1'),(agg,'completed-plan-aggregate/1')):
        check(r['format']==fmt and r['plan']==plan and r['selected_sources']==r['unique_contents']==expected_count and r['acceptedClaims']==0,'report scope')
    check(asr['language']=='my','Myanmar pilot triage only')
    def keyed(rows):
        check(isinstance(rows,list) and len(rows)==expected_count,'row count')
        out={}
        for r in rows:
            h=r['content_sha'];check(hashid(h) and h not in out,'duplicate/invalid content');out[h]=r
        return out
    a,h,b=keyed(asr['records']),keyed(agg['diagnostics']),keyed(agg['bindings'])
    check(set(a)==set(h)==set(b)==set(measurements),'cohort mismatch')
    out=[];queues=collections.Counter()
    for k in sorted(a):
        check(a[k]['context_identity']==b[k]['context_identity']==measurements[k]['context_identity'],'context binding')
        check(hashid(b[k]['harmony_identity']) and b[k]['harmony_identity']==measurements[k]['harmony_identity'] and b[k]['payload_sha256']==measurements[k]['harmony_sha256'],'harmony binding')
        check(a[k]['duration_s']==measurements[k]['duration_s'],'duration binding')
        rec=route(a[k]['backends'],h[k],measurements[k]['frames'],measurements[k]['notes'])
        queues.update(rec['review_queues']);out.append(rec|{'content_sha':k})
    total=sum(r['chord_windows'] for r in out);unknown=sum(r['unknown_windows'] for r in out)
    check((total,unknown,total-unknown)==(agg['chord_windows'],agg['unknown_windows'],agg['identified_candidate_windows']),'harmony aggregate drift')
    return {'format':'private-music-pilot-triage/1','status':'REVIEW_QUEUES_ONLY','plan':plan,'tracks':out,'summary':{'tracks':expected_count,'review_queues':dict(sorted(queues.items())),'chord_windows':total,'unknown_windows':unknown,'whisper_rejected_segments':sum(r['whisper_rejected_segments'] for r in out),'acceptedClaims':0,'cer':None},'limitations':['heuristic queues are not truth labels or authority to run tools','no singing/voice absence inferred from empty ASR or pitch','no model winner, chord accuracy, genre, or population inference']}

def main():
    os.umask(0o077)
    a=argparse.ArgumentParser()
    for n in ('evidence','evidence-sha256','db','asr','aggregate','out','plan'):a.add_argument('--'+n,required=True)
    x=a.parse_args();e=pinned(P(x.evidence),x.evidence_sha256);db=P(x.db).resolve();asr=P(x.asr).resolve();agg=P(x.aggregate).resolve();out=P(x.out).resolve()
    check(e['status']=='SIX_TRACK_TECHNICAL_CANDIDATE_COMPLETE' and e['plan']==x.plan and e['acceptedClaims']==0 and e['cer'] is None,'evidence scope')
    n=e['completions'];check(n==6,'this evidence adapter is scoped to six-track pilot')
    check(digest(db)==e['db_sha256'],'database pin drift')
    A=pinned(asr,e['asr_sha256']);B=pinned(agg,e['aggregate_sha256'])
    check(out not in (db,asr,agg,P(x.evidence).resolve()) and not out.exists(),'fresh output only')
    m={}
    with contextlib.closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as c:
        c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
        check(c.execute('pragma integrity_check').fetchall()==[('ok',)] and c.execute('pragma foreign_key_check').fetchall()==[],'database integrity')
        rows=c.execute('select source_id,plan,content_sha from completion').fetchall()
        check(len(rows)==n and all(p==x.plan for _,p,_ in rows) and len({h for _,_,h in rows})==n,'completion selection')
        check(dict(c.execute('select source_id,content_sha from source'))=={s:h for s,_,h in rows},'source selection')
        stage_counts=dict(c.execute('select name,count(*) from stage group by name'))
        check(stage_counts==e['stage_counts'] and len(stage_counts)==11 and set(stage_counts.values())=={n},'stage count')
        for s,p,h in rows:
            bind=c.execute('select content_sha,context_identity from completion_binding where source_id=? and plan=?',(s,p)).fetchone()
            check(bind is not None and bind[0]==h,'completion binding')
            def get(stage):
                r=c.execute('select identity,payload from stage where content_sha=? and name=?',(h,stage)).fetchall()
                check(len(r)==1,'stage uniqueness')
                return r[0][0],parse(r[0][1])
            hi,hp=get('harmony_structure');pi,pp=get('vocal_pitch');ai,ap=get('acoustic')
            hh=hashlib.sha256(json.dumps(hp,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()
            m[h]={'context_identity':bind[1],'harmony_identity':hi,'harmony_sha256':hh,'duration_s':ap['source_audio']['duration_s'],'frames':len(pp['frames']),'notes':len(pp['note_candidates'])}
    check(digest(db)==e['db_sha256'],'database changed')
    result=summarize(A,B,m,x.plan,n)
    result['evidence_sha256']=x.evidence_sha256
    with out.open('x',encoding='utf-8') as f:json.dump(result,f,sort_keys=True,allow_nan=False)
    print(json.dumps(result['summary'],sort_keys=True))
if __name__=='__main__':main()
