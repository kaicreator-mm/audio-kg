"""Private E10 first caller: exact recipe preflight and generated E03 invocation.
Real-source mode is read-only. No real render or generalized Store/transport grant.
"""
import argparse, hashlib, json, math, pathlib, sys

BASE="4be76495b121af6276cb226008258448fa68b129"
PINS={"r46_pitch_routes.py":"a7b993ce10c0872579abd28b053ec17e1b34fe4b",
      "r46_pitch_adaptive.py":"52d92799a7264b168db41c9627c96c2000a20c14",
      "r46_pitch_observe.py":"869b1028610f918e9eb976b2e8f671290a1fa2d4",
      "r46_pitch_control.py":"8e498e8d547f3408df69052747aed99a3a473395",
      "vocal_local_pitch_edit.py":"b664eb38d45cd7e23b8ea78156070204b2c02b71",
      "vocal_note_center_correction.py":"38cfd88e7847e14dde95aa8b0369cd754ce3fe28",
      "vocal_phase_epoch_tracking.py":"b6282e9164aeecabf64059946ce174e0245fa0ae",
      "__init__.py":"a32c2fb9c0ebb5720e912e3675d78906f9560b59"}
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def seal(v):return sha(canonical(v))
def hex64(v):return type(v) is str and len(v)==64 and all(c in "0123456789abcdef" for c in v)
def need(ok,why):
    if not ok:raise ValueError(why)
def refuse(why,**kw):return dict(state="HOLD",reason=why,execution_authority=False,**kw)

def preflight(recipe,raw,expected_recipe_sha256,authorize=None):
    try:
        need(type(recipe) is dict and set(recipe)=={"scope","source","route","intent","parameters","editable","protected","budget","control","rollback","base"},"RECIPE_FIELDS")
        need(hex64(expected_recipe_sha256) and seal(recipe)==expected_recipe_sha256,"RECIPE_PIN")
        need(recipe["base"]==BASE,"BASE")
        s=recipe["source"];need(type(s) is dict and set(s)=={"sha256","pcm_sha256","clock_id","rate","channels","frames","role","rights"},"SOURCE_FIELDS")
        need(type(raw) is bytes and 0<len(raw)<=64*1024**2 and sha(raw)==s["sha256"] and hex64(s["pcm_sha256"]) and type(s["clock_id"]) is str and 0<len(s["clock_id"])<=256,"SOURCE_PIN")
        n=s["frames"];need(type(n) is int and type(s["rate"]) is int and s["rate"] in (44100,48000) and type(s["channels"]) is int and s["channels"] in (1,2) and s["rate"]<=n<=300*s["rate"],"GEOMETRY")
        need(s["role"]=="target" and recipe["control"]==s["pcm_sha256"] and recipe["rollback"]=="ORIGINAL_IMMUTABLE","CONTROL_ROLLBACK")
        def span(v):return type(v) is list and len(v)==2 and all(type(i) is int for i in v) and 0<=v[0]<v[1]<=n
        e,p=recipe["editable"],recipe["protected"]
        need(type(e) is list and type(p) is list and all(span(v) for v in e+p),"PROTECTION")
        need(not any(a<d and c<b for a,b in e for c,d in p),"PROTECTION_OVERLAP")
        budget=recipe["budget"];need(type(budget) is dict and set(budget)=={"candidates","max_seconds"} and type(budget["candidates"]) is int and budget["candidates"]==1 and type(budget["max_seconds"]) is int and 1<=budget["max_seconds"]<=30,"BUDGET")
        scope=recipe["scope"]
        if scope=="PRIVATE_REAL_SOURCE_READ_ONLY":
            return refuse("REAL_ROUTE_NOT_ADMITTED",source_sha256=s["sha256"],recipe_sha256=expected_recipe_sha256,
                          blockers=["U00_INDEPENDENT_DISPOSITION","SELECTED_REAL_ROUTE","E10_REAL_CALLER_REVIEW"]+([] if e else ["NO_EDITABLE_SUPPORT"]),
                          native_clock=s["clock_id"],role=s["role"],rights=s["rights"],decoded_pcm="PRIOR_RECEIPT_ONLY")
        need(scope=="GENERATED_ONLY" and s["rights"]=="OPERATOR_GENERATED_FIXTURE_ONLY","SCOPE")
        need(recipe["route"]=="E03_FRACTIONAL_PSOLA" and recipe["intent"]=="LOCAL_PITCH_CENTER","ROUTE")
        need(s["rate"]==48000 and s["channels"]==1 and n==48000 and len(raw)==4*n and sha(raw)==s["pcm_sha256"],"GENERATED_GEOMETRY")
        z=recipe["parameters"];need(type(z) is dict and set(z)=={"start","stop","target_hz","strength"} and type(z["start"]) is int and type(z["stop"]) is int and e==[[z["start"],z["stop"]]],"PARAMETERS")
        need(type(z["target_hz"]) in (int,float) and math.isfinite(z["target_hz"]) and 80<=z["target_hz"]<=600 and type(z["strength"]) in (int,float) and math.isfinite(z["strength"]) and 0<=z["strength"]<=1,"PARAMETERS")
        need(callable(authorize) and authorize(expected_recipe_sha256,recipe["route"]) is True,"EXTERNAL_GRANT")
        return dict(state="READY_GENERATED",recipe_sha256=expected_recipe_sha256,execution_authority=False)
    except (ValueError,TypeError,KeyError,OverflowError) as exc:return refuse(str(exc))

