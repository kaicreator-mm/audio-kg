import unittest
import numpy as np
from scipy import signal
import focused as a
ROWS={};NEG={};COMPOSITION={}
def tone(f=220,n=24000,amp=.12):return (amp*np.sin(2*np.pi*f*np.arange(n)/48000)).astype('f4')
def rmse(x,y):return a._rmse(x,y)
def noise(n=24000,seed=42,amp=.03):return (np.random.default_rng(seed).normal(size=n)*amp).astype('f4')
def mark(name,positive,negative):ROWS[name]=positive;NEG[name]=negative
class FocusedTests(unittest.TestCase):
    def render(self,x,r):
        self.assertEqual(r.status,'RENDERED',r.reason);self.assertEqual(r.audio.shape,x.shape);self.assertEqual(r.audio.dtype,np.float32);self.assertTrue(np.isfinite(r.audio).all());self.assertLessEqual(np.max(abs(r.audio)),1);self.assertFalse(np.shares_memory(x,r.audio))
    def obs(self,x,r):
        self.assertEqual(r.status,'OBSERVED',r.reason);np.testing.assert_array_equal(x,r.audio);self.assertFalse(np.shares_memory(x,r.audio))
    def abstain(self,x,r):
        self.assertEqual(r.status,'ABSTAIN',r.reason);np.testing.assert_array_equal(x,r.audio)
    def test_voicing_hysteresis(self):
        x=tone();c=np.zeros(50);c[10:20]=[.9,.65,.5,.7,.6,.5,.55,.5,.45,.3];r=a.voicing_hysteresis(x,c);self.obs(x,r);self.assertEqual(r.detail['runs'],[(4800,9120)]);q=a.voicing_hysteresis(x,np.ones(50));self.obs(x,q);mark('voicing_hysteresis',r.detail,{'unbound_false_confidence':q.detail})
    def test_note_drift_target(self):
        x=tone();t=np.arange(100);score=np.repeat([0.,200.],50);v=score+40+20*np.sin(2*np.pi*t/10);r=a.note_drift_target(x,v,score,21);self.obs(x,r);target=np.array(r.detail['target_cents']);err=rmse(target[11:39],(v-40)[11:39]);self.assertLess(err,2);wrong=a.note_drift_target(x,v,score+80,21);self.obs(x,wrong);mark('note_drift_target',{'interior_error_cents':err,'mean_correction':float(np.mean(r.detail['correction']))},{'wrong_score_target_rmse':rmse(wrong.detail['target_cents'],v-40)})
    def test_chirp_correct(self):
        x=np.zeros(48000,'f4');start,end=8000,32000;src=[200,230,210];dst=[210,242,221];p=a._phase(src,end-start);x[start:end]=(.12*np.cos(p)+.06*np.sin(2*p)).astype('f4');r=a.chirp_correct(x,start,end,src,dst,2);self.render(x,r);p2=a._phase(dst,end-start);truth=.12*np.cos(p2)+.06*np.sin(2*p2);e=rmse(r.audio[start+480:end-480],truth[480:-480]);self.assertLess(e,1e-7);np.testing.assert_array_equal(r.audio[:start],x[:start]);np.testing.assert_array_equal(r.audio[end:],x[end:]);bad=a.chirp_correct(x,start,end,[260,270,290],dst,2);self.abstain(x,bad);mark('chirp_correct',{'interior_rmse':e,'bypass_rmse':rmse(x[start+480:end-480],truth[480:-480]),**r.detail},{'wrong_track_status':bad.reason,'fade_phase_error':rmse(r.audio[start:end],truth)})
    def test_epoch_check(self):
        x=tone(240);epochs=[1000,1200,1400,1700,1900];r=a.epoch_check(x,epochs,[240]*4);self.obs(x,r);self.assertEqual(r.detail['bad_intervals'],[2]);wrong=a.epoch_check(x,[1000,1250,1500],[192]*2);self.obs(x,wrong);mark('epoch_check',r.detail,{'consistent_but_wrong_external_marks':wrong.detail})
    def test_lpc_residual_recolor(self):
        v=noise(24000,amp=.005);s=[1,-.75,.15];t=[1,-.55,.08];x=signal.lfilter([1],s,v).astype('f4');truth=signal.lfilter([1],t,v);r=a.lpc_residual_recolor(x,s,t);self.render(x,r);self.assertLess(rmse(r.audio,truth),1e-7);q=a.lpc_residual_recolor(x,[1,.55],t);self.render(x,q);mark('lpc_residual_recolor',{'before':rmse(x,truth),'after':rmse(r.audio,truth)},{'wrong_source_rmse':rmse(q.audio,truth)})
    def test_harmonic_filter_compensation(self):
        src,tgt=200.,240.;ar=[1,-1.4,.65];k=np.arange(1,5);_,s=signal.freqz([1],ar,worN=k*src,fs=48000);_,t=signal.freqz([1],ar,worN=k*tgt,fs=48000);q=a._basis(2*np.pi*tgt*np.arange(24000)/48000,4);x=(q@np.r_[.008*abs(s),np.zeros(4)]).astype('f4');truth=q@np.r_[.008*abs(t),np.zeros(4)];r=a.harmonic_filter_compensation(x,src,tgt,ar);self.render(x,r);self.assertLess(rmse(r.audio,truth),1e-7);wrong=a.harmonic_filter_compensation(x,src,tgt,[1,.5]);self.render(x,wrong);mark('harmonic_filter_compensation',{'before':rmse(x,truth),'after':rmse(r.audio,truth),**r.detail},{'wrong_model_rmse':rmse(wrong.audio,truth)})
    def test_varying_ar_recolor(self):
        x=noise(12000,amp=.01);s=[[-.2],[-.5]];t=[[-.6],[-.1]];r=a.varying_ar_recolor(x,s,t);self.render(x,r);back=a.varying_ar_recolor(r.audio,t,s);self.render(x,back);self.assertLess(rmse(back.audio,x),1e-7);wrong=a.varying_ar_recolor(r.audio,s,t);self.render(x,wrong);mark('varying_ar_recolor',{'roundtrip_rmse':rmse(back.audio,x),'effect':rmse(r.audio,x)},{'wrong_direction_rmse':rmse(wrong.audio,x)})
    def test_cepstral_distance_track(self):
        x=noise();ref=signal.lfilter([1,-.6],[1],x).astype('f4');r=a.cepstral_distance_track(x,ref);self.obs(x,r);same=a.cepstral_distance_track(x,x);self.obs(x,same);self.assertGreater(np.mean(r.detail['distance']),.01);self.assertEqual(max(same.detail['distance']),0);wrong=a.cepstral_distance_track(x,np.roll(x,2000));self.obs(x,wrong);mark('cepstral_distance_track',{'filtered_mean':float(np.mean(r.detail['distance'])),'identical_max':0.},{'unrelated_time_shift_mean':float(np.mean(wrong.detail['distance']))})
    def test_transient_move(self):
        x=np.zeros(24000,'f4');x[2000:2480]=tone(500,480)*np.hanning(480);r=a.transient_move(x,2000,2480,8000);self.render(x,r);np.testing.assert_array_equal(r.audio[8000:8480],x[2000:2480]);self.assertFalse(r.audio[2000:2480].any());bad=x.copy();bad[8000]=.1;q=a.transient_move(bad,2000,2480,8000);self.abstain(bad,q);mark('transient_move',{'exact_destination':True,**r.detail},{'occupied_destination':q.reason})
    def test_lag_join(self):
        x=noise(24000,amp=.08);cut=12000;guide=x[cut+17:cut+17+480].copy();r=a.lag_join(x,cut,guide);self.render(x,r);self.assertEqual(r.detail['lag'],17);np.testing.assert_array_equal(r.audio[:cut],x[:cut]);np.testing.assert_array_equal(r.audio[cut+480:],x[cut+480:]);q=a.lag_join(x,cut,noise(480,seed=9));self.abstain(x,q);mark('lag_join',{'start_guide_rmse':rmse(r.audio[cut:cut+100],guide[:100]),'before':rmse(x[cut:cut+100],guide[:100]),**r.detail},{'unrelated_guide':q.reason})
    def test_transient_reset_pv(self):
        x=np.zeros(36000,'f4');v=tone(300,16000,.06)*np.hanning(16000);x[4000:20000]=v;r=a.transient_reset_pv(x,4000,20000,1.1,[15,30]);self.render(x,r);q=a.transient_reset_pv(x,4000,20000,1.1,np.array([],int));self.render(x,q);self.assertEqual(r.detail['target'],[4000,21600]);self.assertGreater(rmse(r.audio,q.audio),1e-5);z=x.copy();z[20000:21600]=.04;bad=a.transient_reset_pv(z,4000,20000,1.1,[15]);self.abstain(z,bad);mark('transient_reset_pv',{'reset_vs_no_reset_rmse':rmse(r.audio,q.audio),**r.detail},{'occupied_expansion':bad.reason,'reset_not_quality_proof':True})
    def test_monotone_anchor_map(self):
        x=tone();s=[1000,5000,9000];d=[2000,6000,11000];r=a.monotone_anchor_map(x,s,d,s);self.obs(x,r);np.testing.assert_allclose(r.detail['mapped'],d);q=a.monotone_anchor_map(x,s,[2000,2010,11000],s);self.abstain(x,q);mark('monotone_anchor_map',r.detail,{'excessive_local_warp':q.reason})
    def test_compound_defect_evidence(self):
        x=tone();x[3000:3010]=.9;x[8000]=-.8;x[12000:12040]=0;r=a.compound_defect_evidence(x);self.obs(x,r);self.assertIn([3000,3010],r.detail['plateau']);self.assertIn([12000,12040],r.detail['dropout']);self.assertTrue(any(s<=8000<e for s,e in r.detail['impulse']));q=a.compound_defect_evidence(x);mark('compound_defect_evidence',{k:r.detail[k] for k in ('plateau','impulse','dropout','overlap')},{'intentional_pause_also_proposed':q.detail['dropout']})
    def test_matrix_pencil_gap(self):
        x=tone(220)+tone(740,amp=.06);v=x.copy();v[12000:12040]=0;r=a.matrix_pencil_gap(v,12000,12040);self.render(v,r);self.assertLess(rmse(r.audio[12000:12040],x[12000:12040]),1e-5);np.testing.assert_array_equal(r.audio[:12000],v[:12000]);z=v.copy();z[12040:12296]=tone(400,256);bad=a.matrix_pencil_gap(z,12000,12040);self.abstain(z,bad);mark('matrix_pencil_gap',{'before':rmse(v,x),'after':rmse(r.audio,x),**r.detail},{'changed_right_context':bad.reason})
    def test_protected_spectral_subtract(self):
        clean=tone(320);x=clean+noise();p=np.zeros(len(x),bool);p[10000:11000]=True;r=a.protected_spectral_subtract(x,noise(seed=77),p);self.render(x,r);np.testing.assert_array_equal(r.audio[p],x[p]);self.assertLess(rmse(r.audio,clean),rmse(x,clean));q=a.protected_spectral_subtract(x,clean,p);self.render(x,q);mark('protected_spectral_subtract',{'before':rmse(x,clean),'after':rmse(r.audio,clean),**r.detail},{'contaminated_reference_rmse':rmse(q.audio,clean)})
    def test_robust_poly_gap(self):
        x=tone(75);v=x.copy();s,e=12010,12018;v[s:e]=0;v[s-5]=.6;r=a.robust_poly_gap(v,s,e,24,2);self.render(v,r);err=rmse(r.audio[s:e],x[s:e]);self.assertLess(err,.002);np.testing.assert_array_equal(r.audio[:s],v[:s]);truth=tone(8000);z=truth.copy();z[s:e]=0;q=a.robust_poly_gap(z,s,e);self.render(z,q);mark('robust_poly_gap',{'before':rmse(v[s:e],x[s:e]),'after':err,**r.detail},{'high_frequency_before':rmse(z[s:e],truth[s:e]),'high_frequency_after':rmse(q.audio[s:e],truth[s:e])})
    def test_regularized_band_match(self):
        l=tone(200);h=tone(3000);x=l+h;target=.7*l+1.3*h;r=a.regularized_band_match(x,target);self.render(x,r);self.assertLess(rmse(r.audio,target),rmse(x,target)*.3);q=a.regularized_band_match(x,x);self.abstain(x,q);mark('regularized_band_match',{'before':rmse(x,target),'after':rmse(r.audio,target),**r.detail},{'identity_target':q.reason,'paired_reference_not_natural_truth':True})
    def test_crest_target(self):
        x=tone(220)+tone(600,amp=.12);x[500]=.8;r=a.crest_target(x,5);self.render(x,r);self.assertLess(abs(r.detail['crest_after']-5),abs(r.detail['crest_before']-5));self.assertLess(abs(rmse(r.audio,0)-rmse(x,0)),1e-7);q=a.crest_target(np.zeros_like(x));self.abstain(np.zeros_like(x),q);mark('crest_target',r.detail,{'silent':q.reason,'waveform_change_rmse':rmse(r.audio,x)})
    def test_weighted_span_level(self):
        x=tone();spans=[(0,12000),(12000,24000)];r=a.weighted_span_level(x,spans,[-24,-18],[3,1]);self.render(x,r);self.assertLess(r.detail['weighted_error_after'],r.detail['weighted_error_before']);q=a.weighted_span_level(np.zeros_like(x),spans,[-24,-18],[3,1]);self.abstain(np.zeros_like(x),q);mark('weighted_span_level',r.detail,{'silent':q.reason,'conflicting_targets_not_exact':True})
    def test_paired_fir_transfer(self):
        x=noise(24000,amp=.05);ref=signal.lfilter([.7,.25,-.1],[1],x).astype('f4');r=a.paired_fir_transfer(x,ref,(0,8000),(12000,20000),4);self.render(x,r);self.assertLess(rmse(r.audio,ref),1e-6);bad=ref.copy();bad[12000:20000]*=-1;q=a.paired_fir_transfer(x,bad,(0,8000),(12000,20000),4);self.abstain(x,q);mark('paired_fir_transfer',r.detail,{'contradicted_validation':q.reason})
    def test_composition(self):
        x=tone(220)+tone(740,amp=.06);v=x.copy();v[12000:12040]=0;truth=signal.lfilter([.7,.2,-.1],[1],x).astype('f4');fix=a.matrix_pencil_gap(v,12000,12040);self.render(v,fix);r=a.paired_fir_transfer(fix.audio,truth,(0,8000),(16000,22000),4);base=a.paired_fir_transfer(v,truth,(0,8000),(16000,22000),4);self.render(v,r);self.render(v,base);self.assertLess(rmse(r.audio,truth),rmse(base.audio,truth)*.2);COMPOSITION.update({'before':rmse(base.audio,truth),'after':rmse(r.audio,truth),'frames':len(v),'nonneutral_taps':r.detail['taps'],'intermediate_outside_exact':bool(np.array_equal(fix.audio[:12000],v[:12000]) and np.array_equal(fix.audio[12040:],v[12040:]))})
    def test_lag_kernel_equivalence(self):
        from baseline_preopt import lag_scores
        for n,m in [(120,10),(480,120),(1920,960)]:
            segment=noise(n+2*m,amp=.08).astype(float);guide=segment[m+2:m+2+n].copy();ref=lag_scores(segment,guide);new=a._lag_scores(segment,guide);np.testing.assert_allclose(new,ref,atol=1e-12,rtol=1e-12);self.assertEqual(int(np.argmax(new)),int(np.argmax(ref)))
    def test_chirp_phrase(self):
        # Two evolving harmonic notes separated by a synthetic consonant/noise region.
        x=np.zeros(48000,'f4');x[19500:20500]=noise(1000,seed=19,amp=.04);truth=x.copy();spans=[(4000,18000,[190.,220.,205.],[200.,231.,215.]),(24000,42000,[300.,285.,310.],[315.,299.,325.])]
        for lo,hi,src,dst in spans:
            p=a._phase(src,hi-lo);q=a._phase(dst,hi-lo);x[lo:hi]=(.08*np.cos(p)+.03*np.sin(2*p)).astype('f4');truth[lo:hi]=(.08*np.cos(q)+.03*np.sin(2*q)).astype('f4')
        y=x.copy();before=[];after=[]
        for lo,hi,src,dst in spans:
            r=a.chirp_correct(y,lo,hi,src,dst,2);self.render(y,r);y=r.audio;before.append(rmse(x[lo+480:hi-480],truth[lo+480:hi-480]));after.append(rmse(y[lo+480:hi-480],truth[lo+480:hi-480]))
        self.assertLess(max(after),1e-7);np.testing.assert_array_equal(x[19500:20500],y[19500:20500]);COMPOSITION['chirp_phrase']={'before':before,'after':after,'protected_noise_exact':True,'frames':len(x),'fade_excluded':480}
    def test_silent_model_refusal(self):
        x=np.zeros(24000,'f4');self.abstain(x,a.chirp_correct(x,2000,16000,[200,210],[210,221],2));self.abstain(x,a.matrix_pencil_gap(x,12000,12040));self.abstain(x,a.lag_join(x,12000,np.zeros(480)))
    def test_reset_transient_witness(self):
        # Actual pulse superposed on a sustained synthetic note, compare reset and no-reset.
        x=np.zeros(36000,'f4');lo,hi=4000,20000;x[lo:hi]=tone(300,hi-lo,.03)*np.hanning(hi-lo);k=lo+8192;x[k:k+64]+=(np.hanning(64)*.25).astype('f4')
        p=a.transient_reset_pv(x,lo,hi,1.1,[30]);q=a.transient_reset_pv(x,lo,hi,1.1,np.array([],int));self.render(x,p);self.render(x,q)
        expected=lo+round((k-lo+32)*1.1);w=slice(expected-512,expected+512);lp=expected-512+int(np.argmax(abs(p.audio[w])));lq=expected-512+int(np.argmax(abs(q.audio[w])));COMPOSITION['reset_pulse_witness']={'expected_center':expected,'reset_peak':lp,'no_reset_peak':lq,'reset_peak_offset':lp-expected,'no_reset_peak_offset':lq-expected,'reset_peak_amplitude':float(abs(p.audio[lp])),'no_reset_peak_amplitude':float(abs(q.audio[lq])),'no_quality_claim':True}
    def test_invalid_and_atomic(self):
        x=tone();saved=x.copy()
        for f,args in [(a.voicing_hysteresis,(x,[.9])),(a.lpc_residual_recolor,(x,[1,2],[1,.5])),(a.monotone_anchor_map,(x,[1,3,2],[1,3,4],[2])),(a.matrix_pencil_gap,(x,0,10)),(a.paired_fir_transfer,(x,x,(0,8000),(4000,12000)))]:
            with self.assertRaises(ValueError):f(*args)
        np.testing.assert_array_equal(x,saved)
if __name__=='__main__':unittest.main()
