"""Focused immutable pin parallelism; no actual candidate or grant."""
import json
import pathlib
import subprocess
import threading
import time
import unittest
from unittest.mock import patch
from . import r49_candidate_gate as g
from . import r49_authority_projection as p

CONTROL_PIN='c'*40
VERSION_PIN='a'*40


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
        raw=json.dumps(dict(generation=2,state='ACTIVE',concurrency=dict(pending_claims=[]),
            r49_successor_transition=dict(source_route_grants=[] if mode=='no_grants' else [{}]),
            r49_compact_transport=dict(state='ACTIVE_COMPACT_R49',schema=p.LIVE_SCHEMA,
                version=VERSION_PIN,writer_review='592/123'))).encode()
        doc=p.project_live(raw)
        if mode=='shadow':doc=p.project(raw)
        if mode=='stale':doc['full_ledger_blob']='f'*40
        body=p.canonical_live(doc)
        graph=dict(data=dict(repository=dict(full=dict(oid=g.blob(raw),byteSize=len(raw)),
            shadow=dict(oid=g.blob(body),byteSize=len(body),text=body.decode(),isTruncated=False))))
        expected={k:g.blob((root/v).read_bytes()) for k,v in g.PATHS.items()}
        def get(args,timeout):
            self.assertGreater(timeout,0);self.assertLessEqual(timeout,20)
            if args[2]=='graphql':
                self.assertIn('full='+CONTROL_PIN+':'+g.LEDGER,args)
                self.assertIn('shadow='+CONTROL_PIN+':'+p.LIVE_PATH,args)
                with lock:counts['graphql']=counts.get('graphql',0)+1
                if mode=='graph_timeout':raise subprocess.TimeoutExpired(args,timeout)
                return json.dumps(graph).encode()
            path=args[2][len(g.REPO):]
            with lock:
                counts[path]=counts.get(path,0)+1
                n=counts[path]
            if path.startswith('/git/ref/heads/'):
                obj={'sha':CONTROL_PIN if path.endswith(g.CONTROL) else ('d'*40 if mode=='drift' and n>1 else VERSION_PIN)}
                return json.dumps({'object':obj}).encode()
            if path.startswith('/issues/592/dependencies/'):return b'[{"number":591,"state":"closed"}]'
            if path.startswith('/issues/591/dependencies/'):return b'[{"number":592}]'
            if path=='/issues/592':return b'{"state":"open"}'
            for k,v in g.PATHS.items():
                if path=='/contents/pipelines/music-analysis/'+v+'?ref='+VERSION_PIN:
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
        self.assertEqual(snap['control'],CONTROL_PIN);self.assertEqual(snap['version'],VERSION_PIN);self.assertTrue(snap['native_ready'])
        self.assertEqual(counts['graphql'],1)
        self.assertEqual(counts['/git/ref/heads/'+g.CONTROL],2)
        self.assertEqual(counts['/git/ref/heads/'+g.VERSION],2)
        self.assertEqual(sum(counts.get('/contents/pipelines/music-analysis/'+v+'?ref='+VERSION_PIN,0) for v in g.PATHS.values()),len(g.PATHS))

    def test_timeout_malformed_drift_no_grants_fail_closed(self):
        for mode in ('timeout','malformed','drift','no_grants','shadow','stale','graph_timeout'):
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
