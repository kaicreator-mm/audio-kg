"""Atomic shadow writer contract tests; no live authority."""
import json
import unittest
from . import r49_atomic_pair_writer as w
from . import r49_candidate_gate as g


def terminal():
    # Pure controller fixture; no DSP dependencies.
    a=dict(generation=2,state='ACTIVE',concurrency=dict(pending_claims=[]),
        r49_successor_transition=dict(state='ACTIVE_SCOPED_R49',
            dispatch_enabled=True,initial_cohort=['G12'],
            source_route_grants=[dict(run_id='historic',state='CONSUMED',
                remaining_candidates=0)]))
    return json.dumps(a,sort_keys=True,allow_nan=False).encode()


class Adapter:
    def __init__(self,raw):
        self.head='1'*40;self.blobs={self.head:{w.LEDGER:raw}}
        self.calls=[];self.conflict=False;self.corrupt=False
    def ref(self,branch):return self.head
    def tree(self,commit):return '2'*40
    def create_tree(self,base,entries):
        self.calls.append('tree')
        self.files={z['path']:z['content'].encode() for z in entries}
        return '3'*40
    def create_commit(self,parent,tree,message):
        self.calls.append('commit')
        self.blobs['4'*40]=self.files
        if self.corrupt:self.files[w.SHADOW]+=b' '
        return '4'*40
    def read_blob(self,commit,path):return self.blobs[commit][path]
    def cas(self,branch,expected,new,force=False):
        self.calls.append('cas')
        if self.conflict or force or self.head!=expected:return False
        self.head=new;return True


class AtomicPairWriter(unittest.TestCase):
    def test_exact_pair_and_cas(self):
        raw=terminal();a=Adapter(raw)
        q=w.publish_shadow_pair(a,'experiment/test','1'*40,raw+b'\n','shadow')
        self.assertEqual(a.calls,['tree','commit','cas'])
        self.assertEqual(q['state'],'SHADOW_PAIR_PUBLISHED')
        self.assertFalse(q['execution_authority'])
        self.assertEqual(q['full_blob'],g.blob(raw+b'\n'))
        self.assertEqual(a.blobs[a.head][w.LEDGER],raw+b'\n')

    def test_conflict_and_readback_before_cas(self):
        for case in ('conflict','corrupt','drift','branch','mutation'):
            raw=terminal();a=Adapter(raw);branch='experiment/test';expected='1'*40;new=raw
            if case=='conflict':a.conflict=True
            if case=='corrupt':a.corrupt=True
            if case=='drift':expected='9'*40
            if case=='branch':branch='control/audio-kg-admission'
            if case=='mutation':
                obj=json.loads(raw);obj['state']='CHANGED';new=json.dumps(obj).encode()
            with self.assertRaises(ValueError,msg=case):
                w.publish_shadow_pair(a,branch,expected,new,'shadow')
            self.assertEqual(a.head,'1'*40)
            if case!='conflict':self.assertNotIn('cas',a.calls)

    def test_strict_input_and_terminal_only(self):
        raw=terminal();a=json.loads(raw)
        for bad in (b'{"a":1,"a":2}',b'{"a":NaN}',b'{"a":1e999}',b'{"a":Infinity}'):
            with self.assertRaises(ValueError):w.prepare_pair(bad)
        a['concurrency']['pending_claims']=[{}]
        with self.assertRaisesRegex(ValueError,'PENDING_CLAIMS'):w.prepare_pair(json.dumps(a).encode())
        a=json.loads(raw);a['r49_successor_transition']['source_route_grants'][0]['state']='IN_FLIGHT'
        with self.assertRaisesRegex(ValueError,'ACTIVE_GRANTS'):w.prepare_pair(json.dumps(a).encode())
        a=json.loads(raw);a['r49_successor_transition']['source_route_grants'][0]['remaining_candidates']=False
        with self.assertRaisesRegex(ValueError,'ACTIVE_GRANTS'):w.prepare_pair(json.dumps(a).encode())


if __name__=='__main__':unittest.main()
