"""Generated waveform controls and actual CPU render tests."""
import json,resource,time
from dataclasses import replace
import numpy as np
from scipy.ndimage import uniform_filter1d
from r45_expression import NoteObservation,extract,observe_generated
from r45_local_render import digest,render_relative,render_timing


def observed(x,role,start,stop,offset=0):
    return extract(NoteObservation(role,digest(x),role+"clock",role+"family","generated-pair",
        start,stop,start-offset,observe_generated(x,start,stop)))


def run():
    start=time.monotonic();cases=[];metrics={}
    def check(name,fn):
        assert fn(),name;cases.append(name)
    n=144000;a,b=24000,120000;k=np.arange(n);u=(k-a)/(b-a)
    f=300*2**(22*np.sin(2*np.pi*u)/1200)
    guide=(.25*10**(2*np.sin(2*np.pi*u)/20)*np.cos(2*np.pi*np.cumsum(f)/48000)).astype("<f4")
    x=(.22*np.cos(2*np.pi*200*k/48000)).astype("<f4")
    g,t=observed(guide,"guide",a,b),observed(x,"target",a,b)
    pin=digest(x);gpin=digest(guide)
    def render(src=x,gg=g,tt=t,**kw):
        return render_relative(src,gg,tt,strength=kw.get("strength",1),
             target_clock=kw.get("tc","targetclock"),guide_clock="guideclock",
             protected=kw.get("protected",()),grant_ref="GENERATED_FIXTURE_ONLY",
             authorize_pair=kw.get("pair",lambda *_:True),
             authorize_render=kw.get("auth",lambda _:True))
    y,q=render()
    check("actual_relative_pitch_gain_render",lambda:q["state"]=="RENDERED_DEV_CANDIDATE" and digest(y)!=pin)
    lo,hi=q["support"];p=q["proposal"]
    check("immutable_outside_and_fade",lambda:y[:lo].tobytes()==x[:lo].tobytes() and y[hi:].tobytes()==x[hi:].tobytes() and y[lo]==x[lo] and y[hi-1]==x[hi-1])
    check("geometry_and_no_promotion",lambda:len(y)==len(x) and y.dtype==x.dtype and q["time_map"]=="IDENTITY" and not q["execution_authority"])
    # Independent measurement: positive zero crossings with sub-sample
    # linear interpolation, not B01/Hilbert measurement on the output.
    idx=np.flatnonzero((y[:-1]<=0)&(y[1:]>0));zc=idx-y[idx]/(y[idx+1]-y[idx])
    centers=(zc[1:]+zc[:-1])/2;hz=48000/np.diff(zc)
    m=(centers>lo+4800)&(centers<hi-4800);centers=centers[m];hz=hz[m]
    desired=200*2**(np.interp(centers,p["sample_centers"],p["pitch_delta_cents"])/1200)
    err=float(np.sqrt(np.mean((1200*np.log2(hz/desired))**2)))
    measured=1200*np.log2(hz/200)
    metrics.update(pitch_rmse_cents=err,output_pitch_span_cents=float(np.ptp(measured)),
                   measured_interior_crossings=len(hz),median_pitch_delta_cents=float(np.median(measured)))
    check("independent_pitch_contour",lambda:err<1.5 and np.ptp(measured)>35 and abs(np.median(measured))<4)
    # Actual window RMS at selected centers, independent of Hilbert amp.
    points=np.array([lo+12000,lo+24000,hi-24000,hi-12000])
    measured_gain=np.array([20*np.log10(np.sqrt(np.mean(y[i-1200:i+1200].astype(float)**2))/np.sqrt(np.mean(x[i-1200:i+1200].astype(float)**2))) for i in points])
    wanted=np.interp(points,p["sample_centers"],p["level_delta_db"])
    gain_err=float(np.max(abs(measured_gain-wanted)));metrics["max_gain_error_db"]=gain_err
    check("independent_relative_gain",lambda:gain_err<.35)
    check("both_inputs_immutable",lambda:digest(x)==pin and digest(guide)==gpin)
    def bypass(name,res,state):
        v,r=res;check(name,lambda:r["state"]==state and v.tobytes()==x.tobytes() and r["output_sha256"]==pin)
    bypass("zero_strength",render(strength=0),"NO_CHANGE")
    bypass("unknown_pair",render(pair=None),"BLOCKED")
    bypass("unknown_render_grant",render(auth=None),"BLOCKED")
    bypass("protected_overlap",render(protected=((lo+1,lo+10),)),"ROLLED_BACK")
    bypass("stale_clock",render(tc="stale"),"ROLLED_BACK")
    bypass("stale_hash",render(tt=replace(t,source=replace(t.source,source_sha256="0"*64))),"ROLLED_BACK")
    # A nonzero onset proposal must not be silently ignored or composed.
    gg=extract(replace(g.source,anchor=g.source.anchor-960))
    bypass("nonzero_timing_separate",render(gg=gg),"ABSTAIN")
    # Real polyharmonic target may be rejected by B01 or narrow phase guard.
    harmonic=(x+.09*np.cos(2*np.pi*400*k/48000)).astype("<f4")
    # Keep matching descriptor shape if observer rejects; then exercise
    # exact observation refusal on actual waveform.
    try:
        ht=observed(harmonic,"target",a,b);hv,hr=render(src=harmonic,tt=ht)
        accepted=hr["state"] in ("ABSTAIN","ROLLED_BACK") and hv.tobytes()==harmonic.tobytes()
    except ValueError:
        accepted=True
    check("polyharmonic_not_rendered",lambda:accepted)
    hot=(.98*np.cos(2*np.pi*200*k/48000)).astype("<f4");ht=observed(hot,"target",a,b)
    hv,hr=render(src=hot,tt=ht)
    check("unsafe_peak_rollback",lambda:hr["state"]=="ROLLED_BACK" and hv.tobytes()==hot.tobytes() and hr["reason"]=="unsafe output")
    # Independent B03 timing arm; matched waveform event measurement.
    k=np.arange(96000);s=((.06+.3*np.exp(-.5*((k-48000)/1680)**2))*np.cos(2*np.pi*200*k/48000)).astype("<f4")
    sp=digest(s)
    def timing(shift,**kw):
        return render_timing(s,expected_sha256=kw.get("sha",sp),clock_id="timingclock",
                start=24000,stop=72000,anchor=48000,shift=shift,protected=kw.get("protected",()),
                grant_ref="GENERATED_FIXTURE_ONLY",authorize_render=kw.get("auth",lambda _:True))
    timing_results=[]
    for shift in (-1920,1920):
        v,r=timing(shift);peak=int(np.argmax(uniform_filter1d(v.astype(float)**2,960)))
        timing_results.append(dict(shift=shift,peak=peak,error_samples=abs(peak-(48000+shift)),route=r.get("route")))
        check("actual_b03_"+str(shift),lambda:r["state"]=="RENDERED_DEV_CANDIDATE" and abs(peak-(48000+shift))<=720 and len(v)==len(s) and v[:24000].tobytes()==s[:24000].tobytes() and v[72000:].tobytes()==s[72000:].tobytes() and digest(s)==sp)
    metrics["timing_results"]=timing_results
    for name,params,state in [("no_rounding",{"shift":1200},"ABSTAIN"),("timing_no_grant",{"shift":1920,"auth":None},"BLOCKED"),("timing_protected",{"shift":1920,"protected":((40000,41000),)},"ROLLED_BACK"),("timing_stale",{"shift":1920,"sha":"0"*64},"ROLLED_BACK")]:
        v,r=timing(**params);check(name,lambda:r["state"]==state and v.tobytes()==s.tobytes())
    print(json.dumps(dict(result="PASS",case_count=len(cases),cases=cases,metrics=metrics,
           numpy=np.__version__,scope="generated mono48k controlled PCM only",
           real_song_renders=0,quality="NOT_ASSESSED",gpu=0,
           wall_seconds=time.monotonic()-start,rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024),sort_keys=True))
if __name__=="__main__":run()
