"""Scoped scalar-residual synthetic engineering tests, never real G execution."""
import copy
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from scipy.io import wavfile
from music_algorithms.r49_native_peak import _envelope,_regions,_merge,HALO,pcm_pin
from .test_r49_candidate_gate import setup
from . import r49_candidate_gate as g
from . import r49_staged_candidate as c


def bind(r,s):
    t=s['ledger']['r49_successor_transition'];row=t['b01_actual_route_qualification']['rows'][0]
    row.update({k:copy.deepcopy(r[k]) for k in ('slot','source','route','map','footprint','base_db','baseline_arithmetic','operation_span','scalar_exception','protection_review')})
    t['source_route_grants'][0].update(slot=r['slot'],recipe_sha256=g.seal(r),qualification_sha256=g.seal(row))
    t['owner_scope']['sources']=[dict(slot=r['slot'],raw=r['source']['source_sha256'],pcm=r['source']['pcm_sha256'])]


def fixture_case(slot):
    x,r,s,p=setup();x[0]=[-0.,0.];src=r['source'];src['pcm_sha256']=pcm_pin(x);src['clock_id']=g.seal({k:v for k,v in src.items() if k!='clock_id'})
    n=len(x);base=g.RESIDUAL_BASES[slot];res=_envelope(x,44100,10**((-1-base)/20));fp=_merge([[max(0,a-HALO),min(n,b+HALO)] for a,b in _regions(res<1)])
    unknown=[];cursor=0
    for a,b in fp:
        if cursor<a:unknown.append([cursor,a])
        cursor=b
    if cursor<n:unknown.append([cursor,n])
    m=dict(source=src,provenance='ACTUAL_REVIEWED_SOURCE_BOUND',editable=fp,protected=[],unknown=unknown)
    e=dict(source=src,arm='R',route=g.RESIDUAL_ROUTE,base_db=base,operation_span=[[0,n]],baseline_arithmetic=g.SCALAR_ARITHMETIC,review='synthetic-scalar-review',version='v')
    r.update(slot=slot,route=g.RESIDUAL_ROUTE,base_db=base,operation_span=[[0,n]],baseline_arithmetic=g.SCALAR_ARITHMETIC,scalar_exception=e,protection_review='synthetic-residual-review',map=m,map_pin=g.seal(m),footprint=fp)
    t=s['ledger']['r49_successor_transition'];t['scalar_residual_route_activation']=dict(state='ACTIVE_SCOPED_ACTUAL_QUALIFICATION',version='v',design_review='591/7762087543',implementation_review='synthetic-only')
    bind(r,s);return x,r,s,p


