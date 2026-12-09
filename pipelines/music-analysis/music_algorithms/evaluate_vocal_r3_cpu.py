"""Versioned CPU known-answer benchmark; no independent song truth."""
import json
import time
import numpy as np
from .vocal_tf import analyze
from .vocal_harmonic_nmf import fit
from .vocal_phase_advance import refine
from .vocal_source_filter import describe

def run():
    start=time.monotonic()
    rng=np.random.default_rng(376)
    t=np.arange(16000)/16000
    rows=[]
    for hz in (173.4,443.2,875.5):
        for slope in (0.,80.,-80.):
            for snr in (None,20.,0.):
                x=np.sin(2*np.pi*(hz*t+.5*slope*t*t))
                if snr is not None:
                    n=rng.normal(size=len(t));x+=n*np.linalg.norm(x)/np.linalg.norm(n)*10**(-snr/20)
                z=analyze(x);st=z["stft"];k=np.argmax(abs(st),axis=1);idx=np.arange(len(k))
                ref=hz+slope*z["centers_samples"]/16000
                raw=k*16000/1024
                est=z["frequency_hz"][idx,k]
                valid=np.isfinite(est)
                sq=np.argmax(abs(z["frequency_squeezed"]),axis=1)*16000/1024
                oldsq=np.argmax(abs(z["frequency_squeezed_uncentered"]),axis=1)*16000/1024
                rows.append({"hz":hz,"slope":slope,"snr_db":snr,"frames":len(k),"valid":int(valid.sum()),
                    "bin_mae_hz":float(np.mean(abs(raw-ref))),"reassigned_mae_hz":float(np.mean(abs(est[valid]-ref[valid]))) if valid.any() else None,
                    "squeezed_bin_mae_hz":float(np.mean(abs(sq-ref))),"uncentered_squeezed_bin_mae_hz":float(np.mean(abs(oldsq-ref))),
                    "selected_power_fraction":z["selected_power"]/z["total_power"],
                    "power_relative_delta":abs(z["power_reassigned"].sum()-z["selected_power"])/z["selected_power"]})
    mixtures=[]
    fs=[173.,220.,271.,346.,440.,542.]
    for pair in ((173.,271.),(220.,440.),(271.,542.)):
        for ratio in (1.,.3,.1):
            a,b=pair
            x=sum(np.sin(2*np.pi*k*a*t)/k for k in range(1,13) if k*a<8000)+ratio*sum(np.sin(2*np.pi*k*b*t)/k for k in range(1,13) if k*b<8000)
            z=analyze(x);r=fit(abs(z["stft"]),fs)
            med=np.median(r["activations"],axis=0);top=np.argsort(med)[-2:][::-1]
            mixtures.append({"pair_hz":list(pair),"amplitude_ratio":ratio,"top_two_hz":[fs[i] for i in top],
                             "both_recovered":bool(set(fs[i] for i in top)==set(pair)),"relative_error":r["relative_error"],"median_activations":med.tolist()})
    # First prototype matrix is now reproducible in repository, separate seed.
    t2=np.arange(2304)/16000
    phase=[]
    for hz in (110.3,220.7,442.1,875.5):
        for snr in (None,20,0):
            for off in (-3,0,3):
                x=np.sin(2*np.pi*hz*t2)
                if snr is not None:
                    n=rng.normal(size=len(t2));x+=n*np.linalg.norm(x)/np.linalg.norm(n)*10**(-snr/20)
                q=refine(x,hz+off);phase.append({"hz":hz,"snr_db":snr,"offset":off,"error_hz":abs(q["local_frequency_hz"]-hz)})
    x=rng.normal(size=2048)
    cep=[{"coefficient":a,"envelope_rms":describe(np.convolve(x,[1,-a],mode="same"))["envelope_rms"]} for a in (0.,.3,.6,.9)]
    return {"format":"audio-kg-r3-cpu-known-answer/1","seed":376,"tf":rows,"nmf":mixtures,"phase":phase,"cepstrum":cep,
            "scope":"SYNTHETIC_KNOWN_ANSWER_ONLY","actual_song_accuracy":"NOT_ASSESSED","production_adoption":False,
            "elapsed_seconds":round(time.monotonic()-start,3)}

if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,allow_nan=False))
