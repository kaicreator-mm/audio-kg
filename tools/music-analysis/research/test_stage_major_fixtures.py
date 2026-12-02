import array,math,pathlib,tempfile,unittest,wave
import stage_major_fixtures as f
from stage_major import canonical,sha
P=pathlib.Path
SMALL=(('synthetic-a',1,'short'),('synthetic-b',2,'short'))
def frames(path,step=1):
    with wave.open(str(path),'rb') as w:
        n=w.getnframes();d=array.array('h',w.readframes(n))[::step]
        return w.getparams(),d
class Test(unittest.TestCase):
    def test_small_specs_are_deterministic_pcm(self):
        with tempfile.TemporaryDirectory() as t:
            a=f.generate(P(t)/'a',specs=SMALL);b=f.generate(P(t)/'b',specs=SMALL)
            self.assertEqual(canonical(a),canonical(b));self.assertEqual([r['frames'] for r in a['files']],[44100,88200])
            params,d=frames(P(t)/'a/synthetic-b.wav');self.assertEqual((params.nchannels,params.framerate,params.sampwidth,params.comptype),(2,44100,2,'NONE'))
            self.assertEqual(a['files'][0]['sha256'],sha(P(t)/'a/synthetic-a.wav'));self.assertEqual(a['generator_sha256'],sha(P(f.__file__)))
            with self.assertRaises(FileExistsError):f.generate(P(t)/'a',specs=SMALL)
            with self.assertRaises(ValueError):f.generate(P(t)/'c',specs=(('synthetic-a',1,'unknown'),))
    def test_song_layout_covers_whole_song_durations(self):
        self.assertEqual([(n,d) for n,_,d in f.song_plan(96)],[('intro',8),('A',32),('B',32),("A'",24)])   # the sealed layout, unchanged
        for seconds in (152,240,360):
            plan=f.song_plan(seconds);self.assertEqual(sum(d for _,_,d in plan),seconds);self.assertEqual(plan[0][0],'intro');self.assertEqual(plan[-1][0],"A'");self.assertGreaterEqual(plan[-1][2],24)
            self.assertEqual([s['end_s'] for s in f.sections(seconds,'song')],[sum(d for _,_,d in plan[:i+1]) for i in range(len(plan))])
        self.assertEqual([(s,lay) for _,s,lay in f.SPECS_LONG],[(152,'song'),(360,'song')]);self.assertEqual((f.LAYOUTS['sealed'],f.LAYOUTS['long']),(f.SPECS,f.SPECS_LONG))
        for bad in (92,94,362):   # below 96, not a multiple of 4, not a multiple of 4
            with self.assertRaises(ValueError):f.song_plan(bad)
    def test_section_repeats_exactly_after_whole_seconds(self):
        n=4*44100;layers={k:[0]*2*n for k in f.LAYERS};f.section_a(layers,0,4);f.section_a(layers,4,4)
        for k in ('pad','bass'):self.assertEqual(layers[k][:n],layers[k][n:])
        self.assertNotEqual(layers['drums'][:n],layers['drums'][n:])   # off-beat hats are not periodic by design
        kicks=[[0]*2*n,[0]*2*n]
        for s in range(4):f.kick(kicks[0],s);f.kick(kicks[1],4+s)
        self.assertEqual(kicks[0][:n],kicks[1][n:]);self.assertEqual(kicks[1][:n],[0]*n)   # a kick shifted by whole seconds is identical
        self.assertEqual(layers['lead'],[0]*2*n)
    def test_tone_phase_and_amplitude(self):
        buf=[0]*44100;f.tone(buf,0,1,440,1000);self.assertEqual((min(buf),max(buf)),(-1000,999));self.assertEqual(buf[:2205],buf[2205:4410])   # period 44100/gcd(440,44100)=2205
        half=[0]*44100;f.tone(half,0,.5,440,1000);self.assertEqual(half[:22050],buf[:22050]);self.assertEqual(half[22050:],[0]*22050)
        self.assertEqual(len(f.period(440,1000)),2205);self.assertEqual(f.period(65,500),f.period(65,500));self.assertEqual(len(f.period(65,500)),8820)
    def test_sealed_specs_verify_and_detect_tampering(self):
        with tempfile.TemporaryDirectory() as t:
            m=f.generate(P(t)/'fx');self.assertEqual([r['seconds'] for r in m['files']],[4,96]);self.assertTrue(all(r['bytes']<=64*1024**2 and r['sample_rate']==44100 for r in m['files']))
            self.assertEqual([s['name'] for s in m['files'][1]['sections']],['intro','A','B',"A'"])
            for r in m['files']:
                _,d=frames(P(t)/'fx'/r['file'],97);rms=math.sqrt(sum(v*v for v in d)/len(d))/32768
                self.assertTrue(1e-3<rms<.5 and 0<max(d)<32767 and min(d)>-32768,r['id'])
            self.assertEqual(f.verify(P(t)/'fx')['files'][0]['sha256'],m['files'][0]['sha256'])
            p=P(t)/'fx/synthetic-a.wav';b=bytearray(p.read_bytes());b[-1]^=1;p.write_bytes(b)
            with self.assertRaises(ValueError):f.verify(P(t)/'fx')
            p.write_bytes(b'')
            with self.assertRaises(ValueError):f.verify(P(t)/'fx')
if __name__=='__main__':unittest.main()
