"""Real synthetic CPU audio + frozen KG, no corpus or GPU."""
import json,pathlib,tempfile,types,unittest,contextlib
from unittest.mock import patch
import numpy as np
import soundfile as sf
import features,unified,language_profile as lp
from knowledge_consumption import runtime as kr,replay
from knowledge_consumption.compile_overlay import MY
P=pathlib.Path;HERE=P(__file__).resolve().parent
class KnowledgeAudio(unittest.TestCase):
    def test_real_synthetic_audio_four_profiles(self):
        k=kr.load()
        t=np.arange(22050*3)/22050
        signal=.12*np.sin(2*np.pi*261.626*t)+.12*np.sin(2*np.pi*329.628*t)+.12*np.sin(2*np.pi*391.995*t)
        with tempfile.TemporaryDirectory() as td:
            root=P(td);src=root/'synthetic.wav';sf.write(src,signal,22050)
            for l in ('my','zh','en','ja'):
                with self.subTest(language=l):
                    d=root/l;d.mkdir();profile=lp.load(HERE/'profiles'/f'{l}.json')
                    x=types.SimpleNamespace(mode='cpu',root=d,date=None,profile=profile,knowledge=k,asr=[])
                    with contextlib.closing(unified.open_db(d/'db.sqlite')) as db,patch('unified.guard'):
                        h=unified.track(db,'synthetic',src,d,x,{'cpu_packages':{'test':'synthetic'},'ffmpeg':'actual'})
                        rows={n:json.loads(p) for n,p in db.execute('SELECT name,payload FROM stage WHERE content_sha=?',(h,))}
                        self.assertEqual(rows['harmony_structure']['chord_windows'][0]['label'],'C:maj')
                        r=rows['knowledge_context'];self.assertEqual(r['language'],l)
                        self.assertEqual(r['acceptedClaims'],0)
                        self.assertEqual(r['method_plans']['harmony_structure']['route'],'RUN_BOUNDED_CANDIDATE')
                        self.assertIn('K10-CL-EV07@1',r['method_plans']['harmony_structure']['knowledge_basis'])
                        self.assertTrue(all(not q['reference_verified'] for q in r['review_rules']))
                        b,_,_=replay.snapshot(db,k,profile,h,x.last_context_identity)
                        self.assertEqual(replay.assess(db,k,profile,h,x.last_context_identity,replay.digest(b))['acceptedClaims'],0)
                        if l!='my':
                            self.assertTrue(all(not MY&set(q['review_refs']) for q in r['review_rules']))
    def test_real_silence_remains_missing(self):
        k=kr.load()
        with tempfile.TemporaryDirectory() as td:
            root=P(td);src=root/'silence.wav';sf.write(src,np.zeros(22050*2),22050)
            profile=lp.load(HERE/'profiles/en.json')
            x=types.SimpleNamespace(mode='cpu',root=root,date=None,profile=profile,knowledge=k,asr=[])
            with contextlib.closing(unified.open_db(root/'db.sqlite')) as db,patch('unified.guard'):
                h=unified.track(db,'silence',src,root,x,{'cpu_packages':{'test':'synthetic'},'ffmpeg':'actual'})
                b,old,_=replay.snapshot(db,k,profile,h,x.last_context_identity)
                r=replay.assess(db,k,profile,h,x.last_context_identity,replay.digest(b))
                self.assertNotIn('chord_candidates',r['candidate_inputs_available'])
                self.assertNotIn('level_proxies',r['candidate_inputs_available'])
                self.assertEqual(r['acceptedClaims'],0)
    def test_language_neutral_text_pitch(self):
        pitch={'frames':[[.5,440.,.1]]}
        for l,text in [('my','မြန်မာ'),('zh','中文'),('en','hello'),('ja','日本語')]:
            r=features.link_text_pitch({'segments':[{'start':0.,'end':1.,'text':text}]},pitch,language=l)
            s=r['segments'][0];self.assertEqual(s['language_declared'],l)
            self.assertEqual(s['text_codepoint_count'],len(text))
            self.assertNotIn('myanmar_codepoint_count',s)
            self.assertEqual(s['pitch_samples'],1);self.assertIsNone(r['syllable_alignment'])
if __name__=='__main__':unittest.main()
