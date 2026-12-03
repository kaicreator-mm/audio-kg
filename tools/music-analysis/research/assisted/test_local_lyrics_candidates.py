import unittest
from local_lyrics_candidates import project
def raw(*s):return dict(status='UNVERIFIED_SINGING_ASR_CANDIDATE',segments=[dict(start=a,end=b,text=t) for a,b,t in s])
class T(unittest.TestCase):
    def test_text(self):self.assertEqual(project(raw((0,5,'က'),(5,20,'ခ')))[0],dict(state='TEXT',text='က ခ'))
    def test_empty(self):self.assertEqual(project(raw((0,20,'')))[0],dict(state='UNINTELLIGIBLE',text=None))
    def test_boundary(self):self.assertEqual(project(raw((0,21,'က')))[1],'DECODER_BOUNDARY_ABSTENTION')
if __name__=='__main__':unittest.main()
