"""Offline shell-function checks; no systemd, GPU, actual lease or dispatch."""
import json,pathlib,subprocess,tempfile,unittest
S=pathlib.Path(__file__).with_name('v100_lease.sh').read_text()
DEFS=S[:S.rindex('case ${1:-status} in')]
def sh(body):
    return subprocess.run(['bash','-c',DEFS+'\n'+body],text=True,capture_output=True,check=True).stdout
class Test(unittest.TestCase):
    def test_json(self):
        x=json.loads(sh("json_str 'a\"b\\c'"))
        self.assertEqual(x,'a"b\\c')
        self.assertEqual(json.loads(sh("json_str $'x\\ny'")),'x\ny')
    def test_status(self):
        with tempfile.TemporaryDirectory() as td:
            x=json.loads(sh("STATE="+td+"/missing; LOCKS_FREE=1; LOCKS_DESC='free'; GPU_USED=0; GPU_UTIL=0; GPU_APPS=0; MT_UNITS=''; MT_PROCS=0; LOAD=0.1; FREE=100; status_json"))
            self.assertEqual(x['mt_active_units'],'')
            self.assertIsNone(x['lease'])
    def test_invalid_state(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td)/'state';p.write_text('{broken')
            x=json.loads(sh("STATE="+str(p)+"; LOCKS_FREE=1; LOCKS_DESC='free'; GPU_USED=0; GPU_UTIL=0; GPU_APPS=0; MT_UNITS=''; MT_PROCS=0; LOAD=0.1; FREE=100; status_json"))
            self.assertEqual(x['lease']['status'],'HOLD_INVALID_STATE')
            self.assertEqual(p.read_text(),'{broken')
    def test_unknown_tree(self):
        for fields in ('','LoadState=loaded\nMainPID=1\nControlPID=0\nActiveState=active\nSubState=exited','LoadState=loaded\nMainPID=0\nControlPID=0\nActiveState=active\nSubState=running','LoadState=loaded\nMainPID=0\nControlPID=0\nActiveState=active\nSubState=exited\nControlGroup=/not-user.slice','LoadState=loaded\nMainPID=0\nControlPID=0\nActiveState=active\nSubState=exited\nControlGroup=/user.slice/nonexistent-audio-r10'):
            import shlex
            self.assertEqual(sh('if terminal_tree '+shlex.quote(fields)+'; then echo BAD; else echo HOLD; fi').strip(),'HOLD')
    def test_stale_reservation(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td);(p/'state').write_text('{"status":"HOLD"}');(p/'lock').touch()
            result=sh("LOCK="+str(p/'lock')+"; STATE="+str(p/'state')+"; MT_LOCKS=(); HOLD_AKG=0; if acquire; then echo BAD; else echo HOLD; fi")
            self.assertEqual(result.strip(),'HOLD')
            self.assertEqual((p/'state').read_text(),'{"status":"HOLD"}')
    def test_gpu_query_error(self):
        result=sh("nvidia-smi(){ case $1 in --query-compute-apps=pid) return 1;; *) echo 0;; esac; }; gpu_state; echo $GPU_APPS")
        self.assertEqual(result.strip(),'null')
if __name__=='__main__':unittest.main()