def invoke_generated(recipe,raw,expected_recipe_sha256,authorize,output_dir=None):
    q=preflight(recipe,raw,expected_recipe_sha256,authorize)
    if q["state"]!="READY_GENERATED":return q
    try:
        import numpy as np, scipy
        from music_algorithms import r46_pitch_routes as pitch
        root=pathlib.Path(pitch.__file__).parent
        for name,h in PINS.items():
            b=(root/name).read_bytes()
            need(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==h,"IMPLEMENTATION_PIN")
        need(np.__version__=="2.3.5" and scipy.__version__=="1.17.0","RUNTIME_PIN")
        x=np.frombuffer(raw,dtype="<f4");z=recipe["parameters"]
        y,r=pitch.compare_generated(x,z["start"],z["stop"],z["target_hz"],strength=z["strength"],
                                    editable=recipe["editable"][0],protected=recipe["protected"],generated_dev=True)
        need(sha(x.tobytes())==recipe["source"]["sha256"],"SOURCE_MUTATED")
        if r["state"]!="RENDERED_GENERATED":return refuse("ROUTE_REFUSED",backend=r)
        need(y.shape==x.shape and y.dtype==x.dtype and np.isfinite(y).all(),"OUTPUT_GEOMETRY")
        a,b=recipe["editable"][0]
        need(x[:a].tobytes()==y[:a].tobytes() and x[b:].tobytes()==y[b:].tobytes() and all(x[i:j].tobytes()==y[i:j].tobytes() for i,j in recipe["protected"]),"OUTPUT_PROTECTION")
        need(authorize(expected_recipe_sha256,recipe["route"]) is True,"GRANT_RECHECK")
        output=None
        if output_dir is not None:
            from .r46_private_output import persist_generated
            output=persist_generated(output_dir,y,raw=raw,recipe=recipe,recipe_sha256=expected_recipe_sha256,output_sha256=sha(y.tobytes()),authorize=authorize)
        return dict(state="RENDERED_GENERATED_IN_MEMORY" if output is None else "COMMITTED_GENERATED_PRIVATE",output=output,recipe_sha256=expected_recipe_sha256,
                    source_sha256=sha(raw),output_sha256=sha(y.tobytes()),frames=len(y),
                    backend=r,execution_authority=False,quality="NOT_ASSESSED",published=False)
    except (ValueError,OSError,RuntimeError,TypeError,ImportError) as exc:return refuse(str(exc))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("plan","generated"))
    p.add_argument("--recipe",required=True);p.add_argument("--recipe-sha256",required=True)
    p.add_argument("--source",required=True);p.add_argument("--grant")
    p.add_argument("--output-dir");p.add_argument("--native-receipt");p.add_argument("--native-receipt-sha256")
    a=p.parse_args()
    try:
        rp=pathlib.Path(a.recipe);sp=pathlib.Path(a.source)
        need(rp.is_file() and rp.stat().st_size<=32768 and sp.is_file() and sp.stat().st_size<=64*1024**2,"FILE_BOUND")
        recipe=json.loads(rp.read_text());raw=sp.read_bytes()
        def authorize(pin,route):
            if not a.grant:return False
            gp=pathlib.Path(a.grant)
            if not gp.is_file() or gp.stat().st_size>4096:return False
            return json.loads(gp.read_text())==dict(scope="OPERATOR_GENERATED_FIXTURE_ONLY",recipe_sha256=pin,route=route)
        q=preflight(recipe,raw,a.recipe_sha256,authorize) if a.mode=="plan" else invoke_generated(recipe,raw,a.recipe_sha256,authorize,a.output_dir)
        if a.mode=="plan" and q.get("reason")=="REAL_ROUTE_NOT_ADMITTED" and a.native_receipt:
            from .r46_drive_preflight import native_preflight
            np=pathlib.Path(a.native_receipt)
            need(np.is_file() and np.stat().st_size<=32768,"NATIVE_RECEIPT_BOUND")
            rr=json.loads(np.read_text());s=recipe["source"]
            need(all(rr.get(k)==s[k if k!="source_sha256" else "sha256"] for k in ("source_sha256","pcm_sha256","clock_id","rate","channels","frames","role","rights")) and rr.get("protected")==recipe["protected"] and not recipe["editable"],"NATIVE_RECIPE_BINDING")
            q=native_preflight(sp,rr,a.native_receipt_sha256,max_seconds=recipe["budget"]["max_seconds"])
    except (OSError,ValueError,TypeError) as exc:q=refuse(str(exc))
    print(canonical(q).decode())
    return 0 if q["state"] in ("READY_GENERATED","RENDERED_GENERATED_IN_MEMORY","COMMITTED_GENERATED_PRIVATE") else 2

if __name__=="__main__":sys.exit(main())
