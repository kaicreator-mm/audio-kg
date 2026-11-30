import unittest
from paired_contracts import *
H=lambda c:c*64
class Test(unittest.TestCase):
    def test_text_pair(self):
        u,h=H('a'),H('b');units={u:h};refs={u:{'clip_sha256':h,'state':'TEXT','text':'abc'}};pred={u:{'omni':{'clip_sha256':h,'text':'abc'},'whisper':{'clip_sha256':h,'text':'ab'}}}
        self.assertEqual(len(exact_pairs(units,refs,pred,('omni','whisper'))['pairs']),1)
        with self.assertRaises(ValueError):exact_pairs(units,refs,{},('omni','whisper'))
        pred[u]['omni']['clip_sha256']=H('c')
        with self.assertRaises(ValueError):exact_pairs(units,refs,pred,('omni','whisper'))
    def test_unannotated_excluded(self):
        u,h=H('a'),H('b');p={u:{'omni':{'clip_sha256':h,'text':'x'}}}
        r=exact_pairs({u:h},{u:{'clip_sha256':h,'state':'UNANNOTATED','text':None}},p,('omni',))
        self.assertEqual(r['pairs'],[]);self.assertEqual(r['excluded'],{'UNANNOTATED':1})
    def test_chord_duration(self):
        labels=[str(i) for i in range(24)]
        refs=[dict(start_ms=0,end_ms=400,state='TRIAD',label='0'),dict(start_ms=400,end_ms=700,state='NO_CHORD',label=None),dict(start_ms=700,end_ms=1000,state='AMBIGUOUS',label=None)]
        pred=[dict(start_ms=0,end_ms=500,label='0'),dict(start_ms=500,end_ms=1000,label=None)]
        self.assertEqual(chord_time(refs,pred,1000,labels),{'triad_correct_ms':400,'negative_false_label_ms':100,'negative_abstain_ms':200,'excluded_ambiguous_ms':300})
        with self.assertRaises(ValueError):chord_time(refs,pred[:1],1000,labels)
    def test_telemetry(self):
        a={'input_sha256':H('a'),'output_sha256':H('b'),'wall_ns':100,'phases_ns':{'load':30,'infer':60},'peak_gpu_bytes':1024}
        b=a|{'wall_ns':80,'phases_ns':{'load':10,'infer':60}}
        self.assertEqual(compare_telemetry(a,b)['wall_ratio'],1.25)
        with self.assertRaises(ValueError):compare_telemetry(a,b|{'output_sha256':H('c')})
    def test_candidate_only(self):
        x={k:H('a') for k in ('content_sha','plan','context_identity','stage_identity','payload_sha256','profile_sha256')}
        m={'acceptedClaims':0,'reference_verified':False,'execution_authorized_by_knowledge':False,'route':'RUN_BOUNDED_CANDIDATE','knowledge_basis':['K01-X@1'],'stage':'harmony_structure','reference_needed':'independent_chord'}
        self.assertIsNone(candidate_task(x,m)['proposition'])
        with self.assertRaises(ValueError):candidate_task(x,m|{'reference_verified':True})
if __name__=='__main__':unittest.main()