class ScalarResidual(unittest.TestCase):
    def test_both_fixed_bases_and_exact_pcm(self):
        for slot in ('G11','G12'):
            x,r,s,p=fixture_case(slot);self.assertEqual(g.verify(s,r,g.seal(r),10,p)['state'],'PREFLIGHT_ELIGIBLE')
            self.assertFalse(g.verify(s,r,g.seal(r),10,p)['execution_authority'])
            baseline,expected=g.residual_expected(x,r);y=c.render_pcm(x,r)
            self.assertEqual(expected.tobytes(),y.tobytes());self.assertTrue(np.signbit(y[0,0]))
            self.assertGreater(np.max(np.abs(y-baseline)),1e-5)
            for a,b in r['map']['unknown']:self.assertEqual(y[a:b].tobytes(),baseline[a:b].tobytes())
            q=g.validate_output(x,y,44100,r);self.assertEqual(q['state'],'VALIDATED_IN_MEMORY',q);print('RESIDUAL_FIXTURE',slot,q,flush=True)

    def test_activation_and_identity(self):
        for kind in ('inactive','stale','missing_review','wrong_grant','duplicate','wrong_row_review'):
            x,r,s,p=fixture_case('G12');t=s['ledger']['r49_successor_transition'];q=t['b01_actual_route_qualification']
            if kind=='inactive':t['scalar_residual_route_activation']['state']='ENGINEERING_ONLY'
            if kind=='stale':t['scalar_residual_route_activation']['version']='old'
            if kind=='missing_review':t['scalar_residual_route_activation']['implementation_review']=''
            if kind=='wrong_grant':t['source_route_grants'][0]['qualification_sha256']='wrong'
            if kind=='duplicate':q['rows'].append(copy.deepcopy(q['rows'][0]))
            if kind=='wrong_row_review':q['rows'][0]['protection_review']='wrong'
            self.assertEqual(g.verify(s,r,g.seal(r),10,p)['state'],'HOLD',kind)

    def test_scalar_exception_and_policy(self):
        for kind in ('missing','wrong_base','wrong_arm','stale','wrong_source','wrong_span','wrong_arithmetic','missing_review'):
            x,r,s,p=fixture_case('G12');e=r['scalar_exception']
            if kind=='missing':e.clear()
            if kind=='wrong_base':e['base_db']=-1.5
            if kind=='wrong_arm':e['arm']='E'
            if kind=='stale':e['version']='old'
            if kind=='wrong_source':e['source']=dict(e['source'],pcm_sha256='bad')
            if kind=='wrong_span':e['operation_span']=[[0,1]]
            if kind=='wrong_arithmetic':e['baseline_arithmetic']='DOUBLE_ROUND'
            if kind=='missing_review':e['review']=''
            bind(r,s);self.assertEqual(g.verify(s,r,g.seal(r),10,p)['state'],'HOLD',kind)

    def test_partition_halo_and_unknown(self):
        for kind in ('hole','overlap','unknown','protected','halo'):
            x,r,s,p=fixture_case('G12');m=r['map'];a,b=r['footprint'][0]
            if kind=='hole':m['unknown']=m['unknown'][1:]
            if kind=='overlap':m['protected']=[[a,b]]
            if kind=='unknown':m['unknown']=[[0,len(x)]];m['editable']=[]
            if kind=='protected':m['protected']=m['editable'];m['editable']=[]
            if kind=='halo':m['editable']=[[a+1,b]];m['unknown'][0][1]=a+1
            r['map_pin']=g.seal(m);bind(r,s);self.assertEqual(g.verify(s,r,g.seal(r),10,p)['state'],'HOLD',kind)

    def test_output_tamper_scalar_and_budget(self):
        x,r,s,p=fixture_case('G12');baseline,y=g.residual_expected(x,r)
        for name,z in [('scalar',baseline.copy()),('outside',y.copy()),('inside',y.copy()),('zero',y.copy())]:
            if name=='outside':z[5]*=.99
            if name=='inside':z[r['footprint'][0][0]+HALO,0]*=.99
            if name=='zero':z[0,1]=1e-9
            self.assertEqual(g.validate_output(x,z,44100,r)['state'],'HOLD',name)
        r['max_cut_db']=2
        with self.assertRaises(ValueError):c.render_pcm(x,r)

    def test_staged_roundtrip(self):
        x,r,s,p=fixture_case('G12')
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);stage=root/'.r49-stage-fixture';stage.mkdir(mode=0o700)
            src=stage/'source.audio';wavfile.write(src,44100,x)
            r['source']['source_sha256']=c.sha(src.read_bytes());r['source']['clock_id']=g.seal({k:v for k,v in r['source'].items() if k!='clock_id'})
            r['map_pin']=g.seal(r['map']);r.update(destination=str(root/'out'),run_id='c'*64)
            c.write_exclusive(stage/'recipe.json',c.canonical(r));c.write_exclusive(root/('.r49-attempt-'+r['run_id']),c.run_record(stage,r))
            with patch.object(c,'live'),patch.object(c,'require_runtime',return_value=c.runtime_descriptor()):q=c.stage_worker(stage)
            self.assertEqual(q['state'],'STAGED');dest=pathlib.Path(r['destination'])
            c.publish(stage,dest,r,q,lambda:None);self.assertTrue((dest/'COMMITTED.json').is_file())
            c.readback(dest/'candidate.wav',q,r)
            self.assertEqual(c.sha(src.read_bytes()),r['source']['source_sha256'])
