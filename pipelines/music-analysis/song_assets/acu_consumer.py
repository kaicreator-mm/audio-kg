"""E01 source-local metadata consumer. No audio bytes, dispatch or rights."""
import argparse
import copy
import json
import math
from pathlib import Path
import re
import sys

REPO=Path(__file__).resolve().parents[3]
# Existing registry is the implementation, not a new catalog.
sys.path.insert(0,str(REPO/"tools/music-analysis/research"))
import acu_contract as acu
import acu_timing_readback as timing

FORMAT="audio-kg-acu-consumer/1"
MAX_MESSAGE=65536
MAX_ASSET=8*1024*1024
PROTOCOL="2025-06-18"
OPERATIONS=("search","describe","check","plan","execute","evaluate")
HEX=re.compile(r"[0-9a-f]{64}")

def need(ok,message):
    if not ok:raise ValueError(message)

def dumps(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(",",":"))

def _pairs(items):
    out={}
    for k,v in items:
        need(k not in out,"duplicate JSON field")
        out[k]=v
    return out

def decode(raw):
    need(type(raw) is bytes and len(raw)<=MAX_MESSAGE,"request byte bound")
    def bad_constant(_):raise ValueError("non-finite JSON")
    def finite_float(token):
        value=float(token)
        need(math.isfinite(value),"non-finite JSON number")
        return value
    return json.loads(raw,object_pairs_hook=_pairs,parse_constant=bad_constant,parse_float=finite_float)

def read(root,relative):
    p=root/relative
    need(p.resolve().is_relative_to(root) and p.is_file(),"pinned metadata path")
    with p.open("rb") as f:raw=f.read(MAX_ASSET+1)
    need(len(raw)<=MAX_ASSET,"metadata asset byte bound")
    return raw

def load(root):
    """Only the fixed A03 metadata paths are read; no input-provided artifact path."""
    root=Path(root).resolve(strict=True)
    r="docs/architecture/v020/v02/r4/"
    p="docs/architecture/v020/v02/r4.1/"
    return Consumer(timing.Readback(
        index_raw=read(root,"docs/architecture/v020/sap-v2/R04-UNIFIED-TECHNICAL-INDEX.json"),
        inventory_raw=read(root,p+"a01/INVENTORY.json"),
        fragment_raw=read(root,p+"a03/TIMING-TECHNICAL-FRAGMENT.json"),
        implementation_bytes={path:read(root,path) for path,_,_ in timing.SOURCE.values()},
        evidence_raw={name:read(root,r+name) for name in timing.old.PINS},
        historical_raw=read(root,r+"R5-CONSUMPTION-DEV-ACTUAL-RESULT.json"),
        integrated_registry=True))

def error(message):
    return dict(format=FORMAT,state="REJECTED",reason=message,execution_authority=False,
                production_adoption=False,publication=False,run_status="NOT_RUN",quality_status="NOT_ASSESSED")

def _answer(operation,value):
    return dict(format=FORMAT,operation=operation,result=value,execution_authority=False,
                production_adoption=False,publication=False)

def decision_state(response):
    """Shared transport decision; expected BLOCKED/NO_CHANGE are not errors."""
    result=response["result"]
    if "state" in result:
        return result["state"]
    plan=result.get("plan")
    return plan.get("state") if type(plan) is dict else None

def rejected(response):
    return decision_state(response)=="REJECTED"

