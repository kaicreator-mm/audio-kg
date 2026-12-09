"""Read-only R2 capability projection over the pinned historical registry."""
import ast
import hashlib
import json
from pathlib import Path

REGISTRY="docs/architecture/v020/sap-v2/R82-TOOL-CAPABILITY-EVALUATIONS.json"
REGISTRY_BLOB="16f33117097683f592e19dbe3b5b47bc196a10e3"
TECH_INDEX="docs/architecture/v020/sap-v2/R04-UNIFIED-TECHNICAL-INDEX.json"
TECH_INDEX_BLOB="b101a2783695efd35c38826816e33e8f9b0a095f"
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
# Routes are candidate evidence applicability, not a claim of semantic accuracy.
DIMENSION_ROUTES={
"composition":("CQT-FIXED","R6-PYIN","R6-SPECTRAL-PITCH","R9-HISTOGRAM","RECURRENCE-SEQUENCES"),
"harmony":("CQT-FIXED","STFT","ADAPTIVE-CQT","R9-HISTOGRAM","R9-TRANSITION"),
"rhythm":("LIBROSA-PULSE","R5-MULTIBAND-PULSE","HPSS"),
"lyrics":(),
"lyric_melody":("R6-PYIN","R6-SPECTRAL-PITCH"),
"vocal":("R6-PYIN","R6-SPECTRAL-PITCH"),
"arrangement":("HPSS","MIX-ENERGY","R10-BAND-JS","R10-CEPSTRAL"),
"structure":("WHOLE-RECURRENCE","MIX-ENERGY","RECURRENCE-SEQUENCES","RECURRENCE-TEMPORAL","R7-NOVELTY","R11-ALIGNMENT"),
"production":("R8-RMS","R8-FREQWEIGHT","R10-BAND-JS","R10-CEPSTRAL"),
"style":("R9-HISTOGRAM","R9-TRANSITION","R10-BAND-JS","R10-CEPSTRAL","R11-ALIGNMENT"),
"overall":(),
}
PREFIX="R82-EVAL-"

def static_imports(tree):
    names=set()
    for n in ast.walk(tree):
        if isinstance(n,ast.Import):
            names.update(x.name for x in n.names)
        elif isinstance(n,ast.ImportFrom):
            names.add("."*n.level+(n.module or ""))
    return sorted(names)

def test_methods(tree):
    return sorted(n.name+"."+m.name for n in tree.body if isinstance(n,ast.ClassDef)
                  for m in n.body if isinstance(m,ast.FunctionDef) and m.name.startswith("test_"))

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

def technical_lineage(index,linked,path,source_blob):
    # Only follow authoritative explicit links; a related older capability is
    # not evidence that a newer implementation inherits its qualification.
    if linked is None:
        return {"status":"NO_EXPLICIT_LINK","records":[],"exact_implementation_matches":[]}
    records=index["records"]
    if linked not in records or records[linked]["kind"]!="CAPABILITY":
        raise ValueError("technical capability link drift")
    seen=set(); pending=[linked]; locators=[]; matches=[]
    while pending:
        k=pending.pop(0)
        if k in seen:continue
        seen.add(k)
        if k not in records:raise ValueError("dangling technical reference")
        r=records[k]; refs=r.get("refs",{})
        locators.append({"id":k,"kind":r["kind"],"state":r["state"],
                         "refs":refs,"scope":r.get("scope","UNKNOWN"),
                         "license_state":r.get("license_state","UNKNOWN"),
                         "runtime_state":r.get("runtime_state","UNKNOWN")})
        if r["kind"]=="IMPLEMENTATION" and any(a.get("path")==path and a.get("blob")==source_blob for a in r.get("assets",[])):
            matches.append(k)
        for field in ("implementations","algorithms","papers"):
            pending.extend(refs.get(field,[]))
    return {"status":"EXACT_IMPLEMENTATION_LINK" if matches else "RELATED_HISTORICAL_CAPABILITY_ONLY",
            "records":sorted(locators,key=lambda x:x["id"]),"exact_implementation_matches":sorted(matches)}

