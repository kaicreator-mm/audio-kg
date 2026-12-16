"""Synthetic engineering only; fixed actual identity pins patched for fixture arithmetic."""
import copy
import unittest
from unittest.mock import patch
import numpy as np
from music_algorithms.r49_native_peak import _envelope,_regions,_merge,HALO,pcm_pin
from .test_r49_scalar_residual import fixture_case,bind
from . import r49_candidate_gate as g
from . import r49_staged_candidate as c


def case(extra_db=0):
    x,r,s,p=fixture_case('G12')
    # Choose a nonzero residual of 0.40dB (or 0.80dB for actual cap negative).
    x=(x.astype(float)*10**((.40+extra_db+20*np.log10(_envelope(x,44100,10**(.05)).min()))/20)).astype('<f4')
    src=r['source'];src['pcm_sha256']=pcm_pin(x);src['clock_id']=g.seal({k:v for k,v in src.items() if k!='clock_id'})
    n=len(x);env=_envelope(x,44100,10**(.05))
    fp=_merge([[max(0,a-HALO),min(n,b+HALO)] for a,b in _regions(env<1)])
    unknown=[];cursor=0
    for a,b in fp:
        if a>cursor:unknown.append([cursor,a])
        cursor=b
    if cursor<n:unknown.append([cursor,n])
    r.update(route=g.TREATMENT_ROUTE,footprint=fp,map=dict(source=src,provenance='ACTUAL_REVIEWED_SOURCE_BOUND',editable=[],protected=fp,unknown=unknown))
    r['map_pin']=g.seal(r['map']);r['scalar_exception'].update(source=src,route=g.TREATMENT_ROUTE)
    r['treatment']=dict(source=src,slot='G12',arm='R',route=g.TREATMENT_ROUTE,footprint=fp,base_db=-2,local_cap_db=.57,total_cap_db=2.57,kernel_pin=p['peak'],map_pin=r['map_pin'],evidence_sha256=g.TREATMENT_EVIDENCE,risk_disposition='REVIEWED_TOLERABLE_BOUNDED_EXPERIMENT',component_attribution='UNKNOWN_MIXED_PROTECTED',boundary_disposition='FULL_FOOTPRINT_AND_UNCERTAINTY_REVIEWED',purpose='PRIVATE_DEV_ONLY',review=r['protection_review'],version='v')
    t=s['ledger']['r49_successor_transition']
    t['bounded_transient_treatment']=dict(state='ACTIVE_SCOPED_ACTUAL_QUALIFICATION',version='v',design_review='591/7764914675',implementation_review='synthetic-only',slot='G12')
    rebind(r,s)
    return x,r,s,p


def rebind(r,s):
    bind(r,s);t=s['ledger']['r49_successor_transition'];row=t['b01_actual_route_qualification']['rows'][0]
    if 'treatment' in r:row['treatment']=copy.deepcopy(r['treatment'])
    t['source_route_grants'][0]['qualification_sha256']=g.seal(row)


def fixture_pins(r):
    return patch.multiple(g,TREATMENT_SOURCE={k:r['source'][k] for k in g.TREATMENT_SOURCE},TREATMENT_FOOTPRINT=copy.deepcopy(r['footprint']))


class ReviewedTransient(unittest.TestCase):
    def test_fixed_identity_rejects_synthetic(self):
        x,r,s,p=case()
        self.assertEqual(g.verify(s,r,g.seal(r),10,p)['reason'],'TREATMENT_SOURCE')
        with self.assertRaisesRegex(ValueError,'TREATMENT_SOURCE'):c.render_pcm(x,r)

    def test_exact_arithmetic_and_dual_meter(self):
        x,r,s,p=case()
        with fixture_pins(r):
            q=g.verify(s,r,g.seal(r),10,p);self.assertEqual(q['state'],'PREFLIGHT_ELIGIBLE',q);self.assertFalse(q['execution_authority'])
            y=c.render_pcm(x,r);env=_envelope(x,44100,10**(.05));b=x.astype(float)*10**(-.1)
            self.assertEqual(y.tobytes(),(b*env[:,None]).astype('<f4').tobytes())
            for a,z in r['map']['unknown']:self.assertEqual(y[a:z].tobytes(),b[a:z].astype('<f4').tobytes())
            q=g.validate_output(x,y,44100,r);self.assertEqual(q['state'],'VALIDATED_IN_MEMORY',q);print('TREATMENT_FIXTURE',q,flush=True)
            z=y.copy();z[5]*=.99;self.assertEqual(g.validate_output(x,z,44100,r)['state'],'HOLD')

    def test_actual_gain_cap(self):
        x,r,s,p=case(.4)
        env=_envelope(x,44100,10**(.05))
        cut=-20*np.log10(env.min())
        self.assertGreater(cut,.57);self.assertLess(cut,1)
        with fixture_pins(r),self.assertRaisesRegex(ValueError,'TREATMENT_GAIN_BUDGET'):c.render_pcm(x,r)

    def test_bound_record_and_current_authority(self):
        for kind in ('missing','stale','evidence','kernel','source','span','arm','route','risk','boundary','qualification','grant','consumed','inactive','duplicate','slot','clock'):
            x,r,s,p=case();t=s['ledger']['r49_successor_transition'];record=r['treatment']
            with fixture_pins(r):
                if kind=='missing':del r['treatment']
                if kind=='stale':record['version']='old'
                if kind=='evidence':record['evidence_sha256']='wrong'
                if kind=='kernel':record['kernel_pin']='wrong'
                if kind=='source':record['source']=dict(record['source'],source_sha256='wrong')
                if kind=='span':record['footprint']=[[0,1]]
                if kind=='arm':record['arm']='E'
                if kind=='route':record['route']=g.RESIDUAL_ROUTE
                if kind=='risk':record['risk_disposition']='UNKNOWN'
                if kind=='boundary':record['boundary_disposition']='UNKNOWN'
                if kind=='slot':record['slot']='G11'
                if kind=='clock':record['source']=dict(record['source'],clock_id='wrong')
                rebind(r,s);row=t['b01_actual_route_qualification']['rows'][0];grant=t['source_route_grants'][0]
                if kind=='qualification':row['treatment']['review']='other';grant['qualification_sha256']=g.seal(row)
                if kind=='grant':grant['qualification_sha256']='old'
                if kind=='consumed':grant['state']='CONSUMED'
                if kind=='inactive':t['bounded_transient_treatment']['state']='ENGINEERING_ONLY'
                if kind=='duplicate':t['b01_actual_route_qualification']['rows'].append(copy.deepcopy(row))
                self.assertEqual(g.verify(s,r,g.seal(r),10,p)['state'],'HOLD',kind)

    def test_footprint_drift_and_old_route_refusal(self):
        x,r,s,p=case()
        with fixture_pins(r):
            a,b=r['footprint'][0];fp=[[a,b-1]]
            r['footprint']=fp;r['treatment']['footprint']=fp
            with self.assertRaisesRegex(ValueError,'TREATMENT_FOOTPRINT'):c.render_pcm(x,r)
        x,r,s,p=case();r['route']=g.RESIDUAL_ROUTE;r['scalar_exception']['route']=g.RESIDUAL_ROUTE;rebind(r,s)
        self.assertEqual(g.verify(s,r,g.seal(r),10,p)['reason'],'PROTECTED_OR_UNKNOWN')


if __name__=='__main__':unittest.main()
