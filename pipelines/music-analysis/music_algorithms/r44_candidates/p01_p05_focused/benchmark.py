"""Actual deterministic same-input controls plus paired lag kernel timing."""
import json, time, unittest, sys, platform, resource
import numpy as np
import scipy
import focused as a
import test_focused as t
from baseline_preopt import lag_scores

def main():
    s=unittest.TextTestRunner(stream=sys.stderr,verbosity=1).run(unittest.defaultTestLoader.loadTestsFromTestCase(t.FocusedTests))
    if not s.wasSuccessful():raise SystemExit(1)
    assert len(t.ROWS)==len(t.NEG)==20
    rng=np.random.default_rng(44);segment=rng.normal(size=3840)*.1;guide=segment[957:957+1920].copy();ref_scores=lag_scores(segment,guide);new_scores=a._lag_scores(segment,guide);np.testing.assert_allclose(ref_scores,new_scores,atol=1e-12,rtol=1e-12);assert np.argmax(ref_scores)==np.argmax(new_scores)
    ts=[[],[]]
    for i in range(9):
        for j in ((0,1) if i%2==0 else (1,0)):
            f=(lag_scores,a._lag_scores)[j];start=time.perf_counter();f(segment,guide);ts[j].append(time.perf_counter()-start)
    more={}
    # Three additional paired cases for the major processing routes, not just API smoke.
    for seed in (51,52,53):
        v=t.noise(24000,seed,amp=.035);ref=scipy.signal.lfilter([.78,.19,-.09],[1],v).astype('f4');r=a.paired_fir_transfer(v,ref,(0,8000),(12000,20000),4);assert r.status=='RENDERED';clean=t.tone(160+seed*2)+t.tone(710+seed*3,amp=.06);gap=clean.copy();gap[11000:11040]=0;q=a.matrix_pencil_gap(gap,11000,11040);assert q.status=='RENDERED';src=[200.,220.+seed%5,210.];dst=[s*1.04 for s in src];x=np.zeros(36000,'f4');p=a._phase(src,24000);x[6000:30000]=(.1*np.cos(p)+.04*np.sin(2*p)).astype('f4');truth=.1*np.cos(a._phase(dst,24000))+.04*np.sin(2*a._phase(dst,24000));c=a.chirp_correct(x,6000,30000,src,dst,2);assert c.status=='RENDERED';more[str(seed)]={'fir_before':t.rmse(v,ref),'fir_after':t.rmse(r.audio,ref),'gap_before':t.rmse(gap,clean),'gap_after':t.rmse(q.audio,clean),'chirp_before':t.rmse(x[6480:29520],truth[480:-480]),'chirp_after':t.rmse(c.audio[6480:29520],truth[480:-480])}
    return {'scope':'actual local synthetic only, no natural or execution qualification','runtime':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},'rows':t.ROWS,'negative':t.NEG,'composition':t.COMPOSITION,'additional_paired':more,'optimization':{'kernel':'lag candidate scores; same law, prefix energy + direct correlation','guide_frames':1920,'segment_frames':3840,'baseline_s':ts[0],'optimized_s':ts[1],'baseline_median_s':float(np.median(ts[0])),'optimized_median_s':float(np.median(ts[1])),'max_abs_delta':float(np.max(abs(ref_scores-new_scores))),'argmax':int(np.argmax(new_scores))}}
if __name__=='__main__':print(json.dumps(main(),indent=2,ensure_ascii=False,allow_nan=False))
