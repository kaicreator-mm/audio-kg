import unittest
from blind_authoring import template
from annotation_progress import compare
H=lambda x:x*64
class Test(unittest.TestCase):
    def drafts(self,role):
        units={H('a'):H('b')};h=H('c')
        a,b=template(units,h,role),template(units,h,role)
        for x,n in ((a,'synthetic-A'),(b,'synthetic-B')):
            x['author']={'identifier':n,'qualification':'synthetic fixture','independent_of_predictions':True}
            x['units'][0]['listened']=True
        return a,b,units,h
    def test_lyrics(self):
        a,b,u,h=self.drafts('lyrics')
        a['units'][0].update(state='TEXT',text='စာ')
        b['units'][0].update(state='TEXT',text='စာ။')
        r=compare(a,b,u,h,'lyrics')
        self.assertEqual(r['counts'],{'AGREEMENT_REQUIRES_ADJUDICATION':1});self.assertFalse(r['reference_verified'])
        b['units'][0]['text']='က'
        self.assertEqual(compare(a,b,u,h,'lyrics')['counts'],{'TEXT_DISAGREEMENT':1})
        b['author']['identifier']=a['author']['identifier']
        with self.assertRaises(ValueError):compare(a,b,u,h,'lyrics')
    def test_music(self):
        a,b,u,h=self.drafts('music')
        a['units'][0]['intervals']=[dict(start_ms=0,end_ms=20000,state='TRIAD',label='C:maj')]
        b['units'][0]['intervals']=[dict(start_ms=0,end_ms=10000,state='TRIAD',label='C:maj'),dict(start_ms=10000,end_ms=20000,state='TRIAD',label='C:maj')]
        self.assertEqual(compare(a,b,u,h,'music')['counts'],{'AGREEMENT_REQUIRES_ADJUDICATION':1})
        b['units'][0]['intervals'][1]['label']='D:min'
        self.assertEqual(compare(a,b,u,h,'music')['counts'],{'INTERVAL_DISAGREEMENT':1})
    def test_incomplete(self):
        a,b,u,h=self.drafts('lyrics')
        b['units'][0]['listened']=False
        r=compare(a,b,u,h,'lyrics')
        self.assertEqual(r['counts'],{'LISTENING_INCOMPLETE':1,'UNANNOTATED':1})
if __name__=='__main__':unittest.main()
