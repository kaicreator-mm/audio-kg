"""R4.8 C00: G-native protection and finite generated composition entrance.

No real-media caller, grant issuer, decoder, model or file writer. Historical
ACU route identities are discovery references, not current G2 qualification.
"""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
import struct
import time

POLICY = "r48-g-native-protection/1"
MAX_INTERVALS = 4096
MAX_STAGES = 4
FIXTURE_SCOPE = "OPERATOR_GENERATED_FIXTURE_ONLY"
ROUTES = {
    "FIXTURE_LOCAL_GAIN": dict(scope="GENERATED_ONLY", kind="LOCAL",
        implementation="C00 engineering witness; not a production DSP route",
        footprint="8 native frames on both sides; no time map"),
    "FIXTURE_LINKED_GAIN": dict(scope="GENERATED_ONLY", kind="SCALAR",
        implementation="C00 common-scalar invariant witness; not E08 qualification",
        footprint="whole native clock; positive common scalar"),
    "E08_LINKED_UNIFORM_GAIN": dict(scope="HISTORICAL_REFERENCE_ONLY",
        implementation="music_algorithms/r46_mix_headroom.py",
        blob="4463d2a50f7324e18a39e0b4df138a3b17f58a51"),
    "E03_FRACTIONAL_PSOLA": dict(scope="HISTORICAL_REFERENCE_ONLY",
        implementation="song_assets/r46_recipe_runner.py",
        blob="0199ba28d7c821571420b431e96204d6df68afeb"),
    "E06_WSOLA": dict(scope="HISTORICAL_REFERENCE_ONLY",
        implementation="music_algorithms/vocal_local_timing.py",
        blob="83b13dec3ce582b596270300cc42503ba91d521d"),
    "E06_ATEMPO": dict(scope="HISTORICAL_REFERENCE_ONLY",
        implementation="music_algorithms/vocal_timing_baseline.py",
        blob="2422999b833b7c9ed3ae1f502e0f1703ec337f5f"),
}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def seal(x):
    return hashlib.sha256(canonical(x)).hexdigest()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(x):
    return isinstance(x, str) and len(x) == 64 and all(c in "0123456789abcdef" for c in x)


def fields(x, names, reason):
    need(type(x) is dict and set(x) == set(names.split()), reason)


def source_check(s):
    fields(s, "role source_sha256 pcm_sha256 stream rate channels frames clock_id", "SOURCE_FIELDS")
    need(s["role"] == "G" and pin(s["source_sha256"]) and pin(s["pcm_sha256"]), "SOURCE_PIN")
    need(s["stream"] == "a:0" and type(s["rate"]) is int and 8000 <= s["rate"] <= 192000
         and type(s["channels"]) is int and s["channels"] in (1, 2)
         and type(s["frames"]) is int and 0 < s["frames"] <= 300*s["rate"], "SOURCE_GEOMETRY")
    need(s["clock_id"] == seal({k:v for k,v in s.items() if k != "clock_id"}), "CLOCK_PIN")
    return s["frames"]


def span(x, n):
    need(type(x) in (list, tuple) and len(x) == 2 and all(type(i) is int for i in x)
         and 0 <= x[0] < x[1] <= n, "INTERVAL")
    return tuple(x)


def merge(xs):
    out = []
    for a,b in sorted(xs):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(b,out[-1][1]))
        else:
            out.append((a,b))
    return tuple(out)


def ranges(xs, n):
    need(type(xs) is list and len(xs) <= MAX_INTERVALS, "INTERVAL_COUNT")
    return merge(span(x,n) for x in xs)


def intersect(a, b):
    i = j = 0
    out = []
    while i < len(a) and j < len(b):
        lo,hi = max(a[i][0],b[j][0]), min(a[i][1],b[j][1])
        if lo < hi:
            out.append((lo,hi))
        if a[i][1] <= b[j][1]:
            i += 1
        else:
            j += 1
    return tuple(out)


