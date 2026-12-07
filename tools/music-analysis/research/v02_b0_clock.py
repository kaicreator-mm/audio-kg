"""B0 bounded clock preflight and provisional partition preparation.
No feature extraction, runtime admission, or holdout clearance.
"""
import pathlib,subprocess,os,resource,tempfile,json,sys,collections,math
import v02_local_intake as i
import v02_exposure_control as e
import v02_reference_protocol as ref
P=pathlib.Path
UNION="186fbb5bb59823cec109bbc960fa7a98b0596861b9b45613f57101cbc6c34221"
MAX=128*1024**2
MIB=1024**2
def prepare(z,g):
    rows={r["source_sha256"]:r for r in e.source_rows(z)}
    dev=g["development_provisional"];i.need(len(dev)==len(set(dev))==60,"dev identity")
    bygroup={r["source_sha256"]:a for a in g["groups"] for r in a["members"]}
    used={bygroup[h]["group_id"] for h in dev}
    i.need(len(used)==60,"dev group overlap")
    # Candidate only: no assertion that noncolliding title is a cleared work.
    eligible=[]
    for a in g["groups"]:
        if a["group_id"] in used or a["state"]!="UNVERIFIED_WORK_GROUP" or len(a["members"])!=1:continue
        r=a["members"][0];h=r["source_sha256"];m=rows[h]["metadata"];tags=m["tags"]
        if r["exact_exposure"] or not (tags.get("title") and (tags.get("artist") or tags.get("album_artist"))):continue
        eligible.append(h)
    eligible.sort(key=lambda h:i.digest(("r82-partition-proposal-v1:"+h).encode()))
    i.need(len(eligible)>=40,"40 candidate shortfall")
    # Deterministic proposed assignments are not locked or allowed for output.
    it,final=eligible[:20],eligible[20:40]
    i.need(len(set(dev+it+final))==100 and len({bygroup[h]["group_id"] for h in dev+it+final})==100,"partition group isolation")
    return dict(dev=dev,iteration_candidate=it,locked_final_candidate=final,group_ids={h:bygroup[h]["group_id"] for h in dev+it+final},clearance="PENDING_WORK_RELATION_EVIDENCE",cohort="NOT_FROZEN")
def clock_budget(n,rate,ch):
    i.need(type(n)is int and type(rate)is int and type(ch)is int and rate>0 and ch in (1,2) and n>=20*rate,"clock")
    raw=n*ch*4
    # Conservative integer ceil mapping, never assume floor for a cap.
    mapped=(n*22050+rate-1)//rate
    mix=mapped*ch*4
    i.need(raw<=MAX and mix<=MAX,"per-file cap")
    def ceil(x):return ((x+MIB-1)//MIB)*MIB
    return dict(prepare_output_bytes=ceil(raw)+8*MIB,mix_output_bytes=ceil(mix)+16*MIB,wall_seconds_reserved=220,host_bytes_per_stage=4*1024**3,raw_pcm_bytes=raw,mix_pcm_upper_bytes=mix)
def limits():
    resource.setrlimit(resource.RLIMIT_FSIZE,(MAX,MAX))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    resource.setrlimit(resource.RLIMIT_CPU,(40,40))
def decoded(row,root,work):
    p=root/row["path"];i.need(p.resolve().is_relative_to(root.resolve()) and not p.is_symlink(),"source scope")
    i.need(list(i.stamp(p))==row["stamp"] and i.file_sha(p)==row["source_sha256"],"source drift")
    m=row["metadata"];rate=m["rate"];ch=m["channels"]
    i.need(ch in (1,2) and 8000<=rate<=96000,"decode geometry")
    # No transformed sample rate/channel mapping; raw first audio stream only.
    with tempfile.TemporaryFile(dir=work) as f:
        proc=subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-threads","1","-i",str(p),"-map","0:a:0","-vn","-sn","-dn","-c:a","pcm_f32le","-f","f32le","pipe:1"],stdout=f,stderr=subprocess.DEVNULL,timeout=50,preexec_fn=limits)
        i.need(proc.returncode==0,"bounded decode failed")
        size=f.seek(0,os.SEEK_END)
    i.need(0<size<=MAX and size%(4*ch)==0 and list(i.stamp(p))==row["stamp"],"decoded geometry/source drift")
    n=size//(4*ch);budget=clock_budget(n,rate,ch)
    return dict(source_sha256=row["source_sha256"],clock=dict(frame_count=n,sample_rate_hz=rate,source_channels=ch),metadata_seconds=m["duration_metadata_seconds"],decoded_seconds=n/rate,delta_seconds=n/rate-m["duration_metadata_seconds"],decoded_bytes=size,prospective_budget=budget,legacy_geometry=rate==44100 and ch==2 and 20*rate<=n<=360*rate,clock_scope="FFMPEG_NATIVE_DECODE_PREFLIGHT_NOT_WORKER_LOADER_EQUIVALENCE")
def run(w,dest):
    i.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh preflight output")
    z=e.load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",e.PIN)
    g=e.load_pinned(w/"v02-b0-exposure-union-244-5640329e/exposure-union.private.json",UNION)
    part=prepare(z,g);rows={r["source_sha256"]:r for r in e.source_rows(z)}
    root=P(z["root"]);i.need(root==P("/mnt/e/Music/MM"),"authorized local root")
    # Only dev first four; never read candidate heldout audio bytes.
    dest.mkdir(mode=0o700)
    pp=i.write_private(dest/"partition-candidate.private.json",part)
    outcomes=[]
    for ordinal,h in enumerate(part["dev"][:4],1):
        try:
            q=decoded(rows[h],root,dest);q.update(ordinal=ordinal,status="DONE");outcomes.append(q)
        except (ValueError,OSError,subprocess.SubprocessError) as ex:
            outcomes.append(dict(ordinal=ordinal,source_sha256=h,status="FAILED",reason=type(ex).__name__))
            break
    obj=dict(format="audio-kg-r82-b0-clock-preflight/1",intake_sha256=e.PIN,union_sha256=UNION,partition_sha256=pp,protocol_sha256=i.digest(i.canonical(ref.cards())),planned=4,outcomes=outcomes,heldout_audio_decodes=0,worker_calls=0,runtime="NOT_ADMITTED",cohort="NOT_FROZEN",acceptedClaims=0)
    pin=i.write_private(dest/"clock-preflight.private.json",obj)
    i.need(e.load_pinned(dest/"clock-preflight.private.json",pin)==obj,"clock readback")
    done=[x for x in outcomes if x["status"]=="DONE"]
    return dict(clock_sha256=pin,partition_sha256=pp,dev=60,iteration_candidate=20,final_candidate=20,distinct_hint_groups=100,holdout_cleared=0,planned=4,done=len(done),failed=len(outcomes)-len(done),outcomes=[{k:v for k,v in x.items() if k!="source_sha256"} for x in outcomes],prospective_output_bytes=sum(x["prospective_budget"]["prepare_output_bytes"]+x["prospective_budget"]["mix_output_bytes"] for x in done),heldout_audio_decodes=0,worker_calls=0,cohort="NOT_FROZEN",runtime="NOT_ADMITTED",acceptedClaims=0)
if __name__=="__main__":
    print("R82_CLOCK "+json.dumps(run(P(sys.argv[1]),P(sys.argv[2])),sort_keys=True),flush=True)
