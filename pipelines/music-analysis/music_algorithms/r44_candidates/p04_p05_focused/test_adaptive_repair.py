import unittest
import numpy as np
from scipy import signal
from adaptive_repair import *
from adaptive_repair import _err,_rms,_peaking,_smooth_fit
ROWS={}; NEG={}; COMPOSITION={}
T=np.arange(24000)/48000

def tone(f=300,a=.1):return (a*np.sin(2*np.pi*f*T)).astype('f4')
def gap(x,a,b):z=x.copy();z[a:b]=0;return z
def rec(key,x,z,r,a=None,b=None):
    assert r.status=='RENDERED',(key,r.status,r.reason,r.detail)
    assert r.audio.shape==z.shape and r.audio.dtype==np.float32 and np.isfinite(r.audio).all()
    s=slice(a,b);row={'baseline_rmse':_err(z[s],x[s]),'output_rmse':_err(r.audio[s],x[s]),'detail':r.detail};ROWS.setdefault(key,[]).append(row)
    if a is not None:np.testing.assert_array_equal(r.audio[:a],z[:a]);np.testing.assert_array_equal(r.audio[b:],z[b:])
    return row

def negative(key,r,x):
    NEG[key]={'status':r.status,'reason':r.reason,'change_rmse':_err(r.audio,x),'detail':r.detail}
    if r.status!='RENDERED':np.testing.assert_array_equal(r.audio,x)

def obs(key,r,x,**d):
    assert r.status=='OBSERVED',(key,r.status,r.reason);np.testing.assert_array_equal(r.audio,x);ROWS.setdefault(key,[]).append(dict(r.detail,**d))