def subtract(a,b):
    out = []
    for lo,hi in a:
        cur = lo
        for x,y in b:
            if y <= cur:
                continue
            if x >= hi:
                break
            if cur < x:
                out.append((cur,min(x,hi)))
            cur = max(cur,y)
            if cur >= hi:
                break
        if cur < hi:
            out.append((cur,hi))
    return tuple(out)


def subset(a,b):
    return not subtract(a,b)


def reconcile(source, b01, b02, *, b01_pin, b02_pin):
    """Caller provides separately trusted observation pins; no inferred coverage."""
    n = source_check(source)
    ps = []
    allowed = []
    reasons = []
    for evidence, expected, role in ((b01,b01_pin,"B01"),(b02,b02_pin,"B02")):
        fields(evidence,"role source coverage eligible protected unknown","EVIDENCE_FIELDS")
        need(pin(expected) and seal(evidence)==expected,"STALE_EVIDENCE")
        need(evidence["role"]==role and evidence["source"]==source,"EVIDENCE_BINDING")
        cov = ranges(evidence["coverage"],n)
        elig = ranges(evidence["eligible"],n)
        unk = ranges(evidence["unknown"],n)
        need(subset(elig,cov),"ELIGIBILITY_WITHOUT_COVERAGE")
        need(type(evidence["protected"]) is list and len(evidence["protected"])<=MAX_INTERVALS,"PROTECTION_COUNT")
        declared = []
        for row in evidence["protected"]:
            fields(row,"range reason","PROTECTION_FIELDS")
            need(type(row["reason"]) is str and 0<len(row["reason"])<=160,"PROTECTION_REASON")
            interval = span(row["range"],n)
            declared.append(interval)
            reasons.append(dict(role=role,range=list(interval),reason=row["reason"]))
        gaps = subtract(((0,n),),cov)
        for group,reason in ((unk,"UNKNOWN"),(gaps,"UNCOVERED")):
            reasons.extend(dict(role=role,range=list(x),reason=reason) for x in group)
        ps.extend(declared)
        ps.extend(unk)
        ps.extend(gaps)
        allowed.append(elig)
    protected = merge(ps)
    editable = subtract(intersect(*allowed),protected)
    body = dict(policy=POLICY,source=json.loads(canonical(source)),b01_pin=b01_pin,b02_pin=b02_pin,
                protected=[list(x) for x in protected],editable=[list(x) for x in editable],
                reasons=sorted(reasons,key=lambda x:(x["range"],x["role"],x["reason"])))
    return dict(body, map_sha256=seal(body))


def anchors_check(anchors,n,m):
    need(type(anchors) is list and 2<=len(anchors)<=MAX_INTERVALS,"TIME_MAP_COUNT")
    need(all(type(p) is list and len(p)==2 and all(type(x) is int for x in p) for p in anchors),"TIME_MAP_FIELDS")
    need(anchors[0]==[0,0] and anchors[-1]==[n,m],"TIME_MAP_ENDPOINTS")
    need(all(a[0]<b[0] and a[1]<b[1] for a,b in zip(anchors,anchors[1:])),"TIME_MAP_MONOTONIC")
    return anchors


def project_interval(interval, anchors, *, inverse=False):
    """Conservative half-open projection; exact rational endpoints, no extrapolation."""
    need(type(anchors) is list and len(anchors)>=2 and type(anchors[-1]) is list
         and len(anchors[-1])==2,"TIME_MAP_FIELDS")
    n,m=anchors[-1]
    anchors_check(anchors,n,m)
    points=[(b,a) if inverse else (a,b) for a,b in anchors]
    lo,hi=span(interval,points[-1][0])
    def f(x):
        for (a,b),(c,d) in zip(points,points[1:]):
            if a<=x<=c:
                return Fraction(b)+Fraction((x-a)*(d-b),c-a)
        raise ValueError("TIME_MAP_OUTSIDE")
    return (math.floor(f(lo)),math.ceil(f(hi)))


