import copy,unittest
from unittest.mock import patch
from .r46_dispatch_once import start_transition,terminal_transition,_bound,sha,canon,CALLER_BLOB,VERIFIER_BLOB,REVIEW,cas,blob
from . import test_r46_current_grant as prior
from .r46_current_grant import DISPATCH_DELTA,CALLER,ROUTE,E08_INTEGRATED
class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.s=prior.fixture();self.s['graph']['534']['state']='OPEN'
        self.s['ledger']['private_derivative_policy']['dispatch_delta']=dict(state='ACCEPT_SCOPED_ACTIVE',blob=DISPATCH_DELTA,review=REVIEW)
        self.r=prior.GrantTests().recipe();self.r['runtime']={'test_fixture':True};self.pin=sha(canon(self.r));self.dest='private/MM01'
        self.code=dict(runner='a'*40,caller=CALLER_BLOB,verifier=VERIFIER_BLOB);self.run='b'*64
        common=dict(recipe_sha256=self.pin,claim='claim1',issuer_receipt='537/123',code_pins=self.code,runtime_sha256=sha(canon(self.r['runtime'])),dispatch={'state':'READY_ONCE'},version_head=E08_INTEGRATED,authorization_base_ref='pre-reservation')
        self.s['ledger']['private_experiment_grants']={'MM01':dict(common,state='RESERVED',destination=self.dest,native_dependency_receipt='native1',remaining_candidates=1,expires_unix=11,accepted_caller_head=CALLER,accepted_route_head=ROUTE)}
        self.s['ledger']['concurrency']['pending_claims']=[dict(common,task=537,state='RESERVED',source_id='MM01')]
    def start(self):return start_transition(self.s,self.r,self.pin,self.dest,now=10,code=self.code,run_id=self.run)
    def in_flight(self):self.s['ledger']=self.start()
    def test_start_once(self):
        old=copy.deepcopy(self.s);a=self.start();self.assertEqual(self.s,old)
        self.s['ledger']=a
        with self.assertRaisesRegex(ValueError,'ALREADY_DISPATCHED'):self.start()
        _bound(self.s,self.r,self.pin,self.dest,now=10,phase='PUBLISH_MARKER',code=self.code,run_id=self.run)
        with self.assertRaisesRegex(ValueError,'NOT_CURRENT_INVOCATION'):_bound(self.s,self.r,self.pin,self.dest,now=10,phase='PUBLISH_MARKER',code=self.code,run_id='c'*64)
    def test_no_issuer(self):
        self.s['ledger']['private_experiment_grants']['MM01'].pop('issuer_receipt')
        with self.assertRaisesRegex(ValueError,'INDEPENDENT_ISSUER_RECEIPT'):self.start()
    def test_wrong_review(self):
        self.s['ledger']['private_derivative_policy']['dispatch_delta']['review']='other'
        with self.assertRaisesRegex(ValueError,'DISPATCH_REVIEW'):self.start()
    def test_code_drift(self):
        self.s['ledger']['private_experiment_grants']['MM01']['code_pins']=dict(self.code,runner='c'*40)
        with self.assertRaisesRegex(ValueError,'LOADED_CODE_BINDING'):self.start()
    def test_terminal_refusal_consumes(self):
        self.in_flight()
        a=terminal_transition(self.s,self.r,self.pin,self.dest,run_id=self.run,outcome={'state':'HOLD','reason':'test-only'},now=12)
        self.assertEqual(a['private_experiment_grants']['MM01']['remaining_candidates'],0)
        self.assertEqual(a['concurrency']['pending_claims'][0]['state'],'CONSUMED')
        self.s['ledger']=a
        with self.assertRaisesRegex(ValueError,'CURRENT_EXTERNAL_GRANT'):self.start()
    def test_wrong_terminal_invocation(self):
        self.in_flight()
        with self.assertRaisesRegex(ValueError,'TERMINAL_INVOCATION'):
            terminal_transition(self.s,self.r,self.pin,self.dest,run_id='c'*64,outcome={'state':'HOLD'},now=12)
    def test_expired_phase(self):
        self.in_flight()
        with self.assertRaisesRegex(ValueError,'CURRENT_EXTERNAL_GRANT'):_bound(self.s,self.r,self.pin,self.dest,now=11,phase='BEFORE_COMMIT',code=self.code,run_id=self.run)
    def test_cas_stale(self):
        with patch('song_assets.r46_dispatch_once._api',return_value={'object':{'sha':'other'}}) as api:
            with self.assertRaisesRegex(ValueError,'CAS_STALE'):cas('expected',{},message='fixture')
            self.assertEqual(api.call_count,1)
    def test_cas_competing_write(self):
        import json
        data=json.dumps({},indent=2,ensure_ascii=True).encode()+b'\n'
        replies=[{'object':{'sha':'expected'}},{'tree':{'sha':'tree'}},{'sha':blob(data)},{'sha':'new-tree'},{'sha':'new-commit'},{'object':{'sha':'competing'}}]
        with patch('song_assets.r46_dispatch_once._api',side_effect=replies) as api:
            with self.assertRaisesRegex(ValueError,'CAS_STALE'):cas('expected',{},message='fixture')
            self.assertEqual(api.call_count,6)
            self.assertFalse(any('--method' in call.args and 'PATCH' in call.args for call in api.call_args_list))
if __name__=='__main__':unittest.main()
