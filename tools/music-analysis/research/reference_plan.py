"""Frozen duration-only selection and shadow routing. No acquisition/inference/reference truth."""
import argparse,collections,hashlib,json,math,os,pathlib,re,sqlite3,contextlib,tempfile,hmac
P=pathlib.Path
HEX=re.compile(r'[0-9a-f]{64}\Z')
def require(ok,msg):
    if not ok:raise ValueError(msg)
def pin(p,h):
    raw=p.read_bytes();require(HEX.fullmatch(h) is not None and hashlib.sha256(raw).hexdigest()==h,'pin drift')
    return json.loads(raw)
def clips(ms):
    require(type(ms) is int and 80000<=ms<=600000,'duration outside 4x20s protocol')
    return [(i*ms//4+((i+1)*ms//4-i*ms//4-20000)//2,i*ms//4+((i+1)*ms//4-i*ms//4-20000)//2+20000) for i in range(4)]
def freeze(rows,key):
    require(isinstance(key,bytes) and len(key)>=32 and isinstance(rows,list) and 1<=len(rows)<=50,'bounded freeze')
    require(len({r['content_sha'] for r in rows})==len(rows) and all(HEX.fullmatch(r['content_sha']) for r in rows),'distinct contents')
    private=[];blind=[]
    for r in sorted(rows,key=lambda r:r['content_sha']):
        for index,(start,end) in enumerate(clips(r['duration_ms'])):
            unit=hmac.new(key,f"{r['content_sha']}:{start}:{end}".encode(),'sha256').hexdigest()
            private.append({'unit':unit,'content_sha':r['content_sha'],'start_ms':start,'end_ms':end,'partition':r['partition'],'source_plan':r['source_plan']})
            # No source identity, timestamp in song, model output, or partition in annotator queue.
            blind.append({'unit':unit,'duration_ms':20000,'audio_status':'PENDING_AUTHORIZED_CLIP_EXPORT','reference_status':'UNANNOTATED'})
    return sorted(private,key=lambda x:x['unit']),sorted(blind,key=lambda x:x['unit'])
def shadow(rec):
    """Exploratory track-level route; never permission to skip a required stage."""
    d=rec['duration_s'];o=rec['backends']['omni']
    require(math.isfinite(d) and d>0,'duration')
    n=o['nonempty_segments'];chars=o['letter_mark_codepoints'];target=o['script_counts'].get('MYANMAR',0)
    span=o['nonempty_span_union_seconds'];rep=o['repeated_normalized_segments']
    require(all(type(v) is int and v>=0 for v in (n,chars,target,rep)) and target<=chars and rep<=n and math.isfinite(span) and 0<=span<=d+1e-6,'diagnostics')
    if n==0 or chars==0:return 'INDEPENDENT_VOCAL_REVIEW_NO_SKIP'
    if target/chars<.80 or span/d<.65 or rep/n>.25:return 'FALLBACK_COMPARISON_CANDIDATE'
    return 'OMNI_ONLY_EXPERIMENT_CANDIDATE'
def main():
    os.umask(0o077)
    a=argparse.ArgumentParser();a.add_argument('--root',type=P,required=True);a.add_argument('--out',type=P,required=True);x=a.parse_args()
    r=x.root.resolve();out=x.out.resolve()
    require(out.parent.is_dir() and out.parent.stat().st_mode&0o077==0 and not out.exists(),'fresh private output')
    # External receipt pins, not self-derived values. Scope fixed to the 11 known contents.
    cohorts=[
      ('development-a0','gpu-a0-184/asr.private.json','4747dfcc6557fe6ef2ac9929e64bcdf0cce460d1fce1c3d6880fe93934cd5c20','expected.private.json','a5655225d42429b7442239ce8d73fb6d8ce3e94cd59d52f4527f38c5b9003eb8',2),
      ('development-six','gpu-a1-drive-six-196/asr.private.json','f95cfa0e8ebf1b4c6f3b53eacfe273c2e49f12ddfb2e9cfb4e25414f98ef1a55','a1-owner-pilot-intake/expected.private.json','eb8e55e521093290391ffd73da42badac3278364e69565ba8cb16455e3275dcb',6),
      ('prospective-evaluation-three','gpu-a1-drive-three-201/verified-triage/asr.private.json','846b469097e2ef350221899c0fc0ddbc9f8904d985e03ef743c7777c9f6711cd','a1-three-intake-201/expected.private.json','5b390cf482d4594151037a81fe47adcae77044f55d06cbd76cf1f10cca272978',3)]
    records=[];routes={};pins=[]
    for group,report,rh,expected,eh,n in cohorts:
        p=pin(r/report,rh);e=pin(r/expected,eh)
        require(p['language']=='my' and p['unique_contents']==p['selected_sources']==len(e)==n and p['acceptedClaims']==0,'scope')
        require(set(e.values())=={v['content_sha'] for v in p['records']} and len(set(e.values()))==n,'cohort mismatch')
        c=collections.Counter()
        for v in p['records']:
            records.append({'content_sha':v['content_sha'],'duration_ms':math.floor(v['duration_s']*1000),'source_plan':p['plan'],'partition':group})
            c[shadow(v)]+=1
        routes[group]=dict(sorted(c.items()));pins.append({'report_sha256':rh,'expected_sha256':eh,'tracks':n})
    require(len(records)==11,'exact 11')
    key=os.urandom(32);mapping,blind=freeze(records,key)
    with tempfile.TemporaryDirectory(dir=out.parent,prefix='reference-') as td:
        b=P(td)/'bundle';b.mkdir(mode=0o700)
        data={'mapping.private.json':mapping,'blind-queue.private.json':blind,'shadow-routing.private.json':{'status':'HYPOTHETICAL_ONLY_NO_SKIP_AUTHORITY','thresholds':{'target_script_fraction_min':.8,'nonempty_span_fraction_min':.65,'repeat_fraction_max':.25},'by_cohort':routes,'acceptedClaims':0,'cer':None}}
        hashes={}
        for name,obj in data.items():
            f=b/name
            with f.open('x') as w:json.dump(obj,w,ensure_ascii=False,sort_keys=True,separators=(',',':'))
            hashes[name]=hashlib.sha256(f.read_bytes()).hexdigest()
        receipt={'status':'DURATION_ONLY_REFERENCE_UNITS_FROZEN_NOT_ANNOTATED','tracks':11,'units':len(blind),'seconds':20*len(blind),'source_pins':pins,'file_sha256':hashes,'acceptedClaims':0,'cer':None,'limitations':['no clips exported','no reference text or music labels','evaluation-three aggregate diagnostics previously observed; not pristine model-blind cohort','thresholds exploratory not calibrated']}
        f=b/'receipt.private.json'
        with f.open('x') as w:json.dump(receipt,w,sort_keys=True)
        require(not out.exists(),'output appeared');b.rename(out)
    print(json.dumps({'tracks':11,'units':len(blind),'seconds':len(blind)*20,'shadow':routes,'receipt_sha256':hashlib.sha256((out/'receipt.private.json').read_bytes()).hexdigest(),'reference_status':'UNANNOTATED'},sort_keys=True))
if __name__=='__main__':main()
