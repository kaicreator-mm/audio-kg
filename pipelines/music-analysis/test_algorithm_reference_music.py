"""Known audio and feature references; no natural-song accuracy claim."""
import math
import unittest
import numpy as np
from music_algorithms import (accompaniment, features, harmony, pitch, recurrence,
                              resampling, structure, timbre, vocal_contour,
                              vocal_frames, vocal_windows)


def tone(rate, midi, seconds):
    return np.sin(2*np.pi*440*2**((midi-69)/12)*np.arange(rate*seconds)/rate)


def chord(rate, notes, seconds):
    return (.15*sum(tone(rate,m,seconds) for m in notes)).astype('<f4')


class MusicReferenceTests(unittest.TestCase):
    def test_accompaniment_actual_pcm(self):
        r=16000;b=chord(r,[36],2)[:,None]
        for notes,label in [([60,64,67],'C:maj'),([60,63,67],'C:min')]:
            x=chord(r,notes,2);x=np.column_stack([x,-x])
            q=accompaniment.estimate(x,r,b,r)
            self.assertEqual(q['label'],label);self.assertEqual(q['bass_pitch_class_candidate'],'C')
        q=accompaniment.estimate(chord(r,[60],2)[:,None],r,b,r)
        self.assertIsNone(q['label'])
        q=accompaniment.estimate(np.zeros_like(b),r,np.zeros_like(b),r)
        self.assertIsNone(q['label']);self.assertIsNone(q['bass_pitch_class_candidate'])

    def test_shared_cqt_to_harmony(self):
        r=22050;x=chord(r,[60,64,67],8)
        c,b,h=features.observe(x,r)
        self.assertEqual(c.shape,(12,1+len(x)//512));self.assertEqual(h,512)
        self.assertTrue(all(0<=v<len(x) and v%h==0 for v in b))
        z=harmony.predict_chords(c,[(r,7*r)],h)
        self.assertEqual(z,[(r,7*r,(0,'maj'))]);print('CQT_CHORD',z)
        c,b,h=features.observe(np.zeros_like(x),r)
        self.assertFalse(c.any());self.assertEqual(b,[])

    def test_recurrence_known_blocks(self):
        r=22050;h=512;k=round(4*r/h);n=4*k*h
        c=np.zeros((12,1+n//h))
        for j,pc in enumerate([0,1,2,0]):c[pc,j*k:(j+1)*k]=1
        z=recurrence.observe(c,r,h,n)
        self.assertEqual([b['frame'] for b in z['boundaries']],[k*h,2*k*h,3*k*h])
        self.assertEqual(z['repetition_pairs'],[dict(a=[0,k*h],b=[3*k*h,4*k*h],similarity=1.)])
        c[:,k:2*k]=0
        z=recurrence.observe(c,r,h,n)
        self.assertFalse(z['blocks'][1]['usable'])
        self.assertEqual([b['frame'] for b in z['boundaries']],[3*k*h])
        with self.assertRaises(ValueError):recurrence.observe(c[:,:-1],r,h,n)

    def test_structure_rank_spacing_and_cap(self):
        def changes(roles,db):return [dict(track=k,delta_db=db,direction='RISE') for k in roles]
        evidence={i*100:changes(['bass','other'],20) for i in range(1,12)}
        evidence[110]=changes(['bass','other','vocals'],10)
        z=structure.boundary_candidates(evidence,10)
        self.assertEqual(len(z),8);self.assertEqual(z[0]['boundary_frame'],110)
        self.assertEqual(z[0]['track_count'],3)
        self.assertTrue(all(b['boundary_frame']-a['boundary_frame']>=40 for a,b in zip(z,z[1:])))

    def test_pitch_known_frequency_and_diagnostic(self):
        for midi in [45,57,69]:
            x=(.2*tone(16000,midi,1)).astype('<f4');hz=440*2**((midi-69)/12)
            p=pitch.estimate_pyin(x,16000)
            self.assertGreaterEqual(p['voiced_coverage'],.9)
            self.assertLess(abs(1200*math.log2(p['f0']/hz)),40)
            self.assertTrue(pitch.pitch_diagnostic(x,16000,hz)['accepted'])
        self.assertIsNone(pitch.estimate_pyin(np.zeros(16000,dtype='<f4'),16000)['f0'])
        self.assertFalse(pitch.pitch_diagnostic(np.zeros(16000),16000,220)['accepted'])

    def test_timbre_independent_impulse_reference(self):
        x=np.zeros(2048);x[1024]=.5
        # DFT magnitude of a single windowed impulse is constant at every bin.
        w=.5-.5*math.cos(2*math.pi*1024/2047)
        expected=math.log1p((.5*w)**2)
        np.testing.assert_allclose(timbre.frequency_group_descriptor(x),[expected]*24,rtol=1e-12,atol=1e-12)
        self.assertIsNone(timbre.harmonic_envelope(np.zeros(16000),16000,220))

    def test_legacy_vocal_windows_tone_and_cancellation(self):
        x=chord(16000,[57],1);a=np.column_stack([x,x]);b=np.column_stack([x,-x])
        rows,d,valid=vocal_windows.observe(np.concatenate([a,b]),16000)
        self.assertEqual(valid.tolist(),[True,False]);self.assertIsNone(rows[1]['f0'])
        self.assertGreater(np.linalg.norm(d[0]),0);self.assertFalse(d[1].any())

    def test_actual_audio_to_contour_and_source_clock(self):
        r=44100;x=chord(r,[57],1);x[:r//4]=0
        raw=np.concatenate([x,np.zeros(r,dtype='<f4'),chord(r,[69],1)])
        a,_=resampling.resample_pcm(raw[:,None],r,16000)
        rows,d,pv,dv=vocal_frames.observe(a,16000)
        self.assertEqual(pv.tolist(),[True,False,True]);self.assertEqual(dv.tolist(),[True,False,True])
        self.assertGreater(np.linalg.norm(d[0]),0)
        z=vocal_contour.summarize(rows)
        self.assertEqual([v['midi'] for v in z['notes']],[57,69])
        for v in z['notes']:
            lo,hi=vocal_frames.native_support(v['interval'],0,len(raw),r)
            self.assertTrue(0<=lo<hi<=len(raw))
            self.assertTrue(hi<=r or lo>=2*r)
        print('AUDIO_TO_NOTES',[(v['midi'],v['interval']) for v in z['notes']])


if __name__=='__main__':unittest.main(verbosity=2)
