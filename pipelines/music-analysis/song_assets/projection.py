"""T02/T03 bounded native-stage-to-SAP adapter. PCM source/controlled aligned
stems first. No source acquisition, model dispatch, fabricated context identity,
knowledge admission, or replacement producer. Stage resolver reads exact native
ledger; production context and FFmpeg compressed source integration follow T04.
"""
from pathlib import Path
from fractions import Fraction
import shutil
import math
import numpy as np
import soundfile as sf
import sap

STAGES={"acoustic","harmony_structure","production","separation","arrangement","vocal_pitch","asr_omni","asr_whisper","association_omni","association_whisper"}
CONTRACT_FILES=("manifest-index.sql","manifest.schema.json","records.schema.json","song-review.schema.json","creative-adaptation.schema.json")
MIME={".json":"application/json",".jsonl":"application/x-ndjson",".npz":"application/x-npz",".wav":"audio/wav",".flac":"audio/flac"}

class NativeStages:
    """Read actual ledger rows, with original source/write-receipt and exact
    producer identity checks. No historical context or completion invented.
    Caller must have verified exact producer deployment (HEAD + manifest).
    """
    def __init__(self,db,content,identities,identity):
        from knowledge_consumption import integrity
        self.db,self.content,self.identity=db,content,identity
        self.ids=dict(identities)
        sap.need(sap.pin(content) and set(self.ids)<=STAGES,"stage selection")
        self.read=integrity.read
        self.context=None
        self.context_binding=None
    @classmethod
    def from_context(cls,db,content,context_identity,bundle,profile):
        from knowledge_consumption import replay
        from unified import identity
        binding,old,obs=replay.snapshot(db,bundle,profile,content,context_identity)
        sap.need(old["acceptedClaims"]==0,"noncandidate original context")
        result=cls(db,content,{n:v["identity"] for n,v in obs.items()},identity)
        result.context=(bundle,profile,context_identity)
        result.context_binding=binding
        return result
    def snapshot(self):
        if self.context is not None:
            from knowledge_consumption import replay
            bundle,profile,ci=self.context
            binding,old,obs=replay.snapshot(self.db,bundle,profile,self.content,ci)
            sap.need(binding==self.context_binding and old["acceptedClaims"]==0 and {n:v["identity"] for n,v in obs.items()}==self.ids,"native context drift")
        out={}
        for n,i in sorted(self.ids.items()):
            sap.need(sap.pin(i),"stage identity")
            p,inputs=self.read(self.db,self.content,n,i,self.identity)
            out[n]={"identity":i,"payload_sha256":sap.digest(sap.canonical(p)),
                    "inputs_sha256":sap.digest(sap.canonical(inputs)),"payload":p}
        return out
    def links(self):
        return {"format":"sap-native-stage-links/1","content_sha256":self.content,
                "stages":{n:{k:v for k,v in x.items() if k!="payload"} for n,x in self.snapshot().items()},
                "context_identity":self.context[2] if self.context else None,
                "context_binding":self.context_binding,"acceptedClaims":0}
    def resolve(self,doc,desc,plan):
        expected=self.links()
        if doc!=expected or self.content!=desc["source"]["content_sha256"]:return False
        if plan["input_pins"].get("native_stages")!=expected["stages"] or plan["input_pins"].get("native_context")!=expected["context_binding"]:return False
        return all(v["historical_stage"] is None for v in desc["provenance"])

