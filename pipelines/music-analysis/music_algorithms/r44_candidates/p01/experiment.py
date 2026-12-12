import json,sys,time,resource
import numpy as np,scipy
from scipy import signal
from fractions import Fraction
from pitch import pitch_shift,expression_modulate,SR
from test_pitch import tone,peak,depth

pitch=[]
for f in [110,220,440]:
    for c in [-300,-100,100,300]:
        x=tone(f); start=time.perf_counter(); r=pitch_shift(x,c); elapsed=time.perf_counter()-start
        assert r.status=='RENDERED'
        ratio=Fraction(2**(c/1200)).limit_denominator(256)
        baseline=signal.resample_poly(x,ratio.denominator,ratio.numerator)
        measured=float(1200*np.log2(peak(r.audio)/f)); pitch.append(dict(f0=f,cents=c,observed_cents=measured,error_cents=measured-c,frames=len(r.audio),source_frames=len(x),resample_only_frames=len(baseline),elapsed_s=elapsed,ratio=[ratio.numerator,ratio.denominator]))
expr=[]
for f,rate in [(110,3),(220,5),(440,8)]:
    for c in [-50,50]:
        x=tone(f); start=time.perf_counter(); r=expression_modulate(x,f,c,rate); elapsed=time.perf_counter()-start
        assert r.status=='RENDERED'
        b=depth(r.audio,f,rate); sl=slice(4800,-4800); amp0=np.abs(signal.hilbert(x.astype(float)))[sl]; amp1=np.abs(signal.hilbert(r.audio.astype(float)))[sl]; expr.append(dict(f0=f,rate=rate,depth=c,measured_signed_depth=float(b[1]),quadrature=float(b[2]),mean_cents=float(b[0]),depth_error=float(b[1]-c),interior_envelope_relative_rms=float(np.sqrt(np.mean((amp1-amp0)**2))/np.sqrt(np.mean(amp0**2))),elapsed_s=elapsed,endpoint_exact=bool(r.audio[0]==x[0] and r.audio[-1]==x[-1])))
# Negative witness: harmonic synthetic vowel-like input and transient geometry.
x=tone()+tone(440,a=.15); m=expression_modulate(x,220,50,5)
imp=np.zeros(96000,np.float32); imp[48000]=.5; neg=[]
for c in [-300,300]:
    r=pitch_shift(imp,c); neg.append(dict(cents=c,status=r.status,peak_index=int(np.argmax(np.abs(r.audio))),offset_frames=int(np.argmax(np.abs(r.audio)))-48000,peak=float(np.max(np.abs(r.audio)))))
bench={}
x=tone(n=480000)
for name,func in [('pitch_shift',lambda:pitch_shift(x,200)),('expression_modulate',lambda:expression_modulate(x,220,50,5))]:
    elapsed=[]
    for _ in range(5):
        start=time.perf_counter(); r=func(); elapsed.append(time.perf_counter()-start); assert r.status=='RENDERED'
    bench[name]=dict(durations_s=elapsed,median_s=float(np.median(elapsed)),audio_s=10)
report=dict(runtime=dict(python=sys.version.split()[0],numpy=np.__version__,scipy=scipy.__version__,gpu=0),pitch=pitch,expression=expr,negative=dict(harmonic_status=m.status,harmonic_reason=m.reason,harmonic_exact=m.audio.tobytes()==(tone()+tone(440,a=.15)).tobytes(),impulse=neg),benchmark=bench,process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,scope='SYNTHETIC_ONLY_OFFLINE_PROTOTYPE')
print(json.dumps(report,indent=2))
