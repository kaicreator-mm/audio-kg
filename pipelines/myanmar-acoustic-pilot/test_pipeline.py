import json, sqlite3, tempfile, unittest, wave
from pathlib import Path
import numpy as np
import pipeline as p

class Pilot(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.db=p.connect(self.root/'obs.sqlite')
    def tearDown(self): self.db.close(); self.tmp.cleanup()
    def wav(self,name,y):
        path=self.root/name
        with wave.open(str(path),'wb') as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(p.SR); f.writeframes((np.clip(y,-1,1)*32767).astype('<i2').tobytes())
        return path
    def test_silence(self):
        path=self.wav('s.wav',np.zeros(2*p.SR)); self.assertEqual(p.analyze(path,'s',self.db),'DONE'); r=json.loads(self.db.execute('select result from observations').fetchone()[0]); self.assertEqual(r['signal_quality'],'NEAR_SILENCE'); self.assertIsNone(r['tempo_candidate_bpm']); self.assertIsNone(r['tonal_candidates'])
    def test_tone_chroma_and_resume(self):
        t=np.arange(3*p.SR)/p.SR; path=self.wav('a.wav',.2*np.sin(2*np.pi*440*t)); self.assertEqual(p.analyze(path,'a',self.db),'DONE'); r=json.loads(self.db.execute('select result from observations').fetchone()[0]); self.assertEqual(int(np.argmax(r['pitch_class_distribution'])),9); self.assertEqual(p.analyze(path,'b',self.db),'REUSED_CONTENT'); self.assertEqual(self.db.execute('select count(*) from observations').fetchone()[0],1); self.assertEqual(self.db.execute('select count(*) from sources').fetchone()[0],2)
    def test_pulses(self):
        y=np.zeros(12*p.SR); rng=np.random.default_rng(4); n=int(.025*p.SR)
        for t in np.arange(.25,12,.5): i=int(t*p.SR); y[i:i+n]=.4*rng.normal(size=n)*np.hanning(n)
        r=p.measure(self.wav('pulse.wav',y)); self.assertTrue(110<=r['tempo_candidate_bpm']<=130, r['tempo_candidate_bpm']); self.assertGreaterEqual(len(r['segments']),2)
    def test_invalid(self):
        path=self.root/'bad.mp3'; path.write_bytes(b'not audio');
        with self.assertRaises(Exception): p.analyze(path,'bad',self.db)
        self.assertEqual(self.db.execute('select status from attempts where source_id=?',('bad',)).fetchone()[0],'FAILED'); self.assertEqual(self.db.execute('select count(*) from observations').fetchone()[0],0)

if __name__=='__main__': unittest.main()
