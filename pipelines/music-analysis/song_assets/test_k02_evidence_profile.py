"""C01 conservative mapping and fail-closed consumer unit tests."""
import unittest
import k02_evidence_profile as p
class Tests(unittest.TestCase):
    def test_no_false_vocal_or_instrument(self):
        for k in ("pitch_window_coverage","timbre_window_coverage","mix_reference"):
            self.assertEqual(p.technical_dimension({"kind":k}),"overall")
        self.assertEqual(p.technical_dimension({"kind":"decoded_peak"}),"production")
        self.assertEqual(p.technical_dimension({"kind":"chord_candidate_coverage"}),"harmony")
    def test_note_transition_not_qualified_melody(self):
        self.assertEqual(p.technical_dimension(dict(kind="musical_label_transition",value={"kind":"NOTE_LABEL_TRANSITION"})),"overall")
        self.assertEqual(p.technical_dimension(dict(kind="musical_label_transition",value={"kind":"CHORD_LABEL_TRANSITION"})),"harmony")
        with self.assertRaises(ValueError):p.technical_dimension(dict(kind="musical_label_transition",value={"kind":"unknown"}))
    def test_unknown_record_not_promoted(self):
        self.assertIsNone(p.technical_dimension({"kind":"unknown"}))
        self.assertEqual(len(p.DIMENSIONS),11)
        self.assertEqual(set(p.MISSING["review"]),set(p.DIMENSIONS))
    def test_original_finding_links(self):
        self.assertEqual(p.original_links(["b","a"],{"a":"r1","b":"r2"}),["r2","r1"])
        for ids in ([],["a","a"],["unknown"]):
            with self.assertRaises(ValueError):p.original_links(ids,{"a":"r1"})
if __name__=="__main__":unittest.main(verbosity=2)

