"""Verify retained four-stem outputs against exact original execution receipts.

Local readback only; no model initialization or separation quality claim.
Actual current authorization and original receipt trust are caller-owned.
"""
import hashlib,json,pathlib,wave

ROLES=("bass","drums","other","vocals")
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1048576),b""):h.update(b)
    return h.hexdigest()
def _file(root,rel):
    root=pathlib.Path(root)
    need(isinstance(rel,str) and "\\" not in rel and all(p not in ("",".","..") for p in rel.split("/")),"unsafe retained path")
    path=root
    for p in rel.split("/"):
        path=path/p;need(not path.is_symlink(),"retained symlink")
    need(path.is_file(),"missing retained artifact")
    return path
def _wave(root,row):
    path=_file(root,row["path"]);need(path.stat().st_size==row["bytes"] and sha(path)==row["sha256"],"retained artifact drift")
    with wave.open(str(path),"rb") as f:
        n=f.getnframes();rate=f.getframerate();ch=f.getnchannels()
        need(f.getsampwidth()==2 and f.getcomptype()=="NONE" and 22050<=n<=360*44100 and rate==44100 and ch==2,"retained PCM format")
        need(row["pcm"]==dict(frames=n,rate=rate,channels=ch),"retained PCM geometry")
        count=0
        while count<n:
            m=min(65536,n-count);need(len(f.readframes(m))==m*ch*2,"truncated retained PCM");count+=m
    return n
def verify(root,pins,*,authorize):
    root=pathlib.Path(root)
    need(root.is_dir() and not root.is_symlink(),"retained root")
    names=("request","child-result","child-timing","manager-end")
    need(set(pins)==set(names),"retained receipt pins")
    receipts={}
    for key in names:
        f=_file(root,"phase-demucs/"+key+".json")
        need(sha(f)==pins[key],"retained receipt drift")
        receipts[key]=json.loads(f.read_bytes())
    req,res,timing,end=(receipts[k] for k in names)
    need(req["phase"]=="demucs" and res["request_sha256"]==timing["request_sha256"]==pins["request"] and res["runtime"]==req["runtime"],"retained execution linkage")
    need(end["Result"]=="success" and end["ExecMainStatus"]=="0","retained execution failed")
    need(callable(authorize) and authorize(pins,req) is True,"retained current authority")
    coord=timing["phase_timing"]["coordinate_observation"]
    inputs=req["inputs"];outputs=res["outputs"]
    need(set(inputs)==set(outputs)==set(coord["tracks"]) and 1<=len(inputs)<=11,"retained track set")
    result=[]
    for k,row in sorted(inputs.items()):
        inp=row["separation_input"];n=_wave(root,inp);c=coord["tracks"][k]
        need(c["input_sha256"]==inp["sha256"] and c["input_frames"]==c["loaded_frames"]==n and c["normalized_pcm_exact"] is True,"retained loader observation")
        need(set(outputs[k])==set(c["stems"])==set(ROLES),"retained stem roles")
        for role in ROLES:
            v=outputs[k][role]
            need(v["path"]=="phase-demucs/stems/955717e8/"+k+"/"+role+".wav","retained role path")
            need(_wave(root,v)==n and c["stems"][role]==dict(frames=n,sha256=v["sha256"]),"retained stem linkage")
        result.append(dict(track=k,frames=n,rate=44100,channels=2,stems=4,reference_quality="NOT_ASSESSED"))
    return dict(format="retained-demucs-readback/1",receipt_pins=pins,tracks=result,acceptedClaims=0,
                historical_phase_seconds=timing["phase_ns"]/1e9,acoustic_alignment="NOT_ASSESSED")
