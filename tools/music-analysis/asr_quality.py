"""Private candidate diagnostics, no lyric output or accuracy/knowledge admission."""
import argparse,collections,contextlib,hashlib,json,os,pathlib,re,sqlite3,statistics,sys,unicodedata
P=pathlib.Path
MANIFESTS={
 '39efcf1b730a22ac35bbe3fe0c148d11a4729c0a938d579d36e6bbb626c94364',
 'fc6757e561fab8c171dfccd8d8e038390745ff435bc4a51970dd692d4a2d6f8e'}
MANIFESTS.add('5fc7a57d02a0fc8462ac1674684883a439dfec69578234a406dee14c25d84687')
MANIFESTS.add('9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa')
HEX=re.compile(r'[0-9a-f]{64}\Z')
def hashid(x):return isinstance(x,str) and HEX.fullmatch(x) is not None
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load_runtime(path):
 p=P(path).resolve();m=digest(p/'SHA256SUMS')
 if m not in MANIFESTS:raise ValueError('unqualified runtime manifest')
 for line in (p/'SHA256SUMS').read_text().splitlines():
  h,n=line.split('  ',1);f=(p/n).resolve()
  if not f.is_relative_to(p) or digest(f)!=h:raise ValueError('runtime file drift')
 sys.path.insert(0,str(p));import unified
 if P(unified.__file__).resolve()!=p/'unified.py':raise ValueError('runtime import drift')
 return unified,m
def script(ch):
 code=ord(ch);name=unicodedata.name(ch,'')
 if 0x1000<=code<=0x109f or 0xaa60<=code<=0xaa7f or 0xa9e0<=code<=0xa9ff:return 'MYANMAR'
 if name.startswith(('CJK UNIFIED IDEOGRAPH','CJK COMPATIBILITY IDEOGRAPH')):return 'HAN'
 for prefix in ('LATIN','HIRAGANA','KATAKANA','THAI','HANGUL','CYRILLIC','ARABIC','DEVANAGARI','BENGALI','KHMER','LAO','TAMIL'):
  if name.startswith(prefix):return prefix
 return 'OTHER_OR_INHERITED'
TARGET={'my':{'MYANMAR'},'zh':{'HAN'},'en':{'LATIN'},'ja':{'HAN','HIRAGANA','KATAKANA'}}
def coverage(spans,duration):
 total=0.;end=0.
 for a,b in sorted((max(0.,min(duration,a)),max(0.,min(duration,b))) for a,b in spans):
  total+=max(0.,b-max(a,end));end=max(end,b)
 return total
def describe(asr,association,lang,duration,backend):
 if lang not in TARGET or backend not in ('whisper','omni') or duration<=0:raise ValueError('diagnostic parameters')
 segments=asr['segments'];nonempty=[s for s in segments if s['text'].strip()]
 chars=[ch for s in nonempty for ch in unicodedata.normalize('NFC',s['text']) if unicodedata.category(ch)[0] in ('L','M')]
 counts=collections.Counter(map(script,chars));target=sum(counts[n] for n in TARGET[lang])
 norm=collections.Counter(' '.join(unicodedata.normalize('NFC',s['text']).casefold().split()) for s in nonempty)
 status='NO_NONEMPTY_TRANSCRIPT' if not nonempty else 'NO_TARGET_SCRIPT_EVIDENCE' if not target else 'TARGET_SCRIPT_PRESENT_REVIEW_REQUIRED'
 r={'backend':backend,'declared_language':lang,'time_kind':asr['time_kind'],'status':status,'segments':len(segments),'nonempty_segments':len(nonempty),'distinct_normalized_segments':len(norm),'repeated_normalized_segments':sum(n-1 for n in norm.values()),'max_segment_repetitions':max(norm.values(),default=0),'letter_mark_codepoints':len(chars),'script_counts':dict(sorted(counts.items())),'target_script_fraction':target/len(chars) if chars else None,'nonempty_span_union_seconds':coverage([(s['start'],s['end']) for s in nonempty],duration),'association_status':association['status'],'association_segments_with_pitch':sum(s['pitch_samples']>0 for s in association['segments']),'syllable_alignment':None,'reference_status':'NO_PAIRED_REFERENCE','cer':None,'acceptedClaims':0}
 if backend=='whisper':
  r['decoder_diagnostics']={'median_avg_logprob':statistics.median(s['avg_logprob'] for s in nonempty) if nonempty else None,'median_no_speech_prob':statistics.median(s['no_speech_prob'] for s in nonempty) if nonempty else None,'compression_ratio_above_2_4':sum(s['compression_ratio']>2.4 for s in nonempty)}
  if 'decoder_abstention' in asr:
   a=asr['decoder_abstention'];r['decoder_abstention']={'policy':a['policy'],'raw_segment_count':a['raw_segment_count'],'rejected_segment_count':len(a['rejected_segments']),'reasons':dict(collections.Counter(x['reason'] for x in a['rejected_segments']))}
 else:r['decoder_diagnostics']=None
 return r
