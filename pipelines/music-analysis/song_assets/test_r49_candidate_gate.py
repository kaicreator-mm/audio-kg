import copy
import unittest
import numpy as np
from .r49_candidate_gate import verify,seal,validate_output,PATHS,SCOPE
from music_algorithms.r49_native_peak import pcm_pin,render_fixture,map_pin
from music_algorithms.test_r49_native_peak import fixture


def setup():
    x=fixture(44100);n=len(x);s=dict(role='G',source_sha256='a'*64,pcm_sha256=pcm_pin(x),stream='a:0',rate=44100,channels=2,frames=n);s['clock_id']=seal(s)
    pins={k:'b'*40 for k in PATHS};m=dict(source=s,provenance='ACTUAL_REVIEWED_SOURCE_BOUND',editable=[[0,n]],protected=[],unknown=[])
    r=dict(source=s,slot='G11',arm='R',route='R49_NATIVE_LINKED_PEAK',scope=SCOPE,version='v',ceiling_db=-1,max_cut_db=3,rollback='ORIGINAL_IMMUTABLE',budget=dict(candidates=1,max_seconds=120,gpu_bytes=0),code_pins=pins,map=m,map_pin=seal(m),footprint=[[0,n]],run_id='run',claim='claim',destination='/private/unique',runtime_pin='runtime')
    row=dict(slot='G11',arm='R',source=s,route=r['route'],protection_review='fixture-review',map=m,footprint=r['footprint'])
    grant=dict(slot='G11',arm='R',state='IN_FLIGHT',remaining_candidates=1,expires_unix=100,recipe_sha256=seal(r),run_id='run',claim='claim',version='v',destination=r['destination'],code_pins=pins,runtime_pin='runtime')
    t=dict(state='ACTIVE_SCOPED_R49',dispatch_enabled=True,initial_cohort=['G11','G12'],owner_scope=dict(state='OWNER_AUTHORIZED_CONDITIONAL_PRIVATE_DSP',receipt='591/7756623307',sources=[dict(slot='G11',raw=s['source_sha256'],pcm=s['pcm_sha256'])]),b01_actual_route_qualification=dict(state='ACCEPT_SCOPED_ACTUAL_ROUTE',version='v',independent_review='fixture-review',rows=[row]),source_route_grants=[grant])
    snap=dict(ledger=dict(generation=2,state='ACTIVE',r49_successor_transition=t,concurrency=dict(pending_claims=[dict(task=592,claim='claim',state='RESERVED')])),native_ready=True,task=592,version='v',code_pins=pins)
    return x,r,snap,pins


