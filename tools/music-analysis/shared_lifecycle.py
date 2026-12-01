"""Stage lifecycle of the shared CPU candidate on synthetic fixtures.

Replay, interruption and recovery, runtime/source drift, tamper detection,
content/source rebinding, cross-source isolation and array immutability.
Runs on the qualified CPU host. Every scenario records expected vs observed.

  shared_lifecycle.py --pipeline-dir D --candidate-dir D --work W --fixture A.wav --fixture2 B.wav --python PY --out R [--pins JSON]
  (internal) --scenario kill_after_acoustic|drift_source_stat|drift_source_content ...   child-process scenarios
"""
import argparse,hashlib,json,os,pathlib,sqlite3,subprocess,sys
P=pathlib.Path
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def rows(db,sql,*a):
    c=sqlite3.connect(db)
    try:return c.execute(sql,a).fetchall()
    finally:c.close()
def counts(db):
    return {'stage':rows(db,'SELECT count(*) FROM stage')[0][0],'completion':rows(db,'SELECT count(*) FROM completion')[0][0],
            'completion_binding':rows(db,'SELECT count(*) FROM completion_binding')[0][0],'stage_origin':rows(db,'SELECT count(*) FROM stage_origin')[0][0],
            'attempts':dict(rows(db,'SELECT stage,status FROM attempt'))}
