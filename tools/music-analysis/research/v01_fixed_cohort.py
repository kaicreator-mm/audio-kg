"""V01 private fixed-cohort candidate scope. No dispatch/rights grant.
Input pins are historical provenance only; a fresh exact V01 execution admission
must bind the candidate bytes and integrated/runtime identity before any worker.
"""
import hashlib,json,pathlib,sys
import sap
import sap_v2_contract as c
P=pathlib.Path
MIB=1024**2
BASE="d1f401be8c11d319dc82b1a7e3605d5ffd94969b"
TREE="da311821cda8172e84c773eee64a444efd2bc1fe"
def budgets(frames,rate=44100,channels=2):
    c.need(type(frames) is int and type(rate) is int and type(channels) is int and rate==44100 and channels==2 and 20*rate<=frames<=360*rate,"V01 clock scope")
    # Full-source native f32 + full-source stereo resample (not just 20s analysis).
    def ceil(n):return ((n+MIB-1)//MIB)*MIB
    return {"prepare":dict(wall_seconds=100,host_bytes=4*1024**3,gpu_bytes=0,output_bytes=ceil(frames*channels*4)+8*MIB,provider_calls=0),"mix_cpu":dict(wall_seconds=120,host_bytes=4*1024**3,gpu_bytes=0,output_bytes=ceil(sap.mapped(frames,rate,22050)*channels*4)+16*MIB,provider_calls=0)}
def scope(w):
    w=P(w);i=w.parent/"sap-t05-intake-remaining-four-v2"
    def read(p,h):
        c.need(c.file_sha(p)==h,"V01 input pin");return sap.read_json(p)
    first=read(w/"t05-live-candidate-7f8ca05.private.json","6ff4818fe49c3df4128931a87760f8ab730c401a11abf06757770ff85fbc0db5")
    old=w/"t05-execution-7408431366"
    c.need(c.file_sha(old/"admission.json")=="bc96cb03c33327c3f4fa88339af215960652bb8c1be3c859005888a6f8a81895","V01 original admission pin")
    allowed={x["sha256"] for x in first["sources"]}
    files=sap.read_json(old/"sources/manifest.json")["files"]
    c.need(len(files)==len(allowed)==2 and {x["sha256"] for x in files}==allowed,"V01 first membership")
    for x in files:c.need(c.file_sha(sap.safe(old/"sources",x["file"]))==x["sha256"],"V01 original bytes")
    d=w/"s04-retained-254-1f4b2538";receipt=read(d/"delivery-receipt.json","19daf25d8d3e199f957dedac97f5da4feb0287033f241dde67c04c87d2a0bdea")
    retained=[]
    for x in receipt["rows"]:
        a=x["successor"];s=a["source_sha256"];pkg=d/"published"/s/a["build_id"]
        c.need(s in allowed and sap.verify(pkg,expected_seal=a["seal_sha256"])==a["build_id"],"V01 retained successor")
        retained.append({k:a[k] for k in ("source_sha256","build_id","seal_sha256")})
    c.need({x["source_sha256"] for x in retained}==allowed,"V01 retained set")
    prep=read(i/"remaining-four-preparation.private.json","c6fb69fca0d935b6d6d27842794e639503598a7fdf18d97803d19f80180895f6")
    rows=read(i/"receipt.private.json","75f13c9d8966b7fd08c2b083a7d9004c612218ae30c2ac4a30c2e63519e4ba14")["rows"]
    clocks=read(i/"clock-preflight.private.json","e25d59c08b0017c9d82f34d6b4923743efa388161428ee2c428d77bf13286ff0")["rows"]
    loaders=read(i/"loader-preflight.private.json","e2cde881b8ac820c9f4246f58d00ff1d339561ba26f844a560be6368395711f3")["rows"]
    c.need(len(rows)==len(clocks)==len(loaders)==4,"V01 intake count")
    fresh=[];seen=set(allowed)
    for n,(key,pin) in enumerate([("A","2e41d0c3ff522d7cdcb8a2287291eb915dff050cc643abd20f92f1e654ac46a9"),("B","fc48380b936fc31e9f31d4aa171aa92c1e88c22ad45fac82c72bebb559b7766e")]):
        a=read(i/("candidate-"+key+".private.json"),pin)
        c.need(a["max_tracks"]==len(a["sources"])==2 and a["max_actual_attempts"]==1 and pin==prep["batches"][n]["candidate_sha256"],"V01 historical cohort")
        for j,(s,r,b,z) in enumerate(zip(a["sources"],rows[2*n:2*n+2],clocks[2*n:2*n+2],loaders[2*n:2*n+2])):
            h=s["sha256"];f=sap.safe(i,r["local_filename"]);ordinal=2*n+j+3
            c.need(P(s["source_path"])==f and h not in seen and c.file_sha(f)==h==r["content_sha256"]==b["source"]==z["source_sha256"] and f.stat().st_size==s["bytes"]==r["bytes"] and s["pilot_ordinal"]==r["pilot_ordinal"]==ordinal,"V01 distinct input")
            c.need(b["geometry_matches"] and z["normalized_pcm_exact"] and z["input_sha256"]==b["input_sha256"] and z["frames"]==b["input_frames"] and c.file_sha(i/(h+".separation-input.wav"))==b["input_sha256"],"V01 prior loader evidence")
            frames=b["input_frames"];cost=budgets(frames);seen.add(h)
            fresh.append(dict(ordinal=ordinal,source_sha256=h,source_bytes=s["bytes"],clock=dict(sample_rate_hz=44100,frame_count=frames,source_channels=2),input_locator=str(f),historical_candidate_sha256=pin,prepare_scope=[0,frames],mix_scope=[0,882000],stage_budgets=cost,attempts_per_stage=1,route="FIXED_CQT_CANDIDATE",authority="NOT_ADMITTED"))
    c.need(len(seen)==6 and len(fresh)==4,"V01 fixed six")
    total={k:sum(row["stage_budgets"][stage][k] for row in fresh for stage in ("prepare","mix_cpu")) for k in ("wall_seconds","host_bytes","gpu_bytes","output_bytes","provider_calls")}
    out=dict(format="audio-kg-v01-cpu-candidate/1",base=BASE,tree=TREE,claim_comment=7477187909,retained_members=sorted(retained,key=lambda x:x["source_sha256"]),fresh=fresh,aggregate_reservation=total,capacity=dict(cpu_slots=1,host_bytes=4*1024**3,gpu_bytes=0,output_bytes=max(v["output_bytes"] for row in fresh for v in row["stage_budgets"].values())),dispatch="NOT_ADMITTED",semantic="NOT_SELECTED",gpu="NOT_SELECTED",asr="NOT_SELECTED",acceptedClaims=0)
    return out
if __name__=="__main__":
    w=P(sys.argv[1]);dest=P(sys.argv[2]);c.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"V01 private candidate root")
    z=scope(w);raw=sap.canonical(z);dest.mkdir(mode=0o700);f=dest/"cpu-candidate.private.json"
    with f.open("xb") as o:o.write(raw);o.flush();__import__("os").fsync(o.fileno())
    f.chmod(0o600)
    assert sap.read_json(f)==scope(w)
    print("V01_CANDIDATE",json.dumps(dict(candidate_sha256=sap.digest(raw),retained=len(z["retained_members"]),fresh=[dict(ordinal=x["ordinal"],frames=x["clock"]["frame_count"],prepare_output_bytes=x["stage_budgets"]["prepare"]["output_bytes"],mix_output_bytes=x["stage_budgets"]["mix_cpu"]["output_bytes"]) for x in z["fresh"]],aggregate_reservation=z["aggregate_reservation"],capacity=z["capacity"],dispatch=z["dispatch"],acceptedClaims=0),sort_keys=True))
