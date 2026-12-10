import unittest
from .vocal_boundary_reference import parse_htk
from .vocal_natural_boundary import evaluate_events,evaluate_pcm

class NaturalBoundaryTests(unittest.TestCase):
    def ref(self,raw=b'0 320000 SP\n320000 480000 k\n480000 1000000 a'):
        return parse_htk(raw,sample_rate=48000,frames=4800)
    def test_exact(self):
        q=evaluate_events(self.ref(),[512,768],analysis_frames=1600)
        self.assertEqual(q['routes']['blind_acoustic_onset']['25']['tp'],2)
        self.assertEqual(q['routes']['blind_acoustic_onset']['25']['matched_mae_ms'],0)
    def test_partial_outside(self):
        q=evaluate_events(self.ref(b'400000 500000 k\n500000 700000 a'),[512,768,1024],analysis_frames=1600)
        self.assertEqual(q['blind_candidates_outside_annotated_interior'],1)
        self.assertEqual(q['reference_coverage'],'PARTIAL')
        self.assertEqual(q['routes']['blind_acoustic_onset']['25']['fp'],1)
    def test_edge_retained(self):
        q=evaluate_events(self.ref(b'0 10000 a\n10000 500000 a\n500000 1000000 i'),[768],analysis_frames=1600)
        self.assertEqual(q['reference_outside_detector_support'],1)
        self.assertEqual(q['routes']['blind_acoustic_onset']['25']['fn'],1)
    def test_oracle_fraction(self):
        q=evaluate_events(self.ref(b'0 300001 a\n300001 600001 b\n600001 999999 a'),[],analysis_frames=1600)
        self.assertEqual(q['routes']['oracle_count_span_equal']['25']['predicted'],2)
        self.assertEqual(q['clock_hz']%30000000,0)
    def test_reject_grid(self):
        for xs in ([511],[513],[512,512],[1280]):
            with self.assertRaises(ValueError):evaluate_events(self.ref(),xs,analysis_frames=1600)
    def test_reject_length(self):
        with self.assertRaises(ValueError):evaluate_events(self.ref(),[],analysis_frames=1599)
    def test_native_pcm(self):
        import numpy as np
        x=np.zeros((4800,1),dtype='<f4')
        q=evaluate_pcm(x,b'0 320000 SP\n320000 1000000 a',source_rate=48000,detector=lambda y:[{'sample':512}])
        self.assertEqual(q['analysis_frames'],1600);self.assertEqual(q['routes']['blind_acoustic_onset']['25']['tp'],1)
        self.assertFalse(q['production_adoption'])
