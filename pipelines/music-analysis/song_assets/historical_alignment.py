"""Exact historical coordinate scope accepted in #236/7403794286.
Not a general Demucs alignment validator; no new inference or source access.
The original immutable SAP and original R29 arm are the evidence authority.
"""
from pathlib import Path
import tempfile
import numpy as np
import soundfile as sf
import sap
from shared_pipeline.stage_major_engine import Run
import unified

REPORT="331ece0d35813b7af9b06fb9dafe057e43b3ae1f65e60a3455f1e476c54c5e12"
CONFIG="a26cffe389691e26dd10329c0d5ecfef92bd7e869988a251ef5771ad0f09f10b"
GIT={"head":"914110e7952762cef3195e4e1aaea7bb0b69f237","tree":"3f8fc78fda3a4588a130fc3a66205b4225803de9"}
CHECKPOINT="8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4"
COORD="560cc250c306c4b4df3978611757a25d959351db81baf766e0de22d8ad8c5046"
SCOPES={
"7d71410533945bcdcebec234f41771ce4abde777ca56e52db072a8a1ece9a63e":("cefa1192f1bb8236da3530cb766c290d8c97fb9b4e512a4fb3ddcb66efcd7ad2","a0b6dd39812a6b2aa05f640675c66932ad835c18564a9c5091a229dbf0306989",176400),
"dc1ed2c37f686f2392fb4f789277f2e20448e0fffceaafd2b56fcf847150c5e5":("fc72347e16858a68c913cc91847854cc71ad2379c1803c4d3cf4311482a280b0","acac7497b3f386dfa068c1dd5796996743ab10b759b60121e4d6f22d9a61ff1d",4233600)}
class HistoricalAlignment:
    def __init__(self,run,source,original,coordinate_receipt,stages,work):
        self.run,self.source,self.original,self.stages=run,Path(source),Path(original),stages
        self.coordinate=Path(coordinate_receipt);self.work=Path(work)
        self.content=sap.file_sha(self.source)
        sap.need(isinstance(run,Run) and self.content in SCOPES and self.content==stages.content,"historical alignment scope")
        self.recipe=self.check()
        # Actual legacy vocal16 transcode reproduced once per build, using the
        # original worker recipe; no model. Recheck its output pin at publish.
        self.work.mkdir(mode=0o700,parents=True,exist_ok=False)
        self.vocal16=self.work/"vocal16.wav"
        unified.transcode(self.original/"audio/vocals.wav",self.vocal16,16000,1)
        sap.need(sap.file_sha(self.vocal16)==self.recipe["vocal16_sha256"],"ASR input clock drift")
        i=sf.info(self.vocal16)
        sap.need((i.frames,i.samplerate,i.channels)==(sap.mapped(self.recipe["frames"],44100,16000),16000,1),"ASR input geometry")
    def check(self):
        run=self.run;h=self.content
        sap.need(sap.file_sha(self.source)==h and run.report_sha256==REPORT and run.config_sha256==CONFIG and all(run.git.get(k)==v for k,v in GIT.items()),"historical run scope")
        sap.need(run.models["demucs_whisper"]["models/955717e8-8726e21a.th"]==CHECKPOINT,"historical checkpoint")
        bid,seal,N=SCOPES[h];sap.need(self.original.name==bid and sap.verify(self.original,expected_seal=seal)==bid,"historical original seal")
        sap.need(sap.file_sha(self.coordinate)==COORD,"coordinate evidence pin")
        t=run.tracks[h];a=t["artifacts"];obs=self.stages.snapshot()
        sap.need(set(obs)==set(t["observations"]) and all(v["payload"]==t["observations"][k] for k,v in obs.items()),"native observations differ")
        sap.need(self.stages.links()==sap.read_json(self.original/"evidence/stage-links.json"),"original native context drift")
        q=sap.read_json(self.original/"quality.json");origin=q["stage_major_origin"]
        sap.need(origin["original_report_sha256"]==REPORT and origin["original_config_sha256"]==CONFIG and origin["original_git"]==run.git and origin["original_plan"]==run.plan and origin["artifacts"]=={k:v[1] for k,v in a.items()},"historical lineage")
        for k in ("separation_input","vocal16",*sorted(sap.TRACKS)):
            sap.need(sap.file_sha(a[k][0])==a[k][1],"historical waveform drift")
        # Same-rate, same-layout PCM16 only; equality of actual samples, not
        # container duration or reconstruction correlation.
        for p in (self.source,a["separation_input"][0],*[self.original/"audio"/(k+".wav") for k in sorted(sap.TRACKS)]):
            i=sf.info(p);sap.need((i.format,i.subtype,i.frames,i.samplerate,i.channels)==("WAV","PCM_16",N,44100,2),"historical geometry")
        with sf.SoundFile(self.source) as x,sf.SoundFile(a["separation_input"][0]) as y:
            while True:
                u=x.read(65536,dtype="int16",always_2d=True);v=y.read(65536,dtype="int16",always_2d=True)
                sap.need(np.array_equal(u,v),"historical source/input PCM drift")
                if not len(u):break
        stems={k:a[k][1] for k in sorted(sap.TRACKS)}
        sap.need(t["observations"]["separation"]["stems"]==stems and all(sap.file_sha(self.original/"audio"/(k+".wav"))==v for k,v in stems.items()),"historical stem pins")
        return {"kind":"QUALIFIED_HISTORICAL_R29_COMMON_COORDINATES","review":"#236/7403794286","source_sha256":h,"stems":stems,"frames":N,"sample_rate_hz":44100,"channels":2,"original_build_id":bid,"original_seal_sha256":seal,"report_sha256":REPORT,"config_sha256":CONFIG,"original_git":GIT,"coordinate_receipt_sha256":COORD,"checkpoint_sha256":CHECKPOINT,"separation_identity":obs["separation"]["identity"],"separation_input_sha256":a["separation_input"][1],"vocal16_sha256":a["vocal16"][1],"scope":"COMMON_COORDINATE_GEOMETRY_ONLY"}
    def resolve(self,root,desc,plan):
        recipe=self.check()
        sap.need(recipe==self.recipe and sap.file_sha(self.vocal16)==recipe["vocal16_sha256"],"historical alignment receipt drift")
        sap.need(desc["source"]["content_sha256"]==self.content and (desc["timeline"]["frame_count"],desc["timeline"]["sample_rate_hz"],desc["timeline"]["source_channels"])==(recipe["frames"],44100,2),"alignment timeline")
        sap.need(sap.read_json(Path(root)/"quality.json")["alignment_recipe"]==recipe and plan["methods"].get("aligned-stems")==sap.digest(sap.canonical(recipe)),"alignment plan binding")
        aligned={a["waveform"]["track"]:a for a in desc["artifacts"] if a["waveform"] and a["waveform"]["mapping"]=="ALIGNED_FULL"}
        sap.need(set(aligned)==sap.TRACKS and all(a["sha256"]==recipe["stems"][k] and a["waveform"]["recipe_sha256"]==plan["methods"]["aligned-stems"] and sap.file_sha(sap.safe(Path(root),a["path"]))==a["sha256"] for k,a in aligned.items()),"alignment actual retained stems")
        return True
