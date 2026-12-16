"""Compact live transport and controller migration tests; synthetic only."""
import copy
import json
import unittest
from . import r49_authority_projection as p
from . import r49_atomic_pair_writer as w
from . import r49_candidate_gate as g
from .test_r49_atomic_pair_writer import Adapter,terminal

V='a'*40

def full():
    a=json.loads(terminal())
    a[p.LIVE_ACTIVATION]=dict(state='ACTIVE_COMPACT_R49',schema=p.LIVE_SCHEMA,
        version=V,writer_review='592/123')
    return p.canonical_live(a)

def response(raw,doc):
    b=p.canonical_live(doc)
    return dict(data=dict(repository=dict(full=dict(oid=g.blob(raw),byteSize=len(raw)),
        shadow=dict(oid=g.blob(b),byteSize=len(b),text=b.decode(),isTruncated=False))))

class CompactLive(unittest.TestCase):
    def test_transport_and_version(self):
        raw=full();doc=p.project_live(raw)
        self.assertEqual(p.decode_live(response(raw,doc),V),doc)
        for case in ('shadow','stale','version','mode','duplicate','truncated'):
            d=copy.deepcopy(doc)
            if case=='shadow':d=p.project(raw)
            if case=='stale':d['full_ledger_blob']='f'*40
            if case=='version':d['activation']['version']='b'*40
            if case=='mode':d['mode']=p.MODE
            r=response(raw,d)
            sh=r['data']['repository']['shadow']
            if case=='duplicate':
                b=sh['text'].replace('"mode":','"mode":"CONTROLLER_DERIVED","mode":',1).encode()
                sh.update(text=b.decode(),oid=g.blob(b),byteSize=len(b))
            if case=='truncated':sh['isTruncated']=True
            with self.assertRaises(ValueError,msg=case):p.decode_live(r,V)

    def test_initial_and_subsequent_writer(self):
        a=Adapter(terminal());raw=full()
        q=w.publish_live_pair(a,'1'*40,raw,'migration',initial=True)
        self.assertEqual(q['state'],'LIVE_PAIR_PUBLISHED');self.assertFalse(q['execution_authority'])
        self.assertEqual(a.calls,['tree','commit','cas'])
        self.assertEqual(w.verify_live_readback(a.blobs[a.head][w.LEDGER],
            a.blobs[a.head][p.LIVE_PATH],w.prepare_live_pair(raw))['state'],'LIVE_PAIR_VERIFIED')
        new=json.loads(raw);new['concurrency']['pending_claims']=[dict(task=592,claim='synthetic',state='RESERVED')]
        q=w.publish_live_pair(a,a.head,p.canonical_live(new),'synthetic state')
        self.assertFalse(q['execution_authority'])

    def test_migration_and_legacy_refusal(self):
        a=Adapter(terminal());bad=json.loads(full());bad['state']='CHANGED'
        with self.assertRaisesRegex(ValueError,'MIGRATION_MUTATION'):
            w.publish_live_pair(a,a.head,p.canonical_live(bad),'bad',initial=True)
        self.assertEqual(a.calls,[])
        a=Adapter(terminal());a.conflict=True
        with self.assertRaisesRegex(ValueError,'CAS_REJECTED'):
            w.publish_live_pair(a,a.head,full(),'conflict',initial=True)
        self.assertEqual(a.head,'1'*40)
        a=Adapter(terminal());w.publish_live_pair(a,a.head,full(),'migration',initial=True)
        a.blobs[a.head][w.LEDGER]+=b'\n'
        with self.assertRaisesRegex(ValueError,'PAIR_READBACK_BLOB'):
            w.publish_live_pair(a,a.head,full(),'legacy')
        self.assertEqual(a.calls,['tree','commit','cas'])

if __name__=='__main__':unittest.main()
