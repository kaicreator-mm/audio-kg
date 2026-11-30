import unittest
from paired_evaluate import lyrics,harmony
H=lambda c:c*64
class Test(unittest.TestCase):
    def test_micro_macro(self):
        u,v=H('a'),H('b');h=H('c')
        units={u:h,v:h};refs={u:{'clip_sha256':h,'state':'TEXT','text':'abcd'},v:{'clip_sha256':h,'state':'TEXT','text':'x'}}
        pred={u:{'omni':{'clip_sha256':h,'text':'abc'}},v:{'omni':{'clip_sha256':h,'text':''}}}
        r=lyrics(units,refs,pred,('omni',),{u:H('d'),v:H('e')})
        self.assertEqual(r['scores']['omni']['micro']['micro_cer'],.4)
        self.assertEqual(r['scores']['omni']['macro_track_cer'],.625)
        refs[u]['text']=' ။ '
        with self.assertRaises(ValueError):lyrics(units,refs,pred,('omni',),{u:H('d'),v:H('e')})
    def test_empty_reference(self):
        u,h=H('a'),H('b')
        r=lyrics({u:h},{u:{'clip_sha256':h,'state':'NO_SINGING','text':''}},{u:{'omni':{'clip_sha256':h,'text':'စာ'}}},('omni',),{u:H('c')})
        self.assertIsNone(r['scores']['omni']['micro']['micro_cer'])
        self.assertEqual(r['scores']['omni']['micro']['nonempty_on_empty_units'],1)
    def test_duration(self):
        r={'u':[dict(start_ms=0,end_ms=1000,state='TRIAD',label='0')]}
        p={'u':[dict(start_ms=0,end_ms=800,label='0'),dict(start_ms=800,end_ms=1000,label=None)]}
        a=harmony(r,p,{'u':1000},list(map(str,range(24))))
        self.assertEqual(a['triad_accuracy'],.8)
        self.assertEqual(a['coverage'],.8)
        self.assertIsNone(a['negative_false_rate'])
if __name__=='__main__':unittest.main()
