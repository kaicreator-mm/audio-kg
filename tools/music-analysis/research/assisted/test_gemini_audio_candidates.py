import unittest,json,base64
from gemini_audio_candidates import request_body,extract
def response(obj,reason='STOP'):return {'candidates':[{'finishReason':reason,'content':{'parts':[{'text':json.dumps(obj)}]}}]}
class T(unittest.TestCase):
 def setUp(self):self.obj=dict(lyrics=dict(state='TEXT',text='synthetic'),music=dict(intervals=[dict(start_ms=0,end_ms=20000,state='AMBIGUOUS',label=None)]))
 def test_request(self):
    parts=request_body(b'fake-wav')['contents'][0]['parts'];self.assertEqual(len(parts),2);self.assertEqual(base64.b64decode(parts[1]['inlineData']['data']),b'fake-wav')
 def test_extract(self):self.assertEqual(extract(response(self.obj)),self.obj)
 def test_truncated(self):
    with self.assertRaises(ValueError):extract(response(self.obj,'MAX_TOKENS'))
 def test_bad_partition(self):
    self.obj['music']['intervals'][0]['end_ms']=19999
    with self.assertRaises(ValueError):extract(response(self.obj))
 def test_not_reference(self):
    self.obj['lyrics']={'state':'UNANNOTATED','text':None}
    with self.assertRaises(ValueError):extract(response(self.obj))
if __name__=='__main__':unittest.main()
