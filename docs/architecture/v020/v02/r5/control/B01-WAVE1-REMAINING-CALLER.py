"""One-shot R5 B01 read-only remaining wave1 caller. No rendering or upload."""
import os, sys, json, hashlib, pathlib, tempfile, fcntl, datetime, time
def need(ok, reason):
    if not ok: raise RuntimeError(reason)
def sha(b): return hashlib.sha256(b).hexdigest()
def blob(b): return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def canonical(x): return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
os.umask(0o077)
bundle=json.load(sys.stdin)
grant=bundle["grant"]; source=grant["source"]; slot=grant["slot"]
need(grant["state"]=="RESERVED_ONE_SHOT" and grant["route"]=="B01_NATIVE_READ_ONLY" and slot in ("G12","G19","G20"),"GRANT")
need(grant["runner_sha256"]==sha(pathlib.Path(__file__).read_bytes()),"RUNNER_PIN")
need(datetime.datetime.now(datetime.timezone.utc)<datetime.datetime.fromisoformat(grant["expires_utc"]),"EXPIRED")
need(bundle["product"]==grant["product"] and bundle["control"]==grant["control_commit_readback"],"REF_BINDING")
need(set(bundle["files"])==set(grant["code_pins"]),"CODE_SET")
for name, text in bundle["files"].items(): need(blob(text.encode())==grant["code_pins"][name],"CODE_PIN")
need(sorted(os.sched_getaffinity(0))==[0,1,2,3],"CPU_AFFINITY")
cg=pathlib.Path("/sys/fs/cgroup"+pathlib.Path("/proc/self/cgroup").read_text().strip().split(":",2)[2])
need((cg/"cpu.max").read_text().strip()=="400000 100000" and int((cg/"memory.max").read_text())==8589934592,"RESOURCE_LIMIT")
need(os.environ.get("CUDA_VISIBLE_DEVICES")=="" and grant["gpu"] is False,"GPU_DISABLED")
available=int(next(x.split()[1] for x in pathlib.Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")))*1024
need(available>=8589934592,"MEMORY_HEADROOM")
root=pathlib.Path.home()/"private-r5-b01"; root.mkdir(mode=0o700,exist_ok=True)
need(not root.is_symlink() and root.stat().st_uid==os.getuid() and root.stat().st_mode & 0o077==0,"PRIVATE_ROOT")
with (root/"media.lock").open("a") as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    attempt=root/grant["attempt_id"]
    attempt.mkdir(mode=0o700,exist_ok=False)
    (attempt/"admission.json").write_bytes(canonical(grant))
    with tempfile.TemporaryDirectory(prefix="r5-b01-code-") as tmp:
        tmp=pathlib.Path(tmp)
        for name, text in bundle["files"].items():
            dst=tmp/"music_algorithms"/name; dst.parent.mkdir(parents=True,exist_ok=True); dst.write_text(text)
        sys.path.insert(0,str(tmp))
        import numpy, scipy
        need(numpy.__version__=="2.3.5" and scipy.__version__=="1.17.0","RUNTIME")
        from music_algorithms.r5_acoustic_file_packet import observe_file
        src=pathlib.Path(grant["source_dir"])
        expected={k:v for k,v in source.items() if k!="slot"}
        start=time.monotonic()
        def admitted(x):
            return (x==expected and grant["state"]=="RESERVED_ONE_SHOT"
                    and grant["scope"]=="PRIVATE_GENERATED_SOURCE_READ_ONLY_OBSERVATION"
                    and grant["route"]=="B01_NATIVE_READ_ONLY" and grant["slot"]==slot)
        out=observe_file(src/"generated_audio.m4a",src/"generation_receipt.json",expected,authorize=admitted)
        raw=canonical(out)
        dest=attempt/"observation.json"
        with dest.open("xb") as f: f.write(raw)
        obs=out["observation"]; counts={}
        for event in obs["events"]: counts[event["family"]]=counts.get(event["family"],0)+1
        print(json.dumps(dict(slot=slot,attempt_id=grant["attempt_id"],state="OBSERVATION_ONLY",artifact=str(dest),artifact_sha256=sha(raw),source=out["source"],receipt_sha256=out["receipt_sha256"],event_counts=counts,coverage=obs["coverage"],peak=obs["peak_measurement"],offset=obs["offset_measurement"],wall_seconds=round(time.monotonic()-start,3),edit_eligible=False),allow_nan=False),flush=True)
