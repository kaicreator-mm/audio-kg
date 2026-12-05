"""Exact scoped stage recipe and adaptation receipt, not production authority."""
import hashlib,json
import sap_v2_contract as c
from pipeline_v2_qualification import pinned_object

def digest(raw):return hashlib.sha256(raw).hexdigest()

def recipe(stage,binding,binding_sha,*,authorize):
    b=pinned_object(binding,binding_sha)
    c.need(b["format"]=="audio-kg-scoped-module-binding/1" and b["scope"]=="ADAPTATION_EVALUATION_ONLY"
           and b["acceptedClaims"]==0,"adaptation binding scope")
    required={
      "demucs":{"CAP-R01I-RETAINED-DEMUCS@1":"IMPL-R01I-RETAINED-DEMUCS@1","CAP-R01I-SEPARATION@1":"IMPL-R01I-SEPARATION@1","CAP-P03-WAVEFORM@1":"IMPL-P03-WAVEFORM@1"},
      "mix_cpu":{"CAP-R02AI-FEATURES@1":"IMPL-R02AI-FEATURES@1","CAP-R02AI-PERIODICITY@1":"IMPL-R02AI-PERIODICITY@1","CAP-R02AI-RHYTHM@1":"IMPL-R02AI-RHYTHM@1","CAP-R02AI-HARMONY@1":"IMPL-R02AI-HARMONY@1","CAP-P04-CHANNEL@1":"IMPL-P04-CHANNEL@1","CAP-P04-RECURRENCE@1":"IMPL-P04-RECURRENCE@1"}
    }
    c.need(stage in required and len(b["modules"])==len(required[stage]) and
           {m["capability"]:m["implementation"] for m in b["modules"]}==required[stage],"adaptation recipe module coverage")
    policy={"demucs":dict(route="RETAINED_FOUR_STEM",max_interval_seconds=30,model_dispatch=False,
                            supplement="DEFER",alignment="NATIVE_GEOMETRY_ONLY"),
            "mix_cpu":dict(route="SHARED_CQT_CONDITIONAL",max_interval_seconds=30,min_interval_seconds=4,
                           analysis_rate_hz=22050,hop_frames=512,supplement="SEPARATELY_EVALUATED_NOT_DEFAULT",
                           structure="CHROMA_NOVELTY_RECURRENCE_CANDIDATE")}
    raw=c.canonical(dict(format="audio-kg-scoped-adaptation-recipe/1",stage=stage,scope="ADAPTATION_EVALUATION_ONLY",
                         binding_sha256=binding_sha,modules=b["modules"],policy=policy[stage],acceptedClaims=0))
    c.need(callable(authorize) and authorize(raw) is True,"adaptation recipe authority")
    return raw

def receipt(recipe_raw,recipe_sha,observation,observation_sha,*,handoff=None,handoff_sha=None,authorize):
    r=pinned_object(recipe_raw,recipe_sha);o=pinned_object(observation,observation_sha)
    c.need(r["format"]=="audio-kg-scoped-adaptation-recipe/1" and r["scope"]=="ADAPTATION_EVALUATION_ONLY" and
           r["acceptedClaims"]==o["acceptedClaims"]==0 and o["scope"]==r["scope"] and
           o["binding_sha256"]==r["binding_sha256"],"adaptation receipt lineage")
    stage=r["stage"];clock=o["clock"];c.clock_check(clock)
    a,z=o["interval"];c.bounds(a,z,clock)
    c.need(z is not None and z-a<=30*clock["sample_rate_hz"] and c.pin(o["source_sha256"]),"adaptation receipt interval")
    if stage=="demucs":
        c.need(o["format"]=="audio-kg-v2-separation-adaptation/1" and o["reference_quality"]=="NOT_ASSESSED","separation receipt scope")
        h=pinned_object(handoff,handoff_sha)
        c.need(h["format"]=="audio-kg-v2-stem-staging-plan/1" and h["source_sha256"]==o["source_sha256"] and h["clock"]==clock
               and h["status"]=="PARTIAL" and h["acceptedClaims"]==0 and len(h["artifacts"])==4
               and set(h["roles"])=={"stem_vocals","stem_bass","stem_drums","stem_other"} and all(v["status"]=="PARTIAL" for v in h["roles"].values()),"separation staging receipt")
        for item in h["artifacts"]:
            role=item["id"].removeprefix("stem_");c.need(role in o["stem_assets"] and item["sha256"]==o["stem_assets"][role]["sha256"] and item["bytes"]==o["stem_assets"][role]["bytes"],"staging artifact linkage")
        roles={k:v["status"] for k,v in h["roles"].items()}
    elif stage=="mix_cpu":
        c.need(o["format"]=="audio-kg-v2-mix-adaptation/1" and handoff is None and handoff_sha is None and o["status"] in ("OBSERVED","PARTIAL"),"mix receipt scope")
        if o["status"]=="OBSERVED":
            c.need(o["beat_truth"]==o["chord_truth"]==o["structure"]["section_truth"]=="NOT_ASSESSED","mix truth scope")
        roles={k:"PARTIAL" for k in ("acoustic","beats","chords","sections")}
    else:raise ValueError("adaptation stage")
    result=c.canonical(dict(format="audio-kg-scoped-adaptation-receipt/1",stage=stage,scope="ADAPTATION_EVALUATION_ONLY",
                   recipe_sha256=recipe_sha,observation_sha256=observation_sha,handoff_sha256=handoff_sha,
                   source_sha256=o["source_sha256"],clock=clock,interval=[a,z],roles=roles,status="PARTIAL",
                   production_eligible=False,acceptedClaims=0))
    c.need(callable(authorize) and authorize(result) is True,"adaptation receipt authority")
    return result
