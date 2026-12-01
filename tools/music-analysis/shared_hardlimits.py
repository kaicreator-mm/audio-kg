"""External hard limits against the shared CPU candidate CLI.

MemoryMax, RuntimeMaxSec and TasksMax are enforced by the transient unit
(bounded_unit.sh), never by the Python process. Each scenario checks that a
limit breach is reported as such and leaves no completion row. The baseline
arm runs under the same limits for comparability. Synthetic fixtures only.

  shared_hardlimits.py --pipeline-dir D --candidate-dir D --work W --fixture F.wav --python PY --out R [--pins JSON]
"""
import argparse,json,os,pathlib,sqlite3,subprocess
P=pathlib.Path
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))
def completion_rows(db):
    if not P(db).is_file():return 0
    c=sqlite3.connect(db)
    try:return c.execute('SELECT count(*) FROM completion').fetchone()[0]
    finally:c.close()
def main():
    os.umask(0o077);a=argparse.ArgumentParser()
    for k in ('pipeline-dir','candidate-dir','work','fixture','out'):a.add_argument('--'+k,type=P,required=True)
    a.add_argument('--python',required=True);a.add_argument('--pins',default='{}');x=a.parse_args();pins=json.loads(x.pins)
    work=x.work;work.mkdir(parents=True,exist_ok=True);(work/'tmp').mkdir(exist_ok=True);(work/'numba-cache').mkdir(exist_ok=True)
    profile=work/'profile.json';profile.write_text(canonical({'id':'shared-candidate-synthetic','remote':'synthetic:local','language':'my','culture':'Synthetic hard-limit fixtures, not music truth','timezone':'Asia/Yangon','start_hour':0,'end_hour':24,'namespace':'music.my','knowledge':False,'asr_backends':[]}))
    pins_p=work/'pins.json';pins_p.write_text(canonical(pins))
    env=dict(os.environ,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',NUMBA_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='',NUMBA_CACHE_DIR=str(work/'numba-cache'),TMPDIR=str(work/'tmp'))
    bounded=str(P(__file__).with_name('bounded_unit.sh'));G=1024**3;M=1024**2
    def unit(name,mem,tasks,secs,cmd):
        r=subprocess.run(['bash',bounded,name,mem,tasks,str(secs),'--',*cmd],stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,text=True,timeout=int(secs)+120)
        line=[l for l in r.stdout.splitlines() if l.startswith('{')]
        return json.loads(line[-1]) if line else {'error':r.stderr[-300:]}
    import shutil
    def fresh(tag):
        root=work/tag;shutil.rmtree(root,ignore_errors=True);root.mkdir(parents=True,exist_ok=True);return root,root/'shared.private.sqlite'
    def candidate(root,db):
        return [x.python,'-B',str(P(x.candidate_dir)/'candidate.py'),'--root',str(root),'--db',str(db),'--source-id','hl','--source',str(x.fixture),'--profile',str(profile),'--pipeline-dir',str(x.pipeline_dir),'--pins',str(pins_p),'--out',str(root/'receipt.json')]
    def baseline(out):
        return [x.python,'-B',str(P(__file__).with_name('shared_differential.py')),'baseline','--pipeline-dir',str(x.pipeline_dir),'--source',str(x.fixture),'--out',str(out)]
    report={'format':'shared-hardlimits-report/1','synthetic_only':True,'fixture':str(x.fixture),'scenarios':[]}
    def record(name,limits,expected,receipt,extra,ok):
        report['scenarios'].append({'scenario':name,'limits':limits,'expected':expected,'unit':receipt,'observed':extra,'pass':bool(ok)});print(canonical({'scenario':name,'pass':bool(ok)}),flush=True)
        if x.out:
            tmp=x.out.with_suffix('.part');tmp.write_text(canonical(report));os.replace(tmp,x.out)
    # 1. Reference run with generous limits: both arms succeed; record peaks.
    ref={}
    for arm in ('candidate','baseline'):
        root,db=fresh(f'ref-{arm}')
        cmd=candidate(root,db) if arm=='candidate' else baseline(root/'baseline.json')
        u=unit(f'akg-hl-ref-{arm}',str(2*G),'64','600',cmd);ref[arm]=u
        peak=int(u['memory_peak_bytes']) if str(u.get('memory_peak_bytes','')).isdigit() else None
        record(f'0_ref_{arm}',u.get('limits'),'success under 2GiB/64 tasks/600s',u,{'peak_bytes':peak,'completion_rows':completion_rows(db) if arm=='candidate' else None},u.get('result')=='success' and peak)
    peak_ref=int(ref['candidate']['memory_peak_bytes']) if str(ref['candidate'].get('memory_peak_bytes','')).isdigit() else 600*M
    # 2. RuntimeMaxSec far below the real duration: timeout, no completion.
    root,db=fresh('timeout')
    u=unit('akg-hl-timeout',str(2*G),'64','2',candidate(root,db))
    record('1_runtime_timeout',u.get('limits'),'Result=timeout (SIGTERM to the whole tree), no completion row',u,{'completion_rows':completion_rows(db),'tree_terminated':u.get('tree_terminated')},u.get('result')=='timeout' and completion_rows(db)==0)
    # 3. MemoryMax far below the measured peak: oom-kill, no completion. Baseline for comparison.
    for arm in ('candidate','baseline'):
        root,db=fresh(f'oom-{arm}')
        cmd=candidate(root,db) if arm=='candidate' else baseline(root/'baseline.json')
        u=unit(f'akg-hl-oom-{arm}',str(max(64*M,peak_ref//4)),'64','600',cmd)
        record(f'2_memory_oom_{arm}',u.get('limits'),'Result=oom-kill, peak capped at MemoryMax'+(', no completion row' if arm=='candidate' else ''),u,{'completion_rows':completion_rows(db) if arm=='candidate' else None},u.get('result')=='oom-kill' and (arm=='baseline' or completion_rows(db)==0))
    # 4. TasksMax tight: either clean success or a clean failure; never a completion without all stages.
    root,db=fresh('tasks4')
    u=unit('akg-hl-tasks4',str(2*G),'4','600',candidate(root,db));receipt=root/'receipt.json'
    data=json.loads(receipt.read_text()) if receipt.is_file() else {}
    status=str(u.get('exec_main_status',''))
    # Either a full success, or a clean refusal/abort: non-zero exit and no completion row.
    ok=(status=='0' and data.get('status')=='DONE' and completion_rows(db)==1) or (status not in ('0','') and completion_rows(db)==0)
    record('3_tasks_max_4',u.get('limits'),'success with all stages or clean failure; no partial completion',u,{'status':data.get('status'),'stages':{k:v['status'] for k,v in data.get('stages',{}).items()},'completion_rows':completion_rows(db)},ok)
    report['status']='PASS' if all(s['pass'] for s in report['scenarios']) else 'FAIL';report['failed']=[s['scenario'] for s in report['scenarios'] if not s['pass']]
    if x.out:
        tmp=x.out.with_suffix('.part');tmp.write_text(canonical(report));os.replace(tmp,x.out)
    print(canonical({'status':report['status'],'failed':report['failed'],'reference_peaks':{k:v.get('memory_peak_bytes') for k,v in ref.items()}}));raise SystemExit(0 if report['status']=='PASS' else 1)
if __name__=='__main__':main()
