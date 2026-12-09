"""Read-only R2 capability projection over the pinned historical registry."""
import ast
import hashlib
import json
from pathlib import Path

REGISTRY="docs/architecture/v020/sap-v2/R82-TOOL-CAPABILITY-EVALUATIONS.json"
REGISTRY_BLOB="16f33117097683f592e19dbe3b5b47bc196a10e3"
# entry point, relevant regression suite, input and output scope
SPECS={
"CQT-FIXED":("observe","music_algorithms.test_features_structure","PCM/rate/hop","chroma/beat candidates"),
"STFT":("stft_chroma","v02_tool_comparison","PCM","STFT chroma"),
"ADAPTIVE-CQT":("compare","test_r04_matched_strategy","chroma/beats/peaks/frames/hop","paired triad candidates"),
"HPSS":("split","v02_r2_hpss","PCM","harmonic/percussive estimates"),
"WHOLE-RECURRENCE":("observe","music_algorithms.test_recurrence","chroma/rate/hop/frames","recurrence candidates"),
"MIX-ENERGY":("observe","v02_whole_structure","PCM/spans/rate","energy boundaries"),
"RECURRENCE-SEQUENCES":("observe","test_v02_recurrence_sequences","chroma/rate/hop/frames","sequence candidates"),
"RECURRENCE-TEMPORAL":("observe","test_v02_recurrence_temporal","chroma/rate/hop/frames","ordered recurrence candidates"),
"LIBROSA-PULSE":("observe","music_algorithms.test_features_structure","PCM/rate/hop","beat candidates"),
"R5-MULTIBAND-PULSE":("observe","r5_pulse_grid","PCM/rate","pulse hypotheses"),
"R6-PYIN":("pyin","r6_pitch_pair","PCM","pitch candidates"),
"R6-SPECTRAL-PITCH":("spectral","r6_pitch_pair","PCM","pitch candidates"),
"R7-NOVELTY":("observe","r7_novelty","chroma/rate/hop/frames","novelty boundaries"),
"R8-RMS":("observe","r8_production_pair","PCM","relative dynamics"),
"R8-FREQWEIGHT":("observe","r8_production_pair","PCM","weighted dynamics"),
"R9-HISTOGRAM":("histogram","r9_tonal_pair","chroma","tonal hypothesis"),
"R9-TRANSITION":("transitions","r9_tonal_pair","chroma/frames","tonal transition hypothesis"),
"R10-BAND-JS":("Pair","r10_timbre_pair","shared spectrum/grid","band change"),
"R10-CEPSTRAL":("Pair","r10_timbre_pair","shared spectrum/grid","cepstral change"),
"R11-ALIGNMENT":("observe","r11_alignment","whole/production/timbre","candidate alignment"),
}
PREFIX="R82-EVAL-"
def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def read(root,rel):
    p=root/rel
    if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
        raise ValueError("unavailable asset: "+rel)
    return p.read_bytes()

def unique(rows):
    out={}
    for row in rows:
        if row["id"] in out: raise ValueError("duplicate id")
        out[row["id"]]=row
    return out

def suite_path(suite):
    prefix="pipelines/music-analysis/" if suite.startswith("music_algorithms.") else "tools/music-analysis/research/"
    return prefix+suite.replace(".","/")+".py"

def build(root,exact_blobs):
    """Require exact source/test bytes and preserve historical LIMITED qualification.
    The caller supplies a trusted exact Git tree, not a self-attested provider response.
    """
    root=Path(root)
    raw=read(root,REGISTRY)
    if blob(raw)!=REGISTRY_BLOB: raise ValueError("registry drift")
    reg=json.loads(raw)
    if reg["acceptedClaims"]!=0 or reg["independent_accuracy"]!="NOT_ASSESSED":
        raise ValueError("qualification drift")
    rows,combos=unique(reg["records"]),unique(reg["combinations"])
    if set(rows)!={PREFIX+k+"-1" for k in SPECS} or len(combos)!=13:
        raise ValueError("inventory drift")
    sets=unique(reg["common"]["evaluation_sets"])
    out={}
    for key,row in rows.items():
        entry,suite,inputs,outputs=SPECS[key[len(PREFIX):-2]]
        path,_,declared=row["implementation"].partition(":")
        if declared and declared!=entry: raise ValueError("entry drift")
        bindings={}
        for p in {path,suite_path(suite)}:
            actual=blob(read(root,p))
            if exact_blobs.get(p)!=actual: raise ValueError("asset drift: "+p)
            bindings[p]=actual
        if entry not in {n.name for n in ast.parse(read(root,path)).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}:
            raise ValueError("missing entry")
        refs=[{"set_id":k,"receipt_sha256":sets[k]["receipt"],
               "historical_heads":[sets[k]["exact_head"]] if sets[k].get("exact_head") else sets[k].get("input_heads",[])}
              for k in row["observations"] if k in sets]
        if not refs or any(len(x["receipt_sha256"])!=64 or not x["historical_heads"] for x in refs):
            raise ValueError("unbound evidence")
        if row["status"]!="LIMITED": raise ValueError("qualification drift")
        out[key]={"id":key,"qualification":"LIMITED","registry_blob":REGISTRY_BLOB,
                  "source_locator":path,"entry":entry,"asset_blobs":bindings,"test_suite":suite,
                  "inputs":inputs,"outputs":outputs,"tool":row.get("tool","UNKNOWN"),
                  "version":row.get("version","UNKNOWN"),"linked_capability":row.get("linked_capability"),
                  "scope":row.get("scope") or "SEE_HISTORICAL_RECORD","appropriate":row.get("appropriate","UNKNOWN"),
                  "limitations":row["limitations"],"cost":row.get("cost","UNKNOWN"),
                  "rights":"UNKNOWN_NO_NEW_USE","dependencies":"SEE_EXACT_IMPLEMENTATION",
                  "historical_evidence":refs,"unmapped_observation_keys":sorted(set(row["observations"])-set(sets)),
                  "consumers":["B03","C03"],"independent_accuracy":"NOT_ASSESSED",
                  "dispatch_authorized":False,"acceptedClaims":0}
    combined={}
    for key,row in combos.items():
        if row["status"]!="LIMITED" or not row["members"] or not set(row["members"])<=set(out):
            raise ValueError("combination drift")
        combined[key]={"members":row["members"],"qualification":"LIMITED",
                       "registry_blob":REGISTRY_BLOB,"dispatch_authorized":False,"independent_accuracy":"NOT_ASSESSED"}
    return {"format":"audio-kg-v02-r2-capability-projection/1","capabilities":out,
            "combinations":combined,"acceptedClaims":0,"dispatch_authorized":False}

def for_consumer(catalog,consumer):
    if consumer not in ("B03","C03"): raise ValueError("unsupported consumer")
    return [x for x in catalog["capabilities"].values() if consumer in x["consumers"]]