def historic_discovery(consumer):
    """Reuse existing ACU consumer, not a second catalog; no execute call."""
    q=consumer.call("search",{"query":"timing"})
    need(q["execution_authority"] is False,"HISTORICAL_AUTHORITY")
    result=q["result"]
    matches=result["matches"]
    need(len(matches)==1 and matches[0]["capability"]=="vocal.timing.edit"
         and matches[0]["execution_authority"] is False,"HISTORICAL_DESCRIPTOR")
    return dict(scope="HISTORICAL_ONLY", candidates=matches[0]["candidates"],execution_authority=False)


def hold(reason, **extra):
    return dict(state="HOLD",reason=reason,execution_authority=False,**extra)


def _prepare(recipe, recipe_pin, source, b01, b02, b01_pin, b02_pin):
    fields(recipe,"scope source map_sha256 stages budget rollback","RECIPE_FIELDS")
    need(pin(recipe_pin) and seal(recipe)==recipe_pin,"RECIPE_PIN")
    need(recipe["source"]==source,"RECIPE_SOURCE")
    p=reconcile(source,b01,b02,b01_pin=b01_pin,b02_pin=b02_pin)
    need(recipe["map_sha256"]==p["map_sha256"],"STALE_MAP")
    need(recipe["rollback"]=="ORIGINAL_IMMUTABLE","ROLLBACK")
    budget=recipe["budget"]
    fields(budget,"candidates max_seconds max_frames gpu_bytes","BUDGET_FIELDS")
    n=source["frames"]
    need(type(budget["candidates"]) is int and budget["candidates"]==1
         and type(budget["max_seconds"]) is int and 1<=budget["max_seconds"]<=5
         and type(budget["max_frames"]) is int and n<=budget["max_frames"]<=48000
         and type(budget["gpu_bytes"]) is int and budget["gpu_bytes"]==0,"BUDGET")
    stages=recipe["stages"]
    need(type(stages) is list and 1<=len(stages)<=MAX_STAGES,"STAGE_COUNT")
    need(recipe["scope"]==FIXTURE_SCOPE,"REAL_ROUTE_NOT_ADMITTED")
    # Even a forged generated-scope tag cannot plan against arbitrary media.
    need(source==fixture()[1],"FIXTURE_SOURCE_PIN")
    protected=ranges(p["protected"],n)
    editable=ranges(p["editable"],n)
    all_local=()
    plan=[]
    for stage in stages:
        fields(stage,"route input_clock output_clock target gain time_map","STAGE_FIELDS")
        route=stage["route"]
        need(route in ROUTES and ROUTES[route]["scope"]=="GENERATED_ONLY","ROUTE_NOT_QUALIFIED_G2")
        need(stage["input_clock"]==source["clock_id"] and stage["output_clock"]==source["clock_id"],"STAGE_CLOCK_CONFLICT")
        amap=anchors_check(stage["time_map"],n,n)
        need(all(a==b for a,b in amap),"TIME_MAP_ROUTE_UNQUALIFIED")
        target=span(stage["target"],n)
        g=stage["gain"]
        need(type(g) in (int,float) and math.isfinite(g) and .5<=g<1,"GAIN_BOUND")
        if ROUTES[route]["kind"]=="LOCAL":
            # Engineering fixture declares conservative padded support, not only nominal target.
            full=(max(0,target[0]-8),min(n,target[1]+8))
            original=project_interval(full,amap,inverse=True)
            need(subset((original,),editable) and not intersect((original,),protected),"FOOTPRINT_PROTECTED_OR_UNKNOWN")
            all_local=merge(all_local+(original,))
        else:
            need(target==(0,n),"SCALAR_WHOLE_CLOCK")
            full=original=(0,n)
        plan.append(dict(route=route,target=list(target),footprint=list(full),
                         original_footprint=list(original),gain=g,kind=ROUTES[route]["kind"]))
    return p,plan,all_local


