import unittest
from unittest.mock import patch
import numpy as np
from scipy import signal
import library as a

def tone(f=300,n=24000,amp=.2):return (amp*np.sin(2*np.pi*f*np.arange(n)/48000)).astype('f4')
def rmse(x,y):return float(np.sqrt(np.mean((x.astype(float)-y)**2)))
def freq(x):
    v=x[len(x)//4:3*len(x)//4];z=abs(np.fft.rfft(v*np.hanning(len(v)),n=262144));return float(np.argmax(z)*48000/262144)
def mag(x,f):
    v=x[len(x)//4:3*len(x)//4].astype(float);t=np.arange(len(v))/48000;return float(2*abs(np.mean(v*np.exp(-2j*np.pi*f*t))))
def aligned_rmse(y,target,limit=4096):
    # Evaluation-only bounded lag search. Never used to alter algorithm output.
    y=y.astype(float);target=target.astype(float);c=signal.correlate(y,target,method='fft');lags=signal.correlation_lags(len(y),len(target));ok=abs(lags)<=limit;lag=int(lags[ok][np.argmax(c[ok])]);n=min(len(y)-max(lag,0),len(target)-max(-lag,0));b=min(2048,n//5);s=max(lag,0)+b;t=max(-lag,0)+b;return rmse(y[s:s+n-2*b],target[t:t+n-2*b]),lag

def noise_fixture(n=24000,seed=31):
    rng=np.random.default_rng(seed);t=np.arange(n)/48000;x=(.18*np.sin(2*np.pi*(180*t+80*t*t))+.06*np.sin(2*np.pi*730*t)).astype('f4');return x,(x+.035*rng.normal(size=n)).astype('f4')

class LibraryTests(unittest.TestCase):
    def result(self,x,r,length=None):
        self.assertEqual(r.status,'RENDERED',r);self.assertEqual(len(r.audio),len(x) if length is None else length);self.assertEqual(r.audio.dtype,np.float32);self.assertTrue(np.isfinite(r.audio).all());self.assertLessEqual(np.max(abs(r.audio)),1);self.assertFalse(np.shares_memory(r.audio,x))
    def observe(self,x,r):
        self.assertEqual(r.status,'OBSERVED',r);np.testing.assert_array_equal(r.audio,x);self.assertFalse(np.shares_memory(r.audio,x))
    def test_rubberband_pitch(self):
        x=tone(n=48000);r=a.rubberband_pitch(x,100);self.result(x,r);self.assertLess(abs(freq(r.audio)-300*2**(100/1200)),1.5);self.assertEqual(r.detail['alignment'],'UNVERIFIED')
    def test_rubberband_tempo(self):
        x=tone(n=48000);r=a.rubberband_tempo(x,1.15);self.result(x,r,round(len(x)/1.15));self.assertLess(abs(freq(r.audio)-300),3.0)
    def test_fft_noise(self):
        x,y=noise_fixture();r=a.fft_noise_reduce(y,-30,18);self.result(y,r);self.assertGreater(rmse(y,r.audio),.001);err,lag=aligned_rmse(r.audio,x);self.assertTrue(np.isfinite(err));self.assertLessEqual(abs(lag),4096)
    def test_wavelet(self):
        x,y=noise_fixture();r=a.wavelet_noise_reduce(y,.035,85);self.result(y,r);self.assertLess(rmse(r.audio,x),rmse(y,x));self.assertGreater(rmse(y,r.audio),.001)
    def test_nonlocal(self):
        x,y=noise_fixture();r=a.nonlocal_noise_reduce(y,.1);self.result(y,r);self.assertGreater(rmse(y,r.audio),.001);err,lag=aligned_rmse(r.audio,x);self.assertTrue(np.isfinite(err))
    def test_declick(self):
        x=tone(n=24000);y=x.copy();y[12000:12002]=.8;r=a.ffmpeg_declick(y);self.result(y,r);self.assertLess(aligned_rmse(r.audio,x)[0],rmse(y,x));self.assertNotEqual(r.audio.tobytes(),y.tobytes())
    def test_declip(self):
        x=tone(n=12000,amp=.3);y=np.clip(x,-.22,.22);r=a.ffmpeg_declip(y);self.result(y,r);self.assertTrue(np.isfinite(aligned_rmse(r.audio,x)[0]));self.assertGreater(rmse(y,r.audio),1e-5)
    def test_limiter(self):
        x=tone(n=24000,amp=.75);r=a.ffmpeg_sample_limit(x,-6);self.result(x,r);self.assertLessEqual(np.max(abs(r.audio)),10**(-6/20)+1e-6);self.assertGreater(rmse(x,r.audio),.02)
    def test_deess(self):
        x=tone(300)+tone(8000,amp=.3);r=a.ffmpeg_deess(x);self.result(x,r);self.assertLess(mag(r.audio,8000),mag(x,8000)*.9)
    def test_tilt(self):
        x=tone(300,amp=.08)+tone(8000,amp=.08);r=a.ffmpeg_tilt(x,1500,6);self.result(x,r);self.assertLess(mag(r.audio,8000)/mag(r.audio,300),mag(x,8000)/mag(x,300)*.7)
    def test_pole(self):
        rng=np.random.default_rng(31);v=rng.normal(size=24000)*.0002;rho=np.exp(-np.pi*180/48000);den=[1,-2*rho*np.cos(2*np.pi*900/48000),rho*rho];x=signal.lfilter([1],den,v).astype('f4');r=a.pole_bandwidth(x);self.result(x,r);rho2=np.exp(-np.pi*270/48000);truth=signal.lfilter([1],[1,-2*rho2*np.cos(2*np.pi*900/48000),rho2*rho2],v);self.assertLess(rmse(r.audio,truth),1e-6)
    def test_flatness(self):
        x=tone();noise=(np.random.default_rng(31).normal(size=len(x))*.08).astype('f4');r=a.spectral_flatness(x);q=a.spectral_flatness(noise);self.observe(x,r);self.observe(noise,q);self.assertLess(r.detail['flatness'],.01);self.assertGreater(q.detail['flatness'],.8)
    def test_contrast(self):
        x=tone(800)+tone(820,amp=.1);r=a.subband_contrast(x);self.observe(x,r);self.assertEqual(len(r.detail['contrast_db']),6);self.assertGreater(r.detail['contrast_db'][1],10)
    def test_beat(self):
        x=tone(n=96000);v=np.zeros(200);v[10::50]=1;r=a.beat_path(x,v,50);self.observe(x,r);self.assertEqual(r.detail['frames'],[480*k for k in (10,60,110,160)])
    def test_whitened(self):
        x=np.zeros(48000,'f4');rng=np.random.default_rng(31);x[12000:14400]=rng.normal(size=2400)*.08;x[30000:32400]=rng.normal(size=2400)*.08;r=a.whitened_flux(x,.12);self.observe(x,r);self.assertTrue(all(any(abs(k-j)<=1024 for k in r.detail['frames']) for j in (12000,30000)),r.detail)
    def test_rotate(self):
        x=np.stack([tone(300),tone(500)],axis=1);r=a.stereo_rotate(x,25);self.result(x,r);np.testing.assert_allclose(np.sum(r.audio.astype(float)**2,axis=1),np.sum(x.astype(float)**2,axis=1),atol=1e-8);v=a.stereo_rotate(r.audio,-25);np.testing.assert_allclose(v.audio,x,atol=3e-8)
    def test_peak(self):
        x=(.8*np.sin(np.pi/2*np.arange(24000)+np.pi/4)).astype('f4');r=a.interpolated_peak(x,8);self.observe(x,r);self.assertGreater(r.detail['grid_peak'],r.detail['sample_peak']*1.25)
    def test_expander(self):
        x=tone(100,amp=.15)+tone(8000,amp=.008);r=a.band_expander(x,3500,-30,2);self.result(x,r);self.assertLess(mag(r.audio,8000),mag(x,8000)*.7);self.assertGreater(mag(r.audio,100),mag(x,100)*.9)
    def test_coherence(self):
        x=(np.random.default_rng(32).normal(size=24000)*.08).astype('f4');ref=x.copy();r=a.reference_coherence(x,ref);self.observe(x,r);self.assertTrue(all(v>.999 for v in r.detail['coherence']));other=(np.random.default_rng(33).normal(size=len(x))*.08).astype('f4');q=a.reference_coherence(x,other);self.assertLess(max(q.detail['coherence']),.2)
    def test_pchip(self):
        x=tone(150);y=x.copy();y[12010:12018]=0;r=a.pchip_gap(y,12010,12018);self.result(y,r);self.assertLess(rmse(r.audio[12010:12018],x[12010:12018]),rmse(y[12010:12018],x[12010:12018])*.1);np.testing.assert_array_equal(r.audio[:12010],y[:12010]);np.testing.assert_array_equal(r.audio[12018:],y[12018:])
    def test_missing_dependency_and_invalid(self):
        x=tone();with_missing=None
        with patch('library.shutil.which',return_value=None):with_missing=a.rubberband_pitch(x)
        self.assertEqual(with_missing.status,'ABSTAIN');np.testing.assert_array_equal(with_missing.audio,x)
        for f,args in [(a.pchip_gap,(x,12000,12040)),(a.interpolated_peak,(x,5)),(a.beat_path,(x,[1,2],50)),(a.ffmpeg_sample_limit,(x,0)),(a.stereo_rotate,(x,5))]:
            with self.assertRaises(ValueError):f(*args)
    def test_window_spectra_equivalence(self):
        from scipy import fft
        x=np.random.default_rng(41).normal(size=48013).astype("f4")*.08
        reference=abs(fft.rfft(np.lib.stride_tricks.sliding_window_view(x,1024)[::240]*np.hanning(1024),axis=1))
        np.testing.assert_array_equal(a._window_spectra(x),reference)
    def test_alignment_boundary(self):
        x,y=noise_fixture();r=a.fft_noise_reduce(y,-40,12);self.result(y,r);err,lag=aligned_rmse(r.audio,x);self.assertEqual(lag,1200);self.assertGreater(rmse(r.audio,x),rmse(y,x));self.assertLess(err,rmse(r.audio,x));self.assertEqual(r.detail["alignment"],"UNVERIFIED")
    def test_composition(self):
        x=tone(150,amp=.7);y=x.copy();y[12010:12018]=0;fixed=a.pchip_gap(y,12010,12018);r=a.ffmpeg_sample_limit(fixed.audio,-6);baseline=a.ffmpeg_sample_limit(y,-6);truth=a.ffmpeg_sample_limit(x,-6);self.result(y,r);self.assertLess(rmse(r.audio,truth.audio),rmse(baseline.audio,truth.audio));self.assertLessEqual(np.max(abs(r.audio)),10**(-6/20)+1e-6)

if __name__=='__main__':unittest.main()