class Builder:
    """Fresh private staging with explicit component states and real files.
    Do not pass unverified observations as native stage evidence.
    """
    def __init__(self,root,source,source_ref,contract,producer_head,producer_manifest,stages,profile="generation-assets",*,source_clock=None):
        self.root,self.source,self.contract=map(Path,(root,source,contract))
        self.root.mkdir(mode=0o700,parents=True,exist_ok=False)
        self.source_clock=source_clock
        if source_clock is None:
            info=sf.info(str(self.source))
            sap.need(info.format in ("WAV","FLAC") and info.frames>0,"PCM source scope")
            timeline={"kind":"DECODED_SOURCE_FRAME","sample_rate_hz":info.samplerate,"frame_count":info.frames,"source_channels":info.channels,"interval_semantics":"HALF_OPEN"}
            clock_recipe=sap.digest(sap.canonical({"format":"sap-pcm-clock/1","format_actual":info.format,"subtype":info.subtype}))
        else:
            from source_clock import NativeClock
            sap.need(isinstance(source_clock,NativeClock),"native clock type")
            source_clock.check_source(self.source)
            timeline=source_clock.timeline
            clock_recipe=source_clock.recipe_sha256
        self.N,self.R=timeline["frame_count"],timeline["sample_rate_hz"]
        self.stages=stages
        self.obs=stages.snapshot()
        h=sap.file_sha(self.source);sap.need(h==stages.content,"native source mismatch")
        self.methods={n:x["inputs_sha256"] for n,x in self.obs.items()}
        self.methods["projection"]=sap.digest(sap.canonical({"format":"sap-projection/1","time":"decimal-seconds-to-source-frame-ties-even"}))
        self.methods["source-clock"]=clock_recipe
        self.methods["interval-render"]=sap.digest(sap.canonical({"format":"sap-interval-render/1","sum":"unscaled-float32"}))
        self.methods["timbre"]=sap.digest(sap.canonical({"format":"sap-spectral-reference/1","window_s":1,"fft":2048,"bins":24,"min_rms":.005}))
        self.desc={"format":"audio-kg-song-asset/1","source":{"content_sha256":h,"bytes":self.source.stat().st_size,"source_ref":source_ref,"decode_recipe_sha256":self.methods["source-clock"]},
           "build":{"id":"0"*64,"producer_head":producer_head,"producer_manifest_sha256":producer_manifest,"profile_sha256":"0"*64,"status":"PARTIAL"},
           "timeline":timeline,
           "rights":{k:{"status":"UNKNOWN","receipt_sha256":None} for k in sap.USAGES},
           "components":{k:{"status":"NOT_RUN","artifacts":[],"reason":"no qualified output in this build"} for k in sap.COMPONENTS},
           "provenance":[],"artifacts":[],"acceptedClaims":0}
        self.profile={"name":profile,"required":sap.PROFILES[profile],"retention":"FULL_ALIGNED_STEMS" if profile=="generation-assets" else "REFERENCE_ONLY"}
        self.meta={"content_sha256":h,"features":{}}
        self.quality={"projection_omissions":{},"stage_status":{n:x["payload"].get("status") for n,x in self.obs.items()},"limitations":["candidate technical data, not verified music or singer identity"]}
        if source_clock is not None:
            self.quality["native_clock"]=source_clock.receipt
            if source_clock.acoustic_quality is not None:
                self.quality["decoded_acoustic_qa"]=source_clock.acoustic_quality
                self.methods["decoded-acoustic-qa"]=source_clock.acoustic_quality["recipe_sha256"]
        self.interval_candidates=[];self.alignment_resolver=None
        self.parts=[];self.summaries={"package":{},"components":{},"artifacts":{}}
        self.prov("projection","projection",[h])
        for n,x in self.obs.items():self.prov(n,n,[h,x["payload_sha256"]])
    def prov(self,id,method,pins):
        self.desc["provenance"].append(dict(id=id,method=method,producer_manifest_sha256=self.desc["build"]["producer_manifest_sha256"],model_checkpoint_sha256=None,config_sha256=self.methods[method],input_sha256=list(dict.fromkeys(pins)),historical_stage=None,external_receipt_sha256=None))
    def path(self,rel):
        p=self.root/rel;p.parent.mkdir(parents=True,exist_ok=True);return p
    def add(self,aid,rel,component,prov,summary,metrics,w=None):
        p=self.root/rel
        a=dict(id=aid,path=rel,sha256=sap.file_sha(p),bytes=p.stat().st_size,media_type=MIME[p.suffix],provenance_id=prov,waveform=w)
        sap.need(not any(v["id"]==aid or v["path"]==rel for v in self.desc["artifacts"]),"artifact duplicate")
        self.desc["artifacts"].append(a)
        c=self.desc["components"][component];c["artifacts"].append(aid);c.update(status="PARTIAL",reason="scoped candidate output; profile integration pending")
        self.summaries["artifacts"][aid]=dict(summary_md=summary,summary_json=metrics)
        return a
    def json(self,aid,rel,component,prov,value,summary,metrics=None):
        sap.put_json(self.path(rel),value);return self.add(aid,rel,component,prov,summary,metrics or {})
    def array(self,aid,rel,component,prov,arrays,units,axes,summary,extra=None):
        sap.need(set(arrays)==set(units)==set(axes),"array metadata")
        np.savez_compressed(self.path(rel),**arrays)
        self.meta["features"][aid]={"schema":"sap-feature/1","arrays":{k:{"shape":list(v.shape),"dtype":str(v.dtype),"unit":units[k],"axes":axes[k]} for k,v in arrays.items()},**(extra or {})}
        self.add(aid,rel,component,prov,summary,{"array_count":len(arrays)})
    def records(self,aid,rel,component,prov,rows,summary):
        if not rows:return
        self.path(rel).write_bytes(b"".join(sap.canonical(x)+b"\n" for x in rows))
        self.add(aid,rel,component,prov,summary,{"record_count":len(rows)})
        # Index meaningful interval assets; no per-frame row duplication.
        for z in rows:
            if z["record_type"]=="interval_asset" or z["kind"] in ("section","lyric"):
                self.parts.append(dict(id="part-"+z["id"],component_key=component,artifact_id=aid,label=z["kind"],kind=z["kind"],start_frame=z["start_frame"],end_frame=z["end_frame"],locator_json={"kind":"record","id":z["id"]},summary_md=z["kind"]+" candidate",summary_json={"track":z["track"]},state=z["state"]))
    def frame(self,t):
        sap.need(type(t) in (int,float) and math.isfinite(t),"invalid native time")
        return round(Fraction(str(t))*self.R)
    def event(self,stage,kind,i,start,end,value,track="mix",state="CANDIDATE"):
        a=self.frame(start);b=None if end is None else self.frame(end)
        try:sap.interval(a,b,self.N)
        except ValueError:
            self.quality["projection_omissions"][stage]=self.quality["projection_omissions"].get(stage,0)+1
            return None
        return dict(record_type="event",id=f"{stage}-{kind}-{i}",track=track,kind=kind,start_frame=a,end_frame=b,state=state,provenance_id=stage,value=value,quality_flags=["NATIVE_TIME_ROUNDED"])
    def project(self):
        """Project actual stage payloads; preserve abstention and native scope."""
        rows=lambda x:[v for v in x if v is not None]
        p=self.obs.get("acoustic",{}).get("payload")
        if p:
            scalars={k:np.array([p[k]],dtype="<f8") for k in ("rms_linear","peak_linear","near_full_scale_fraction") if p.get(k) is not None}
            if scalars:self.array("acoustic","features/acoustic.npz","acoustic","acoustic",scalars,{k:"linear" if k!="near_full_scale_fraction" else "fraction" for k in scalars},{k:["value"] for k in scalars},"Native mono acoustic measurements")
            g=p.get("beat_grid_candidate",{})
            self.records("beats","events/beats.jsonl","rhythm","acoustic",rows(self.event("acoustic","beat",i,t,None,{"index":i,"downbeat":None,"bar_index":None,"bpm":g.get("tempo_bpm")}) for i,t in enumerate(g.get("times_s",[]))),"Beat-grid candidates; meter/downbeat unknown")
        p=self.obs.get("harmony_structure",{}).get("payload")
        if p:
            self.records("chords","events/chords.jsonl","harmony","harmony_structure",rows(self.event("harmony_structure","chord",i,z["start_s"],z["end_s"],{"label":z["label"],"vocabulary":"triad-24/1","score":z["similarity"],"label_state":"LABEL" if z["label"] is not None else "AMBIGUOUS"},state="CANDIDATE" if z["label"] is not None else "AMBIGUOUS") for i,z in enumerate(p.get("chord_windows",[]))),"Native triad candidates; null is ambiguity, not silence")
            boundaries=sorted({0.0,*[z["time_s"] for z in p.get("boundary_candidates_s",[]) if 0<self.frame(z["time_s"])<self.N],self.N/self.R})
            if p.get("status")=="CANDIDATE":
                self.records("sections","events/sections.jsonl","structure","harmony_structure",rows(self.event("harmony_structure","section",i,a,b,{"label":None,"repeat_group":None,"method":"native-novelty-boundary"}) for i,(a,b) in enumerate(zip(boundaries,boundaries[1:]))),"Unlabeled sections from novelty boundaries; not verse/chorus")
            if p.get("vector"):
                a=np.asarray(p["vector"],dtype="<f4");self.array("embeddings","features/embeddings.npz","embeddings","harmony_structure",{"vector":a},{"vector":"mixed-handcrafted-descriptors"},{"vector":["descriptor"]},"Handcrafted MFCC/chroma vector, not singer identity",{"kind":p.get("embedding_kind")})
        # A retained waveform is not automatically aligned. Preserve native
        # stem-local observations, but do not label local offsets as source frames.
        stem_stages={n:v for n,v in self.obs.items() if n in ("arrangement","vocal_pitch","asr_omni","asr_whisper","association_omni","association_whisper")}
        aligned=all(any(a["id"]==k and a["waveform"] and a["waveform"]["mapping"]=="ALIGNED_FULL" for a in self.desc["artifacts"]) for k in sap.TRACKS)
        if stem_stages:
            native={"format":"sap-native-stem-observations/1","content_sha256":self.desc["source"]["content_sha256"],"timebase":"NATIVE_STEM_OR_DECODER_LOCAL_UNQUALIFIED" if not aligned else "NATIVE_LOCAL_WITH_QUALIFIED_COMMON_COORDINATES","stages":stem_stages,"acceptedClaims":0}
            self.json("native-stem-observations","evidence/native-stem-observations.json","evidence","projection",native,"Native stem/ASR candidates retained; no source-frame alignment asserted",{"stage_count":len(stem_stages)})
            for stage,comp in (("vocal_pitch","melody"),("arrangement","arrangement"),("asr_omni","lyrics"),("asr_whisper","lyrics")):
                if stage in stem_stages:
                    c=self.desc["components"][comp]
                    if "native-stem-observations" not in c["artifacts"]:c["artifacts"].append("native-stem-observations")
                    c.update(status="PARTIAL",reason="native candidates preserved; "+("qualified common coordinate geometry, not acoustic truth" if aligned else "source-time alignment unqualified"))
        p=self.obs.get("vocal_pitch",{}).get("payload") if aligned else None
        if p:
            f=[(self.frame(t),hz,rms) for t,hz,rms in p.get("frames",[]) if 0<=self.frame(t)<self.N]
            # Only retained energy-gated YIN candidates. Valid is candidate
            # presence, not a voiced/unvoiced classification.
            if f and all(a[0]<b[0] for a,b in zip(f,f[1:])):
                arrays={"frame":np.array([z[0] for z in f],"<i8"),"hz":np.array([z[1] for z in f],"<f4"),"valid":np.ones(len(f),dtype=bool),"rms":np.array([z[2] for z in f],"<f4")}
                self.array("pitch","features/pitch.npz","melody","vocal_pitch",arrays,{"frame":"source-frame","hz":"Hz","valid":"candidate-presence","rms":"linear"},{k:["candidate_frame"] for k in arrays},"Sparse energy-gated YIN F0 candidates",{"limitations":p.get("limitations",[])})
            self.records("notes","events/notes.jsonl","melody","vocal_pitch",rows(self.event("vocal_pitch","note",i,z["start_s"],z["end_s"],{"midi":z["midi"],"f0_hz":None,"velocity":None,"pitch_curve_asset_id":"pitch" if f and any(a["id"]=="pitch" for a in self.desc["artifacts"]) else None},"vocals") for i,z in enumerate(p.get("note_candidates",[])) if 0<=z["midi"]<=127),"Unverified semitone-run notes")
        p=self.obs.get("arrangement",{}).get("payload") if aligned else None
        if p:
            self.records("activity","events/activity.jsonl","arrangement","arrangement",rows(self.event("arrangement","activity",f"{k}-{i}",z["start_s"],z["end_s"],{"rms":z["rms"],"label":None},k,"MEASURED") for k,st in p.get("stems",{}).items() if k in sap.TRACKS for i,z in enumerate(st["windows"])),"Estimated-stem RMS activity")
        lyric=[]
        for backend in ("omni","whisper"):
            name="asr_"+backend;p=self.obs.get(name,{}).get("payload") if aligned else None
            if p:
                for i,z in enumerate(p.get("segments",[])):
                    if not z.get("text","").strip():
                        self.quality.setdefault("asr_projection_abstentions",[]).append({"stage":name,"segment":i,"reason":"EMPTY_TEXT_NOT_NO_SINGING"});continue
                    if backend=="whisper" and (z.get("compression_ratio",0)>2.4 or z.get("no_speech_prob",0)>.6 and z.get("avg_logprob",0)<-1):
                        self.quality.setdefault("asr_projection_abstentions",[]).append({"stage":name,"segment":i,"reason":"DECODER_DIAGNOSTIC_REJECTED"});continue
                    row=self.event(name,"lyric",i,z["start"],z["end"],{"text":z["text"],"language":None,"granularity":"CHUNK","alignment":"INPUT_CHUNK" if p.get("time_kind")=="input_chunk_only" else "DECODER_SEGMENT" if p.get("time_kind")=="decoder_segment_candidate" else "NONE","text_state":"TEXT"},"vocals")
                    if row:lyric.append(row)
        if lyric:self.records("lyrics","events/lyrics.jsonl","lyrics",lyric[0]["provenance_id"],lyric,"Separate native ASR candidates; no syllable alignment")
        p=self.obs.get("production",{}).get("payload")
        if p:self.quality["production_proxy"]=p
    def retain(self,stems,alignment_recipe,*,qualification=None):
        """Only actual pinned separation bytes, or controlled fixture with
        independently constructed alignment. No inferred alignment from length.
        The production caller must supply a qualified alignment recipe.
        """
        p=self.obs.get("separation",{}).get("payload")
        sap.need(p is not None and set(stems)==sap.TRACKS and set(p["stems"])==sap.TRACKS,"separation scope")
        sap.need(isinstance(alignment_recipe,dict) and alignment_recipe.get("kind") in ("CONTROLLED_SYNTHETIC_FULL_ALIGNMENT","UNQUALIFIED_NATIVE_STEM_ALIGNMENT","QUALIFIED_HISTORICAL_R29_COMMON_COORDINATES","QUALIFIED_LIVE_STAGE_MAJOR_COMMON_COORDINATES") and alignment_recipe.get("source_sha256")==self.desc["source"]["content_sha256"] and alignment_recipe.get("stems")==p["stems"],"alignment source/stems binding")
        aligned=alignment_recipe["kind"]!="UNQUALIFIED_NATIVE_STEM_ALIGNMENT"
        if alignment_recipe["kind"]=="QUALIFIED_HISTORICAL_R29_COMMON_COORDINATES":
            from historical_alignment import HistoricalAlignment
            sap.need(isinstance(qualification,HistoricalAlignment) and qualification.recipe==alignment_recipe and qualification.stages is self.stages,"historical alignment resolver required")
            self.alignment_resolver=qualification.resolve
        elif alignment_recipe["kind"]=="QUALIFIED_LIVE_STAGE_MAJOR_COMMON_COORDINATES":
            from live_alignment import LiveAlignment
            sap.need(isinstance(qualification,LiveAlignment) and qualification.recipe==alignment_recipe and qualification.stages is self.stages,"live alignment resolver required")
            self.alignment_resolver=qualification.resolve
        elif aligned:
            sap.need(p.get("status")=="CONTROLLED_SYNTHETIC_STEMS","synthetic alignment cannot qualify estimated stems")
            def fixture_resolver(root,desc,plan):
                current=self.stages.snapshot()["separation"]["payload"]
                return current["status"]=="CONTROLLED_SYNTHETIC_STEMS" and current["stems"]==alignment_recipe["stems"] and sap.read_json(root/"quality.json")["alignment_recipe"]==alignment_recipe and plan["methods"]["aligned-stems"]==sap.digest(sap.canonical(alignment_recipe)) and {a["waveform"]["track"]:a["sha256"] for a in desc["artifacts"] if a["waveform"] and a["waveform"]["mapping"]=="ALIGNED_FULL"}==current["stems"]
            self.alignment_resolver=fixture_resolver
        self.methods["aligned-stems"]=sap.digest(sap.canonical(alignment_recipe))
        self.prov("aligned-stems","aligned-stems",[self.desc["source"]["content_sha256"],*p["stems"].values()])
        self.quality["alignment_recipe"]=alignment_recipe
        for track,src in sorted(stems.items()):
            src=Path(src);sap.need(sap.file_sha(src)==p["stems"][track],"stem hash drift")
            info=sf.info(str(src));encoding={"PCM_16":"PCM_S16","PCM_24":"PCM_S24","PCM_32":"PCM_S32","FLOAT":"PCM_F32"}.get(info.subtype)
            sap.need(info.format in ("WAV","FLAC") and encoding is not None,"unsupported retained stem")
            rel=f"audio/{track}."+info.format.lower()
            dst=self.path(rel)
            with src.open("rb") as f,dst.open("xb") as out:shutil.copyfileobj(f,out)
            w=dict(track=track,sample_rate_hz=info.samplerate,channels=info.channels,frame_count=info.frames,encoding=encoding,mapping="ALIGNED_FULL" if aligned else "UNKNOWN",recipe_sha256=self.methods["aligned-stems"])
            sap.validate_wave(dst,w,self.N,self.R)
            sap.need(sap.file_sha(dst)==p["stems"][track],"retained stem bytes drift")
            self.add(track,rel,"stems","aligned-stems","Retained exact "+track+" waveform; "+("qualified common coordinate geometry" if aligned else "alignment unqualified"),{"frames":info.frames,"mapping":w["mapping"]},w)
        if aligned:self.desc["components"]["stems"].update(status="AVAILABLE",reason=None)
        else:self.desc["components"]["stems"].update(status="PARTIAL",reason="actual stems retained; source-time alignment unqualified")
    def vocal_material(self):
        """Compact per-second spectral envelope and ranked reference regions.
        Not neural singer embedding or independent voicing/separation quality."""
        a=next((a for a in self.desc["artifacts"] if a["id"]=="vocals"),None)
        if not a or a["waveform"]["mapping"]!="ALIGNED_FULL":return
        y,S=sf.read(self.root/a["path"],dtype="float32",always_2d=True)
        self.prov("timbre","timbre",[a["sha256"]])
        frames=[];rms=[];envelopes=[];regions=[]
        for lo in range(0,len(y),S):
            hi=min(len(y),lo+S);v=y[lo:hi].mean(axis=1)
            if len(v)<2048:continue
            e=float(np.sqrt(np.mean(v.astype("float64")**2)))
            if e<.005:continue
            segments=np.lib.stride_tricks.sliding_window_view(v,2048)[::1024]
            power=(np.abs(np.fft.rfft(segments*np.hanning(2048),axis=1))**2).mean(axis=0)
            band=np.array([np.log1p(x.mean()) for x in np.array_split(power,24)],"<f4")
            start=round(Fraction(lo*self.R,S));end=round(Fraction(hi*self.R,S))
            if not 0<=start<end<=self.N:continue
            frames.append(start);rms.append(e);envelopes.append(band);regions.append((e,start,end))
        if not frames:
            self.quality["vocal_material_abstention"]="NO_ENERGY_ELIGIBLE_WINDOWS_NOT_NO_SINGING";return
        self.array("timbre","features/timbre.npz","timbre","timbre",{"frame":np.array(frames,"<i8"),"rms":np.array(rms,"<f4"),"log_power_bands":np.asarray(envelopes,"<f4")},{"frame":"source-frame","rms":"linear","log_power_bands":"log1p FFT power"},{"frame":["window"],"rms":["window"],"log_power_bands":["window","frequency_bin_group"]},"Vocal-stem spectral envelope candidates; not disentangled timbre",{"limitations":["energy selection, not singer/voicing/bleed qualification"],"fft":2048,"sample_rate_hz":S})
        self.prov("interval-render","interval-render",[a["sha256"]])
        clips=[]
        for i,(e,start,end) in enumerate(sorted(regions,key=lambda z:(-z[0],z[1]))[:8]):
            clips.append(dict(record_type="interval_asset",id=f"vocal-ref-{i}",kind="VOCAL_REFERENCE",track="vocals",source_artifact_ids=["vocals"],start_frame=start,end_frame=end,recipe={"operation":"SLICE","recipe_sha256":self.methods["interval-render"]},state="CANDIDATE",provenance_id="interval-render",quality={"status":"UNASSESSED","flags":["ENERGY_SELECTED","NOT_VOICING_VERIFIED"],"scores":{"voiced_fraction":None,"clip_fraction":None,"residual_accompaniment":None}}))
        self.interval_candidates.extend(clips)
    def instrument_material(self):
        """Bounded, energy/clipping-screened estimated stem excerpts. No
        exact instrument, verified phrase/beat-loop or isolated source claim."""
        arts={a["id"]:a for a in self.desc["artifacts"] if a["waveform"] and a["waveform"]["mapping"]=="ALIGNED_FULL"}
        if not sap.TRACKS<=set(arts):return
        keys=("bass","drums","other")
        self.methods["instrument-material"]=sap.digest(sap.canonical({"format":"sap-instrument-reference/1","window_seconds":4,"max_per_track":3,"min_rms":.005,"max_clip_fraction":.001,"selection":"nonoverlapping energy ranked"}))
        self.prov("instrument-material","instrument-material",[arts[k]["sha256"] for k in keys])
        self.quality["instrument_material"]={}
        for track in (*keys,"accompaniment"):
            ids=list(keys) if track=="accompaniment" else [track]
            S=arts[ids[0]]["waveform"]["sample_rate_hz"];M=arts[ids[0]]["waveform"]["frame_count"]
            from contextlib import ExitStack
            regions=[]
            with ExitStack() as stack:
                fs=[stack.enter_context(sf.SoundFile(self.root/arts[k]["path"])) for k in ids]
                for lo in range(0,M,4*S):
                    hi=min(M,lo+4*S)
                    if hi-lo<S:continue
                    values=[f.read(hi-lo,dtype="float32",always_2d=True) for f in fs]
                    y=values[0] if len(values)==1 else np.sum(values,axis=0,dtype="float32")
                    e=float(np.sqrt(np.mean(y.astype("float64")**2)));clip=float(np.mean(np.abs(y)>=.999))
                    a=round(Fraction(lo*self.R,S));b=round(Fraction(hi*self.R,S))
                    if e>=.005 and clip<=.001 and 0<=a<b<=self.N:regions.append((e,a,b,clip))
            self.quality["instrument_material"][track]={"eligible_windows":len(regions),"selected_windows":min(3,len(regions))}
            for i,(e,a,b,clip) in enumerate(sorted(regions,key=lambda z:(-z[0],z[1]))[:3]):
                self.interval_candidates.append(dict(record_type="interval_asset",id=f"{track}-reference-{i}",kind="SECTION",track=track,source_artifact_ids=ids,start_frame=a,end_frame=b,recipe={"operation":"SLICE" if len(ids)==1 else "SUM_ALIGNED_STEMS","recipe_sha256":self.methods["interval-render"]},state="CANDIDATE",provenance_id="instrument-material",quality={"status":"SCREENED","flags":["ENERGY_CLIPPING_SCREEN_ONLY","FIXED_WINDOW_NOT_VERIFIED_PHRASE_OR_LOOP"],"scores":{"voiced_fraction":None,"clip_fraction":clip,"residual_accompaniment":None}}))
    def mix_material(self):
        """Virtual source-master references for candidate sections. No audio copy,
        no invented bar grid/section labels; original must resolve at readback."""
        path=self.root/"events/sections.jsonl"
        if not path.is_file():return
        import json
        if not any(p["id"]=="interval-render" for p in self.desc["provenance"]):
            self.prov("interval-render","interval-render",[self.desc["source"]["content_sha256"]])
        # Keep mix and vocal references independently bound to actual sources.
        self.prov("mix-interval","interval-render",[self.desc["source"]["content_sha256"],sap.file_sha(path)])
        for i,line in enumerate(path.read_text(encoding="utf-8").splitlines()):
            row=json.loads(line)
            if row["kind"]!="section":continue
            self.interval_candidates.append(dict(record_type="interval_asset",id=f"mix-section-{i}",kind="SECTION",track="mix",source_artifact_ids=["source-master"],start_frame=row["start_frame"],end_frame=row["end_frame"],recipe={"operation":"SLICE","recipe_sha256":self.methods["interval-render"]},state="CANDIDATE",provenance_id="mix-interval",quality={"status":"UNASSESSED","flags":["SECTION_BOUNDARY_CANDIDATE"],"scores":{"voiced_fraction":None,"clip_fraction":None,"residual_accompaniment":None}}))
    def finish(self,dest,*,semantic_runner=None):
        """Seal a scoped partial result; never promote missing semantic outputs."""
        from stem_activity import measure
        activity=measure(self.root,self.desc["artifacts"],self.N,self.R)
        if activity is not None:
            self.methods["stem-activity"]=activity["recipe_sha256"]
            self.prov("stem-activity","stem-activity",[self.desc["source"]["content_sha256"],*[z["artifact_sha256"] for z in activity["tracks"].values()]])
            self.json("stem-activity","evidence/stem-activity.json","arrangement","stem-activity",activity,"Multiscale RMS of aligned estimated stems; no section or instrument truth",{"track_count":len(activity["tracks"]),"change_count":sum(len(z["selected_changes"]) for z in activity["tracks"].values())})
        from harmony_evidence import measure as measure_harmony
        import json
        chord_path=self.root/"events/chords.jsonl"
        chords=[json.loads(line) for line in chord_path.read_text(encoding="utf-8").splitlines()] if chord_path.is_file() else []
        harmony=measure_harmony(self.root,self.desc["artifacts"],self.N,self.R,chords)
        if harmony is not None:
            self.methods["accompaniment-harmony"]=harmony["recipe_sha256"]
            pins=[self.desc["source"]["content_sha256"],*harmony["stem_pins"].values()]
            if chord_path.is_file():pins.append(sap.file_sha(chord_path))
            self.prov("accompaniment-harmony","accompaniment-harmony",pins)
            self.json("accompaniment-harmony","evidence/accompaniment-harmony.json","harmony","accompaniment-harmony",harmony,"Accompaniment triad and independent bass pitch-class candidates; no verified harmony",harmony["summary"])
        from vocal_runs import measure as measure_vocal_runs
        note_path=self.root/"events/notes.jsonl";lyric_path=self.root/"events/lyrics.jsonl"
        if note_path.is_file():
            notes=[json.loads(line) for line in note_path.read_text(encoding="utf-8").splitlines()]
            lyrics=[json.loads(line) for line in lyric_path.read_text(encoding="utf-8").splitlines()] if lyric_path.is_file() else []
            runs=measure_vocal_runs(notes,lyrics,self.N,self.R)
            if runs is not None:
                self.methods["vocal-note-runs"]=runs["recipe_sha256"]
                pins=[self.desc["source"]["content_sha256"],sap.file_sha(note_path)]
                if lyric_path.is_file():pins.append(sap.file_sha(lyric_path))
                self.prov("vocal-note-runs","vocal-note-runs",pins)
                self.json("vocal-note-runs","evidence/vocal-note-runs.json","melody","vocal-note-runs",runs,"Vocal note-run candidates and ASR interval overlap; not lyric or phrase alignment",runs["summary"])
        self.instrument_material()
        self.mix_material()
        if self.interval_candidates:
            self.records("intervals","assets/intervals.jsonl","intervals","interval-render",self.interval_candidates,"Virtual source/stem candidate intervals; use qualification unknown")
        links=self.stages.links()
        self.json("stage-links","evidence/stage-links.json","evidence","projection",links,"Exact native stage identities and payload digests",{"stage_count":len(links["stages"])})
        self.json("metadata","metadata.json","metadata","projection",self.meta,"Source and actual feature descriptors")
        if semantic_runner is not None and callable(getattr(semantic_runner,"reuse_quality",None)):
            self.quality=semantic_runner.reuse_quality(self.quality)
        self.json("quality","quality.json","metadata","projection",self.quality,"Scoped measurement and projection limitations")
        if "decoded_acoustic_qa" in self.quality or "production_proxy" in self.quality:self.desc["components"]["production"].update(status="PARTIAL",artifacts=["quality"],reason="decoded-file measurements and/or native proxies; no artistic quality verdict")
        import semantic
        brief=semantic.brief(self.root,self.desc)
        self.json("evidence-brief","evidence/evidence-brief.json","semantic","projection",brief,"Deterministic measurements and selected candidate records; no listening implied",{"evidence_cards":len(brief["cards"])})
        semantic_resolver=None;semantic_pin={}
        if semantic_runner is not None:
            try:
                pair=semantic_runner.execute(brief,self.contract)
            except Exception as error:
                self.json("semantic-attempt","evidence/semantic-attempt.json","semantic","projection",{"status":"FAILED","error_type":type(error).__name__,"scope":semantic_runner.profile["scope"]},"Semantic attempt failed; other assets preserved")
                self.desc["components"]["semantic"]["reason"]="review/adaptation attempt failed"
            else:
                receipt=semantic_runner.receipt
                self.methods["semantic-request"]=semantic_runner.profile_sha
                self.prov("semantic-run","semantic-request",[receipt["evidence_sha256"],receipt["request_sha256"],receipt["response_sha256"]])
                self.json("semantic-run","evidence/semantic-run.json","semantic","semantic-run",receipt,"Actual semantic return and exact evidence pins; scope "+receipt["profile"]["scope"])
                review,adapt=pair["review"],pair["adaptation"]
                self.json("song-review","evidence/song-review.json","semantic","semantic-run",review,"Candidate critique: "+review["summary"]["distinctive"],{"status":review["status"],"finding_count":len(review["findings"]),"scope":receipt["profile"]["scope"]})
                self.json("creative-adaptation","evidence/creative-adaptation.json","semantic","semantic-run",adapt,"Candidate adaptation: "+adapt["summary"],{"status":adapt["status"],"plan_count":len(adapt["plans"]),"scope":receipt["profile"]["scope"]})
                self.parts.extend(semantic.semantic_parts(pair))
                semantic_pin={"semantic_request":{"profile_sha256":semantic_runner.profile_sha,"evidence_sha256":receipt["evidence_sha256"]}}
                semantic_resolver=lambda root,desc,plan,parts:semantic_runner.resolve(root,desc,plan,parts,self.contract)
                self.desc["components"]["semantic"]["reason"]="candidate review and adaptation; "+receipt["profile"]["scope"]
        self.desc["components"]["metadata"].update(status="AVAILABLE",reason=None)
        b=self.desc["build"];b["profile_sha256"]=sap.digest(sap.canonical(self.profile))
        plan=dict(format="audio-kg-sap-plan/1",canonicalizer="python-json-sorted-v1",source=self.desc["source"],timeline=self.desc["timeline"],producer_head=b["producer_head"],producer_manifest_sha256=b["producer_manifest_sha256"],profile=self.profile,methods=self.methods,input_pins={"source":self.desc["source"]["content_sha256"],"native_stages":links["stages"],"native_context":links["context_binding"],**({"native_clock":self.source_clock.receipt} if self.source_clock is not None else {}),**semantic_pin},budgets={"llm_calls":getattr(semantic_runner,"llm_calls",1) if semantic_runner is not None else 0},renderer="sap-md/1",contract_pins={n:sap.file_sha(self.contract/n) for n in CONTRACT_FILES})
        self.json("plan","evidence/build-plan.json","evidence","projection",plan,"Pinned source, native stages and output recipe")
        b["plan_sha256"]=sap.file_sha(self.root/"evidence/build-plan.json")
        self.summaries["package"]={"summary_md":"Scoped candidate music assets; no verified claims","summary_json":{"native_stage_count":len(links["stages"]),"duration_frames":self.N}}
        for k,c in self.desc["components"].items():
            self.summaries["components"][k]={"summary_md":c["status"]+" — "+str(c["reason"] or "actual files present"),"summary_json":{"artifact_count":len(c["artifacts"])}}
        return sap.publish(self.root,dest,self.desc,self.summaries,self.parts,self.contract,source_path=self.source,stage_resolver=self.stages.resolve,source_clock=self.source_clock,semantic_resolver=semantic_resolver,alignment_resolver=self.alignment_resolver)

