"""Focused R3 residual regression; frozen source, no real evidence or rights."""
import copy,unittest
from unittest.mock import patch
import catalog as c
import target_contracts as tc

class R4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.d=c.build()
    def test_independent_listener_comparison(self):
        ref='K13-CL-LA08@1'
        # Source contrasts same candidate, different familiarity, 8/10 and
        # 6/10, independent audio identification vs assisted/self report.
        source=self.d['records'][ref]['statement']
        for word in ('8/10','6/10','文字辅助','UNKNOWN','独立音频'):self.assertIn(word,source)
        for name in ('listener_comparison','unassisted_recognition'):
            r=c.describe(self.d,ref,name)['selected_target'];spec=r['target_contract']
            conditions={x['kind']:x for x in r['conditions']}
            for k in ('independent_audio_identification','matched_stimuli','participant_vs_response_identity','denominator_validity','denominator_and_assistance','recognition_task_identity','genre_familiarity','listener_population'):
                self.assertEqual(conditions[k]['selected_state'],'REQUIRED_UNKNOWN')
            self.assertEqual(conditions['independent_audio_identification']['category'],'INDEPENDENT_REFERENCE')
            self.assertEqual(spec['metric_scope'],'INDEPENDENT_AUDIO_WORD_RECOGNITION_ONLY')
            self.assertEqual(spec['missing_independent_audio'],'UNKNOWN')
            self.assertEqual(set(spec['evidence_exclusions']),{'INFORMED_PERFORMER_SELF_RATING','TEXT_ASSISTED_COMPREHENSION','PREFERENCE_OR_NATURALNESS'})
            self.assertEqual(r['status'],'REVIEW_ONLY_UNVERIFIED')
            self.assertFalse(r['dispatch_authorized']);self.assertFalse(r['rights_authorized'])
        denominator=c.describe(self.d,ref,'response_denominator')['selected_target']
        self.assertEqual(next(x['selected_state'] for x in denominator['conditions'] if x['kind']=='independent_audio_identification'),'NOT_REQUIRED_FOR_SELECTED_TARGET')
        self.assertNotIn('metric_scope',denominator['target_contract'])
    def test_listener_requirement_cannot_disappear(self):
        ref='K13-CL-LA08@1';rows=tc.variant_rows()
        for variant,condition in [('listener_comparison','independent_audio_identification'),('unassisted_recognition','denominator_validity'),('listener_comparison','denominator_and_assistance')]:
            bad=copy.deepcopy(rows);bad[ref][variant][1].remove(condition)
            with patch.object(tc,'variant_rows',return_value=bad):
                with self.assertRaisesRegex(ValueError,'LA08 independent recognition obligations'):c.build()
    def test_all_eighteen_use_contracts(self):
        expected={
          ('MU05','reuse_work'):('reuse_permission',),
          ('MU12','participant_research'):('participant_consent',),
          ('MU13','participant_research'):('participant_consent',),
          ('MU15','participant_research'):('participant_consent',),
          ('MU17','participant_research'):('participant_consent',),
          ('MU25','listen'):('listening_access',),
          ('MU25','record'):('recording_consent',),
          ('MU25','reproduce'):('reproduction_permission',),
          ('MU25','train'):('training_permission',),
          ('MU26','internal_research'):('research_permission',),
          ('MU26','reuse'):('reuse_permission',),
          ('MU36','access'):('access_permission',),
          ('MU36','record'):('recording_consent',),
          ('MU38','participant_research'):('participant_consent',),
          ('MU41','publish'):('publication_permission',),
          ('MU41','new_use'):('new_use_approval',),
          ('MU42','restricted_access'):('authorized_researcher_access',),
          ('MU42','publication'):('publication_permission',),
        }
        self.assertEqual(set(tc.authority_registry()),{('K16-CL-'+r+'@1',u) for r,u in expected})
        for (ref,use),perms in expected.items():
            with self.subTest(ref=ref,use=use):
                r=c.describe(self.d,'K16-CL-'+ref+'@1',use)['selected_target']
                spec=r['target_contract']['use_contract'];shared={'refusal_respected'} if ref=='MU36' else set()
                self.assertEqual(set(spec['permissions']),set(perms));self.assertEqual(set(spec['shared_constraints']),shared)
                actual={x['kind'] for x in r['conditions'] if x['required'] and x['category']=='AUTHORITY'}
                self.assertEqual(actual,set(perms)|shared)
                self.assertEqual({x['kind'] for x in r['conditions'] if x['required'] and x['category']=='AUTHORITY_SCOPE'},set(tc.AUTH_SCOPE))
                self.assertEqual(r['requested_use'],use);self.assertFalse(r['rights_authorized'])
    def test_actual_build_wrong_permissions(self):
        rows=tc.variant_rows();ref='K16-CL-MU25@1'
        # Swapped permissions preserve full coverage and are still rejected.
        for mutations in [
            {'record':('AUTHORITY',['training_permission']),'train':('AUTHORITY',['recording_consent'])},
            {'record':('AUTHORITY',['training_permission'])},
            {'record':('AUTHORITY',['recording_consent','training_permission'])},
        ]:
            bad=copy.deepcopy(rows);bad[ref].update(mutations)
            with patch.object(tc,'variant_rows',return_value=bad):
                with self.assertRaisesRegex(ValueError,'authority use/permission mismatch'):c.build()
        bad=copy.deepcopy(rows);bad[ref]['capture']=bad[ref].pop('record')
        with patch.object(tc,'variant_rows',return_value=bad):
            with self.assertRaisesRegex(ValueError,'authority use coverage'):c.build()
        bad=copy.deepcopy(rows);bad['K16-CL-MU36@1']['record']=('AUTHORITY',['recording_consent'])
        with patch.object(tc,'variant_rows',return_value=bad):
            with self.assertRaisesRegex(ValueError,'authority use/permission mismatch'):c.build()
    def test_legitimate_multiple_permissions_and_shared_constraints(self):
        # Generic future use fixture, not a claim about actual permission.
        uses={('X','record'):{'permissions':['recording_consent','access_permission'],'shared_constraints':['refusal_respected'],'definition':'Synthetic fixture for multiple requirements.'},('X','access'):{'permissions':['access_permission'],'shared_constraints':['refusal_respected'],'definition':'Synthetic fixture for shared constraints.'}}
        conditions,specs=tc.contract('X',['language'],[],['recording_consent','access_permission','refusal_respected'],{'scope':('PREMISE',['language']),'record':('AUTHORITY',['recording_consent','access_permission','refusal_respected']),'access':('AUTHORITY',['access_permission','refusal_respected'])},uses)
        self.assertEqual(set(specs['record']['required_conditions']),set(tc.AUTH_SCOPE)|{'recording_consent','access_permission','refusal_respected'})
        self.assertNotIn('recording_consent',specs['access']['required_conditions'])
        self.assertTrue(all(x['state']=='UNKNOWN' for x in conditions))
if __name__=='__main__':unittest.main()
