import unittest, json
import numpy as np
from scipy import signal
import production as p
N=24000
T=np.arange(N)/48000

def tone(f=1000,a=.15,n=N):return (a*np.sin(2*np.pi*f*np.arange(n)/48000)).astype('f4')
def impulse(a=.3,i=100):
 x=np.zeros(N,'f4');x[i]=a;return x

def rms(x):return float(np.sqrt(np.mean(np.asarray(x,float)**2)))
def amp(x,f):
 t=np.arange(len(x))/48000;return float(2*abs(np.dot(x,np.exp(-2j*np.pi*f*t)))/len(x))
def diff(a,b):return rms(a.astype(float)-b)
ROWS={};NEG={}
class Tests(unittest.TestCase):
 def check(self,name,x,r,**metrics):
  self.assertEqual(r.status,'RENDERED',r.reason);self.assertEqual(r.audio.shape,x.shape);self.assertEqual(r.audio.dtype,np.float32);self.assertTrue(np.isfinite(r.audio).all());self.assertLessEqual(float(np.max(abs(r.audio))),1.);self.assertGreater(diff(x,r.audio),0.)
  ROWS[name]=dict(frames=len(x),input_rms=rms(x),output_rms=rms(r.audio),change_rmse=diff(x,r.audio),detail=r.detail,**metrics)
 def negative(self,name,reason,**m):NEG[name]=dict(reason=reason,**m)
 def test_convolution_room(self):
  x=impulse();h=np.zeros(2001);h[[0,500,2000]]=[.5,.25,-.1];r=p.convolution_room(x,h,1);y=signal.convolve(x.astype(float),h,method='direct')[:N];self.check('convolution_room',x,r,reference_rmse=diff(r.audio,y));self.assertLess(diff(r.audio,y),1e-8)
  q=p.convolution_room(impulse(i=N-10),h,1);self.assertEqual(np.count_nonzero(abs(q.audio)>1e-7),1);self.negative('convolution_room','tail beyond clip lost',visible_taps=int(np.count_nonzero(abs(q.audio)>1e-7)))
 def test_schroeder_room(self):
  x=impulse();r=p.schroeder_room(x,.65,1);self.check('schroeder_room',x,r,first_arrival=float(r.audio[100+1423]),tail_rms=rms(r.audio[5000:]));self.assertAlmostEqual(float(r.audio[1523]),.3*(1-.65)/4*.25,places=7);self.assertGreater(rms(r.audio[5000:]),0)
  q=p.schroeder_room(impulse(i=N-10),.65,1);self.assertEqual(rms(q.audio),0);self.negative('schroeder_room','short remaining clip truncates all wet sound',tail_rms=rms(q.audio))
 def test_fdn_room(self):
  x=impulse();r=p.fdn_room(x,.65,1);self.check('fdn_room',x,r,first_arrival=float(r.audio[1523]),tail_rms=rms(r.audio[5000:]));self.assertAlmostEqual(float(r.audio[1523]),.075,places=7);self.assertAlmostEqual(float(r.audio[1659]),-.075,places=7);self.assertGreater(rms(r.audio[5000:]),0)
  q=p.fdn_room(impulse(i=N-10),.65,1);self.assertEqual(rms(q.audio),0);self.negative('fdn_room','wet tail truncated',visible_rms=rms(q.audio))
 def test_chorus(self):
  x=tone(440);r=p.chorus(x,18,3,.7,1);idx=10000;d=48*(18+3*np.sin(2*np.pi*.7*T[idx]+np.arange(3)*2*np.pi/3));t=idx-d;j=np.floor(t).astype(int);expected=np.mean((1-(t-j))*x[j]+(t-j)*x[j+1]);self.check('chorus',x,r,sample_error=abs(float(r.audio[idx])-expected));self.assertAlmostEqual(float(r.audio[idx]),expected,places=7);self.assertEqual(rms(r.audio[:400]),0);self.negative('chorus','zero startup history',lost_start_frames=400)
 def test_flanger(self):
  x=impulse(i=0);r=p.flanger(x,3,.1,.7,.45,1);self.check('flanger',x,r,first_echo_peak=float(np.max(abs(r.audio[:200]))),second_echo_peak=float(np.max(abs(r.audio[250:350]))));self.assertGreater(np.max(abs(r.audio[250:350])),.02);self.assertGreater(np.max(abs(r.audio[130:160])),.1);self.assertEqual(r.audio[0],0);self.negative('flanger','wet-only signal delays initial attack',initial=float(r.audio[0]))
 def test_phaser(self):
  x=impulse(i=0);r=p.phaser(x,.6,250,2200,1);f=np.sqrt(250*2200);v=np.tan(np.pi*f/48000);a=(v-1)/(v+1);self.check('phaser',x,r,first_sample=float(r.audio[0]),first_expected=.3*a**4);self.assertAlmostEqual(float(r.audio[0]),.3*a**4,places=6);self.assertLess(float(r.audio[0]),.3);self.negative('phaser','phase modulation alters impulse waveform',peak=float(np.max(abs(r.audio))))
 def test_pingpong_delay(self):
  x=np.c_[impulse(),np.zeros(N,'f4')];r=p.pingpong_delay(x,2400,.5,1);self.check('pingpong_delay',x,r,first_right=float(r.audio[2500,1]),second_left=float(r.audio[4900,0]));self.assertAlmostEqual(float(r.audio[2500,1]),.3,places=6);self.assertAlmostEqual(float(r.audio[4900,0]),.15,places=6);self.assertEqual(float(r.audio[2500,0]),0);self.negative('pingpong_delay','wet-only relocates channel and time',source_sample=float(r.audio[100,0]))
 def test_ducked_multitap_echo(self):
  x=impulse();r=p.ducked_multitap_echo(x,[(1000,.5),(2400,-.25)],1,.05,12,480);self.check('ducked_multitap_echo',x,r,first=float(r.audio[1100]),second=float(r.audio[2500]));self.assertAlmostEqual(float(r.audio[1100]),.15,places=7);self.assertAlmostEqual(float(r.audio[2500]),-.075,places=7);self.assertEqual(float(r.audio[100]),0)
  y=x.copy();y[600:2000]=.1;q=p.ducked_multitap_echo(y,[(1000,.5)],1,.05,12,480);self.assertAlmostEqual(float(q.audio[1100]),.15*10**(-12/20),places=7);self.assertLess(q.detail['minimum_wet_gain'],.3);self.negative('ducked_multitap_echo','dry activity suppresses wanted echoes; wet-only relocates dry event',active_echo=float(q.audio[1100]),quiet_echo=float(r.audio[1100]))
 def test_frequency_shift(self):
  x=tone(400);r=p.frequency_shift(x,100);target=tone(500);self.check('frequency_shift',x,r,reference_rmse=diff(r.audio,target));self.assertLess(diff(r.audio,target),1e-7);self.assertAlmostEqual(amp(r.audio,500),.15,places=6)
  q=p.frequency_shift(tone(50),-100);self.negative('frequency_shift','negative translated frequency folds for real output',folded_amplitude=amp(q.audio,50));self.assertGreater(amp(q.audio,50),.14)
 def test_ring_mod(self):
  x=tone(400);r=p.ring_mod(x,100,1);self.check('ring_mod',x,r,lower=amp(r.audio,300),upper=amp(r.audio,500));self.assertAlmostEqual(amp(r.audio,300),.075,places=6);self.assertAlmostEqual(amp(r.audio,500),.075,places=6);self.assertLess(amp(r.audio,400),1e-7);self.negative('ring_mod','wanted carrier removed at full wet',carrier=amp(r.audio,400))
 def test_harmonic_exciter(self):
  x=tone(4000,.2);r=p.harmonic_exciter(x,2500,3,.35);self.check('harmonic_exciter',x,r,second_harmonic=amp(r.audio[12000:],8000));self.assertGreater(amp(r.audio[12000:],8000),.001);self.negative('harmonic_exciter','not transparent; high fundamental changes',fundamental=amp(r.audio[12000:],4000))
 def test_asymmetric_waveshape(self):
  x=tone(1000,.3);r=p.asymmetric_waveshape(x,3,.4,1);self.check('asymmetric_waveshape',x,r,second_harmonic=amp(r.audio[12000:],2000),mean=float(np.mean(r.audio,dtype=float)));self.assertGreater(amp(r.audio[12000:],2000),.02);self.assertLess(abs(np.mean(r.audio,dtype=float)),1e-4);self.negative('asymmetric_waveshape','wanted harmonic coloration not transparent',third=amp(r.audio[12000:],3000))
 def test_midside_eq(self):
  m=tone(1000,.1);s=tone(1000,.05);x=np.c_[m+s,m-s];r=p.midside_eq(x,1000,1,0,6);mid=r.audio.mean(axis=1);side=(r.audio[:,0]-r.audio[:,1])/2;self.check('midside_eq',x,r,mid=amp(mid[12000:],1000),side=amp(side[12000:],1000));self.assertLess(diff(mid,m),1e-8);self.assertAlmostEqual(amp(side[12000:],1000),.05*10**(.3),places=5);self.negative('midside_eq','side boost changes stereo width, peak may increase',peak=float(np.max(abs(r.audio))))
 def test_phase_peak_reduce(self):
  x=impulse();r=p.phase_peak_reduce(x);self.check('phase_peak_reduce',x,r,peak_before=float(np.max(abs(x))),peak_after=float(np.max(abs(r.audio))));self.assertLess(np.max(abs(r.audio)),np.max(abs(x)));self.assertGreater(diff(x,r.audio),.001);self.negative('phase_peak_reduce','reduced sample peak not waveform preservation',rmse=diff(x,r.audio));q=p.phase_peak_reduce(np.zeros(N,'f4'));self.assertEqual(q.status,'IDENTITY')
 def test_resonance_suppress(self):
  x=tone(3000);r=p.resonance_suppress(x,12,12,1024);self.check('resonance_suppress',x,r,band_before=amp(x[12000:],3000),band_after=amp(r.audio[12000:],3000));self.assertLess(amp(r.audio[12000:],3000),.07);self.negative('resonance_suppress','intentional isolated note also suppressed',wanted_after=amp(r.audio[12000:],3000))
 def test_tpdf_dither(self):
  x=tone(440,.003);r=p.tpdf_dither(x,8,42);self.check('tpdf_dither',x,r,error_rms=diff(x,r.audio));self.assertTrue(np.all(r.audio*128==np.round(r.audio*128)));self.assertTrue(np.array_equal(r.audio,p.tpdf_dither(x,8,42).audio));q=p.tpdf_dither(np.zeros(N,'f4'),8,42);self.assertGreater(rms(q.audio),0);self.negative('tpdf_dither','dither adds noise to silence',silent_rms=rms(q.audio))
 def test_shaped_dither(self):
  x=tone(440,.003);r=p.shaped_dither(x,8,42,.8);q=p.tpdf_dither(x,8,42);f,a=signal.welch(r.audio-x,48000,nperseg=1024);_,b=signal.welch(q.audio-x,48000,nperseg=1024);low=float(np.sum(a[f<3000])/np.sum(b[f<3000]));high=float(np.sum(a[f>15000])/np.sum(b[f>15000]));self.check('shaped_dither',x,r,low_power_ratio=low,high_power_ratio=high);self.assertLess(low,.5);self.assertGreater(high,1.5);self.assertTrue(np.all(r.audio*128==np.round(r.audio*128)));self.negative('shaped_dither','high-band error increases',high_power_ratio=high)
 def test_loudnorm_two_pass(self):
  x=tone(1000,.08,96000);r=p.loudnorm_two_pass(x,-18,-2,7);self.check('loudnorm_two_pass',x,r);self.assertLess(abs(float(r.detail['render']['output_i'])+18),.2);q=p.loudnorm_two_pass(np.zeros(24000,'f4'));self.assertEqual(q.status,'ABSTAIN');self.negative('loudnorm_two_pass','silence unmeasurable',status=q.status,reason_code=q.reason)
 def test_spectral_transient_shape(self):
  x=tone(300,.03);x[8000:8500]+=tone(3000,.2,n=500);r=p.spectral_transient_shape(x,-.5,1024);self.check('spectral_transient_shape',x,r,attack_before=rms(x[8000:8500]),attack_after=rms(r.audio[8000:8500]));self.assertLess(rms(r.audio[8000:8500]),rms(x[8000:8500]));self.negative('spectral_transient_shape','desired attack attenuated, not event recognition',gain_min=r.detail['gain_min'])
 def test_oversampled_domain_limit(self):
  x=tone(12000,.9);r=p.oversampled_domain_limit(x,.5,120,480);self.check('oversampled_domain_limit',x,r,base_peak_before=float(np.max(abs(x))),base_peak_after=float(np.max(abs(r.audio))));self.assertLessEqual(r.detail['grid_peak'],.5);self.assertLess(np.max(abs(r.audio)),.5);self.negative('oversampled_domain_limit','resampling and limiter alter waveform, finite-grid only',rmse=diff(x,r.audio))
 def test_contract(self):
  for x in [np.zeros(N),np.full(N,np.nan,'f4'),np.ones(100,'f4')]:
   with self.assertRaises(ValueError):p.frequency_shift(x)
  with self.assertRaises(ValueError):p.pingpong_delay(tone())
  with self.assertRaises(ValueError):p.ducked_multitap_echo(tone(),[(100,.5),(50,.5)])
  with self.assertRaises(ValueError):p.flanger(tone(),feedback=.95)
 def test_overflow(self):
  x=np.full(N,.95,'f4');r=p.convolution_room(x,[1,1],1);self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(x,r.audio)
 def test_signed_grid_guard(self):
  x=np.full(N,.999,'f4')
  for fn in (p.tpdf_dither,p.shaped_dither):
   r=fn(x,8,42);self.assertEqual(r.status,'ABSTAIN');self.assertEqual(r.reason,'SIGNED_GRID_OVERFLOW');np.testing.assert_array_equal(x,r.audio)
 def test_stereo_limiter_and_bypass(self):
  x=tone(12000,.9);v=np.c_[x,x*.4];r=p.oversampled_domain_limit(v,.5,120,480);self.assertEqual(r.status,'RENDERED');self.assertLessEqual(r.detail['grid_peak'],.5);self.assertLess(diff(r.audio[:,0]*.4,r.audio[:,1]),1e-7)
  z=v*.1;q=p.oversampled_domain_limit(z,.5,120,480);self.assertEqual(q.status,'IDENTITY');np.testing.assert_array_equal(z,q.audio)
 def test_loudnorm_target_refusal(self):
  x=tone(1000,.005,96000);x[12000]=.99;r=p.loudnorm_two_pass(x,-14,-2,7);self.assertEqual(r.status,'ABSTAIN');self.assertIn(r.reason,('DYNAMIC_FALLBACK','TARGET_UNMET'));np.testing.assert_array_equal(x,r.audio)
  if r.reason=='TARGET_UNMET':self.assertGreater(abs(float(r.detail['render']['output_i'])+14),.2)
 def test_combination(self):
  x=impulse(.4);h=np.zeros(1001);h[[0,1000]]=[1.,.8];r=p.convolution_room(x,h,1);s=p.oversampled_domain_limit(r.audio,.25,120,480);self.assertEqual(s.status,'RENDERED');self.assertLessEqual(s.detail['grid_peak'],.25);self.assertGreater(diff(r.audio,s.audio),.0001)

if __name__=='__main__':unittest.main()
