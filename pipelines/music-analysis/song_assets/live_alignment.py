"""Prospective same-rate coordinate qualification for an explicitly admitted
live stage-major arm. Actual supervised phase receipts, runtime, source and
waveform bytes are required; no authorization from a diagnostic alone.
This proves coordinate geometry only, not acoustic separation/event accuracy.
"""
import contextlib,tempfile
from pathlib import Path
import soundfile as sf
import sap,unified
from alignment import diagnose
from shared_pipeline.stage_major_engine import Run

RULE="SAP_COMMON_COORDINATE_GEOMETRY_SAME_RATE_44100_STEREO"
CHECKPOINT="8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4"
def phase_evidence(run,report,name):
    work=run.root/("phase-"+name)
    with contextlib.closing(sap.ro(run.root/"orchestration.sqlite")) as db:
        row=db.execute("select receipt from phase where name=?",(name,)).fetchone()
    sap.need(row is not None,"live phase missing")
    import json
    ledger=json.loads(row[0])
    req=work/"request.json";res=work/"child-result.json";sup=work/"supervision.json";tim=work/"child-timing.json"
    q,z,s,t=map(sap.read_json,(req,res,sup,tim))
    rq,rp,sp,tp=map(sap.file_sha,(req,res,sup,tim))
    sap.need(ledger["plan"]==run.plan and ledger["phase"]==name and ledger["terminal"]==sp and ledger["inputs"]==q["inputs"] and ledger["outputs"]==z["outputs"],"live phase ledger binding")
    sap.need(q["phase"]==name and q["plan"]==report["plan_sha256"] and q["config_sha256"]==run.config_sha256 and q["arm"]=="stage-major" and q["runtime"]==ledger["runtime"]==z["runtime"]==t["runtime"],"live request binding")
    sap.need(z["request_sha256"]==s["request_sha256"]==t["request_sha256"]==rq and s["result_sha256"]==t["result_sha256"]==rp,"live supervised result binding")
    sap.need(s["exit_code"]==0 and s["result"]=="success" and s["active_state"]=="inactive" and s["main_pid"]==s["control_pid"]==0 and s["effective_limits"]==q["limits"] and 0<s["memory_peak"]<=q["limits"]["memory_max"] and s["swap_peak"]==0,"live supervision terminal")
    phases=[v for v in report["phases"] if v["phase"]==name]
    sap.need(len(phases)==1 and phases[0]["child_timing"]==t and phases[0]["invocation_id"]==s["invocation_id"],"live timing report binding")
    return ledger,t,{"request_sha256":rq,"result_sha256":rp,"supervision_sha256":sp,"timing_sha256":tp}

class LiveAlignmentScope:
    """Use the existing private admitted-source receipt. The trusted caller
    resolves its actual GitHub authorization AND explicit coordinate rule;
    a locally manufactured receipt or a generic historical verdict is invalid.
    """
    def __init__(self,run,report_path,config_path,admission_path,authorize):
        sap.need(isinstance(run,Run) and callable(authorize),"live scope resolver")
        self.run=run;self.report_path=Path(report_path);self.config_path=Path(config_path);self.admission_path=Path(admission_path);self.authorize=authorize
        self.admission_sha=sap.file_sha(self.admission_path)
        self.check()
    def check(self):
        run=self.run
        sap.need(sap.file_sha(self.report_path)==run.report_sha256 and sap.file_sha(self.config_path)==run.config_sha256 and sap.file_sha(self.admission_path)==self.admission_sha,"live scope pin drift")
        report,cfg,a=map(sap.read_json,(self.report_path,self.config_path,self.admission_path))
        sap.need(report.get("source_kind")=="admitted" and report.get("measured") is True and report.get("status")=="DONE","live admitted arm required")
        sap.need(a.get("format")=="akg-stage-major-admission/1" and a.get("repo")=="kaicreator-mm/audio-kg" and a.get("issue")==236 and sap.pin(a.get("comment_sha256")),"live admission receipt")
        sap.need(report["admission"]=={"issue":a["issue"],"comment_id":a["comment_id"],"receipt_sha256":self.admission_sha} and a["head"]==run.git["head"] and a["tree"]==run.git["tree"] and a["config_sha256"]==run.config_sha256,"live admission binding")
        sap.need(1<=len(run.tracks)<=a["max_tracks"]<=2 and set(run.tracks)<=set(a["expected"]) and self.authorize(a,RULE) is True,"exact coordinate authority required")
        env=cfg["gpu"]["demucs_whisper"]
        sap.need(env["models"]["models/955717e8-8726e21a.th"]["sha256"]==CHECKPOINT and env["coordinate_runtime"]["format"]=="demucs-coordinate-runtime/1","live model coordinate recipe")
        return report,cfg,a
    def qualify(self,stages,clock,source,stems,retention):
        return LiveAlignment(self,stages,clock,source,stems,retention)

