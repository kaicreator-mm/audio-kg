import hashlib,struct,unittest
import numpy as np
from .r45_midi_score import parse_smf
from .r46_score_alignment import align_generated

def vlq(n):
    a=[n&127];n>>=7
    while n:
        a.insert(0,(n&127)|128);n>>=7
    return bytes(a)

def midi(pitches=(60,64,67,62,65)):
    data=b""
    for i,p in enumerate(pitches):
        if i==2:
            data+=b"\x00\xff\x51\x03"+(600000).to_bytes(3,"big")
        data+=vlq(0 if i==0 else 120)+bytes([0x90,p,80])
        data+=vlq(360+i*30)+bytes([0x80,p,0])
    data+=b"\x00\xff\x2f\x00"
    return b"MThd"+struct.pack(">IHHH",6,0,1,480)+b"MTrk"+struct.pack(">I",len(data))+data

def wave(data,scale=1.06,offset=6240,transpose=0,wrong_note=False,wrong_timing=False,drop=False):
    notes=parse_smf(data).sample_notes(48000)
    x=np.zeros(round(notes[-1][2]*scale+offset)+9600,dtype="<f4")
    for i,(n,a,b) in enumerate(notes):
        if drop and i==2:continue
        a,b=round(a*scale+offset),round(b*scale+offset)
        if wrong_timing and i==2:a+=2500;b+=2500
        p=n.pitch+transpose+(2 if wrong_note and i==2 else 0)
        t=np.arange(b-a)/48000
        x[a:b]=(.3*np.sin(2*np.pi*440*2**((p-69)/12)*t)).astype("<f4")
    return x

class AlignmentTest(unittest.TestCase):
    def call(self,data,x,**kw):
        a=dict(track=0,channel=0,score_clock="score-1",audio_clock="audio-1",
               expected_score_sha256=hashlib.sha256(data).hexdigest(),
               expected_audio_sha256=hashlib.sha256(x.tobytes()).hexdigest(),
               authorize_pair=lambda *args:True,generated_dev=True)
        a.update(kw)
        return align_generated(data,x,**a)
    def test_matching_tempo_map_and_clock(self):
        d=midi();x=wave(d)
        r=self.call(d,x)
        self.assertEqual(r["state"],"CANDIDATE",r)
        self.assertLess(abs(r["scale"]-1.06),.01)
        self.assertLess(abs(r["offset_samples"]-6240),480)
        self.assertLess(r["max_residual_samples"],480)
        self.assertEqual(len(r["notes"]),5)
        self.assertFalse(r["execution_authority"])
        print("alignment",r["scale"],r["offset_samples"],r["max_residual_samples"])
    def test_transpose(self):
        d=midi()
        r=self.call(d,wave(d,transpose=2))
        self.assertEqual(r["reason"],"TRANSPOSED_REFERENCE",r)
        self.assertEqual(r["semitones"],2)
    def test_wrong_note(self):
        d=midi()
        self.assertEqual(self.call(d,wave(d,wrong_note=True))["reason"],"PITCH_SEQUENCE_MISMATCH")
    def test_wrong_timing(self):
        d=midi()
        self.assertEqual(self.call(d,wave(d,wrong_timing=True))["reason"],"TIMING_VERSION_MISMATCH")
    def test_wrong_score(self):
        d=midi();wrong=midi((60,64,65,62,67))
        self.assertEqual(self.call(wrong,wave(d))["reason"],"PITCH_SEQUENCE_MISMATCH")
    def test_missing_note(self):
        d=midi()
        self.assertEqual(self.call(d,wave(d,drop=True))["reason"],"NOTE_COUNT_MISMATCH")
    def test_silence(self):
        d=midi()
        self.assertEqual(self.call(d,np.zeros(96000,dtype="<f4"))["reason"],"UNQUALIFIED_AUDIO_OBSERVATION")
    def test_binding(self):
        d=midi();x=wave(d)
        self.assertEqual(self.call(d,x,expected_audio_sha256="x")["reason"],"SOURCE_BINDING")
        self.assertEqual(self.call(d,x,audio_clock="score-1")["reason"],"CLOCK_BINDING")
        self.assertEqual(self.call(d,x,audio_role="score")["reason"],"ROLE_BINDING")
        self.assertEqual(self.call(d,x,authorize_pair=lambda *a:False)["reason"],"PAIR_AUTHORITY_REQUIRED")
    def test_scope(self):
        d=midi()
        self.assertEqual(self.call(d,wave(d),generated_dev=False)["reason"],"GENERATED_SCOPE_REQUIRED")
    def test_guide(self):
        d=midi()
        self.assertEqual(self.call(d,wave(d),audio_role="guide")["audio_role"],"guide")

if __name__=="__main__":
    unittest.main()
