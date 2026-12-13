import copy,unittest
from .r46_current_grant import native_check,verify,sha,canon,IDS,U00,CALLER,ROUTE,MANIFEST,REVIEWS,DISPATCH_DELTA

def fixture():
    g={str(n):dict(state='CLOSED',blocked_by=[],blocking=[]) for n in IDS}
    g['537']['state']='OPEN'
    for n in (525,535,534,532):
        g['537']['blocked_by'].append(n);g[str(n)]['blocking'].append(537)
    return dict(graph=g,control='live',version=U00,caller=CALLER,route=ROUTE,ledger=dict(state='ACTIVE',generation=1,private_derivative_policy=dict(manifest=dict(state='ACCEPT_SCOPED_INTEGRATED',review=REVIEWS['u00'],blob=MANIFEST),selected_route=dict(state='ACCEPT_SCOPED_CANDIDATE',review=REVIEWS['route']),selected_caller=dict(state='ACCEPT_SCOPED_ENGINEERING',review=REVIEWS['caller'],head=CALLER,source_blob='145f4958d151af6f7f03e301436e52a77fcc4b92')),concurrency=dict(pending_claims=[])))
class GrantTests(unittest.TestCase):
    def test_open_native(self):
        s=fixture();s['graph']['534']['state']='OPEN';q=native_check(s)
        self.assertEqual(q['state'],'HOLD');self.assertEqual(q['open_predecessors'],[534])
    def test_missing_route(self):
        s=fixture();s['graph']['537']['blocked_by'].remove(532);s['graph']['532']['blocking']=[]
        self.assertEqual(native_check(s)['missing_selected_edges'],[532])
    def test_reverse(self):
        s=fixture();s['graph']['532']['blocking']=[]
        self.assertEqual(native_check(s)['reason'],'GRAPH_REVERSE')
    def test_cycle(self):
        s=fixture();s['graph']['532']['blocked_by']=[537];s['graph']['537']['blocking']=[532]
        self.assertEqual(native_check(s)['reason'],'GRAPH_CYCLE')
    def test_unissued_grant(self):
        s=fixture();r=self.recipe()
        self.assertEqual(verify(s,r,sha(canon(r)),phase='BEFORE_STAGE',destination='private/MM01',now=10)['reason'],'CURRENT_EXTERNAL_GRANT')
    def recipe(self):
        return dict(scope='PRIVATE_RESEARCH_DERIVATIVE',route='E08_LINKED_UNIFORM_GAIN',source=dict(id='MM01'),budget=dict(candidates=1),authority=dict(controller_ref='pre-reservation',caller_review=REVIEWS['caller'],e08_review=REVIEWS['route'],u00_review=REVIEWS['u00'],manifest_blob=MANIFEST,current_claim='claim1',native_dependency_receipt='native1'))
    def test_scope_delta_inactive(self):
        s=fixture();s['graph']['534']['state']='OPEN';s['graph']['532']['state']='OPEN';r=self.recipe()
        self.assertEqual(verify(s,r,sha(canon(r)),phase='BEFORE_STAGE',destination='private/MM01',now=10)['reason'],'NATIVE_DEPENDENCIES')
        s['ledger']['private_derivative_policy']['dispatch_delta']=dict(state='ACCEPT_SCOPED_ACTIVE',blob=DISPATCH_DELTA,review='test-only-review')
        self.assertEqual(verify(s,r,sha(canon(r)),phase='BEFORE_STAGE',destination='private/MM01',now=10)['reason'],'CURRENT_EXTERNAL_GRANT')
        s['graph']['525']['state']='OPEN'
        self.assertEqual(verify(s,r,sha(canon(r)),phase='BEFORE_STAGE',destination='private/MM01',now=10)['reason'],'NATIVE_DEPENDENCIES')
    def test_reserved_then_revoked(self):
        s=fixture();r=self.recipe();pin=sha(canon(r))
        s['ledger']['private_experiment_grants']={'MM01':dict(state='RESERVED',recipe_sha256=pin,destination='private/MM01',claim='claim1',native_dependency_receipt='native1',remaining_candidates=1,expires_unix=11,authorization_base_ref='pre-reservation',accepted_caller_head=CALLER,accepted_route_head=ROUTE)}
        s['ledger']['concurrency']['pending_claims']=[dict(task=537,state='RESERVED',claim='claim1',recipe_sha256=pin,source_id='MM01',authorization_base_ref='pre-reservation')]
        self.assertEqual(verify(s,r,pin,phase='BEFORE_STAGE',destination='private/MM01',now=10)['state'],'GRANT_VERIFIED')
        self.assertEqual(verify(s,r,pin,phase='PUBLISH_MARKER',destination='private/MM01',now=11)['reason'],'CURRENT_EXTERNAL_GRANT')
        s['ledger']['private_experiment_grants']['MM01']['authorization_base_ref']='wrong'
        self.assertEqual(verify(s,r,pin,phase='BEFORE_STAGE',destination='private/MM01',now=10)['reason'],'CURRENT_EXTERNAL_GRANT')
        s['ledger']['private_experiment_grants']['MM01']['authorization_base_ref']='pre-reservation'
        s['ledger']['private_experiment_grants']['MM01']['remaining_candidates']=0
        self.assertEqual(verify(s,r,pin,phase='BEFORE_COMMIT',destination='private/MM01',now=10)['reason'],'CURRENT_EXTERNAL_GRANT')
if __name__=='__main__':unittest.main()