class Gate(unittest.TestCase):
    def test_valid_fixture_snapshot_no_authority(self):
        _,r,s,p=setup();q=verify(s,r,seal(r),10,p);self.assertEqual(q['state'],'PREFLIGHT_ELIGIBLE');self.assertFalse(q['execution_authority'])

    def test_currentness_and_grant(self):
        _,r,s,p=setup()
        for kind in ('native','version','expired','missing','consumed','claim','code','recipe','no_qualification'):
            z=copy.deepcopy(s);t=z['ledger']['r49_successor_transition'];g=t['source_route_grants'][0];pin=seal(r)
            if kind=='native':z['native_ready']=False
            if kind=='version':z['version']='stale'
            if kind=='expired':g['expires_unix']=10
            if kind=='missing':t['source_route_grants']=[]
            if kind=='consumed':g['state']='CONSUMED'
            if kind=='claim':z['ledger']['concurrency']['pending_claims']=[]
            if kind=='code':z['code_pins']={}
            if kind=='recipe':pin='wrong'
            if kind=='no_qualification':del t['b01_actual_route_qualification']
            self.assertEqual(verify(z,r,pin,10,p)['state'],'HOLD',kind)

    def test_protection_and_roster(self):
        _,r,s,p=setup();t=s['ledger']['r49_successor_transition'];r['map']['editable']=[];r['map']['unknown']=[[0,r['source']['frames']]];r['map_pin']=seal(r['map']);t['source_route_grants'][0]['recipe_sha256']=seal(r)
        self.assertEqual(verify(s,r,seal(r),10,p)['reason'],'PROTECTED_OR_UNKNOWN')
        t['owner_scope']['sources']=[];self.assertEqual(verify(s,r,seal(r),10,p)['reason'],'SOURCE_ROSTER')

    def test_duplicate_qualification_order_independence(self):
        for kind in ('identical','route','source','map'):
            for reverse in (False,True):
                _,r,s,p=setup();rows=s['ledger']['r49_successor_transition']['b01_actual_route_qualification']['rows'];bad=copy.deepcopy(rows[0])
                if kind=='route':bad['route']='WRONG_ROUTE'
                if kind=='source':bad['source']['source_sha256']='c'*64
                if kind=='map':bad['map']['editable']=[]
                rows.append(bad)
                if reverse:rows.reverse()
                q=verify(s,r,seal(r),10,p);self.assertEqual(q['reason'],'AMBIGUOUS_QUALIFICATION',(kind,reverse));self.assertFalse(q['execution_authority'])

    def test_duplicate_grants_order_independence(self):
        for kind in ('identical','consumed_same_run','competing_run','invalid_consumed_history','other_slot_same_run','other_claim_same_run','other_recipe_same_run'):
            for reverse in (False,True):
                _,r,s,p=setup();rows=s['ledger']['r49_successor_transition']['source_route_grants'];bad=copy.deepcopy(rows[0])
                if kind=='consumed_same_run':bad.update(state='CONSUMED',remaining_candidates=0)
                if kind=='competing_run':bad['run_id']='other'
                if kind=='invalid_consumed_history':bad.update(run_id='other',state='CONSUMED',remaining_candidates=1)
                if kind=='other_slot_same_run':bad['slot']='G12'
                if kind=='other_claim_same_run':bad['claim']='other'
                if kind=='other_recipe_same_run':bad['recipe_sha256']='other'
                rows.append(bad)
                if reverse:rows.reverse()
                q=verify(s,r,seal(r),10,p);self.assertEqual(q['state'],'HOLD',(kind,reverse,q));self.assertFalse(q['execution_authority'])

    def test_distinct_consumed_history_and_exact_identity(self):
        for reverse in (False,True):
            _,r,s,p=setup();rows=s['ledger']['r49_successor_transition']['source_route_grants'];old=copy.deepcopy(rows[0]);old.update(run_id='old-run',claim='old-claim',recipe_sha256='old-recipe',version='old-version',state='CONSUMED',remaining_candidates=0);rows.append(old)
            if reverse:rows.reverse()
            q=verify(s,r,seal(r),10,p);self.assertEqual(q['state'],'PREFLIGHT_ELIGIBLE',q);self.assertFalse(q['execution_authority'])
            for field,value in (('run_id','missing'),('claim','wrong'),('recipe_sha256','wrong'),('slot','G12')):
                z=copy.deepcopy(s);g=next(a for a in z['ledger']['r49_successor_transition']['source_route_grants'] if a['run_id']=='run');g[field]=value
                self.assertEqual(verify(z,r,seal(r),10,p)['state'],'HOLD',field)

    def test_output_dual_meter_and_rejections(self):
        x,r,_,_=setup();n=len(x);p=pcm_pin(x);y,q=render_fixture(x,44100,p,[[0,n]],map_pin(44100,n,p,[[0,n]]),synthetic_fixture=True);self.assertEqual(q['state'],'RENDERED_FIXTURE');r['footprint']=q['footprint']
        v=validate_output(x,y,44100,r);self.assertEqual(v['state'],'VALIDATED_IN_MEMORY',v);print('dual_meter',v,flush=True)
        bad=y.copy();bad[1]*=.9;self.assertEqual(validate_output(x,bad,44100,r)['state'],'HOLD')
        z=(x.astype(float)*10**(-3/20)).astype('<f4');r['footprint']=[[0,n]];self.assertEqual(validate_output(x,z,44100,r)['reason'],'SCALAR_ONLY')
        r['arm']='E';self.assertEqual(validate_output(x,z,44100,r)['state'],'VALIDATED_IN_MEMORY')
        r['arm']='R';self.assertEqual(validate_output(x,x,44100,r)['reason'],'SCALAR_ONLY')

if __name__=='__main__':unittest.main()
