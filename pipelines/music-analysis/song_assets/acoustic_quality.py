"""Deterministic decoded-source QA; no artistic or mastering verdict."""
import re,subprocess
import numpy as np
import sap
from tempo_periodicity import candidates
import scipy

def measure(pcm,rate,ffmpeg):
    sap.need(pcm.ndim==2 and len(pcm)>0 and pcm.shape[1] in (1,2),"QA PCM geometry")
    n,c=pcm.shape
    sums=np.zeros(c);sq=np.zeros(c);cross=0.;peak=0.;over=0
    for i in range(0,n,rate):
        x=pcm[i:i+rate].astype(np.float64)
        sums+=x.sum(axis=0);sq+=(x*x).sum(axis=0)
        if c==2:cross+=float((x[:,0]*x[:,1]).sum())
        peak=max(peak,float(np.abs(x).max()));over+=int((np.abs(x)>1).sum())
    corr=ratio=None
    if c==2:
        var=np.maximum(0.,sq-sums*sums/n)
        if min(var)>0:corr=float(np.clip((cross-sums[0]*sums[1]/n)/np.sqrt(var.prod()),-1,1))
        mid=max(0.,float(sq.sum()+2*cross))
        if mid>0:ratio=float(np.sqrt(max(0.,float(sq.sum()-2*cross))/mid))
    window=max(1,rate//10);quiet=0
    for a in range(0,n,window):
        x=pcm[a:min(a+window,n)].astype(np.float64)
        if float(np.mean(x*x))>=1e-6:break
        quiet=a+len(x)
    cmd=[str(ffmpeg),"-hide_banner","-nostats","-nostdin","-threads","1","-f","f32le","-ar",str(rate),"-ac",str(c),"-i","pipe:0","-af","ebur128=peak=true","-f","null","-"]
    loud={"integrated_lufs":None,"lra_lu":None,"true_peak_dbtp":None}
    status="PARTIAL"
    try:
        proc=subprocess.run(cmd,input=pcm.tobytes(order="C"),capture_output=True,timeout=120,check=True)
        tail=proc.stderr.decode("utf-8",errors="replace").rsplit("Summary:",1)[-1]
        for key,pattern in (("integrated_lufs",r"I:\s+(-?[\d.]+) LUFS"),("lra_lu",r"LRA:\s+(-?[\d.]+) LU"),("true_peak_dbtp",r"Peak:\s+(-?[\d.]+) dBFS")):
            match=re.search(pattern,tail)
            if match:loud[key]=float(match.group(1))
        if all(v is not None for v in loud.values()):status="MEASURED"
    except (OSError,subprocess.SubprocessError):pass
    recipe={"format":"sap-decoded-acoustic-qa/2","numpy_version":np.__version__,"ffmpeg_sha256":sap.file_sha(ffmpeg),"ebur128_filter":"ebur128=peak=true","pcm":"little-endian-float32; no gain","stereo":"centered Pearson; uncentered side/mid RMS","leading_quiet":"consecutive 100ms all-channel RMS windows below -60 dBFS; last partial window allowed","spectral_metrics":"not included pending canonical estimator","periodicity":{"scipy_version":scipy.__version__,"method":"mean-channel-magnitude STFT positive log-magnitude flux, 30s blocks, FFT=round(rate*2048/44100), hop=round(rate*512/44100), centered autocorrelation, peaks 60-190 BPM >=0.1; top 5","scope":"not tempo truth or meter"}}
    flags=[]
    if over:flags.append("DECODED_FLOAT_ABOVE_FULL_SCALE")
    if loud["true_peak_dbtp"] is not None and loud["true_peak_dbtp"]>0:flags.append("POSITIVE_TRUE_PEAK")
    if quiet>=rate:flags.append("LEADING_LOW_LEVEL_INTERVAL")
    return {"format":"sap-acoustic-quality/1","status":status,"recipe":recipe,"recipe_sha256":sap.digest(sap.canonical(recipe)),"sample_rate_hz":rate,"frame_count":n,"channels":c,
            **loud,"pulse_periodicity":candidates(pcm,rate),"sample_peak_linear":peak,"samples_above_full_scale":over,"stereo_correlation":corr,"side_mid_rms_ratio":ratio,"leading_quiet_end_frame":quiet,"leading_quiet_threshold_dbfs":-60,"flags":flags,
            "limitations":["Decoded-file metrics only; cannot establish original mastering, silence intent, clipping origin or artistic quality.","Loudness null if filter unavailable; no inferred missing measurements."],"acceptedClaims":0}
