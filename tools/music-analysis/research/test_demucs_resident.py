import os,pathlib,tempfile,unittest,wave,shutil
from demucs_resident import run_native,sha,STEMS,MODEL
def padded_wav(path,frames,pad=0,fill=1):
    """A 44.1 kHz stereo PCM16 WAV of `frames` frames; `pad` bytes of an extra
    header chunk before the data, as a transcoder's longer header (FFmpeg
    writes 78 bytes where a bare WAV header is 44)."""
    data=bytes([fill,0,0,0])*frames
    fmt=b'fmt '+(16).to_bytes(4,'little')+(1).to_bytes(2,'little')+(2).to_bytes(2,'little')+(44100).to_bytes(4,'little')+(176400).to_bytes(4,'little')+(4).to_bytes(2,'little')+(16).to_bytes(2,'little')
    junk=(b'JUNK'+pad.to_bytes(4,'little')+bytes(pad)) if pad else b''
    body=fmt+junk+b'data'+len(data).to_bytes(4,'little')+data
    path.write_bytes(b'RIFF'+(4+len(body)).to_bytes(4,'little')+b'WAVE'+body);return path
def copy_stems(args,tracks):
    out=pathlib.Path(args[args.index('-o')+1])
    for t in tracks:
        p=pathlib.Path(t['path']);d=out/MODEL/p.stem;d.mkdir(parents=True)
        for s in STEMS:shutil.copyfile(p,d/(s+'.wav'))
class Test(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.d=pathlib.Path(self.t.name)
        self.tracks=[];self.calls=[];self.checks=0
        for i,n in enumerate(('synthetic-a','synthetic-b')):
            p=self.d/(n+'.wav')
            with wave.open(str(p),'wb') as w:w.setparams((2,2,44100,44100,'NONE',''));w.writeframes(bytes([i+1,0,0,0])*44100)
            self.tracks.append({'path':str(p),'sha256':sha(p)})
    def verify(self):self.checks+=1
    def invoke(self,args):
        self.calls.append(args);copy_stems(args,self.tracks)
    def run_batch(self,invoke=None):return run_native(self.d,self.d/'out',self.tracks,self.verify,invoke or self.invoke)
    def test_one_native_call_four_stems(self):
        r=self.run_batch();self.assertEqual(len(self.calls),1);self.assertEqual(self.checks,2)
        self.assertEqual(self.calls[0][-2:],[t['path'] for t in self.tracks])
        self.assertEqual(self.calls[0][2:12],['-n',MODEL,'-d','cuda','--segment','5','--shifts','0','-j','0'])
        self.assertEqual(len(r['tracks']),2);self.assertEqual(set(r['tracks'][0]['stems']),set(STEMS))
    def test_missing_stem(self):
        def f(args):
            self.invoke(args);(self.d/'out'/MODEL/'synthetic-b'/'bass.wav').unlink()
        with self.assertRaises(ValueError):self.run_batch(f)
    def test_pin_drift(self):
        self.tracks[0]['sha256']='0'*64
        with self.assertRaises(ValueError):self.run_batch()
        self.assertEqual(self.calls,[])
    def test_output_length(self):
        def f(args):
            self.invoke(args);p=self.d/'out'/MODEL/'synthetic-b'/'bass.wav'
            with wave.open(str(p),'wb') as w:w.setparams((2,2,44100,22050,'NONE',''));w.writeframes(bytes(88200))
        with self.assertRaises(ValueError):self.run_batch(f)
    def test_track_at_the_profile_cap_with_a_transcoder_header(self):
        # The admitted long-duration run of 2026-12-02 stopped here: its 360 s input is 63,504,078 bytes behind
        # FFmpeg's 78-byte header, 34 bytes over a bound that assumed a bare 44-byte header. The cap is the frame count.
        from demucs_resident import validate_tracks,wav_info
        p=padded_wav(self.d/'synthetic-b.wav',360*44100,pad=34)
        self.assertEqual(p.stat().st_size,360*44100*4+86);self.assertGreater(p.stat().st_size,360*44100*4+44)
        self.assertEqual(wav_info(p,360),360*44100)
        self.assertEqual(validate_tracks([{'path':str(p),'sha256':sha(p)}],360)[0][1],360*44100)
        with self.assertRaisesRegex(ValueError,'WAV PCM format'):wav_info(p,359)
        with self.assertRaisesRegex(ValueError,'WAV PCM format'):wav_info(padded_wav(self.d/'synthetic-a.wav',360*44100+1),360)
        (self.d/'short.wav').write_bytes(b'RIFF\x00\x00\x00\x00WAVE')
        with self.assertRaisesRegex(ValueError,'WAV file bound'):wav_info(self.d/'short.wav')
    def test_admitted_track_names(self):
        # Admitted real contents are named admitted-01..admitted-11; the adapter used to accept only the sealed
        # synthetic pair, two tracks at most.
        from demucs_resident import validate_tracks
        tracks=[{'path':str(padded_wav(self.d/('admitted-%02d.wav'%i),44100,fill=i+1)),'sha256':None} for i in range(1,12)]
        for t in tracks:t['sha256']=sha(t['path'])
        self.assertEqual([n for _,n,_ in validate_tracks(tracks,360)],[44100]*11)
        for bad in ('admitted-12','admitted-1','admitted-001','Admitted-01','song','synthetic-c'):
            q=padded_wav(self.d/(bad+'.wav'),44100)
            with self.assertRaisesRegex(ValueError,'track naming'):validate_tracks([{'path':str(q),'sha256':sha(q)}],360)
    @unittest.skipIf(os.name!='posix','private directory modes')
    def test_native_batch_of_admitted_tracks(self):
        tracks=[]
        for i,n in enumerate(('admitted-01','admitted-02','admitted-03')):
            p=padded_wav(self.d/(n+'.wav'),44100,fill=i+1);tracks.append({'path':str(p),'sha256':sha(p)})
        r=run_native(self.d,self.d/'out',tracks,self.verify,lambda a:copy_stems(a,tracks))
        self.assertEqual([t['input_sha256'] for t in r['tracks']],[t['sha256'] for t in tracks]);self.assertEqual(self.checks,2)
        bad=[{'path':str(padded_wav(self.d/'admitted-12.wav',44100)),'sha256':'0'*64}]
        with self.assertRaisesRegex(ValueError,'track naming'):run_native(self.d,self.d/'out2',bad,self.verify,lambda a:copy_stems(a,bad))
if __name__=='__main__':unittest.main()