class Tests(unittest.TestCase):
    def test_rail_asymmetry(self):
        x=tone();x[100:109]=.8;x[201:205]=-.7;r=rail_asymmetry(x,negative=-.7);obs('rail_asymmetry',r,x);self.assertEqual(r.detail['positive'],[[100,109]]);self.assertEqual(r.detail['negative'],[[201,205]])
        # Legitimate square signal also triggers: no clipping truth.
        z=np.full_like(x,.8);negative('rail_asymmetry',rail_asymmetry(z),z)
    def test_stereo_glitch_coincidence(self):
        x=np.stack([tone(),tone()],axis=1);x[100,0]=.8;x[200]=.8;r=stereo_glitch_coincidence(x);obs('stereo_glitch_coincidence',r,x);self.assertIn(100,r.detail['left_only']);self.assertIn(200,r.detail['shared'])
        z=np.stack([tone(15000,.3)]*2,axis=1);negative('stereo_glitch_coincidence',stereo_glitch_coincidence(z),z)
    def test_bandlimited_gap(self):
        for f in [375,750,1125]:
            # local FFT length 512=2*248+16, periodic grid tones
            x=tone(f);z=gap(x,8000,8016);r=bandlimited_gap(z,8000,8016,248,2000,150);q=rec('bandlimited_gap',x,z,r,8000,8016);self.assertLess(q['output_rmse'],q['baseline_rmse']*.2)
        z=gap(tone(12000),8000,8016);r=bandlimited_gap(z,8000,8016,248,2000);negative('bandlimited_gap',r,z);self.assertEqual(r.status,'ABSTAIN')
    def test_harmonic_am_gap(self):
        for f in [220,300,440]:
            x=((.07+.2*T)*np.sin(2*np.pi*f*T)+(.02+.01*T)*np.cos(4*np.pi*f*T)).astype('f4');z=gap(x,8000,8128);r=harmonic_am_gap(z,8000,8128,f,2,512);q=rec('harmonic_am_gap',x,z,r,8000,8128);self.assertLess(q['output_rmse'],1e-6)
        z=gap(tone(731),8000,8128);negative('harmonic_am_gap',harmonic_am_gap(z,8000,8128,300,2,512),z)
    def test_stft_phase_bridge(self):
        for f in [375,750,1500]:
            x=tone(f);z=gap(x,8000,8077);r=stft_phase_bridge(z,8000,8077);q=rec('stft_phase_bridge',x,z,r,8000,8077);self.assertLess(q['output_rmse'],1e-6)
        x=tone(613);z=gap(x,8000,8077);r=stft_phase_bridge(z,8000,8077);negative('stft_phase_bridge',r,z);NEG['stft_phase_bridge']['off_grid_rmse']=_err(r.audio[8000:8077],x[8000:8077])
    def test_template_click_remove(self):
        for gain in [.1,.2,.3]:
            a=8000;q=np.sin(np.linspace(0,8*np.pi,64))*np.hanning(64);x=tone();x[a:a+64]=np.linspace(.02,.03,64);z=x.copy();z[a:a+64]+=gain*q;r=template_click_remove(z,a,q);m=rec('template_click_remove',x,z,r,a,a+64);self.assertLess(m['output_rmse'],1e-7)
        z=tone();z[8000:8064]=q*.2;negative('template_click_remove',template_click_remove(z,8000,q),z)
    def test_robust_baseline(self):
        u=np.linspace(-1,1,len(T));x=tone();x[:2400]=x[-2400:]=0;z=(x+.02+.03*u+.01*u*u).astype('f4');z[100:200]+=.3;r=robust_baseline(z,[(0,2400),(21600,24000)],delta=.001);q=rec('robust_baseline',x,z,r);self.assertLess(_err(r.audio[2400:21600],x[2400:21600]),.001)
        z=tone();negative('robust_baseline',robust_baseline(z,[(0,100)]),z)
    def test_tracked_narrowband(self):
        for lo,hi in [(80,120),(120,180),(200,270)]:
            hz=np.linspace(lo,hi,len(T));ph=2*np.pi*np.r_[0.,np.cumsum(hz[:-1])]/48000;x=tone(1000);z=(x+.05*np.cos(ph)).astype('f4');r=tracked_narrowband(z,[lo,hi]);q=rec('tracked_narrowband',x,z,r);self.assertLess(_err(r.audio[4000:-4000],x[4000:-4000]),.005);q['interior_rmse']=_err(r.audio[4000:-4000],x[4000:-4000])
        z=tone(200);negative('tracked_narrowband',tracked_narrowband(z,[200,200]),z)
    def test_sure_dct_denoise(self):
        for seed in [2,3,4]:
            x=tone(375);z=(x+np.random.default_rng(seed).normal(0,.025,len(x))).astype('f4');r=sure_dct_denoise(z,.025);q=rec('sure_dct_denoise',x,z,r);self.assertLess(q['output_rmse'],q['baseline_rmse'])
        z=tone(9000,.015);negative('sure_dct_denoise',sure_dct_denoise(z,.1),z)
    def test_inverse_softclip(self):
        for amp in [.2,.4,.6]:
            x=tone(300,amp);z=(.8*np.tanh(2*x.astype(float))).astype('f4');r=inverse_softclip(z);q=rec('inverse_softclip',x,z,r);self.assertLess(q['output_rmse'],1e-7)
        z=np.full_like(x,.8);negative('inverse_softclip',inverse_softclip(z),z);self.assertEqual(inverse_softclip(z).status,'ABSTAIN')
    def test_peak_constrained_level(self):
        x=tone();r=peak_constrained_level(x);q=rec('peak_constrained_level',(x.astype(float)*.1/_rms(x)).astype('f4'),x,r);self.assertLess(abs(_rms(r.audio)-.1),1e-7)
        z=x.copy();z[100]=.9;r=peak_constrained_level(z,-10,.5);negative('peak_constrained_level',r,z);self.assertFalse(r.detail['target_feasible']);self.assertLessEqual(np.max(abs(r.audio)),.5)
    def test_smooth_gain_fit(self):
        x=tone();r=smooth_gain_fit(x,[3,3,-9,3,3],[1,1,0,1,1]);q=rec('smooth_gain_fit',x*10**(3/20),x,r);self.assertLess(q['output_rmse'],1e-7)
        negative('smooth_gain_fit',smooth_gain_fit(x,[3,3],[0,0]),x)
    def test_calibrated_transfer(self):
        x=tone(300,.3);r=calibrated_transfer(x,[0,.1,.3,.6],[0,.05,.15,.3]);q=rec('calibrated_transfer',x*.5,x,r);self.assertLess(q['output_rmse'],1e-8)
        negative('calibrated_transfer',calibrated_transfer(x,[0,.1,.2],[0,.05,.1]),x)
    def test_fit_peaking_eq(self):
        f=np.array([300,600,900,1400,2500,5000,10000]);v=np.array([400,1100,1800,3500]);x=tone(1000)
        for g in [-6,3,6]:
            b,a=_peaking(1200,1.2,g);resp=lambda h:20*np.log10(abs(signal.freqz(b,a,worN=h,fs=48000)[1]));y=signal.lfilter(b,a,x.astype(float)).astype('f4');r=fit_peaking_eq(x,f,resp(f),v,resp(v));q=rec('fit_peaking_eq',y,x,r);self.assertLess(q['output_rmse'],1e-6)
        negative('fit_peaking_eq',fit_peaking_eq(x,f,resp(f),v,-resp(v)),x)
    def test_calibrated_gate_threshold(self):
        x=tone();r=calibrated_gate_threshold(x,[-60,-59,-58,-57,-56],[-35,-34,-33,-32,-31]);obs('calibrated_gate_threshold',r,x);self.assertGreater(r.detail['threshold_db'],-56);self.assertLess(r.detail['threshold_db'],-35)
        negative('calibrated_gate_threshold',calibrated_gate_threshold(x,[-40]*5,[-41]*5),x)
    def test_attack_time_fit(self):
        x=tone();t=np.array([2,5,10,20,40,80]);
        for tau in [10,20,40]:
            r=attack_time_fit(x,t,.5+.5*np.exp(-t/tau));obs('attack_time_fit',r,x,expected=tau);self.assertAlmostEqual(r.detail['tau_ms'],tau,places=8)
        negative('attack_time_fit',attack_time_fit(x,t,[.9,.6,.8,.9,.6,.8]),x)
    def test_validated_mix(self):
        x=tone();a=(x+tone(700,.2)).astype('f4');ref=(x+tone(700,.06)).astype('f4');r=validated_mix(x,a,ref,[(0,4000)],[(8000,12000)]);q=rec('validated_mix',ref,x,r);self.assertLess(q['output_rmse'],1e-7)
        ref[8000:12000]=x[8000:12000]-tone(700,.06)[8000:12000];negative('validated_mix',validated_mix(x,a,ref,[(0,4000)],[(8000,12000)]),x)
    def test_protected_level(self):
        x=tone();r=protected_level(x,[(0,12000)],-20);self.assertEqual(r.status,'RENDERED');np.testing.assert_array_equal(r.audio[:12000],x[:12000]);self.assertLess(abs(_rms(r.audio)-.1),1e-7);ROWS['protected_level']=[dict(r.detail,protected_exact=True)]
        negative('protected_level',protected_level(x,[(0,12000)],-60),x)
    def test_quantile_dynamics_match(self):
        x=(tone(300)*np.repeat(np.linspace(.3,1.1,50),480)).astype('f4');r=(x*1.4).astype('f4');q=rec('quantile_dynamics_match',r,x,quantile_dynamics_match(x,r));self.assertLess(q['output_rmse'],.003)
        z=tone(300);negative('quantile_dynamics_match',quantile_dynamics_match(z,z),z)
    def test_compressor_curve_fit(self):
        x=tone();u=np.array([-60,-48,-36,-24,-18,-12,-6,0]);
        for ratio in [2,4,8]:
            r=compressor_curve_fit(x,u,u-np.maximum(u+24,0)*(1-1/ratio));obs('compressor_curve_fit',r,x,expected_ratio=ratio);self.assertAlmostEqual(r.detail['ratio'],ratio,places=5)
        negative('compressor_curve_fit',compressor_curve_fit(x,u,u),x)
    def test_compound_composition(self):
        x=tone(300,.35);z=(.8*np.tanh(2*x.astype(float))).astype('f4');z[8000:8128]=0
        first=inverse_softclip(z);self.assertEqual(first.status,'RENDERED');second=harmonic_am_gap(first.audio,8000,8128,300,1,512);self.assertEqual(second.status,'RENDERED');base=_err(first.audio,x);err=_err(second.audio,x);self.assertLess(err,base*.01);np.testing.assert_array_equal(second.audio[:8000],first.audio[:8000]);COMPOSITION.update(baseline_rmse=base,combined_rmse=err,raw_rmse=_err(z,x),frames=len(x),outside_intermediate_exact=True)
    def test_smooth_equivalence(self):
        rng=np.random.default_rng(8);n=127;v=rng.normal(size=n);w=rng.uniform(.1,1,size=n);d=np.diff(np.eye(n),axis=0);a=np.diag(w)+5*d.T@d;np.testing.assert_allclose(_smooth_fit(v,w,5),np.linalg.solve(a,w*v),atol=1e-12,rtol=0)
    def test_mismatched_context(self):
        x=tone(300);z=gap(x,8000,8128);r=harmonic_am_gap(z,8000,8128,731,1,512);self.assertEqual(r.status,'ABSTAIN');np.testing.assert_array_equal(r.audio,z)
        # Same shoulder data can conceal an additional wanted event inside a gap.
        hidden=x.copy();hidden[8000:8128]+=tone(7300,.1)[8000:8128];r=harmonic_am_gap(z,8000,8128,300,1,512);self.assertEqual(r.status,'RENDERED');NEG['hidden_harmonic_gap_event']={'rmse':_err(r.audio[8000:8128],hidden[8000:8128])};self.assertGreater(NEG['hidden_harmonic_gap_event']['rmse'],.05)
    def test_gain_protection_boundary(self):
        x=np.full(24000,.1,dtype='f4');r=protected_level(x,[(0,12000)],-15);self.assertEqual(r.status,'RENDERED');np.testing.assert_array_equal(r.audio[:12000],x[:12000]);step=abs(float(r.audio[12000])-float(r.audio[11999]));self.assertGreater(step,.1);NEG['protected_level_boundary']={'step':step}
    def test_input_rejection(self):
        with self.assertRaises(ValueError): inverse_softclip(np.zeros(12000,dtype='f8'))
        with self.assertRaises(ValueError): protected_level(tone(),[(20,100),(90,200)])
        with self.assertRaises(ValueError): stereo_glitch_coincidence(tone())
        with self.assertRaises(ValueError): calibrated_transfer(tone(),[0,.2,.1],[0,.2,.3])
        with self.assertRaises(ValueError): attack_time_fit(tone(),[1,2,3,4],[.9,.8,.7,.6],initial=True)
if __name__=='__main__':unittest.main()
