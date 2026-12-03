import unittest,copy
from collect_human_returns import reconcile
class T(unittest.TestCase):
 def setUp(self):
    self.bpin='a'*64;self.apin='b'*64;self.rpin='c'*64
    self.u='d'*64;self.clip='e'*64
    self.b=dict(role='lyrics',acceptedClaims=0,units=[dict(unit=self.u,clip_sha256=self.clip)])
    row=dict(unit=self.u,clip_sha256=self.clip,listened=True,uncertain=False,notes='',value=dict(state='TEXT',text='synthetic'),decision='DRAFT')
    self.a=dict(format='assisted-human/1',bundle_sha256=self.bpin,role='lyrics',mode='author',acceptedClaims=0,identifier='a',qualification='fixture',author_sha256=None,units=[row])
    self.r=copy.deepcopy(self.a);self.r.update(mode='review',identifier='r',author_sha256=self.apin);self.r['units'][0]['decision']='CONFIRM'
 def result(self):return reconcile(self.b,self.bpin,self.a,self.apin,self.r,self.rpin)['units'][0]
 def test_wait(self):
    self.assertEqual(reconcile(self.b,self.bpin)['counts'],{'WAIT_AUTHOR':1})
    self.assertEqual(reconcile(self.b,self.bpin,self.a,self.apin)['counts'],{'WAIT_REVIEW':1})
 def test_confirm(self):
    x=self.result();self.assertEqual(x['status'],'READY_FOR_AUTHENTICATED_VERIFIED_REVIEW');self.assertFalse(x['reference_verified']);self.assertFalse(x['independent_of_predictions']);self.assertEqual(x['acceptedClaims'],0)
 def test_correction_reject(self):
    self.r['units'][0].update(decision='CORRECT',value=dict(state='TEXT',text='changed'))
    self.assertIn('CORRECTION_REQUIRES_CONFIRMATION',self.result()['reasons'])
    self.r['units'][0]['decision']='REJECT';self.assertIn('REJECTED',self.result()['reasons'])
 def test_uncertainty_and_blank(self):
    self.a['units'][0]['uncertain']=True;self.assertIn('UNCERTAIN',self.result()['reasons'])
    for d in (self.a,self.r):d['units'][0]['value']=dict(state='UNANNOTATED',text=None)
    self.assertIn('UNANNOTATED',self.result()['reasons'])
 def test_wrong_author_and_unit(self):
    self.r['author_sha256']='f'*64
    with self.assertRaises(ValueError):self.result()
    self.r['author_sha256']=self.apin;self.r['units'][0]['unit']='f'*64
    with self.assertRaises(ValueError):self.result()
 def test_music_applicability(self):
    self.b['role']='music'
    for d in (self.a,self.r):
        d['role']='music';d['units'][0]['value']=dict(intervals=[dict(start_ms=0,end_ms=20000,state='AMBIGUOUS',label=None)])
    self.assertIn('APPLICABILITY_REVIEW',self.result()['reasons'])
if __name__=='__main__':unittest.main()
