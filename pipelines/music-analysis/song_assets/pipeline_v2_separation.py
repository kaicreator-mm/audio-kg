"""P03 local retained separation adapter. Never dispatches a model."""
import json
import pathlib
import soundfile as sf
import sap_v2_contract as c
import pipeline_v2_intent as p
import retained_separation as retained
from music_algorithms import separation,waveform

REQUIRED={"CAP-R01I-RETAINED-DEMUCS@1":"IMPL-R01I-RETAINED-DEMUCS@1",
          "CAP-R01I-SEPARATION@1":"IMPL-R01I-SEPARATION@1",
          "CAP-P03-WAVEFORM@1":"IMPL-P03-WAVEFORM@1"}
def analyze(root,path,source,prepared,prepared_sha,track,prepare_pins,demucs_pins,start,end,binding,binding_sha,*,
            authorize_source,authorize_adaptation,authorize_receipts):
    root=pathlib.Path(root)
    c.need(c.pin(binding_sha) and retained.hashlib.sha256(binding).hexdigest()==binding_sha,"separation binding pin")
    b=json.loads(binding)
    c.need(b["format"]=="audio-kg-scoped-module-binding/1" and b["scope"]=="ADAPTATION_EVALUATION_ONLY"
           and {m["capability"]:m["implementation"] for m in b["modules"]}==REQUIRED,"separation module selection")
    actual=p.source_identity(path,source["content_sha256"],source["source_ref"],source["group"])
    c.need(actual==source and authorize_source(actual) is True,"separation source authority")
    c.need(c.pin(prepared_sha) and retained.hashlib.sha256(prepared).hexdigest()==prepared_sha,"separation prepared pin")
    obj=json.loads(prepared);clock=obj["clock"];c.clock_check(clock)
    c.need(obj["format"]=="audio-kg-v2-prepared-source/1" and obj["source"]==source,"separation prepared source")
    c.need(callable(authorize_adaptation) and authorize_adaptation(binding,source,start,end) is True,"separation adaptation authority")
    report=retained.verify(root,demucs_pins,authorize=authorize_receipts)
    c.need(set(prepare_pins)=={"request","child-result"},"prepare receipt pins")
    def load(phase,key,pin):
        f=retained._file(root,phase+"/"+key+".json");c.need(retained.sha(f)==pin,"historical receipt drift")
        return json.loads(f.read_bytes())
    req=load("phase-prepare","request",prepare_pins["request"])
    res=load("phase-prepare","child-result",prepare_pins["child-result"])
    sep_req=load("phase-demucs","request",demucs_pins["request"])
    sep_res=load("phase-demucs","child-result",demucs_pins["child-result"])
    c.need(req["phase"]=="prepare" and res["request_sha256"]==prepare_pins["request"]
           and req["plan"]==sep_req["plan"] and req["config_sha256"]==sep_req["config_sha256"]
           and req["code_sha256"]==sep_req["code_sha256"] and res["outputs"]==sep_req["inputs"],"historical preparation linkage")
    inp=req["inputs"][track]["source"];mix=sep_req["inputs"][track]["separation_input"];stems=sep_res["outputs"][track]
    c.need(inp["sha256"]==source["content_sha256"] and inp["bytes"]==source["bytes"],"historical source mismatch")
    R=clock["sample_rate_hz"];N=clock["frame_count"];C=clock["source_channels"]
    c.need(mix["pcm"]==dict(rate=R,frames=N,channels=C),"separation native geometry")
    c.need(type(start) is int and type(end) is int and 0<=start<end<=N and end-start<=30*R,"separation bounded interval")
    def read(row):
        f=retained._file(root,row["path"])
        with sf.SoundFile(str(f)) as s:
            c.need((s.frames,s.samplerate,s.channels)==(N,R,C),"separation sample geometry")
            s.seek(start);x=s.read(end-start,dtype="float32",always_2d=True)
        c.need(len(x)==end-start and retained.sha(f)==row["sha256"],"separation artifact drift")
        return x
    x=read(mix);waves={k:read(v) for k,v in stems.items()}
    diagnostics=separation.evaluate(x,waves)
    return c.canonical(dict(format="audio-kg-v2-separation-adaptation/1",scope="ADAPTATION_EVALUATION_ONLY",
             source_sha256=source["content_sha256"],prepared_sha256=prepared_sha,binding_sha256=binding_sha,
             clock=clock,interval=[start,end],prepare_receipts=prepare_pins,demucs_receipts=demucs_pins,
             stem_assets=stems,diagnostics=diagnostics,stem_observations={k:waveform.describe(v) for k,v in waves.items()},
             alignment="NATIVE_GEOMETRY_AND_ORIGINAL_LOADER_ONLY",reference_quality="NOT_ASSESSED",
             supplement="NOT_AUTHORIZED_OR_QUALIFIED",acceptedClaims=0))
