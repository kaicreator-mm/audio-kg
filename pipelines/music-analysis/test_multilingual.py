import json,unittest,tempfile,pathlib,types,copy
from datetime import datetime,timezone
from unittest.mock import patch
import language_profile as lp,unified,knowledge_bridge as kb,evaluate
P=pathlib.Path
class Multilingual(unittest.TestCase):
    def setUp(self):self.root=pathlib.Path(__file__).resolve().parent
    def profile(self,code):return lp.load(self.root/'profiles'/f'{code}.json')
    def test_language_map(self):
        for c,w,o in [('my','my','mya_Mymr'),('zh','zh','cmn_Hans'),('en','en','eng_Latn'),('ja','ja','jpn_Jpan')]:
            with self.subTest(c=c):
                p=self.profile(c);self.assertEqual(lp.language(p)['whisper'],w);self.assertEqual(lp.language(p)['omni'],o)
    def test_invalid_profile(self):
        for patch_ in ({'language':'xx'},{'remote':'-bad:/foo'},{'remote':'drive:../bad'},{'start_hour':7},{'knowledge':'yes'}):
            with self.subTest(patch=patch_):
                with self.assertRaises(ValueError):lp.validate(self.profile('en')|patch_)
    def test_window(self):
        now=datetime(2026,11,29,18,0,tzinfo=timezone.utc)
        self.assertTrue(lp.open_window(self.profile('my'),'2026-11-30',now));self.assertFalse(lp.open_window(self.profile('en'),'2026-11-30',now))
    def test_manifest_cross_profile(self):
        p=self.profile('en');q='album/a.mp3';m={'profile':'music-acoustic-v2','remote':p['remote'],'audio':[{'id':unified.acoustic.stable_hash(p['remote']+'\0'+q+'\0'+'10'+'\0'+'2026'),'path':q,'size':10,'mtime':'2026'}]}
        self.assertEqual(len(unified.validated_manifest(m,p)),1)
        with self.assertRaises(ValueError):unified.validated_manifest(m,self.profile('my'))
    def test_transcript_backend_validation(self):
        for c in ('my','zh','en','ja'):
            p=self.profile(c);lang=lp.language(p)
            for model,language,target in [('whisper-large-v3',lang['whisper'],None),('omniASR_CTC_1B_v2','UNCONDITIONED',lang['omni'])]:
                segment={'start':0,'end':1,'text':'test'}
                x={'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','model':model,'language':language,'time_kind':'decoder_segment_candidate' if model=='whisper-large-v3' else 'input_chunk_only','segments':[segment]}
                if model=='whisper-large-v3':segment.update(avg_logprob=-.1,no_speech_prob=.1,compression_ratio=1)
                else:x['target_language']=target
                self.assertEqual(unified.transcript(x,2,model,p),x)
                q=self.profile('en' if c!='en' else 'my')
                with self.assertRaises(ValueError):unified.transcript(x,2,model,q)
    def test_worker_language_argument(self):
        with patch('unified.guard'),patch('unified.run') as run:
            unified.worker('python','omni',P('/models'),P('/src'),P('/dst'),P('/root'),None,self.profile('ja'))
            self.assertEqual(run.call_args.args[0][-2:],['--language','ja'])
    def test_language_cache_isolation(self):
        a=unified.identity('asr_omni',{'language':lp.language(self.profile('my')),'model':'same'});b=unified.identity('asr_omni',{'language':lp.language(self.profile('ja')),'model':'same'});self.assertNotEqual(a,b)
    def test_knowledge_context_language_scope(self):
        policy=json.loads((self.root/'knowledge-policy.json').read_text());roots={r for p in policy.values() for r in p['roots']};claims={r:{'requires':[],'condition':'test condition','limits':'test limits','cases':[{'ref':'neg','polarity':'NEGATIVE'}]} for r in roots};b={'policy':policy,'claims':claims,'sha256':'fixture','kgBase':kb.BASE}
        m={'association_omni':{'identity':'fixture','payload':{}},'acoustic':{'identity':'fixture2','payload':{}}}
        my=kb.interpret(b,self.profile('my'),m);en=kb.interpret(b,self.profile('en'),m)
        self.assertIn('association_my',[r['policy'] for r in my['review_rules']]);self.assertNotIn('association_my',[r['policy'] for r in en['review_rules']]);self.assertEqual(my['acceptedClaims'],0);self.assertIn('NO_FORCED_ALIGNMENT',my['unresolved']);self.assertIn('association_my',kb.preflight(b,self.profile('my'),'gpu',['omni']));self.assertNotIn('association_my',kb.preflight(b,self.profile('ja'),'gpu',['omni']))
    def test_normalization_all_languages(self):
        for s in ('မြန်မာ','中文','hello','日本語'):self.assertEqual(evaluate.score(s+'。',s)['cer'],0)
    def test_profile_runtime_binding(self):
        with tempfile.TemporaryDirectory() as td:
            unified.bind_profile(P(td),self.profile('my'));unified.bind_profile(P(td),self.profile('my'))
            with self.assertRaises(ValueError):unified.bind_profile(P(td),self.profile('en'))
    def test_real_bundle_if_packaged(self):
        if not (self.root/'knowledge-context.json').exists():self.skipTest('real compiled KG bundle validated in repository execution')
        b=kb.load();self.assertEqual(len(b['validatedOwners']),19);self.assertEqual(b['acceptedClaims'],0)
        self.assertTrue(all(c['sources'] for c in b['claims'].values()));self.assertGreater(len(b['claims']),25)
        k=kb.interpret(b,self.profile('my'),{'vocal_pitch':{'identity':'test','payload':{}}});self.assertTrue(k['review_rules'][1]['claim_conditions'])
if __name__=='__main__':unittest.main()
