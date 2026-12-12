import unittest
import numpy as np
from scipy import signal
from mature import *
from mature import _ffmpeg, _slew_kernel
ROWS={};NEG={}
def tone(f=200,n=48000,a=.2):return (a*np.sin(2*np.pi*f*np.arange(n)/SR)).astype(np.float32)
def noise(seed=30,n=48000,a=.04):return np.random.default_rng(seed).normal(0,a,n).astype(np.float32)
def rmse(a,b):return float(np.sqrt(np.mean((a.astype(float)-b.astype(float))**2)))
def amp(x,f):return float(abs(2*np.mean(x*np.exp(-2j*np.pi*f*np.arange(len(x))/SR))))
def db(a,b):return float(20*np.log10(max(a,1e-15)/max(b,1e-15)))
def frequency(x):
    v=x[4800:-4800];return float(np.argmax(abs(np.fft.rfft(v*np.hanning(len(v)),n=192000)))*SR/192000)
def ref_fixture(seed=30):
    q=noise(seed,a=.1);clean=tone(173);clean[:12000]=0;dist=signal.lfilter([.5,-.2,.1],[1],q).astype(np.float32);return clean,q,clean+dist
class Tests(unittest.TestCase):
    def test_amdf(self):
        rr=[]
        for f in (125,200,320):
            x=tone(f)+tone(2*f,a=.06);r=amdf_pitch(x);self.assertEqual(r.status,'OBSERVED');self.assertLess(abs(r.detail['f0']-f),2);np.testing.assert_array_equal(r.audio,x);rr.append({'truth':f,**r.detail})
        ROWS['amdf_pitch']=rr;NEG['amdf_pitch']=amdf_pitch(noise()).status;self.assertEqual(NEG['amdf_pitch'],'ABSTAIN')
    def test_pitch(self):
        rr=[]
        for c in (-200,100,200):
            x=tone(300,n=96000);r=ffmpeg_pitch(x,c);self.assertEqual(r.status,'RENDERED');self.assertEqual(len(r.audio),len(x));f=frequency(r.audio);self.assertLess(abs(f-300*2**(c/1200)),2);rr.append({'cents':c,'hz':f,'target_hz':300*2**(c/1200),**r.detail})
        ROWS['ffmpeg_pitch']=rr;NEG['ffmpeg_pitch']={'tail_adjustments':[r['tail_adjustment'] for r in rr],'not_formant_preserving':True}
        with self.assertRaises(ValueError):ffmpeg_pitch(x,400)
    def test_shape(self):
        rr=[]
        for f in (300,1000,5000):
            x=tone(f);r=spectral_shape(x);self.assertLess(abs(r.detail['centroid']-f),2);np.testing.assert_array_equal(r.audio,x);rr.append({'truth':f,**r.detail})
        ROWS['spectral_shape']=rr;NEG['spectral_shape']=spectral_shape(np.zeros(48000,np.float32)).status
    def test_preemphasis(self):
        rr=[]
        for a in (.5,.7,.9):
            x=tone(300)+tone(8000,a=.1);r=preemphasis(x,a);lo=db(amp(r.audio[4800:],300),amp(x[4800:],300));hi=db(amp(r.audio[4800:],8000),amp(x[4800:],8000));self.assertAlmostEqual(hi-lo,db(abs(1-a*np.exp(-2j*np.pi*8000/SR)),abs(1-a*np.exp(-2j*np.pi*300/SR))),places=5);rr.append({'coefficient':a,'low_db':lo,'high_db':hi})
        ROWS['preemphasis']=rr;NEG['preemphasis']={'wanted_low_db':rr[-1]['low_db']}
    def test_hnr(self):
        x=tone();rr=[]
        for a in (.01,.05,.1):
            r=periodicity_hnr(x+noise(a=a));rr.append({'noise_rms':a,**r.detail});self.assertEqual(r.status,'OBSERVED')
        self.assertGreater(rr[0]['hnr_db'],rr[-1]['hnr_db']);ROWS['periodicity_hnr']=rr;NEG['periodicity_hnr']=periodicity_hnr(x,120).detail
    def test_tempo(self):
        rr=[]
        for a in (.85,1.1,1.25):
            x=tone(300,n=96000);r=ffmpeg_tempo(x,a);self.assertEqual(r.status,'RENDERED');self.assertEqual(len(r.audio),round(len(x)/a));f=frequency(r.audio);self.assertLess(abs(f-300),2);rr.append({'ratio':a,'frames':len(r.audio),'hz':f,**r.detail})
        ROWS['ffmpeg_tempo']=rr;NEG['ffmpeg_tempo']={'tail_adjustments':[r['tail_adjustment'] for r in rr],'not_anchor_preserving':True}
    def test_complex(self):
        rr=[]
        for s in (12000,24000,36000):
            x=np.zeros(48000,np.float32);x[s:]=tone(400,n=len(x)-s);r=complex_onset(x,.3);d=min(abs(k-s) for k in r.detail['frames']);self.assertLessEqual(d,1024);np.testing.assert_array_equal(r.audio,x);rr.append({'truth':s,'nearest_error':d,'proposals':r.detail['frames']})
        ROWS['complex_onset']=rr;x=tone(400);x[24000:]*=2;NEG['complex_onset']=complex_onset(x,.2).detail
    def test_pause(self):
        rr=[];x=tone(200)
        for n in (480,2400,4800):
            r=insert_pause(x,24000,n,240);self.assertEqual(len(r.audio),len(x)+n);self.assertEqual(np.max(abs(r.audio[24000:24000+n])),0);np.testing.assert_array_equal(r.audio[:23760],x[:23760]);np.testing.assert_array_equal(r.audio[24240+n:],x[24240:]);rr.append({'length':len(r.audio),**r.detail})
        ROWS['insert_pause']=rr;NEG['insert_pause']={'modified_adjacent_frames':480,'not_exact_inside_fades':True}
    def test_beat(self):
        x=tone(n=96000);rr=[]
        for p,j in ((40,5),(50,13),(60,23)):
            v=np.zeros(200);v[j::p]=1;r=beat_phase(x,v,p);self.assertEqual(r.detail['phase'],j);np.testing.assert_array_equal(r.audio,x);rr.append({'truth':j,**r.detail})
        ROWS['beat_phase']=rr;NEG['beat_phase']=beat_phase(x,np.ones(200),50).status
    def test_biquad(self):
        rr=[]
        for g in (-9,-6,3):
            x=tone(1000)+tone(8000,a=.1);r=biquad_peaking(x,1000,2,g);m=db(amp(r.audio[4800:],1000),amp(x[4800:],1000));other=db(amp(r.audio[4800:],8000),amp(x[4800:],8000));self.assertLess(abs(m-g),.01);rr.append({'target_db':g,'measured_db':m,'other_db':other})
        ROWS['biquad_peaking']=rr;NEG['biquad_peaking']={'causal_impulse_peak_index':int(np.argmax(abs(biquad_peaking(np.r_[np.float32(.3),np.zeros(47999,np.float32)],1000,2,-9).audio)))}
    def test_butter(self):
        rr=[]
        for kind in ('highpass','lowpass'):
            x=tone(100)+tone(4000);r=butter_pass(x,1000,kind,4);lo=db(amp(r.audio[4800:],100),amp(x[4800:],100));hi=db(amp(r.audio[4800:],4000),amp(x[4800:],4000));self.assertGreater(hi-lo if kind=='highpass' else lo-hi,40);rr.append({'kind':kind,'low_db':lo,'high_db':hi})
        ROWS['butter_pass']=rr;NEG['butter_pass']={'wanted_low_removed_db':rr[0]['low_db']}
    def test_compress(self):
        rr=[]
        for a in (.15,.3,.6):
            x=tone(500,a=a);r=sample_envelope_compress(x,-24,4);d=db(np.std(r.audio[24000:].astype(float)),np.std(x[24000:].astype(float)));self.assertLess(d,-2);rr.append({'amplitude':a,'steady_db':d,**r.detail})
        ROWS['sample_envelope_compress']=rr;x=np.zeros(48000,np.float32);x[12000]=.9;NEG['sample_envelope_compress']={'impulse_peak':float(np.max(abs(sample_envelope_compress(x).audio)))}
    def test_slew(self):
        rr=[];x=tone(200,n=96000);g=np.zeros(len(x));g[24000:]=-12
        for speed in (12,30,60):
            r=slew_gain(x,g,speed);self.assertLessEqual(r.detail['max_slew'],speed+1e-7);self.assertLess(abs(db(np.std(r.audio[-12000:].astype(float)),np.std(x[-12000:].astype(float)))+12),.01);rr.append({'speed':speed,**r.detail})
        ROWS['slew_gain']=rr;NEG['slew_gain']={'step_unreached_db':rr[0]['unreached_db']}
    def test_stereo(self):
        rr=[];x=tone();z=tone(300)
        for y in (x,-x,z):
            a=np.column_stack([x,y]);r=stereo_correlation(a);np.testing.assert_array_equal(r.audio,a);rr.append(r.detail)
        self.assertGreater(rr[0]['rho'],.999);self.assertLess(rr[1]['rho'],-.999);self.assertLess(abs(rr[2]['rho']),.001);ROWS['stereo_correlation']=rr;NEG['stereo_correlation']=stereo_correlation(np.column_stack([x,np.zeros_like(x)])).status
    def test_crest(self):
        rr=[]
        for f in (100,200,400):
            x=tone(f);r=crest_observe(x);self.assertLess(abs(r.detail['median_db']-3.0103),.02);rr.append({'hz':f,**r.detail})
        ROWS['crest_observe']=rr;NEG['crest_observe']=crest_observe(np.zeros(48000,np.float32)).status
    def test_nlms(self):
        rr=[]
        for seed in (30,31,32):
            clean,q,x=ref_fixture(seed);r=nlms_cancel(x,q,8,.08);s=slice(18000,None);before=rmse(x[s],clean[s]);after=rmse(r.audio[s],clean[s]);self.assertLess(after,before);rr.append({'seed':seed,'before':before,'after':after,'improve_db':db(before,after)})
        ROWS['nlms_cancel']=rr;NEG['nlms_cancel']={'wanted_reference_rmse':rmse(nlms_cancel(tone(),tone(),8,.2).audio,tone())}
    def test_calibrated(self):
        rr=[]
        for seed in (30,31,32):
            clean,q,x=ref_fixture(seed);r=calibrated_fir_cancel(x,q);self.assertEqual(r.status,'RENDERED');self.assertLess(rmse(r.audio,clean),1e-7);rr.append({'seed':seed,'before':rmse(x,clean),'after':rmse(r.audio,clean),**r.detail})
        ROWS['calibrated_fir_cancel']=rr;q=noise(a=.1);bad=calibrated_fir_cancel(q,q);zero=calibrated_fir_cancel(tone(),np.zeros(48000,np.float32));self.assertEqual(zero.status,'ABSTAIN');self.assertEqual(bad.status,'RENDERED');NEG['calibrated_fir_cancel']={'contaminated_prefix_rmse':rmse(bad.audio,q),'rank_deficient_status':zero.status}
    def test_hankel(self):
        rr=[]
        for f in (300,600,900):
            x=tone(f)+tone(2*f,a=.08);v=x.copy();s=24003;e=s+24;v[s:e]=0;r=hankel_gap(v,s,e,4,40);self.assertEqual(r.status,'RENDERED');self.assertLess(rmse(r.audio[s:e],x[s:e]),rmse(v[s:e],x[s:e])*.5);np.testing.assert_array_equal(r.audio[:s],v[:s]);np.testing.assert_array_equal(r.audio[e:],v[e:]);rr.append({'hz':f,'before':rmse(v[s:e],x[s:e]),'after':rmse(r.audio[s:e],x[s:e])})
        ROWS['hankel_gap']=rr;z=x.copy();z[s:e]+=tone(3000,n=e-s,a=.1);NEG['hankel_gap']={'hidden_gap_rmse':rmse(r.audio[s:e],z[s:e])}
    def test_kalman(self):
        rr=[]
        for seed in (30,31,32):
            x=tone(100);v=x+noise(seed);r=kalman_smooth(v);self.assertLess(rmse(r.audio,x),rmse(v,x));rr.append({'seed':seed,'before':rmse(v,x),'after':rmse(r.audio,x)})
        ROWS['kalman_smooth']=rr;x=tone(8000);NEG['kalman_smooth']={'wanted_8khz_db':db(amp(kalman_smooth(x).audio[4800:],8000),amp(x[4800:],8000))}
    def test_declip(self):
        rr=[]
        for f in (400,500,600):
            x=tone(f,a=.32);v=np.clip(x,-.3,.3);s=int(np.flatnonzero(v>=.3)[0]);e=s+int(np.argmax(v[s:]<.3));r=shoulder_hermite_declip(v,s,e,.3);self.assertEqual(r.status,'RENDERED');self.assertLess(rmse(r.audio[s:e],x[s:e]),rmse(v[s:e],x[s:e]));np.testing.assert_array_equal(r.audio[:s],v[:s]);np.testing.assert_array_equal(r.audio[e:],v[e:]);rr.append({'hz':f,'before':rmse(v[s:e],x[s:e]),'after':rmse(r.audio[s:e],x[s:e]),**r.detail})
        ROWS['shoulder_hermite_declip']=rr;NEG['shoulder_hermite_declip']=shoulder_hermite_declip(tone(),1000,1010,.3).status
    def test_composition(self):
        clean,q,x=ref_fixture();target=biquad_peaking(clean,173,2,-6).audio;before=biquad_peaking(x,173,2,-6).audio;r=calibrated_fir_cancel(x,q);out=biquad_peaking(r.audio,173,2,-6);self.assertLess(rmse(out.audio,target),1e-7);self.assertEqual(len(out.audio),len(x));ROWS['composition']={'before':rmse(before,target),'after':rmse(out.audio,target),'frames':len(x)}
    def test_slew_equivalence(self):
        g=np.random.default_rng(30).uniform(-18,18,24013);rate=60/SR;y=np.empty(len(g));y[0]=g[0]
        for i in range(1,len(g)):y[i]=y[i-1]+np.clip(g[i]-y[i-1],-rate,rate)
        np.testing.assert_array_equal(y,_slew_kernel(g,rate))
    def test_ffmpeg_missing_refusal(self):
        from unittest.mock import patch
        x=tone()
        with patch('mature.shutil.which',return_value=None):
            r=ffmpeg_tempo(x);self.assertEqual(r.reason,'FFMPEG_MISSING');np.testing.assert_array_equal(r.audio,x)
    def test_geometry(self):
        with self.assertRaises(ValueError):nlms_cancel(tone(),tone(n=24000))
        with self.assertRaises(ValueError):butter_pass(tone(),1000,'bad')
        with self.assertRaises(ValueError):slew_gain(tone(),np.zeros(2))
        with self.assertRaises(ValueError):beat_phase(tone(),np.zeros(2))
        self.assertEqual(preemphasis(np.tile(np.array([.9,-.9],np.float32),24000),.9).status,'ABSTAIN')
if __name__=='__main__':unittest.main()
