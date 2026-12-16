"""Focused immutable pin parallelism; no actual candidate or grant."""
import json
import pathlib
import subprocess
import threading
import time
import unittest
from unittest.mock import patch
from . import r49_candidate_gate as g


class LivePinParallel(unittest.TestCase):
    def test_bounded_concurrency_exact_paths(self):
        lock=threading.Lock();active=0;maximum=0;paths=[]
        def get(path):
            nonlocal active,maximum
            with lock:
                paths.append(path);active+=1;maximum=max(maximum,active)
            try:
                time.sleep(.02)
                return {'sha':path}
            finally:
                with lock:active-=1
        result=g._version_pins(get,'fixed-sha')
        expected={k:'/contents/pipelines/music-analysis/'+v+'?ref=fixed-sha' for k,v in g.PATHS.items()}
        self.assertEqual(result,expected);self.assertCountEqual(paths,expected.values());self.assertEqual(maximum,3)

    def _fake(self,mode):
        lock=threading.Lock();counts={};root=pathlib.Path(g.__file__).resolve().parent.parent
        raw=json.dumps({'r49_successor_transition':{'source_route_grants':[] if mode=='no_grants' else [{}]}}).encode()
        expected={k:g.blob((root/v).read_bytes()) for k,v in g.PATHS.items()}
        def get(args,timeout):
            self.assertGreater(timeout,0);self.assertLessEqual(timeout,20)
            path=args[2][len(g.REPO):]
            with lock:
                counts[path]=counts.get(path,0)+1
                n=counts[path]
            if path.startswith('/git/ref/heads/'):
                obj={'sha':'ctrl' if path.endswith(g.CONTROL) else ('drift' if mode=='drift' and n>1 else 'ver')}
                return json.dumps({'object':obj}).encode()
            if path=='/contents/'+g.LEDGER+'?ref=ctrl':
                return raw if '-H' in args else json.dumps({'sha':g.blob(raw)}).encode()
            if path.startswith('/issues/592/dependencies/'):return b'[{"number":591,"state":"closed"}]'
            if path.startswith('/issues/591/dependencies/'):return b'[{"number":592}]'
            if path=='/issues/592':return b'{"state":"open"}'
            for k,v in g.PATHS.items():
                if path=='/contents/pipelines/music-analysis/'+v+'?ref=ver':
                    if mode=='timeout' and k=='peak':raise subprocess.TimeoutExpired(args,timeout)
                    if mode=='malformed' and k=='peak':return b'{}'
                    return json.dumps({'sha':'wrong' if mode=='pin_mismatch' and k=='peak' else expected[k]}).encode()
            raise AssertionError(path)
        return get,counts,expected

    def test_live_snapshot_and_final_ref_recheck(self):
        get,counts,pins=self._fake('ok')
        sentinel={'state':'PREFLIGHT_ELIGIBLE','execution_authority':False}
        with patch.object(g.subprocess,'check_output',side_effect=get),patch.object(g,'verify',return_value=sentinel) as verify:
            self.assertEqual(g.live_preflight({},'pin'),sentinel)
        snap,recipe,pin,now,loaded=verify.call_args.args
        self.assertEqual(snap['code_pins'],pins);self.assertEqual(loaded,pins)
        self.assertEqual(snap['control'],'ctrl');self.assertEqual(snap['version'],'ver');self.assertTrue(snap['native_ready'])
        self.assertEqual(counts['/git/ref/heads/'+g.CONTROL],2)
        self.assertEqual(counts['/git/ref/heads/'+g.VERSION],2)
        self.assertEqual(sum(counts.get('/contents/pipelines/music-analysis/'+v+'?ref=ver',0) for v in g.PATHS.values()),6)

    def test_timeout_malformed_drift_no_grants_fail_closed(self):
        for mode in ('timeout','malformed','drift','no_grants'):
            get,counts,pins=self._fake(mode)
            with patch.object(g.subprocess,'check_output',side_effect=get),patch.object(g,'verify') as verify:
                q=g.live_preflight({},'pin')
                self.assertEqual(q['state'],'HOLD',mode);self.assertFalse(q['execution_authority']);verify.assert_not_called()
            if mode=='no_grants':self.assertEqual(sum(v for k,v in counts.items() if k.startswith('/contents/pipelines/')),0)
            if mode=='drift':self.assertEqual(q['reason'],'REF_DRIFT')

    def test_wrong_pin_reaches_existing_exact_verifier(self):
        get,counts,pins=self._fake('pin_mismatch')
        with patch.object(g.subprocess,'check_output',side_effect=get),patch.object(g,'verify',wraps=g.verify) as verify:
            q=g.live_preflight({},'pin')
        self.assertEqual(q['state'],'HOLD');self.assertFalse(q['execution_authority'])
        self.assertEqual(verify.call_args.args[0]['code_pins']['peak'],'wrong')
        self.assertEqual(verify.call_args.args[4]['peak'],pins['peak'])


if __name__=='__main__':unittest.main()
