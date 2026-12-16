"""No live authority: projection equivalence and transport rejection tests."""
import copy
import json
import unittest
from . import r49_authority_projection as p
from . import r49_candidate_gate as g
from .test_r49_candidate_gate import setup


def raw(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()


def response(full,doc):
    body=raw(doc)
    return dict(data=dict(repository=dict(full=dict(oid=g.blob(full),byteSize=len(full)),
        shadow=dict(oid=g.blob(body),byteSize=len(body),text=body.decode(),isTruncated=False))))


class AuthorityProjection(unittest.TestCase):
    def test_equivalence_and_complete_history(self):
        for case in ('valid','duplicate_grant','duplicate_qualification','consumed','competing','claim_missing'):
            _,r,s,pins=setup()
            a=s['ledger'];t=a['r49_successor_transition']
            a['concurrency']['completed_claims']=[dict(irrelevant='large history')]
            t['unrelated_history']=['not live input']
            if case=='duplicate_grant':t['source_route_grants'].append(copy.deepcopy(t['source_route_grants'][0]))
            if case=='duplicate_qualification':t['b01_actual_route_qualification']['rows'].append(copy.deepcopy(t['b01_actual_route_qualification']['rows'][0]))
            if case=='consumed':t['source_route_grants'][0]['state']='CONSUMED'
            if case=='competing':
                old=copy.deepcopy(t['source_route_grants'][0]);old['run_id']='other';t['source_route_grants'].append(old)
            if case=='claim_missing':a['concurrency']['pending_claims']=[]
            data=raw(a);doc=p.project(data);small=doc['ledger']
            self.assertEqual(small['r49_successor_transition']['source_route_grants'],t['source_route_grants'])
            self.assertEqual(small['concurrency']['pending_claims'],a['concurrency']['pending_claims'])
            self.assertNotIn('completed_claims',small['concurrency'])
            self.assertEqual(p.decode_shadow(response(data,doc)),doc)
            self.assertEqual(p.validate_derivation(data,doc)['execution_authority'],False)
            original=g.verify(s,r,g.seal(r),10,pins)
            reduced=g.verify(dict(s,ledger=small),r,g.seal(r),10,pins)
            self.assertEqual(original,reduced,case)
            self.assertFalse(reduced['execution_authority'])
            self.assertEqual(reduced['state'],'PREFLIGHT_ELIGIBLE' if case=='valid' else 'HOLD',case)

    def test_transport_fail_closed(self):
        _,_,s,_=setup();data=raw(s['ledger']);doc=p.project(data)
        for case in ('stale','truncated','size','blob','schema','live_mode','graphql_error'):
            z=response(data,doc);root=z['data']['repository'];sh=root['shadow']
            if case=='stale':root['full']['oid']='f'*40
            if case=='truncated':sh['isTruncated']=True
            if case=='size':sh['byteSize']+=1
            if case=='blob':sh['oid']='f'*40
            if case in ('schema','live_mode'):
                d=copy.deepcopy(doc);d['schema' if case=='schema' else 'mode']='wrong';z=response(data,d)
            if case=='graphql_error':z['errors']=[{'message':'ref unavailable'}]
            with self.assertRaises(ValueError,msg=case):p.decode_shadow(z)

    def test_writer_derivation_not_just_blob_binding(self):
        _,_,s,_=setup();data=raw(s['ledger']);doc=p.project(data)
        bad=copy.deepcopy(doc);bad['ledger']['r49_successor_transition']['source_route_grants']=[]
        self.assertEqual(p.decode_shadow(response(data,bad)),bad)
        with self.assertRaisesRegex(ValueError,'PROJECTION_DERIVATION'):p.validate_derivation(data,bad)


if __name__=='__main__':unittest.main()