class Consumer:
    """One explicit bounded operation seam for SDK, CLI, and local MCP."""
    def __init__(self,readback):
        need(isinstance(readback,timing.Readback) and readback.integrated_registry,"integrated registry required")
        self._readback=readback

    def call(self,name,args=None):
        try:
            need(name in OPERATIONS,"unknown operation")
            args={} if args is None else args
            need(type(args) is dict and len(dumps(args).encode())<=MAX_MESSAGE,"argument shape/size")
            args=copy.deepcopy(args)
            if name=="search":
                need(set(args)=={"query"} and type(args["query"]) is str and 0<len(args["query"])<=128,"search query")
                query=args["query"].strip().lower()
                need(bool(query),"empty search")
                d=self._readback.discover()
                # Search only the implemented semantic capability, not every DSP function.
                value={"matches":[d] if query in ("timing","vocal.timing.edit","vocal timing","wsola","atempo") else [],
                       "scope":"PINNED_HISTORICAL_METADATA_ONLY","next_operation":"describe"}
            elif name=="describe":
                need(set(args) in ({"route"},{"route","source_sha256"}),"describe fields")
                route=args["route"]
                need(type(route) is str and route in timing.SOURCE,"unknown route")
                d=self._readback.describe(route)
                value={"descriptor":d,"descriptor_sha256":acu.descriptor(d),
                       "historical_sources":self._readback.historical_sources(),
                       "current_audio_authority":False,"execution_authority":False}
                if "source_sha256" in args:
                    self._source(args["source_sha256"])
                    value["historical_request_template"]=self._readback.request(route,args["source_sha256"])
            else:
                # Omitted explicit request is always NO_CHANGE. No implicit plan or route.
                need(set(args) in (set(),{"route","source_sha256","request"}),"decision fields")
                if args:
                    need(type(args["route"]) is str and args["route"] in timing.SOURCE,"unknown route")
                    self._source(args["source_sha256"])
                    need(type(args["request"]) is dict,"request object")
                route=args.get("route");source=args.get("source_sha256");req=args.get("request")
                if name=="evaluate":
                    value=self._readback.evaluate(route,source,req)
                else:
                    p=self._readback.plan(route,source,req)
                    if name=="check":
                        value={"applicability":p["state"],"plan":p,"current_artifact_availability":"NOT_CHECKED",
                               "current_audio_authority":False}
                    elif name=="plan":
                        value=p
                    else:
                        # No qualified current execution binding exists for A03.
                        # Do not start a second runner or use historical metadata as a permit.
                        state="BLOCKED" if p["state"] in ("EVALUATION_ONLY","READY") else p["state"]
                        value=dict(state=state,reason="current qualified source-local runner binding/authority unavailable" if state=="BLOCKED" else p["reason"],
                                   plan=p,runner_invoked=False,run_status="NOT_RUN",quality_status="NOT_ASSESSED",
                                   execution_authority=False,production_adoption=False,publication=False)
            return _answer(name,value)
        except (ValueError,TypeError,KeyError,OverflowError,AttributeError,RecursionError):
            return _answer(name if type(name) is str and name in OPERATIONS else "unknown",error("invalid or unsupported operation arguments"))

    @staticmethod
    def _source(s):
        need(type(s) is str and HEX.fullmatch(s) is not None,"source reference")

def tools():
    """Small fixed JSON schemas, exact nested ACU checks delegated to A02."""
    route={"type":"string","enum":list(timing.SOURCE)}
    source={"type":"string","pattern":"^[0-9a-f]{64}$"}
    common={"route":route,"source_sha256":source,"request":{"type":"object"}}
    def schema(props,required):
        return dict(type="object",properties=props,required=required,additionalProperties=False)
    out=[
      dict(name="search",description="Find supported semantic ACU capability, no execution authority",inputSchema=schema({"query":{"type":"string","minLength":1,"maxLength":128}},["query"])),
      dict(name="describe",description="Exact implementation descriptor and optional historical request template",inputSchema=schema({"route":route,"source_sha256":source},["route"]))]
    desc={"check":"Check explicit request through existing ACU contract","plan":"Plan exact historical readback, no render authority","execute":"Fail closed unless qualified current runner and authority; unavailable for this slice","evaluate":"Replay exact historical metadata; never new acoustic quality"}
    for n in OPERATIONS[2:]:
        s=schema(common,[])
        s["oneOf"]=[{"maxProperties":0},{"required":["route","source_sha256","request"]}]
        out.append(dict(name=n,description=desc[n],inputSchema=s))
    return copy.deepcopy(out)

