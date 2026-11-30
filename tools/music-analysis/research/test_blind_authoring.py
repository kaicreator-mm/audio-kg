import copy,unittest
from blind_authoring import template,validate
H=lambda x:x*64
class Test(unittest.TestCase):
    def setUp(self):self.u={H('a'):H('b')};self.h=H('c')
    def test_unannotated(self):
        for role in ('lyrics','music'):
            d=template(self.u,self.h,role);r=validate(d,self.u,self.h,role)
            self.assertEqual(r['claimed_listened_units'],0);self.assertFalse(r['reference_verified'])
    def test_reject_fake_implicit_listening(self):
        d=template(self.u,self.h,'lyrics');d['units'][0].update(state='TEXT',text='စာ')
        with self.assertRaises(ValueError):validate(d,self.u,self.h,'lyrics')
        d['units'][0]['listened']=True
        with self.assertRaises(ValueError):validate(d,self.u,self.h,'lyrics')
        d['author']={'identifier':'synthetic fixture','qualification':'synthetic only','independent_of_predictions':True}
        self.assertFalse(validate(d,self.u,self.h,'lyrics')['reference_verified'])
    def test_state_and_binding(self):
        d=template(self.u,self.h,'lyrics');d['units'][0]['clip_sha256']=H('d')
        with self.assertRaises(ValueError):validate(d,self.u,self.h,'lyrics')
        d=template(self.u,self.h,'music');d['units'][0]['intervals'][0]['end_ms']=19999
        with self.assertRaises(ValueError):validate(d,self.u,self.h,'music')
    def test_uncertainty(self):
        d=template(self.u,self.h,'lyrics');d['author']={'identifier':'synthetic','qualification':'synthetic','independent_of_predictions':True}
        d['units'][0].update(state='UNINTELLIGIBLE',listened=True,uncertain=True)
        self.assertEqual(validate(d,self.u,self.h,'lyrics')['needs_second_listener'],1)
if __name__=='__main__':unittest.main()