def build(root,exact_blobs):
    """Require exact source/test bytes and preserve historical LIMITED qualification.
    The caller supplies a trusted exact Git tree, not a self-attested provider response.
    """
    root=Path(root)
    raw=read(root,REGISTRY)
    if blob(raw)!=REGISTRY_BLOB: raise ValueError("registry drift")
    reg=json.loads(raw)
    tech_raw=read(root,TECH_INDEX)
    if blob(tech_raw)!=TECH_INDEX_BLOB:raise ValueError("technical index drift")
    tech=json.loads(tech_raw)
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
        source_ast=ast.parse(read(root,path))
        nodes=[n for n in source_ast.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name==entry]
        if len(nodes)!=1: raise ValueError("missing or ambiguous entry")
        node=nodes[0]
        tests=test_methods(ast.parse(read(root,suite_path(suite))))
        if not tests: raise ValueError("missing test methods")
        refs=[{"set_id":k,"receipt_sha256":sets[k]["receipt"],
               "historical_heads":[sets[k]["exact_head"]] if sets[k].get("exact_head") else sets[k].get("input_heads",[])}
              for k in row["observations"] if k in sets]
        if not refs or any(len(x["receipt_sha256"])!=64 or not x["historical_heads"] for x in refs):
            raise ValueError("unbound evidence")
        if row["status"]!="LIMITED": raise ValueError("qualification drift")
        out[key]={"id":key,"qualification":"LIMITED","registry_blob":REGISTRY_BLOB,
                  "source_locator":path,"entry":entry,"source_lines":[node.lineno,node.end_lineno],
                  "asset_blobs":bindings,"test_suite":suite,"test_methods":tests,
                  "test_scope":"SUITE_LOCATOR_NOT_FULL_COVERAGE",
                  "inputs":inputs,"outputs":outputs,"tool":row.get("tool","UNKNOWN"),
                  "version":row.get("version","UNKNOWN"),"linked_capability":row.get("linked_capability"),
                  "scope":row.get("scope") or "SEE_HISTORICAL_RECORD","appropriate":row.get("appropriate","UNKNOWN"),
                  "limitations":row["limitations"],"not_appropriate":row.get("not_appropriate","SEE_LIMITATIONS"),
                  "role":row["role"],"cost":row.get("cost","UNKNOWN"),
                  "technical_lineage":technical_lineage(tech,row.get("linked_capability"),path,bindings[path]),
                  "technical_index_blob":TECH_INDEX_BLOB,"training_rights":"NOT_AUTHORIZED",
                  "rights":"UNKNOWN_NO_NEW_USE","dependencies":{"static_imports":static_imports(source_ast),
                  "runtime_transitive_and_versions":"UNKNOWN_UNLESS_HISTORICALLY_PINNED"},
                  "dimensions":[d for d,keys in DIMENSION_ROUTES.items() if key[len(PREFIX):-2] in keys],
                  "historical_evidence":refs,"unmapped_observation_keys":sorted(set(row["observations"])-set(sets)),
                  "consumers":["B03","C03"],"independent_accuracy":"NOT_ASSESSED",
                  "dispatch_authorized":False,"acceptedClaims":0}
    if set().union(*(set(v) for v in DIMENSION_ROUTES.values()))!=set(SPECS):
        raise ValueError("route inventory drift")
    combined={}
    for key,row in combos.items():
        if row["status"]!="LIMITED" or not row["members"] or not set(row["members"])<=set(out):
            raise ValueError("combination drift")
        combined[key]={"members":row["members"],"qualification":"LIMITED",
                       "registry_blob":REGISTRY_BLOB,"dispatch_authorized":False,"independent_accuracy":"NOT_ASSESSED"}
    return {"format":"audio-kg-v02-r2-capability-projection/1","capabilities":out,
            "combinations":combined,"acceptedClaims":0,"dispatch_authorized":False,
            "historical_operational_failures":{"registry_blob":REGISTRY_BLOB,"json_pointer":"/operational_failures","count":len(reg["operational_failures"])},
            "research_candidates":{"technical_index_blob":TECH_INDEX_BLOB,"record_count":len(tech["records"]),
                                   "paper_records":sorted(k for k,r in tech["records"].items() if r["kind"]=="PAPER"),
                                   "status":"RESEARCH_LOCATORS_ONLY_NOT_EXECUTABLE"}}

def for_consumer(catalog,consumer):
    if consumer not in ("B03","C03"): raise ValueError("unsupported consumer")
    return [x for x in catalog["capabilities"].values() if consumer in x["consumers"]]

def evidence_route(catalog,dimension):
    """Narrow B03 evidence candidates; an empty route is explicit abstention.
    No call authorization, no lyrics/style truth from signal proxies.
    """
    if dimension not in DIMENSION_ROUTES: raise ValueError("unknown dimension")
    rows=[catalog["capabilities"][PREFIX+k+"-1"] for k in DIMENSION_ROUTES[dimension]]
    if any(dimension not in x["dimensions"] or x["dispatch_authorized"] for x in rows):
        raise ValueError("route drift")
    return {"dimension":dimension,"status":"LIMITED_CANDIDATES" if rows else "NO_DETERMINISTIC_ROUTE",
            "capabilities":rows,"dispatch_authorized":False,"independent_accuracy":"NOT_ASSESSED"}

def feedback_target(catalog,capability_id):
    """C03 exact target only; no fuzzy match, execution or automatic adoption."""
    if capability_id not in catalog["capabilities"]: raise ValueError("unknown capability")
    x=catalog["capabilities"][capability_id]
    if x["dispatch_authorized"] or x["qualification"]!="LIMITED":
        raise ValueError("qualification drift")
    return x
