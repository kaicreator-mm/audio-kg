import unittest
from build_human_package import triage,distance
def c(p,t):return dict(provider=p,value={'state':'TEXT','text':t} if t else {'state':'UNINTELLIGIBLE','text':None})
def pair(a,b):return {'candidates':[c('omni',a),c('whisper',b)]}
class T(unittest.TestCase):
 def test_agreement(self):self.assertEqual(triage(pair('က ခ','ကခ'))['kind'],'SAME_NORMALIZED_TEXT')
 def test_missing(self):self.assertEqual(triage(pair('က',''))['kind'],'ONE_NO_TEXT');self.assertEqual(triage(pair('',''))['kind'],'BOTH_NO_TEXT')
 def test_diff(self):self.assertEqual(triage(pair('က','ခ'))['normalized_edit_distance'],1.0);self.assertEqual(distance('abc','ab'),0.3333)
if __name__=='__main__':unittest.main()