def dry_run(recipe, recipe_pin, source, b01, b02, *, b01_pin,b02_pin):
    try:
        p,plan,local=_prepare(recipe,recipe_pin,source,b01,b02,b01_pin,b02_pin)
        return dict(state="READY_GENERATED_FIXTURE",map_sha256=p["map_sha256"],stages=plan,
                    composed_local_footprint=[list(x) for x in local],execution_authority=False)
    except (ValueError,TypeError,KeyError,IndexError,OverflowError) as exc:
        return hold(str(exc))


def fixture():
    """Internal deterministic stereo float32, no input paths and no audio reads."""
    n=2400
    raw=b"".join(struct.pack("<ff",.5*math.sin(i*.07),.4*math.cos(i*.05)) for i in range(n))
    s=dict(role="G",source_sha256=digest(raw),pcm_sha256=digest(raw),stream="a:0",rate=48000,channels=2,frames=n)
    s["clock_id"]=seal(s)
    return raw,s


def _scaled(raw,n,channels,target,gain):
    a,b=target
    w=channels*4
    z=bytearray(raw)
    for pos in range(a*w,b*w,4):
        value=struct.unpack_from("<f",raw,pos)[0]
        struct.pack_into("<f",z,pos,value*gain)
    return bytes(z)


def _same_outside(before,after,spans,n,channels):
    w=4*channels
    return all(before[a*w:b*w]==after[a*w:b*w] for a,b in subtract(((0,n),),spans))


def _execute_fixture(recipe,recipe_pin,b01,b02,*,b01_pin,b02_pin,cancel=lambda:False,_inject=None):
    """Internal test seam: candidate remains in memory until verified; rollback returns exact G."""
    raw,source=fixture()
    start=time.monotonic()
    try:
        p,plan,local=_prepare(recipe,recipe_pin,source,b01,b02,b01_pin,b02_pin)
        n,c=source["frames"],source["channels"]
        def live():
            need(not cancel(),"CANCELLED")
            need(time.monotonic()-start<recipe["budget"]["max_seconds"],"TIME_BUDGET")
        cur=raw
        reference=raw
        witnesses=[]
        for i,row in enumerate(plan):
            live()
            expected=_scaled(cur,n,c,row["target"],row["gain"])
            z=expected if _inject is None else _inject(i,expected)
            need(type(z) is bytes and len(z)==len(raw),"OUTPUT_GEOMETRY")
            if row["kind"]=="SCALAR":
                need(z==expected,"SCALAR_INVARIANT")
                reference=_scaled(reference,n,c,(0,n),row["gain"])
            else:
                need(_same_outside(cur,z,(tuple(row["footprint"]),),n,c),"LOCALIZED_PROTECTION")
                # Fixture route has an exact numerical witness, stronger than mere footprint.
                need(z==expected,"ROUTE_WITNESS")
            witnesses.append(dict(stage=i,route=row["route"],output_sha256=digest(z),localized_verified=True))
            cur=z
        live()
        need(_same_outside(reference,cur,local,n,c),"COMPOSED_PROTECTION")
        need(digest(raw)==source["pcm_sha256"],"ORIGINAL_DRIFT")
        return cur,dict(state="RENDERED_GENERATED_IN_MEMORY",recipe_sha256=recipe_pin,
                        source_sha256=digest(raw),output_sha256=digest(cur),witnesses=witnesses,
                        map_sha256=p["map_sha256"],execution_authority=False,quality="NOT_ASSESSED")
    except Exception as exc:
        # Callback/backend exceptions must also discard the entire staged result.
        return raw,hold(str(exc) if isinstance(exc, (ValueError,TypeError,KeyError,IndexError,OverflowError)) else "CALLBACK_OR_BACKEND_ERROR",rollback="ORIGINAL_IMMUTABLE",source_sha256=digest(raw),
                        output_sha256=digest(raw),candidate_published=False)


def execute_fixture(recipe,recipe_pin,b01,b02,*,b01_pin,b02_pin,cancel=lambda:False):
    return _execute_fixture(recipe,recipe_pin,b01,b02,b01_pin=b01_pin,b02_pin=b02_pin,cancel=cancel)