def read_interval(package,part_id,*,source_path=None):
    """Internal technical readback of verified package, not an authorization
    to deliver/export/use a voice. Model-specific exporters must resolve rights.
    """
    root=Path(package);sap.verify(root)
    db=sap.ro(root/"manifest.sqlite")
    try:
        row=db.execute("select p.locator_json,a.path from part p join artifact a on a.id=p.artifact_id where p.id=? and p.component_key='intervals'",(part_id,)).fetchone()
        sap.need(row is not None,"unknown interval part")
        import json
        loc=json.loads(row[0]);items=[json.loads(x) for x in sap.safe(root,row[1]).read_text().splitlines()]
        hits=[x for x in items if x["id"]==loc["id"]]
        sap.need(len(hits)==1 and hits[0]["quality"]["status"]!="REJECTED","interval unavailable")
        z=hits[0];N,R=db.execute("select frame_count,sample_rate_hz from package").fetchone()
        if z["source_artifact_ids"]==["source-master"]:
            sap.need(source_path is not None,"source-master original unavailable")
            src=Path(source_path);source_sha,source_bytes,C=db.execute("select content_sha256,source_bytes,source_channels from package").fetchone()
            sap.need(src.is_file() and not src.is_symlink() and src.stat().st_size==source_bytes and sap.file_sha(src)==source_sha,"source-master source drift")
            plan=sap.read_json(root/"evidence/build-plan.json")
            receipt=plan["input_pins"].get("native_clock")
            a,b=sap.map_interval(z["start_frame"],z["end_frame"],N,R,R,N)
            if receipt is not None:
                from source_clock import NativeClock
                clock=NativeClock(src,source_sha,duration=receipt["recipe"]["duration_profile"],keep_pcm=True)
                sap.need(clock.receipt==receipt,"source-master decode receipt drift")
                y=clock.pcm[a:b].copy()
            else:
                with sf.SoundFile(src) as f:
                    sap.need((f.frames,f.samplerate,f.channels)==(N,R,C) and f.format in ("WAV","FLAC"),"source-master PCM clock")
                    f.seek(a);y=f.read(b-a,dtype="float32",always_2d=True)
            sap.need(y.shape==(b-a,C) and np.isfinite(y).all(),"source-master readback")
            return y,R
        arrays=[];rates=[]
        for aid in z["source_artifact_ids"]:
            path,descriptor=db.execute("select path,descriptor_json from artifact where id=?",(aid,)).fetchone()
            w=json.loads(descriptor)["waveform"];sap.need(w["mapping"]=="ALIGNED_FULL","interval not aligned")
            a,b=sap.map_interval(z["start_frame"],z["end_frame"],N,R,w["sample_rate_hz"],w["frame_count"])
            with sf.SoundFile(sap.safe(root,path)) as f:
                f.seek(a);y=f.read(b-a,dtype="float32",always_2d=True)
            sap.need(len(y)==b-a and np.isfinite(y).all(),"interval readback");arrays.append(y);rates.append(w["sample_rate_hz"])
        sap.need(len(set(rates))==1 and len({a.shape for a in arrays})==1,"interval geometry")
        y=arrays[0] if z["recipe"]["operation"]=="SLICE" else np.sum(arrays,axis=0,dtype="float32")
        return y,rates[0]
    finally:db.close()