class Stdio:
    """Minimal legacy MCP tools transport; no HTTP, resources, prompts or sampling."""
    def __init__(self,consumer):
        self.consumer=consumer;self.initialized=False;self.negotiated=False

    def handle(self,msg):
        def reply(result=None,code=None,reason=None):
            rid=msg.get("id") if type(msg) is dict else None
            out={"jsonrpc":"2.0","id":rid if type(rid) in (str,int) else None}
            if code is None:out["result"]=result
            else:out["error"]={"code":code,"message":reason}
            return out
        if type(msg) is not dict or msg.get("jsonrpc")!="2.0" or type(msg.get("method")) is not str:
            return reply(code=-32600,reason="Invalid Request")
        method=msg["method"];notification="id" not in msg
        if not notification and type(msg["id"]) not in (str,int):
            return reply(code=-32600,reason="Invalid Request")
        params=msg.get("params",{})
        if type(params) is not dict:
            return None if notification else reply(code=-32602,reason="Invalid params")
        if notification:
            if method=="notifications/initialized" and self.negotiated:
                self.initialized=True
            return None
        if method=="initialize":
            if self.negotiated or type(params.get("protocolVersion")) is not str:
                return reply(code=-32602,reason="Invalid initialize")
            self.negotiated=True
            return reply(dict(protocolVersion=PROTOCOL,capabilities={"tools":{"listChanged":False}},
                              serverInfo={"name":"audio-kg-acu","version":"0.1.0"}))
        if method=="ping":return reply({})
        if not self.initialized:return reply(code=-32002,reason="Server not initialized")
        if method=="tools/list":
            if set(params)-{"_meta"}:return reply(code=-32602,reason="Unsupported list parameters")
            return reply({"tools":tools()})
        if method=="tools/call":
            if set(params)-{"name","arguments","_meta"} or type(params.get("name")) is not str or params["name"] not in OPERATIONS:
                return reply(code=-32602,reason="Invalid tool call")
            value=self.consumer.call(params["name"],params.get("arguments",{}))
            err=rejected(value)
            return reply(dict(content=[dict(type="text",text=dumps(value))],isError=err))
        return reply(code=-32601,reason="Method not found")

def serve(consumer,stdin,stdout):
    server=Stdio(consumer)
    while True:
        raw=stdin.readline(MAX_MESSAGE+1)
        if not raw:return
        if len(raw)>MAX_MESSAGE:
            stdout.write(dumps(dict(jsonrpc="2.0",id=None,error={"code":-32600,"message":"Request byte bound"}))+"\n")
            stdout.flush();return
        try:msg=decode(raw)
        except (ValueError,UnicodeError,RecursionError):
            result=dict(jsonrpc="2.0",id=None,error={"code":-32700,"message":"Parse error"})
        else:result=server.handle(msg)
        if result is not None:
            stdout.write(dumps(result)+"\n");stdout.flush()

def main(argv=None):
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--root",type=Path,default=REPO,help="trusted operator repository root")
    sub=a.add_subparsers(dest="transport",required=True)
    p=sub.add_parser("call");p.add_argument("operation",choices=OPERATIONS)
    sub.add_parser("mcp")
    z=a.parse_args(argv)
    try:c=load(z.root)
    except (ValueError,OSError,KeyError,TypeError):
        print("pinned metadata unavailable or drifted",file=sys.stderr);return 2
    if z.transport=="mcp":serve(c,sys.stdin.buffer,sys.stdout);return 0
    try:args=decode(sys.stdin.buffer.read(MAX_MESSAGE+1))
    except (ValueError,UnicodeError,RecursionError):print(dumps(_answer(z.operation,error("invalid JSON or byte bound"))));return 2
    result=c.call(z.operation,args);print(dumps(result))
    return 2 if rejected(result) else 0

if __name__=="__main__":raise SystemExit(main())