def report(db,profile,expected,plan):
 import unified as u
 from knowledge_consumption import integrity,replay,runtime
 if not profile['knowledge'] or not hashid(plan) or not isinstance(expected,dict) or not 1<=len(expected)<=50 or any(not hashid(k) or not hashid(v) for k,v in expected.items()):raise ValueError('exact input selection')
 if db.execute('pragma integrity_check').fetchall()!=[('ok',)]:raise ValueError('DB integrity')
 if dict(db.execute('select source_id,content_sha from source'))!=expected:raise ValueError('source/content mismatch')
 rows=db.execute('select source_id,plan,content_sha from completion').fetchall()
 if len(rows)!=len(expected) or any(p!=plan or expected.get(s)!=h for s,p,h in rows) or {s for s,p,h in rows}!=set(expected):raise ValueError('completion mismatch')
 bundle=runtime.load();records={};cfg0=None
 for sid,_,h in sorted(rows):
  b=db.execute('select content_sha,context_identity from completion_binding where source_id=? and plan=?',(sid,plan)).fetchone()
  if not b or b[0]!=h or not hashid(b[1]):raise ValueError('completion binding')
  ci=b[1]
  _,inputs=integrity.read(db,h,'knowledge_context',ci,u.identity)
  cfg=inputs['config'];backends=cfg['asr']
  if u.identity('plan',cfg)!=plan or cfg['profile']!=profile or cfg['mode']!='gpu' or not backends or len(backends)!=len(set(backends)) or not set(backends)<={'whisper','omni'}:raise ValueError('plan drift')
  if cfg0 is not None and cfg!=cfg0:raise ValueError('mixed plan')
  cfg0=cfg
  if not u.verify_completion(db,sid,plan,bundle,profile,'gpu',backends,cfg):raise ValueError('replay failed')
  _,old,obs=replay.snapshot(db,bundle,profile,h,ci,expected_mode='gpu',expected_backends=backends,expected_config=cfg)
  if old['acceptedClaims']!=0:raise ValueError('unexpected admitted claims')
  dur=obs['acoustic']['payload']['source_audio']['duration_s']
  result={'content_sha':h,'context_identity':ci,'duration_s':dur,'backends':{b:describe(obs['asr_'+b]['payload'],obs['association_'+b]['payload'],profile['language'],dur,b) for b in backends}}
  if h in records and records[h]!=result:raise ValueError('ambiguous same-content results')
  records[h]=result
 return {'format':'private-asr-candidate-diagnostic/1','plan':plan,'language':profile['language'],'selected_sources':len(expected),'unique_contents':len(records),'records':[v for _,v in sorted(records.items())],'acceptedClaims':0,'limitations':['script evidence is not language identification or transcription accuracy','decoder scores are not comparable across models','span union is not singing coverage or word alignment','no paired reference, no CER','do not select a winner on script fraction alone']}
def main():
 os.umask(0o077)
 a=argparse.ArgumentParser()
 for n in ('runtime','db','profile','expected','plan','out'):a.add_argument('--'+n,required=True)
 x=a.parse_args();u,m=load_runtime(x.runtime);db=P(x.db).resolve();out=P(x.out).resolve()
 if out.exists() or out==db:raise ValueError('fresh output required')
 with contextlib.closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as c:
  c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
  result=report(c,u.lp.load(P(x.profile)),json.loads(P(x.expected).read_text()),x.plan)
 result['runtime_manifest']=m
 with out.open('x',encoding='utf8') as f:json.dump(result,f,ensure_ascii=False,allow_nan=False,sort_keys=True)
 print(json.dumps({'status':'DIAGNOSTIC_COMPLETE_NOT_ACCURACY_VALIDATED','selected_sources':result['selected_sources'],'unique_contents':result['unique_contents'],'acceptedClaims':0}))
if __name__=='__main__':main()
