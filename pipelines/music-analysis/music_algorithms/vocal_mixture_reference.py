"""Reference-bound waveform and band errors for two-role separation candidates."""
import numpy as np
from .vocal_mixture_consistency import inputs,project,ROUTES,rms,ratio
BANDS=((0,150),(150,500),(500,22051))
def band_errors(y,ref):
    f=np.fft.rfftfreq(len(y),1/44100)
    def energy(x):
        z=np.abs(np.fft.rfft(x,axis=0))**2
        z[1:]*=2
        if len(x)%2==0:z[-1]*=.5
        return z.sum(axis=1)
    e,r=energy(y-ref),energy(ref);out=[]
    for lo,hi in BANDS:
        k=(f>=lo)&(f<hi);a=float(r[k].sum());b=float(e[k].sum())
        out.append(dict(lo_hz=lo,hi_hz=hi,relative_rms=float(np.sqrt(b/a)) if a>1e-12 else None,reference_energy_share=a/float(r.sum()) if r.sum()>1e-12 else None))
    return out
def score(mix,vocal,other,ref_vocal,ref_other):
    m,v,o=inputs(mix,vocal,other);_,rv,ro=inputs(m,ref_vocal,ref_other)
    z={}
    for route in ROUTES:
        a,b=project(m,v,o,route)
        z[route]=dict(mix_relative_rms=ratio(m-a-b,m),vocal_relative_rms=ratio(a-rv,rv),other_relative_rms=ratio(b-ro,ro),joint_error_rms=float(np.sqrt((rms(a-rv)**2+rms(b-ro)**2)/2)),vocal_error_rms=rms(a-rv),other_error_rms=rms(b-ro),vocal_bands=band_errors(a,rv),other_bands=band_errors(b,ro),local=[dict(start=i,end_exclusive=min(i+44100,len(m)),vocal_relative_rms=ratio(a[i:i+44100]-rv[i:i+44100],rv[i:i+44100]),other_relative_rms=ratio(b[i:i+44100]-ro[i:i+44100],ro[i:i+44100])) for i in range(0,len(m),44100)])
    return dict(reference_mix_relative_rms=ratio(m-rv-ro,m),routes=z,scope="DECODED_REFERENCE_DISCREPANCY_ONLY")
