"""Reproducible generated-signal tests and paired production witnesses."""
import json, time, statistics, unittest, sys, resource
import numpy as np
from scipy import signal
import scipy
import production as p
import test_production as t

def main():
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(t.Tests));assert result.wasSuccessful();assert len(t.ROWS)==len(t.NEG)==20
 rng=np.random.default_rng(17);paired={'convolution':[],'loudnorm':[],'dither':[],'limiter':[]}
 for m in (1001,3001,6001):
  x=(rng.normal(0,.025,48000)).astype('f4');h=rng.normal(0,.0001,m);h[0]=.8;h[m-1]=.1
  y=signal.convolve(x.astype(float),h,method='direct')[:len(x)];r=p.convolution_room(x,h,1);assert r.status=='RENDERED';paired['convolution'].append({'ir_frames':m,'reference_rmse':t.diff(r.audio,y),'change_rmse':t.diff(r.audio,x)})
 for target in (-24,-21,-18):
  x=t.tone(1000,.08,96000);r=p.loudnorm_two_pass(x,target,-2,7);assert r.status=='RENDERED',(target,r);paired['loudnorm'].append({'target':target,'analysis':r.detail['analysis'],'render':r.detail['render'],'frames':len(r.audio)})
 for seed in (7,42,71):
  x=t.tone(440,.003);a=p.tpdf_dither(x,8,seed);b=p.shaped_dither(x,8,seed,.8);assert a.status==b.status=='RENDERED';f,u=signal.welch(a.audio-x,48000,nperseg=1024);_,v=signal.welch(b.audio-x,48000,nperseg=1024);paired['dither'].append({'seed':seed,'low_power_ratio':float(v[f<3000].sum()/u[f<3000].sum()),'high_power_ratio':float(v[f>15000].sum()/u[f>15000].sum()),'tpdf_rmse':t.diff(a.audio,x),'shaped_rmse':t.diff(b.audio,x)})
 for hz in (800,6000,12000):
  x=t.tone(hz,.9);r=p.oversampled_domain_limit(x,.5,120,480);assert r.status=='RENDERED',r.reason;g=float(np.max(abs(signal.resample_poly(r.audio.astype(float),16,1,window=('kaiser',10.)))));paired['limiter'].append({'hz':hz,'before_sample_peak':float(np.max(abs(x))),'after_sample_peak':float(np.max(abs(r.audio))),'internal_grid_peak':r.detail['grid_peak'],'separate_16x_grid_peak':g,'guard_at_16x':g<=.5})
 # Non-neutral composition on a generated two-note/percussive phrase; retain crop contract.
 x=t.tone(440,.3);x[12000:]=t.tone(660,.24,12000);x[100]+=.2;h=np.zeros(3001);h[[0,1000,3000]]=[.9,.5,.2];r=p.convolution_room(x,h,.7);assert r.status=='RENDERED';s=p.oversampled_domain_limit(r.audio,.25,120,480);assert s.status=='RENDERED';d=p.tpdf_dither(s.audio,16,77);assert d.status=='RENDERED';comp={'frames':len(x),'dry_sample_peak':float(np.max(abs(x))),'room_sample_peak':float(np.max(abs(r.audio))),'limited_grid_peak':s.detail['grid_peak'],'final_16x_grid_peak':float(np.max(abs(signal.resample_poly(d.audio.astype(float),16,1,window=('kaiser',10.))))),'limiter_change_rmse':t.diff(s.audio,r.audio),'dither_change_rmse':t.diff(d.audio,s.audio),'scope':'creative wet target; no natural quality/clean target superiority; remeasure after dither'}
 # Actual identical convolution arithmetic, direct vs overlap-add, not end-to-end.
 x=rng.normal(0,.025,48000);h=rng.normal(0,.0001,6001);h[0]=.8
 ds=[];os=[];err=[]
 for _ in range(7):
  st=time.perf_counter();a=signal.convolve(x,h,method='direct')[:len(x)];ds.append(time.perf_counter()-st)
  st=time.perf_counter();b=signal.oaconvolve(x,h)[:len(x)];os.append(time.perf_counter()-st);err.append(float(np.max(abs(a-b))))
 optimization={'frames':len(x),'ir_frames':len(h),'direct_s':ds,'overlap_add_s':os,'direct_median_s':statistics.median(ds),'overlap_add_median_s':statistics.median(os),'speedup':statistics.median(ds)/statistics.median(os),'max_abs_delta':max(err)}
 x=t.tone(1000,.005,96000);x[12000]=.99;q=p.loudnorm_two_pass(x,-14,-2,7);assert q.status=='ABSTAIN';t.NEG['loudnorm_two_pass']['peak_conflict']={'reason':q.reason,'detail':q.detail};t.NEG['tpdf_dither']['signed_grid_overflow']=p.tpdf_dither(np.full(24000,.999,'f4'),8,42).reason;t.NEG['shaped_dither']['signed_grid_overflow']=p.shaped_dither(np.full(24000,.999,'f4'),8,42).reason
 payload={'scope':'ACTUAL_LOCAL_GENERATED_PCM_ONLY','rows':t.ROWS,'negative':t.NEG,'additional_paired':paired,'composition':comp,'optimization':optimization,'runtime':{'python':sys.version,'numpy':np.__version__,'scipy':scipy.__version__,'ffmpeg':p.FFMPEG_VERSION,'cpu_only':True,'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
 with open('evidence.json','w') as f:json.dump(payload,f,indent=2,allow_nan=False);f.write('\n')
 print(json.dumps({'composition':comp,'optimization':optimization,'additional_paired':paired},indent=2))
if __name__=='__main__':main()
