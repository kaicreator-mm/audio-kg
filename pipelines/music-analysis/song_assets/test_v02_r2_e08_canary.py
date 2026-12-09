import unittest
from v02_r2_e08_canary import project,acoustics
class Canary(unittest.TestCase):
    def test_wrong_pcm_pin(self):
        import tempfile,pathlib
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"pcm";p.write_bytes(b"0000")
            with self.assertRaisesRegex(ValueError,"PCM pin"):acoustics(p,clock={},source_sha="a"*64,expected_pcm_sha="b"*64,ffmpeg="unused")
