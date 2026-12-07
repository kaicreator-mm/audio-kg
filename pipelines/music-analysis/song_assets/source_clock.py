"""Full first-stream source-clock receipt, using existing bounded FFmpeg decoder.
No duration-probe guess, source acquisition or stem alignment claim."""
import json,shutil,subprocess
from pathlib import Path
import numpy as np
import sap
from shared_pipeline.bounded_input import run_decoder
from shared_pipeline.contracts import duration_profile

class NativeClock:
    def __init__(self,source,expected_sha,*,duration="standard-120",keep_pcm=False,measure_quality=False):
        src=Path(source);profile=duration_profile(duration)
        sap.need(src.is_file() and not src.is_symlink() and 0<src.stat().st_size<=profile["max_bytes"] and sap.file_sha(src)==expected_sha,"native clock source pin")
        self.executables={n:Path(shutil.which(n)).resolve() for n in ("ffmpeg","ffprobe")}
        pins={k:sap.file_sha(p) for k,p in self.executables.items()}
        probe=subprocess.run([str(self.executables["ffprobe"]),"-v","error","-select_streams","a:0","-show_entries","stream=sample_rate,channels,codec_name","-of","json",str(src)],capture_output=True,timeout=30,check=True)
        sap.need(not probe.stderr,"native clock probe errors")
        s=json.loads(probe.stdout)["streams"];sap.need(len(s)==1,"first audio stream")
        R,C=int(s[0]["sample_rate"]),int(s[0]["channels"])
        sap.need(8000<=R<=96000 and C in (1,2),"native clock profile rate/channels")
        args=["-v","error","-nostdin","-xerror","-i","<source>","-map","0:a:0","-ar",str(R),"-ac",str(C),"-c:a","pcm_f32le","-f","f32le","-"]
        cap=min(192*1024**2,profile["max_seconds"]*R*C*4)
        raw=run_decoder([self.executables["ffmpeg"],*[src if a=="<source>" else a for a in args]],120,cap)
        sap.need(len(raw)%(4*C)==0 and len(raw)>0,"native decoded frame alignment")
        N=len(raw)//(4*C)
        sap.need(R//2<=N<=profile["max_seconds"]*R and np.isfinite(np.frombuffer(raw,dtype="<f4")).all(),"native decoded scope")
        self.recipe={"format":"sap-native-clock/1","stream":"0:a:0","options":args,"duration_profile":profile["name"],"pcm_cap_bytes":cap,"executables":pins,"rate_hz":R,"channels":C}
        self.recipe_sha256=sap.digest(sap.canonical(self.recipe))
        self.timeline={"kind":"DECODED_SOURCE_FRAME","sample_rate_hz":R,"frame_count":N,"source_channels":C,"interval_semantics":"HALF_OPEN"}
        self.receipt={"format":"sap-native-clock-receipt/1","source_sha256":expected_sha,"source_bytes":src.stat().st_size,"recipe":self.recipe,"recipe_sha256":self.recipe_sha256,"timeline":self.timeline,"decoded_pcm_sha256":sap.digest(raw),"decoded_pcm_bytes":len(raw),"codec":s[0]["codec_name"]}
        pcm=np.frombuffer(raw,dtype="<f4").reshape(N,C)
        self.pcm=pcm if keep_pcm else None
        self.acoustic_quality=None
        if measure_quality:
            from acoustic_quality import measure
            self.acoustic_quality=measure(pcm,R,self.executables["ffmpeg"])
        self.check_source(src)
    @classmethod
    def restore(cls,source,receipt,pcm,*,authorize):
        """Reopen retained exact native PCM; caller authenticates original
        decode receipt against current stage authority. No FFmpeg rerun."""
        sap.need(callable(authorize) and authorize(receipt) is True,"native retained receipt authority")
        sap.need(receipt["format"]=="sap-native-clock-receipt/1" and receipt["recipe"]["format"]=="sap-native-clock/1","native retained format")
        obj=cls.__new__(cls)
        obj.receipt=receipt;obj.recipe=receipt["recipe"];obj.timeline=receipt["timeline"];obj.recipe_sha256=receipt["recipe_sha256"]
        sap.need(sap.digest(sap.canonical(obj.recipe))==obj.recipe_sha256 and obj.timeline["kind"]=="DECODED_SOURCE_FRAME" and obj.timeline["interval_semantics"]=="HALF_OPEN","native retained recipe")
        R,N,C=(obj.timeline[k] for k in ("sample_rate_hz","frame_count","source_channels"))
        sap.need(obj.recipe["rate_hz"]==R and obj.recipe["channels"]==C and isinstance(pcm,np.ndarray) and pcm.dtype==np.dtype("<f4") and pcm.shape==(N,C) and np.isfinite(pcm).all(),"native retained PCM geometry")
        raw=pcm.tobytes(order="C")
        sap.need(len(raw)==receipt["decoded_pcm_bytes"] and sap.digest(raw)==receipt["decoded_pcm_sha256"],"native retained PCM bytes")
        obj.executables={n:Path(shutil.which(n)).resolve() for n in ("ffmpeg","ffprobe")}
        obj.pcm=pcm;obj.acoustic_quality=None
        obj.check_source(source)
        return obj

    def check_source(self,src):
        src=Path(src)
        sap.need(src.is_file() and not src.is_symlink() and src.stat().st_size==self.receipt["source_bytes"] and sap.file_sha(src)==self.receipt["source_sha256"],"native clock source drift")
        sap.need({k:sap.file_sha(p) for k,p in self.executables.items()}==self.recipe["executables"],"native decoder drift")
    def verify(self,src,desc,plan):
        self.check_source(src)
        return (desc["timeline"]==self.timeline and desc["source"]["decode_recipe_sha256"]==self.recipe_sha256 and
            desc["source"]["content_sha256"]==self.receipt["source_sha256"] and
            plan["input_pins"].get("native_clock")==self.receipt and plan["methods"].get("source-clock")==self.recipe_sha256)
