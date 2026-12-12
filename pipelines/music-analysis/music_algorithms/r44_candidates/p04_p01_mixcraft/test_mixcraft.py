import unittest
import numpy as np
from scipy import signal
import mixcraft as m
N=24000;T=np.arange(N)/48000

def tone(f,a=.12,phase=0):return (a*np.sin(2*np.pi*f*T+phase)).astype('f4')
def rmse(a,b):return float(np.sqrt(np.mean((a.astype(float)-b.astype(float))**2)))
def amp(x,f):return float(abs(np.sum(x.astype(float)*np.exp(-2j*np.pi*f*T)))*2/len(T))
def peak(x):return float(np.max(abs(x)))
def power(x):return float(np.mean(x.astype(float)**2))
ROWS={};NEG={}
class MixTests(unittest.TestCase):
    def record(self,name,r,negative,**metrics):
        self.assertIn(r.status,('RENDERED','OBSERVED'));self.assertTrue(np.isfinite(r.audio).all());self.assertEqual(len(r.audio),N);self.assertLessEqual(peak(r.audio),1)
        ROWS[name]=dict(status=r.status,frames=len(r.audio),channels=1 if r.audio.ndim==1 else r.audio.shape[1],**metrics);NEG[name]=negative
    def test_mix_gain_fit(self):
        a,b=tone(220),tone(510);target=(.6*a+1.4*b).astype('f4');r=m.mix_gain_fit([a,b],target);bad=m.mix_gain_fit([a,a],target);bad2=target.copy();bad2[14400:]*=-1;wrong=m.mix_gain_fit([a,b],bad2)
        self.assertEqual(r.status,'RENDERED');self.assertLess(rmse(r.audio,target),1e-7);self.assertEqual(bad.reason,'UNIDENTIFIABLE_STEMS');self.assertEqual(wrong.reason,'HELDOUT_MISMATCH');np.testing.assert_array_equal(wrong.audio,a);self.record('mix_gain_fit',r,dict(collinear=bad.reason,phase_reversal=wrong.reason),before=rmse(a+b,target),after=rmse(r.audio,target),gains=r.detail['gains'])
    def test_priority_peak_mix(self):
        a,b=tone(220,.45),tone(220,.5);r=m.priority_peak_mix(a,b,.7);bad=m.priority_peak_mix(a,b,.3);self.assertLessEqual(peak(r.audio),.7000001);self.assertEqual(bad.reason,'FOREGROUND_EXCEEDS_CEILING');expected=np.concatenate([(a[i:i+960].astype(float)+b[i:i+960].astype(float)*min(1,(.7-.45*float(np.max(abs(b[i:i+960])))/.5)/float(np.max(abs(b[i:i+960]))))) for i in range(0,N,960)]);self.assertLess(rmse(r.audio,expected),1e-7);self.record('priority_peak_mix',r,dict(lead_over_ceiling=bad.reason),before=peak(a+b),after=peak(r.audio),gain=r.detail['gains'][0])
    def test_priority_energy_mix(self):
        a,b=tone(200,.1),tone(200,.2);r=m.priority_energy_mix(a,b,.12,2400);bad=m.priority_energy_mix(a,b,.04);self.assertAlmostEqual(power(r.audio)**.5,.12,places=6);self.assertEqual(bad.reason,'FOREGROUND_EXCEEDS_ENERGY');self.record('priority_energy_mix',r,dict(lead_over_rms=bad.reason),before=power(a+b)**.5,after=power(r.audio)**.5,gain=r.detail['gains'][0])
    def test_spectral_carve(self):
        a=tone(375)+tone(3000);key=tone(375,.35);r=m.spectral_carve(a,key,2,18,1024);bad=m.spectral_carve(a,np.zeros_like(a));wrong=m.spectral_carve(a,tone(3000,.35),2,18,1024);self.assertLess(amp(r.audio,375),.06);self.assertGreater(amp(r.audio,3000),.11);self.assertEqual(bad.reason,'SILENT_KEY');self.record('spectral_carve',r,dict(silent=bad.reason,wrong_key_wanted_high=amp(wrong.audio,3000)),low_before=amp(a,375),low_after=amp(r.audio,375),high_after=amp(r.audio,3000))
    def test_stereo_correlation_guard(self):
        a,b=tone(200,.08),tone(400,.2);x=np.c_[a+b,a-b];r=m.stereo_correlation_guard(x,.5);bad=m.stereo_correlation_guard(np.c_[b,-b],.5);self.assertLess(rmse(r.audio.mean(1),a),1e-7);corr=float(np.sum(r.audio[:,0]*r.audio[:,1])/np.sqrt(np.sum(r.audio[:,0]**2)*np.sum(r.audio[:,1]**2)));self.assertGreaterEqual(corr,.49999);self.assertEqual(bad.reason,'SIDE_ONLY_BLOCK');np.testing.assert_array_equal(bad.audio,np.c_[b,-b]);self.record('stereo_correlation_guard',r,dict(antiphase_refusal=bad.reason),corr_before=float(np.corrcoef(x.T)[0,1]),corr_after=corr,mid_rmse=rmse(r.audio.mean(1),a))
    def test_itd_ild_pan(self):
        x=tone(220);r=m.itd_ild_pan(x,1,24,6);bad=m.itd_ild_pan(tone(1000),1,24,0);np.testing.assert_array_equal(r.audio[:,1],x);np.testing.assert_allclose(r.audio[24:,0],x[:-24]*10**(-6/20),atol=1e-8);self.assertLess(power(bad.audio.mean(1)),power(tone(1000))*.01);self.record('itd_ild_pan',r,dict(mono_cancellation_rms=power(bad.audio.mean(1))**.5),delay=r.detail['far_delay'],far_gain=r.detail['far_gain'])
    def test_band_pan(self):
        x=tone(250)+tone(4000);r=m.band_pan(x,1200,-1,1);bad=m.band_pan(tone(1200),1200,-1,1);self.assertGreater(amp(r.audio[:,0],250),.115);self.assertGreater(amp(r.audio[:,1],4000),.115);self.assertLess(amp(r.audio[:,0],4000),.002);self.record('band_pan',r,dict(crossover_both_channels=[amp(bad.audio[:,i],1200) for i in range(2)]),left_low=amp(r.audio[:,0],250),right_high=amp(r.audio[:,1],4000),left_high=amp(r.audio[:,0],4000))
    def test_moving_pan(self):
        x=tone(220);r=m.moving_pan(x,[0,N-1],[-1,1]);self.assertLess(np.max(abs(np.sum(r.audio.astype(float)**2,axis=1)-x.astype(float)**2)),1e-8)
        with self.assertRaises(ValueError):m.moving_pan(x,[0,N-1,N-1],[-1,0,1])
        self.record('moving_pan',r,dict(repeated_knot='rejected',mono_gain_varies=True),power_delta=float(np.max(abs(np.sum(r.audio.astype(float)**2,axis=1)-x.astype(float)**2))))
    def test_principal_mono(self):
        a=tone(200);x=np.c_[a,-a];r=m.principal_mono(x);bad=m.principal_mono(np.c_[tone(200),tone(400)]);lost=m.principal_mono(np.c_[a,tone(400,.01)]);self.assertAlmostEqual(power(r.audio),power(a),places=7);self.assertEqual(bad.reason,'AMBIGUOUS_PRINCIPAL_AXIS');self.record('principal_mono',r,dict(equal_eigenvalues=bad.reason,quiet_tone_output=amp(lost.audio,400)),ordinary_fold_power=power(x.mean(1)),after_power=power(r.audio),retained=r.detail['retained_power_fraction'])
    def test_covariance_color(self):
        x=np.c_[tone(200),tone(400,.08)];ref=(x@np.array([[1.2,.25],[.25,.8]])).astype('f4');r=m.covariance_color(x,ref);bad=m.covariance_color(np.c_[x[:,0],x[:,0]],ref);self.assertEqual(bad.reason,'SINGULAR_COVARIANCE');self.assertLess(rmse(r.audio,ref),1e-7);self.record('covariance_color',r,dict(rank_one=bad.reason),before=rmse(x,ref),after=rmse(r.audio,ref))
    def test_stereo_matrix_room(self):
        x=np.c_[tone(200),tone(400)];h=np.zeros((2,2,128));h[0,0,0]=.7;h[0,1,97]=.2;h[1,0,54]=.3;h[1,1,0]=.8;r=m.stereo_matrix_room(x,h,1);y=np.column_stack([sum(np.convolve(x[:,j],h[i,j])[:N] for j in range(2)) for i in range(2)]);self.assertLess(rmse(r.audio,y),1e-7)
        impulse=np.zeros_like(x);impulse[-1,1]=.5;bad=m.stereo_matrix_room(impulse,h,1);self.assertLess(peak(bad.audio[:,0]),1e-8);self.record('stereo_matrix_room',r,dict(delayed_tail_outside_output=True,late_cross_peak=peak(bad.audio[:,0])),matched_rmse=rmse(r.audio,y),cross_left_400=amp(r.audio[:,0],400))
    def test_channel_vocoder(self):
        c=tone(500)+tone(2500);u=tone(500,.2);r=m.channel_vocoder(c,u);bad=m.channel_vocoder(c,np.zeros_like(c));self.assertEqual(bad.reason,'NO_EXCITATION_OR_MODULATOR');self.assertGreater(amp(r.audio,500),5*amp(r.audio,2500));self.record('channel_vocoder',r,dict(silent=bad.reason,carrier_harmonics_not_identity=True),low=amp(r.audio,500),high=amp(r.audio,2500))
    def test_subharmonic_layer(self):
        x=tone(440);r=m.subharmonic_layer(x,np.full(N,440),.3);wrong=m.subharmonic_layer(x,np.full(N,600),.3);self.assertGreater(amp(r.audio,220),.03);self.assertGreater(amp(wrong.audio,300),.03);self.record('subharmonic_layer',r,dict(wrong_f0_generated_300=amp(wrong.audio,300)),new_220=amp(r.audio,220),old_440=amp(r.audio,440))
    def test_granular_texture(self):
        x=tone(200);r=m.granular_texture(x,[0,2400,4800,7200],960,480);self.assertGreater(peak(r.audio),.1);self.assertEqual(peak(r.audio[2400:]),0)
        with self.assertRaises(ValueError):m.granular_texture(x,[N-100,0],960,480)
        self.record('granular_texture',r,dict(uncovered_silence_frames=N-r.detail['covered_frames'],bad_grain='rejected'),coverage=r.detail['covered_frames'])
    def test_phase_diffuse(self):
        x=tone(200)+tone(450);r=m.phase_diffuse(x,.8,1);neutral=m.phase_diffuse(x,0,1);self.assertLess(rmse(neutral.audio,x),1e-8);self.assertLess(np.max(abs(abs(np.fft.rfft(r.audio.astype(float)))-abs(np.fft.rfft(x.astype(float))))),1e-4);self.assertGreater(rmse(r.audio,x),.01);self.record('phase_diffuse',r,dict(waveform_damage=rmse(r.audio,x)),magnitude_delta=float(np.max(abs(abs(np.fft.rfft(r.audio.astype(float)))-abs(np.fft.rfft(x.astype(float)))))))
    def test_spectral_freeze(self):
        x=tone(375);x[2048:]=0;r=m.spectral_freeze(x,0,1024);bad=m.spectral_freeze(x,4000,1024);self.assertEqual(bad.reason,'SILENT_FREEZE_FRAME');self.assertGreater(power(r.audio[4000:]),1e-4);self.record('spectral_freeze',r,dict(silent=bad.reason,sustain_not_original=True),tail_rms=power(r.audio[4000:])**.5,carrier=amp(r.audio,375))
    def test_harmonic_chroma(self):
        x=tone(261.6256)+tone(329.6276)+tone(391.9954);r=m.harmonic_chroma(x);bad=m.harmonic_chroma(np.zeros_like(x));c=np.array(r.detail['chroma']);self.assertEqual(set(np.argsort(c)[-3:]),{0,4,7});self.assertEqual(bad.reason,'NO_PEAKS');self.record('harmonic_chroma',r,dict(silent=bad.reason,harmonic_bias='unresolved'),triad_mass=float(c[[0,4,7]].sum()))
    def test_tuning_offset(self):
        x=tone(440);f=np.array([220,440,660,880])*2**(.17/12);r=m.tuning_offset(x,f,[1,1,0,1]);bad=m.tuning_offset(x,[440,440*2**(.5/12),880,880*2**(.5/12)],[1]*4);self.assertAlmostEqual(r.detail['cents'],17,places=8);self.assertEqual(bad.reason,'AMBIGUOUS_TUNING');self.record('tuning_offset',r,dict(mixed_tuning=bad.reason),cents=r.detail['cents'],concentration=r.detail['concentration'])
    def test_chord_template(self):
        x=tone(440);c=np.zeros(12);c[[0,4,7]]=1;r=m.chord_template(x,c);bad=m.chord_template(x,np.ones(12));self.assertEqual((r.detail['root'],r.detail['quality']),(0,'major'));self.assertEqual(bad.reason,'AMBIGUOUS_CHORD');self.record('chord_template',r,dict(flat=bad.reason,observations_not_bound_to_audio=True),score=r.detail['score'],margin=r.detail['margin'])
    def test_swing_targets(self):
        x=tone(440);r=m.swing_targets(x,[0,6000,12000,18000],[3900,10100,15900]);bad=m.swing_targets(x,[0,6000,12000],[3900,3950]);self.assertEqual(r.detail['targets'],[4000,10000,16000]);self.assertEqual(bad.reason,'GRID_COLLISION_OR_SHIFT_LIMIT');self.record('swing_targets',r,dict(collision=bad.reason),targets=r.detail['targets'],deltas=r.detail['deltas'])
    def test_composed_mix(self):
        a=tone(375,.25);b=tone(375,.35)+tone(3000,.25);c=m.spectral_carve(b,a,2,18,1024);r=m.priority_peak_mix(a,c.audio,.45,960);self.assertEqual(r.status,'RENDERED');self.assertLessEqual(peak(r.audio),.4500001);base=m.priority_peak_mix(a,b,.45,960);self.assertGreater(amp(r.audio-a,3000),amp(base.audio-a,3000));self.assertLess(amp(r.audio-a,375),amp(base.audio-a,375));self.assertLess(amp(r.audio-a,3000),amp(b,3000))
    def test_peak_vector_equivalence(self):
        rng=np.random.default_rng(31)
        for shape in ((24013,),(24013,2)):
            a=rng.uniform(-.4,.4,shape);b=rng.uniform(-.7,.7,shape);v,g=m._peak_mix_vector(a,b,.65,480);q,h=m._peak_mix_loop(a,b,.65,480);np.testing.assert_array_equal(v,q);np.testing.assert_array_equal(g,h)
    def test_validation(self):
        x=tone(440);with_error=x.copy();with_error[1]=np.nan
        for y in [with_error,x.astype(float),x[:100]]:
            with self.assertRaises(ValueError):m.phase_diffuse(y)
        with self.assertRaises(ValueError):m.priority_peak_mix(x,x,True)
    def test_peak_cross_term(self):
        a=tone(200,.3);r=m.priority_energy_mix(a,-a,.23);self.assertEqual(r.status,'RENDERED');self.assertLess(peak(r.audio),1e-8)
    def test_overflow(self):
        x=tone(200,.9);r=m.subharmonic_layer(x,np.full(N,200),.5);self.assertEqual(r.reason,'OUTPUT_RANGE');np.testing.assert_array_equal(r.audio,x)
if __name__=='__main__':unittest.main()