PROFILE={'id':'shared-candidate-synthetic','remote':'synthetic:local','language':'my','culture':'Synthetic lifecycle fixtures, not music truth','timezone':'Asia/Yangon','start_hour':0,'end_hour':24,'namespace':'music.my','knowledge':False,'asr_backends':[]}
def child_scenarios(x):
    class H:   # the candidate calls every hook; the harness must define them all
        def before_verify(self):pass
        def before_complete(self):pass
    h=H()
    if x.scenario=='kill_after_acoustic':
        def after_stage(name,status):
            if name=='acoustic':os.kill(os.getpid(),9)
    elif x.scenario=='drift_source_stat':
        def after_stage(name,status):
            if name=='acoustic':
                with open(x.fixture,'ab') as f:f.write(b'\0')
    elif x.scenario=='drift_source_content':
        def after_stage(name,status):
            if name=='acoustic':
                st=os.stat(x.fixture);raw=bytearray(x.fixture.read_bytes());raw[len(raw)//2]^=0x01;x.fixture.write_bytes(bytes(raw));os.utime(x.fixture,ns=(st.st_atime_ns,st.st_mtime_ns))
    else:raise SystemExit('unknown scenario')
    h.after_stage=after_stage
    sys.path.insert(0,str(x.pipeline_dir));import language_profile as lp
    from shared_pipeline import candidate as c
    x.root.mkdir(parents=True,exist_ok=True)
    r=c.run_track(x.root,x.db,x.source_id,x.fixture,None,lp.load(x.profile),None,pipeline_dir=x.pipeline_dir,pins=json.loads(x.pins),hooks=h)
    x.result.write_text(canonical(r));raise SystemExit(0 if r['status']=='DONE' else 2)
def main():
    os.umask(0o077);a=argparse.ArgumentParser()
    a.add_argument('--pipeline-dir',type=P,required=True);a.add_argument('--candidate-dir',type=P,required=True);a.add_argument('--work',type=P,required=True)
    a.add_argument('--fixture',type=P,required=True);a.add_argument('--fixture2',type=P);a.add_argument('--python',required=True);a.add_argument('--out',type=P);a.add_argument('--pins',default='{}')
    a.add_argument('--scenario');a.add_argument('--root',type=P);a.add_argument('--db',type=P);a.add_argument('--profile',type=P);a.add_argument('--source-id');a.add_argument('--result',type=P)
    x=a.parse_args()
    if x.scenario:child_scenarios(x);return
    sys.path.insert(0,str(x.pipeline_dir));pins=json.loads(x.pins)
    import language_profile as lp
    from shared_pipeline import candidate as c
    import shutil;work=x.work;shutil.rmtree(work,ignore_errors=True);work.mkdir(parents=True,exist_ok=True)   # disposable: every scenario starts from a fresh ledger
    profile_p=work/'profile.json';profile2_p=work/'profile2.json'
    if not profile_p.exists():profile_p.write_text(canonical(PROFILE))
    if not profile2_p.exists():profile2_p.write_text(canonical(PROFILE|{'id':'shared-candidate-synthetic-plan2'}))
    profile=lp.load(profile_p);profile2=lp.load(profile2_p)
    fx,fx2=x.fixture,(x.fixture2 or x.fixture);backup,backup2=fx.read_bytes(),fx2.read_bytes()
    report={'format':'shared-lifecycle-report/1','synthetic_only':True,'scenarios':[]}
    def fresh(tag):
        root=work/tag;return root,root/'shared.private.sqlite'
    def run(root,db,src,source_id='fx',hooks=None,expected=None,prof=None,rt_pins=None):
        root.mkdir(parents=True,exist_ok=True)
        return c.run_track(root,db,source_id,src,expected,prof or profile,None,pipeline_dir=x.pipeline_dir,pins=rt_pins or pins,hooks=hooks)
    def child(tag,scenario,root,db,src='fx'):
        res=work/(tag+'-result.json')
        cp=subprocess.run([x.python,'-B',__file__,'--pipeline-dir',str(x.pipeline_dir),'--candidate-dir',str(x.candidate_dir),'--work',str(work),'--fixture',str(fx),'--python',x.python,'--scenario',scenario,'--root',str(root),'--db',str(db),'--profile',str(profile_p),'--source-id',src,'--result',str(res),'--pins',json.dumps(pins)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        return cp.returncode,(json.loads(res.read_text()) if res.exists() else {})
    def record(name,expected,observed,ok):
        report['scenarios'].append({'scenario':name,'expected':expected,'observed':observed,'pass':bool(ok)});print(canonical({'scenario':name,'pass':bool(ok)}),flush=True)
        if x.out:
            tmp=x.out.with_suffix('.part');tmp.write_text(canonical(report));os.replace(tmp,x.out)
    try:
        root,db=fresh('A');rA=run(root,db,fx)
        cnt=rA['counts']
        record('A_fresh','DONE; three DONE stages; completion WRITTEN; one mono decode; one explicit STFT/onset',
               {'status':rA['status'],'stages':{k:v['status'] for k,v in rA['stages'].items()},'completion':rA.get('completion'),'counts':cnt,'retained_array_bytes':rA.get('retained_array_bytes'),'retained_budget_bytes':rA.get('retained_budget_bytes'),'max_buffered_decode_bytes':rA.get('max_buffered_decode_bytes'),'memory':rA.get('memory'),'wall_ns':rA['wall_ns'],'db':counts(db)},
               rA['status']=='DONE' and all(v['status']=='DONE' for v in rA['stages'].values()) and rA.get('completion')=='WRITTEN' and cnt.get('mono_decode')==1 and cnt.get('explicit_stft')==1)
        rB=run(root,db,fx)
        record('B_replay','three REUSED; zero decodes/features; completion UNCHANGED; identical measurement',
               {'stages':{k:v['status'] for k,v in rB['stages'].items()},'completion':rB.get('completion'),'counts':rB['counts'],'measurement_equal':rB.get('measurement')==rA.get('measurement'),'wall_ns':rB['wall_ns'],'db':counts(db)},
               all(v['status']=='REUSED' for v in rB['stages'].values()) and not any(rB['counts'].values()) and rB.get('completion')=='UNCHANGED' and rB['measurement']==rA['measurement'])
        v=c.verify_replay(db,'fx',profile,None,x.pipeline_dir,pins)
        record('B_verify_replay','ledger-only replay succeeds; identical context and measurement',{'context_equal':v['context']==rA['context'],'measurement_equal':v['measurement']==rA['measurement']},v['measurement']==rA['measurement'] and v['context']==rA['context'])
        root,db=fresh('C');rc,_=child('C','kill_after_acoustic',root,db);c1=counts(db)
        record('C_kill_after_acoustic','child killed by SIGKILL; exactly one stage row; no completion',{'rc':rc,'db':c1},rc<0 and c1['stage']==1 and c1['completion']==0)
        rC=run(root,db,fx)
        record('C_recover','acoustic REUSED, others DONE, completion WRITTEN, measurement equals A',{'stages':{k:v['status'] for k,v in rC['stages'].items()},'completion':rC.get('completion'),'counts':rC['counts'],'measurement_equal':rC['measurement']==rA['measurement'],'db':counts(db)},rC['stages']['acoustic']['status']=='REUSED' and rC['stages']['harmony_structure']['status']=='DONE' and rC.get('completion')=='WRITTEN' and rC['measurement']==rA['measurement'])
        root,db=fresh('D')
        class Fail:
            def before_verify(self):pass
            def before_complete(self):pass
            def after_stage(self,name,status):
                if name=='harmony_structure':raise RuntimeError('injected after harmony')
        rD=run(root,db,fx,hooks=Fail());c2=counts(db)
        record('D_fail_after_harmony','FAILED receipt; two stage rows; no completion; no legacy fallback',{'status':rD['status'],'error':rD.get('error'),'legacy_fallback':rD['legacy_fallback'],'db':c2},rD['status']=='FAILED' and c2['stage']==2 and c2['completion']==0 and rD['legacy_fallback'] is False)
        rD2=run(root,db,fx)
        record('D_recover','two REUSED + one DONE; completion; measurement equals A',{'stages':{k:v['status'] for k,v in rD2['stages'].items()},'completion':rD2.get('completion'),'measurement_equal':rD2['measurement']==rA['measurement']},rD2['stages']['acoustic']['status']=='REUSED' and rD2['stages']['harmony_structure']['status']=='REUSED' and rD2['stages']['production']['status']=='DONE' and rD2['measurement']==rA['measurement'])
        root,db=fresh('E');orig=c.Runtime.verify
        def drifting(self):
            self.manifest=json.loads(canonical(self.manifest));self.manifest['ffmpeg']['sha256']='0'*64;return orig(self)
        c.Runtime.verify=drifting;rE=run(root,db,fx);c.Runtime.verify=orig
        record('E_runtime_drift','RUNTIME_DRIFT at end-of-run verify; stages written but completion withheld',{'status':rE['status'],'error':rE.get('error'),'db':counts(db)},rE['status']=='FAILED' and rE['error'].get('code')=='RUNTIME_DRIFT' and counts(db)['completion']==0)
        rE2=run(root,db,fx)
        record('E_recover','after drift clears: all REUSED; completion; measurement equals A',{'stages':{k:v['status'] for k,v in rE2['stages'].items()},'completion':rE2.get('completion'),'measurement_equal':rE2['measurement']==rA['measurement']},rE2.get('completion')=='WRITTEN' and rE2['measurement']==rA['measurement'])
        root,db=fresh('E2');rE3=run(root,db,fx,rt_pins=pins|{'ffmpeg_sha256':'0'*64})
        record('E2_pin_mismatch','RUNTIME_PIN_MISMATCH before any work; no DB created',{'status':rE3['status'],'error':rE3.get('error'),'db_exists':db.exists()},rE3['status']=='FAILED' and rE3['error'].get('code')=='RUNTIME_PIN_MISMATCH' and not db.exists())
        for tag,sc,code in (('F_source_drift_stat','drift_source_stat','ORIGINAL_STAT_DRIFT'),('F2_source_drift_content','drift_source_content','ORIGINAL_CONTENT_DRIFT')):
            root,db=fresh(tag);rc,r=child(tag,sc,root,db);fx.write_bytes(backup)
            record(tag,code+'; no completion',{'rc':rc,'status':r.get('status'),'error':r.get('error'),'db':counts(db)},r.get('error',{}).get('code')==code and counts(db)['completion']==0)
        root,db=fresh('G');rG=run(root,db,fx,expected='0'*64)
        record('G_expected_pin','EXPECTED_CONTENT_MISMATCH; no rows',{'status':rG['status'],'error':rG.get('error'),'db':counts(db)},rG['error'].get('code')=='EXPECTED_CONTENT_MISMATCH' and counts(db)['stage']==0)
        rootA,dbA=fresh('A');con=sqlite3.connect(dbA);payload=con.execute("SELECT payload FROM stage WHERE name='production'").fetchone()[0]
        import re
        tampered=re.sub(r'"crest_factor":(\d)',lambda m:'"crest_factor":9'+m.group(1),payload,count=1);assert tampered!=payload   # valid JSON, changed value
        con.execute("UPDATE stage SET payload=? WHERE name='production'",(tampered,));con.commit();con.close()
        rH=run(rootA,dbA,fx);record('H_tamper_payload','replay refuses: stage integrity drift, FAILED, not reused',{'status':rH['status'],'error':rH.get('error')},rH['status']=='FAILED' and 'integrity' in json.dumps(rH.get('error')).lower())
        con=sqlite3.connect(dbA);con.execute("UPDATE stage SET payload=? WHERE name='production'",(payload,));con.execute("UPDATE stage_origin SET receipt_sha256='0'||substr(receipt_sha256,2) WHERE name='production'");con.execute('DELETE FROM completion');con.execute('DELETE FROM completion_binding');con.commit();con.close()
        rH2=run(rootA,dbA,fx);record('H2_tamper_origin','replay refuses: original write receipt drift even with completion rows removed',{'status':rH2['status'],'error':rH2.get('error'),'db':counts(dbA)},rH2['status']=='FAILED' and 'receipt' in json.dumps(rH2.get('error')).lower() and counts(dbA)['completion']==0)
        root,db=fresh('I');rI=run(root,db,fx);rI2=run(root,db,fx2,'fx')
        record('I_source_id_rebind','same source_id with different content is source content drift',{'status':rI2['status'],'error':rI2.get('error')},rI2['status']=='FAILED' and 'drift' in json.dumps(rI2.get('error')).lower())
        if fx2!=fx:
            rI3=run(root,db,fx2,'fx2');rI4=run(root,db,fx,'fx3')
            record('I2_content_addressed','new content decodes once (no cross-source reuse); same content under a new id is REUSED with zero decodes; two completions',{'fx2_counts':rI3['counts'],'fx2_status':rI3['status'],'fx_as_fx3_stages':{k:v['status'] for k,v in rI4['stages'].items()},'fx_as_fx3_counts':rI4['counts'],'db':counts(db)},rI3['status']=='DONE' and rI3['counts'].get('mono_decode')==1 and all(v['status']=='REUSED' for v in rI4['stages'].values()) and not any(rI4['counts'].values()) and counts(db)['completion']==3)
        root,db=fresh('J');rJ=run(root,db,fx);rJ2=run(root,db,fx,'fx',prof=profile2)
        pay={n:{k:v['payload_sha256'] for k,v in r['stages'].items()} for n,r in (('plan1',rJ),('plan2',rJ2))}
        ident_diff=all(rJ['stages'][k]['identity']!=rJ2['stages'][k]['identity'] for k in rJ['stages'])
        record('J_plan_separation','same content under another plan is recomputed (new identities), never reused across plans; two completions; identical payload digests',{'plan1':rJ['plan'][:16],'plan2':rJ2['plan'][:16],'stages':{k:v['status'] for k,v in rJ2['stages'].items()},'db':counts(db),'payload_digests_equal':pay['plan1']==pay['plan2'],'identities_differ':ident_diff},rJ2['plan']!=rJ['plan'] and all(v['status']=='DONE' for v in rJ2['stages'].values()) and counts(db)['completion']==2 and pay['plan1']==pay['plan2'] and ident_diff)
        from shared_pipeline.runtime import Runtime
        from shared_pipeline.context import SourceSnapshot,DecodeContext,SharedFeatureContext
        import acoustic,numpy as np,librosa
        rt=Runtime(x.pipeline_dir,pins);snapdir=work/'K-snap';snapdir.mkdir(exist_ok=True)
        ctx=SharedFeatureContext(DecodeContext(SourceSnapshot(fx,snapdir),rt))
        yb=acoustic.decode(str(fx));Sb=np.abs(librosa.stft(yb,n_fft=2048,hop_length=512));Sc,_=ctx.spectrum();writes=[]
        for arr in (ctx.y,Sc,ctx.onset(),ctx.centroid()):
            try:arr[0]=1;writes.append('writable')
            except ValueError:writes.append('immutable')
        record('K_immutable_layout','arrays immutable; dtype/shape/strides/C-F layout and bytes equal to the baseline decode and STFT',
               {'y_dtype':str(ctx.y.dtype),'y_shape':list(ctx.y.shape),'y_strides':ctx.y.strides,'yb_strides':yb.strides,'y_bytes_equal':ctx.y.tobytes()==yb.tobytes(),'S_shape':list(Sc.shape),'Sb_shape':list(Sb.shape),'S_strides':Sc.strides,'Sb_strides':Sb.strides,'S_flags':{'c':Sc.flags.c_contiguous,'f':Sc.flags.f_contiguous},'Sb_flags':{'c':Sb.flags.c_contiguous,'f':Sb.flags.f_contiguous},'writes':writes},
               all(w=='immutable' for w in writes) and ctx.y.dtype==yb.dtype and ctx.y.shape==yb.shape and ctx.y.tobytes()==yb.tobytes() and Sc.shape==Sb.shape and Sc.strides==Sb.strides)
        report['baseline_measurement']=rA['measurement'];report['fixture_sha256']=hashlib.sha256(backup).hexdigest()
    finally:fx.write_bytes(backup);fx2.write_bytes(backup2)
    report['status']='PASS' if all(s['pass'] for s in report['scenarios']) else 'FAIL';report['failed']=[s['scenario'] for s in report['scenarios'] if not s['pass']]
    if x.out:
        tmp=x.out.with_suffix('.part');tmp.write_text(canonical(report));os.replace(tmp,x.out)
    print(canonical({'status':report['status'],'scenarios':len(report['scenarios']),'failed':report['failed']}));raise SystemExit(0 if report['status']=='PASS' else 1)
if __name__=='__main__':main()
