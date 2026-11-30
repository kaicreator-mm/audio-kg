import copy,unittest
import unified as u
from knowledge_consumption import observation as ob
def segment(start,end,text='synthetic'):
    return {'start':start,'end':end,'text':text,'avg_logprob':-.3,'no_speech_prob':.1,'compression_ratio':1.2}
def raw(*segments):
    return {'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','model':'whisper-large-v3','language':'my','time_kind':'decoder_segment_candidate','segments':list(segments)}
class Test(unittest.TestCase):
    def test_observed_boundary(self):
        x=raw(segment(0,1),segment(241.92,271.9,'synthetic out-of-range text'))
        before=copy.deepcopy(x)
        with self.assertRaisesRegex(ValueError,'observation segment'):u.transcript(x,242.928005,'whisper-large-v3')
        p=u.whisper_candidate(x,242.928005)
        self.assertEqual(x,before);self.assertEqual(p['segments'],x['segments'][:1])
        r=p['decoder_abstention']['rejected_segments'][0]
        self.assertEqual((r['index'],r['start'],r['end'],r['raw_segment_sha256']),(1,241.92,271.9,u.hash_json(x['segments'][1])))
        self.assertNotIn('text',r);self.assertEqual(u.transcript(p,242.928005,'whisper-large-v3'),p)
    def test_valid_unchanged_and_tolerance(self):
        x=raw(segment(0,2),segment(2,3.0))
        self.assertEqual(u.whisper_candidate(x,2),x)
    def test_all_rejected(self):
        p=u.whisper_candidate(raw(segment(2.5,5)),2)
        self.assertEqual(p['segments'],[]);self.assertEqual(p['decoder_abstention']['raw_segment_count'],1)
    def test_mixed_order(self):
        p=u.whisper_candidate(raw(segment(0,5),segment(1,2)),2)
        self.assertEqual(p['segments'],[segment(1,2)])
        self.assertEqual(p['decoder_abstention']['rejected_segments'][0]['index'],0)
    def test_other_malformed_failures_not_hidden(self):
        for s in (segment(-1,10),segment(5,4),segment(1,float('inf')),segment(1,9)|{'avg_logprob':float('nan')},segment(1,9)|{'text':12},segment(1,9)|{'no_speech_prob':2}):
            with self.subTest(s=s),self.assertRaises(ValueError):u.whisper_candidate(raw(s),2)
        with self.assertRaises(ValueError):u.whisper_candidate(raw(segment(1,9),segment(0,2)),2)
    def test_tamper_replay(self):
        p=u.whisper_candidate(raw(segment(0,1),segment(1,9)),2)
        for field,value in [('raw_segment_count',4),('source_duration_s',2.5),('policy','other')]:
            q=copy.deepcopy(p);q['decoder_abstention'][field]=value
            with self.assertRaises(ValueError):u.transcript(q,2,'whisper-large-v3')
        for field,value in [('end',2),('index',2),('reason','other'),('raw_segment_sha256','bad'),('text_codepoint_count',-1)]:
            q=copy.deepcopy(p);q['decoder_abstention']['rejected_segments'][0][field]=value
            with self.assertRaises(ValueError):u.transcript(q,2,'whisper-large-v3')
    def test_omni_unchanged(self):
        p={'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','model':'omniASR_CTC_1B_v2','language':'UNCONDITIONED','target_language':'mya_Mymr','time_kind':'input_chunk_only','segments':[{'start':0,'end':1,'text':'synthetic'}]}
        self.assertEqual(u.transcript(p,2,p['model']),p)
        p['decoder_abstention']={}
        with self.assertRaises(ValueError):u.transcript(p,2,p['model'])
if __name__=='__main__':unittest.main()
