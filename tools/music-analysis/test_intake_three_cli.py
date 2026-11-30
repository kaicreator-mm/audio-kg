"""Actual CLI gate with only synthetic files and an isolated fake rclone."""
import datetime,hashlib,json,os,pathlib,subprocess,sys,tempfile,unittest
from zoneinfo import ZoneInfo
P=pathlib.Path
ROOT=P(__file__).resolve().parent
H=lambda s:hashlib.sha256(s).hexdigest()
class Test(unittest.TestCase):
    def test_date_gate_cli(self):
        runtime=P(os.environ['INTAKE_TEST_RUNTIME']).resolve()
        with tempfile.TemporaryDirectory() as td:
            root=P(td);bin=root/'bin';bin.mkdir()
            log=root/'calls';stub=bin/'rclone'
            stub.write_text("""#!/usr/bin/env python3
import sys,json,pathlib,os,hashlib
args=sys.argv[1:]
with open(os.environ['INTAKE_TEST_LOG'],'a') as f:f.write(args[0]+'\\n')
if args[0]=='lsjson':
 n=args[-1].split('/')[-1][0]
 print(json.dumps({'ID':'object'+n,'Size':1,'ModTime':'2026-01-01T00:00:00Z','IsDir':False,'Hashes':{'md5':hashlib.md5(n.encode(),usedforsecurity=False).hexdigest()}}))
elif args[0]=='copyto':
 n=args[-2].split('/')[-1][0];pathlib.Path(args[-1]).write_bytes(n.encode())
else:sys.exit(3)
""");stub.chmod(0o700)
            env=os.environ|{'PATH':str(bin)+os.pathsep+os.environ['PATH'],'INTAKE_TEST_LOG':str(log),'PYTHONDONTWRITEBYTECODE':'1'}
            now=datetime.datetime.now(ZoneInfo('UTC'));day=now.date().isoformat()
            remote='bba_gdrive:Music/MM/audio';mtime='2026-01-01T00:00:00Z'
            selected=[dict(id=H((remote+'\0'+str(i)+'.mp3\0'+'1\0'+mtime).encode()),path=str(i)+'.mp3',size=1,mtime=mtime) for i in range(3)]
            history={H(('old'+str(i)).encode()):H(('oldbytes'+str(i)).encode()) for i in range(8)}
            proposal=dict(status='METADATA_PROPOSAL_ONLY_NO_INTAKE_AUTHORITY',inventory_sha256=H(b'inventory'),selected=selected,rights='EXTERNAL',expected_content=None)
            def save(name,obj):
                p=root/(name+'.json');p.write_text(json.dumps(obj,sort_keys=True));return p,H(p.read_bytes())
            pp,ph=save('proposal',proposal);hp,hh=save('history',history);review=H(b'synthetic-review')
            def invoke(label,date,closed):
                hour=(now.hour+2)%24
                profile=dict(id='synthetic',remote=remote,language='my',culture='test',timezone='UTC',start_hour=hour if closed else 0,end_hour=hour+1 if closed else 24,namespace='music.synthetic',knowledge=True,asr_backends=['whisper','omni'])
                p,pin=save('profile',profile)
                rights=dict(format='private-source-rights-scope/2',purpose='DOWNLOAD_ONLY_HASH_INTAKE',profile_sha256=pin,proposal_sha256=ph,history_sha256=hh,review_receipt_sha256=review,sources={r['id']:dict(decision='AUTHORIZED_PRIVATE_HASH_INTAKE',evidence_sha256=H(b'synthetic'),provider_id='object'+str(i),observed_version=mtime,provider_revision_id='revision'+str(i),provider_md5=hashlib.md5(str(i).encode(),usedforsecurity=False).hexdigest()) for i,r in enumerate(selected)})
                rp,rh=save('rights',rights);out=root/label
                if log.exists():log.unlink()
                cmd=[sys.executable,'-B',str(ROOT/'intake_three.py'),'--runtime',str(runtime),'--profile',str(p),'--proposal',str(pp),'--history',str(hp),'--rights',str(rp),'--profile-sha256',pin,'--proposal-sha256',ph,'--history-sha256',hh,'--rights-sha256',rh,'--review-receipt-sha256',review,'--root',str(root),'--out',str(out),'--date',date]
                q=subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=30)
                calls=log.read_text().splitlines() if log.exists() else []
                return q,out,calls
            for index,(d,closed) in enumerate([('',False),('',True),(' ',False),('2026-2-01',False),('2026-02-30',False),((now.date()-datetime.timedelta(days=1)).isoformat(),False),(day,True)]):
                q,out,calls=invoke('negative-'+str(index),d,closed)
                self.assertNotEqual(q.returncode,0,q.stderr);self.assertFalse(out.exists());self.assertEqual(calls,[],q.stderr)
            q,out,calls=invoke('positive',day,False)
            self.assertEqual(q.returncode,0,q.stderr);self.assertTrue(out.is_dir());self.assertEqual(calls,['lsjson','copyto','lsjson']*3)
            self.assertEqual(len(json.loads((out/'expected.private.json').read_text())),3)
if __name__=='__main__':unittest.main()
