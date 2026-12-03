"""Synthetic-only validator compatibility differential, no historical replay."""
import copy,unittest
from knowledge_consumption import observation as ob
def base():
    return dict(status='UNVERIFIED_SINGING_ASR_CANDIDATE',model='whisper-large-v3',language='my',time_kind='decoder_segment_candidate',segments=[dict(start=0,end=1,text='synthetic',avg_logprob=-.3,no_speech_prob=.1,compression_ratio=1.2)])
def candidate():
    p=base();p['decoder_abstention']=dict(policy='whisper-duration-abstention/1',source_duration_s=2,raw_segment_count=2,rejected_segments=[dict(index=1,start=1,end=9,reason='DECODER_TIME_OUTSIDE_SOURCE_BOUND',text_codepoint_count=4,raw_segment_sha256='a'*64)])
    return p
class T(unittest.TestCase):
    def test_legacy(self):self.assertEqual(ob.validate('asr_whisper',base(),duration=2),base())
    def test_accepted_a_extension(self):self.assertEqual(ob.validate('asr_whisper',candidate(),duration=2),candidate())
    def test_invalid_receipts(self):
        for key,val in [('raw_segment_count',3),('source_duration_s',3),('policy','other')]:
            p=candidate();p['decoder_abstention'][key]=val
            with self.assertRaises(ValueError):ob.validate('asr_whisper',p,duration=2)
        for key,val in [('end',2),('index',2),('reason','other'),('raw_segment_sha256','bad'),('text_codepoint_count',-1)]:
            p=candidate();p['decoder_abstention']['rejected_segments'][0][key]=val
            with self.assertRaises(ValueError):ob.validate('asr_whisper',p,duration=2)
    def test_no_retained_outside_bound(self):
        p=candidate();p['segments'][0]['end']=5
        with self.assertRaises(ValueError):ob.validate('asr_whisper',p,duration=2)
    def test_omni_no_extension(self):
        p=dict(status='UNVERIFIED_SINGING_ASR_CANDIDATE',model='omniASR_CTC_1B_v2',language='UNCONDITIONED',target_language='mya_Mymr',time_kind='input_chunk_only',segments=[])
        ob.validate('asr_omni',p,duration=2)
        p['decoder_abstention']=candidate()['decoder_abstention']
        with self.assertRaises(ValueError):ob.validate('asr_omni',p,duration=2)
if __name__=='__main__':unittest.main()
