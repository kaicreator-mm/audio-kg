"""Installed tools qualification, synthetic F0/loudness probes. No private audio."""
import collections,importlib.metadata,importlib.util,json,pathlib,re,shutil,subprocess,tempfile,time
import numpy as np
import librosa,soundfile as sf
from acoustic import SR
from features import HOP
def installed():
    binaries={n:bool(shutil.which(n)) for n in ('ffmpeg','ffprobe','sox','aubio','sonic-annotator','sonic-visualiser','audacity','rubberband','praat','fluidsynth')}
    modules={n:importlib.util.find_spec(n) is not None for n in ('numpy','scipy','librosa','soundfile','sklearn','essentia','madmom','mir_eval','jams','music21','basic_pitch','torchcrepe','onnxruntime','ctranslate2','faster_whisper','torch')}
    return {'binaries':binaries,'modules_cpu_env':modules,'versions':{n:importlib.metadata.version(n) for n in ('numpy','scipy','librosa','soundfile')}}
def pitch():
    # Periodicity and F0, not a singing-voice classifier. Common 2048-sample
    # frame centers and explicit stable reference/negative intervals.
    rng=np.random.default_rng(204);t=np.arange(8*SR)/SR
    hz=220+12*np.sin(2*np.pi*5*t);phase=2*np.pi*np.cumsum(hz)/SR
    y=np.zeros_like(t);valid=(t>=1)&(t<3)|(t>=4)&(t<6)
    y[valid]=.11*np.sin(phase[valid])+.035*np.sin(2*phase[valid])
    y[(t>=3)&(t<4)]=.06*rng.normal(size=np.sum((t>=3)&(t<4)))
    y[(t>=6)&(t<7)]=.12*rng.normal(size=np.sum((t>=6)&(t<7)))
    truth=valid;res={}
    for method in ('yin_rms','pyin'):
        start=time.monotonic()
        if method=='yin_rms':
            f=librosa.yin(y,fmin=65,fmax=1200,sr=SR,frame_length=2048,hop_length=HOP,center=False)
            rms=librosa.feature.rms(y=y,frame_length=2048,hop_length=HOP,center=False)[0];voiced=(rms>=.005)&np.isfinite(f)&(f>=65)&(f<=1200)
        else:
            f,voiced,_=librosa.pyin(y,fmin=65,fmax=1200,sr=SR,frame_length=2048,hop_length=HOP,center=False)
        c=collections.Counter()
        for j,(p,v) in enumerate(zip(f,voiced)):
            a=j*HOP;b=a+2048;k=a+1024
            if b>len(t) or np.any(truth[a:b]!=truth[k]):c['boundary_excluded']+=1;continue
            if truth[k]:
                c['positive']+=1
                if not v or not np.isfinite(p):c['missed']+=1
                elif abs(1200*np.log2(p/hz[k]))<=50:c['within_50_cents']+=1
                else:c['wrong_pitch']+=1
            else:
                c['negative']+=1;c['false_periodic' if v and np.isfinite(p) else 'negative_abstain']+=1
        res[method]={'counts':dict(c),'elapsed_s':round(time.monotonic()-start,4)}
    return res
def loudness():
    # FFmpeg analysis only, no rewriting original file. Relative synthetic
    # level check, not an independently calibrated standards qualification.
    out=[]
    with tempfile.TemporaryDirectory() as td:
        t=np.arange(5*48000)/48000
        for amp in (.1,.05):
            p=pathlib.Path(td)/'test.wav';sf.write(p,amp*np.sin(2*np.pi*1000*t),48000,subtype='FLOAT')
            q=subprocess.run(['ffmpeg','-hide_banner','-nostdin','-i',str(p),'-af','loudnorm=I=-23:TP=-2:LRA=7:print_format=json','-f','null','-'],capture_output=True,text=True,check=True,timeout=30)
            m=re.findall(r'\{\s*"input_i".*?\}',q.stderr,re.S)
            if len(m)!=1:raise ValueError('loudnorm measurement output')
            a=json.loads(m[0]);out.append({'amplitude':amp,'integrated_lufs':float(a['input_i']),'true_peak_dbtp':float(a['input_tp'])})
    assert abs(out[0]['integrated_lufs']-out[1]['integrated_lufs']-6.0206)<.2
    assert abs(out[0]['true_peak_dbtp']-out[1]['true_peak_dbtp']-6.0206)<.2
    return out
if __name__=='__main__':
    print(json.dumps({'scope':'SYNTHETIC_TOOL_PROBE_NOT_REAL_ACCURACY','availability':installed(),'pitch':pitch(),'loudness':loudness(),'acceptedClaims':0},sort_keys=True))