class LiveAlignment:
    def __init__(self,scope,stages,clock,source,stems,retention):
        self.scope=scope;self.stages=stages;self.clock=clock;self.source=Path(source);self.stems={k:Path(v) for k,v in stems.items()};self.retention=retention
        self.content=stages.content
        self.recipe=self.check()
    def check(self):
        run=self.scope.run;report,cfg,admission=self.scope.check()
        self.clock.check_source(self.source)
        h=self.content;T=self.clock.timeline;N=T["frame_count"]
        sap.need(h==self.clock.receipt["source_sha256"] and h in run.tracks and (T["sample_rate_hz"],T["source_channels"])==(44100,2),"live same-rate stereo scope")
        sap.need(self.clock.recipe["executables"]=={"ffmpeg":cfg["cpu_pins"]["ffmpeg_sha256"],"ffprobe":cfg["cpu_pins"]["ffprobe_sha256"]},"live decoder pins")
        track=run.tracks[h];sid=track["id"];art=track["artifacts"];obs=self.stages.snapshot()
        sap.need(set(obs)==set(track["observations"]) and all(v["payload"]==track["observations"][k] for k,v in obs.items()),"live native observation drift")
        pins={}
        for name in ("prepare","demucs","stem_cpu","omni","whisper"):
            ledger,t,p=phase_evidence(run,report,name);pins[name]=p
            if name=="prepare":sap.need(ledger["inputs"][sid]["source"]["sha256"]==h and ledger["outputs"][sid]["separation_input"]["sha256"]==art["separation_input"][1],"live prepare chain")
            if name=="demucs":
                timing=t["phase_timing"];coord=timing["coordinate_observation"]
                sap.need(timing["model_load_count"]==1 and coord["format"]=="demucs-live-coordinate-observation/1" and coord["runtime"]==cfg["gpu"]["demucs_whisper"]["coordinate_runtime"] and coord["alignment_qualified"] is False,"live coordinate observation")
                v=coord["tracks"][sid]
                sap.need(v["input_sha256"]==art["separation_input"][1]==ledger["inputs"][sid]["separation_input"]["sha256"] and v["routes"]==["DEMUCS_AUDIOFILE_FFMPEG_SUCCESS"] and v["normalized_pcm_exact"] is True and (v["input_frames"],v["loaded_frames"],v["rate_hz"],v["channels"])==(N,N,44100,2),"live loader coordinates")
                sap.need(v["stems"]=={k:{"sha256":art[k][1],"frames":N} for k in sap.TRACKS} and all(ledger["outputs"][sid][k]["sha256"]==art[k][1] for k in sap.TRACKS),"live stem output chain")
            if name=="stem_cpu":sap.need(ledger["inputs"][sid]["vocals"]["sha256"]==art["vocals"][1] and ledger["outputs"][sid]["vocal16"]["sha256"]==art["vocal16"][1],"live vocal input chain")
            if name in ("omni","whisper"):sap.need(ledger["inputs"][sid]["vocal16"]["sha256"]==art["vocal16"][1] and ledger["outputs"][sid]["asr_"+name+"_raw"]["sha256"]==art["asr_"+name+"_raw"][1],"live ASR input chain")
        for k in ("separation_input","vocal16","asr_omni_raw","asr_whisper_raw",*sorted(sap.TRACKS)):
            sap.need(sap.file_sha(art[k][0])==art[k][1],"live artifact drift")
        stems={k:art[k][1] for k in sap.TRACKS}
        sap.need(set(self.stems)==sap.TRACKS and stems==obs["separation"]["payload"]["stems"] and all(sap.file_sha(self.stems[k])==stems[k] for k in stems),"live retained stems")
        sap.need(self.retention["source_sha256"]==h and self.retention["separation_input_sha256"]==art["separation_input"][1] and self.retention["separation_identity"]==obs["separation"]["identity"],"live retention chain")
        for p in (art["separation_input"][0],*self.stems.values()):
            i=sf.info(p);sap.need((i.format,i.subtype,i.frames,i.samplerate,i.channels)==("WAV","PCM_16",N,44100,2),"live waveform geometry")
        diag=diagnose(self.clock,self.source,art["separation_input"][0],self.stems)
        sap.need(diag["input_pcm_equal"] is True and bool(diag["windows"]) and all(v["peak_lag_frames"]==0 for v in diag["windows"]),"live coordinate corroboration unresolved")
        # This independently verifies the actual resampled vocal input, not
        # merely a duration approximation or ASR timestamps.
        i=sf.info(art["vocal16"][0])
        sap.need((i.format,i.subtype,i.frames,i.samplerate,i.channels)==("WAV","PCM_16",sap.mapped(N,44100,16000),16000,1),"live ASR clock geometry")
        with tempfile.TemporaryDirectory(dir=next(iter(self.stems.values())).parent) as d:
            p=Path(d)/"vocal16.wav";unified.transcode(self.stems["vocals"],p,16000,1)
            sap.need(sap.file_sha(p)==art["vocal16"][1],"live ASR clock bytes")
        return {"kind":"QUALIFIED_LIVE_STAGE_MAJOR_COMMON_COORDINATES","rule":RULE,"scope":"COMMON_COORDINATE_GEOMETRY_ONLY",
            "source_sha256":h,"stems":stems,"frames":N,"sample_rate_hz":44100,"channels":2,"report_sha256":run.report_sha256,
            "config_sha256":run.config_sha256,"original_git":run.git,"admission_sha256":self.scope.admission_sha,
            "admission_comment":admission["comment_id"],"phase_pins":pins,"checkpoint_sha256":CHECKPOINT,
            "separation_identity":obs["separation"]["identity"],"separation_input_sha256":art["separation_input"][1],
            "producer_config_sha256":self.retention["producer_config_sha256"],"vocal16_sha256":art["vocal16"][1],"diagnostic":diag}
    def resolve(self,root,desc,plan):
        recipe=self.check()
        sap.need(recipe==self.recipe and desc["source"]["content_sha256"]==self.content and desc["timeline"]==self.clock.timeline,"live alignment receipt drift")
        sap.need(sap.read_json(Path(root)/"quality.json")["alignment_recipe"]==recipe and plan["methods"].get("aligned-stems")==sap.digest(sap.canonical(recipe)),"live alignment plan")
        aligned={a["waveform"]["track"]:a for a in desc["artifacts"] if a["waveform"] and a["waveform"]["mapping"]=="ALIGNED_FULL"}
        sap.need(set(aligned)==sap.TRACKS and all(a["sha256"]==recipe["stems"][k] and a["waveform"]["recipe_sha256"]==plan["methods"]["aligned-stems"] and sap.file_sha(sap.safe(Path(root),a["path"]))==a["sha256"] for k,a in aligned.items()),"live aligned output")
        return True
