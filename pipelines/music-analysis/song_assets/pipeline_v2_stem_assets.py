"""Local P03 asset handoff. No publication, copying or acoustic quality claim."""
import hashlib,json
import soundfile as sf
import sap_v2_contract as c
import retained_separation as retained

ROLES=("vocals","bass","drums","other")
def make(raw,anchor,root,*,authorize):
    c.need(c.pin(anchor) and hashlib.sha256(raw).hexdigest()==anchor,"stem observation pin")
    z=json.loads(raw)
    c.need(c.canonical(z)==raw and z["format"]=="audio-kg-v2-separation-adaptation/1" and z["acceptedClaims"]==0,"stem observation scope")
    c.need(callable(authorize) and authorize(anchor,z) is True,"stem observation authority")
    clock=z["clock"];c.clock_check(clock)
    c.need(set(z["stem_assets"])==set(ROLES),"four stem roles")
    N,R,C=clock["frame_count"],clock["sample_rate_hz"],clock["source_channels"]
    assets={}
    for role in ROLES:
        row=z["stem_assets"][role];path=retained._file(root,row["path"])
        c.need(retained._wave(root,row)==N and row["pcm"]==dict(frames=N,rate=R,channels=C),"stem clock")
        assets[role]=dict(role="stem_"+role,locator=row["path"],sha256=row["sha256"],bytes=row["bytes"],
            waveform=dict(sample_rate_hz=R,frame_count=N,channels=C,encoding="PCM_S16",
                          mapping="NATIVE_GEOMETRY_ONLY"),source_interval=[0,N],
            status="PARTIAL",limitations=["acoustic alignment not assessed","reference separation quality not assessed"])
    return c.canonical(dict(format="audio-kg-v2-local-stem-assets/1",source_sha256=z["source_sha256"],
        clock=clock,observation_sha256=anchor,binding_sha256=z["binding_sha256"],
        assets=assets,acceptedClaims=0))
def read_region(raw,anchor,root,role,start,end,*,authorize):
    c.need(c.pin(anchor) and hashlib.sha256(raw).hexdigest()==anchor,"stem asset pin")
    obj=json.loads(raw);c.need(c.canonical(obj)==raw and obj["format"]=="audio-kg-v2-local-stem-assets/1"
           and obj["acceptedClaims"]==0 and set(obj["assets"])==set(ROLES),"stem asset scope")
    c.need(callable(authorize) and authorize(anchor,obj,role,start,end) is True,"stem read authority")
    clock=obj["clock"];c.bounds(start,end,clock);c.need(end is not None and end-start<=30*clock["sample_rate_hz"],"stem interval bound")
    a=obj["assets"][role];f=retained._file(root,a["locator"]);w=a["waveform"]
    c.need(a["role"]=="stem_"+role and a["status"]=="PARTIAL" and a["source_interval"]==[0,clock["frame_count"]]
           and w==dict(sample_rate_hz=clock["sample_rate_hz"],frame_count=clock["frame_count"],
                       channels=clock["source_channels"],encoding="PCM_S16",mapping="NATIVE_GEOMETRY_ONLY")
           and f.stat().st_size==a["bytes"] and retained.sha(f)==a["sha256"],"stem asset drift")
    with sf.SoundFile(str(f)) as s:
        c.need((s.frames,s.samplerate,s.channels,s.subtype)==(w["frame_count"],w["sample_rate_hz"],w["channels"],"PCM_16"),"stem read geometry")
        s.seek(start);x=s.read(end-start,dtype="float32",always_2d=True)
    c.need(len(x)==end-start,"stem read length")
    return x,dict(role=role,asset_sha256=a["sha256"],receipt_sha256=anchor,source_start_frame=start,source_end_frame=end,
                  mapping="NATIVE_GEOMETRY_ONLY")
