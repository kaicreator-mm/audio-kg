import unittest
from unittest.mock import patch
import numpy as np
from context_notes import Span,infer,render
from p02_p03_reused import Result

def hz(m): return 440*2**((m-69)/12)
def spans(m, conf=None): return [Span(i*24000,(i+1)*24000,hz(v),1 if conf is None else conf[i]) for i,v in enumerate(m)]
def audio(m): return np.concatenate([(0.2*np.sin(2*np.pi*hz(v)*np.arange(24000)/48000)).astype(np.float32) for v in m])
class ContextTests(unittest.TestCase):
    def test_context_stabilizes(self):
        s=spans([60.05,60.48,60.52,60.45,60.05]); self.assertEqual(infer(s,[60,61],frames=120000),(60,)*5)
    def test_nearest_baseline(self):
        s=spans([60.05,60.48,60.52,60.45,60.05]); self.assertEqual(infer(s,[60,61],frames=120000,transition_penalty=0),(60,60,61,60,60))
    def test_sustained_transition(self):
        m=[60.1,60.1,62.1,62.1,62.1]; self.assertEqual(infer(spans(m),[60,62],frames=120000),(60,60,62,62,62))
    def test_low_confidence_break(self):
        self.assertEqual(infer(spans([60.1,60.5,61.1],[1,.3,1]),[60,61],frames=72000),(60,None,61))
    def test_unreachable(self): self.assertEqual(infer(spans([64]),[60],frames=24000),(None,))
    def test_gap_break(self):
        s=[Span(0,24000,hz(60.48),1),Span(48000,72000,hz(60.52),1)]; self.assertEqual(infer(s,[60,61],frames=72000),(60,61))
    def test_render_exact_geometry_and_no_mutation(self):
        m=[60.35,60.4,60.52]; x=audio(m); old=x.copy(); r=render(x,spans(m),[60,61]); self.assertEqual(r.status,'RENDERED'); self.assertEqual(len(x),len(r.audio)); np.testing.assert_array_equal(x,old); self.assertEqual(r.audio[0],x[0]); self.assertEqual(r.audio[-1],x[-1])
    def test_untouched_low_confidence(self):
        m=[60.3,61.5,60.3]; x=audio(m); r=render(x,spans(m,[1,.2,1]),[60,61]); self.assertEqual(r.status,'RENDERED'); np.testing.assert_array_equal(r.audio[24000:48000],x[24000:48000])
    def test_identity(self):
        x=audio([60]); r=render(x,spans([60]),[60]); self.assertEqual(r.status,'IDENTITY'); np.testing.assert_array_equal(x,r.audio)
    def test_atomic_rollback(self):
        m=[60.3,60.3]; x=audio(m); good=Result(x[:24000].copy(),'RENDERED','OK'); bad=Result(x[:24000].copy(),'ABSTAIN','TEST');
        with patch('context_notes.pitch_shift',side_effect=[good,bad]): r=render(x,spans(m),[60]);
        self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(r.audio,x)
    def test_invalid(self):
        with self.assertRaises(ValueError): infer(spans([60]),[61,60],frames=24000)
        with self.assertRaises(ValueError): infer([Span(0,12000,220,1),Span(10000,24000,220,1)],[60],frames=24000)
        with self.assertRaises(ValueError): render(audio([60]).astype(float),spans([60]),[60])
    def test_passing_note_negative_retained(self):
        s=spans([60.05,60.05,60.65,60.05,60.05]); self.assertEqual(infer(s,[60,61],frames=120000),(60,)*5); self.assertEqual(infer(s,[60,61],frames=120000,transition_penalty=0),(60,60,61,60,60))
    def test_silence_refuses(self):
        x=np.zeros(24000,np.float32); r=render(x,spans([60.4]),[60]); self.assertEqual(r.status,'ABSTAIN'); np.testing.assert_array_equal(x,r.audio)
if __name__=='__main__': unittest.main()
