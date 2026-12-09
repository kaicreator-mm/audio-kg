"""V02-R1 Linux source-local batch orchestration, not a replacement SAP ledger.

The trusted controller pins a private plan and its admission, and supplies the
existing worker/validator commands. DONE means the command and readback passed,
not a music claim. Each attempt is permanently charged before starting.
"""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time

PIN = re.compile(r"[0-9a-f]{64}")
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}")

def need(ok, message):
    if not ok:
        raise ValueError(message)

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def syncdir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def atomic(path, value):
    # A partial temporary file is never a checkpoint.
    tmp = path.with_name("." + path.name + "." + str(os.getpid()) + "." + str(time.monotonic_ns()))
    with tmp.open("xb") as f:
        f.write(canonical(value))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    syncdir(path.parent)

def private(root):
    need(root.is_dir() and not root.is_symlink() and root.stat().st_mode & 0o077 == 0,
         "private job root required")

def read(path):
    need(path.is_file() and not path.is_symlink(), "checkpoint is not regular")
    return json.loads(path.read_bytes())

def integer(n, lo, hi):
    return type(n) is int and lo <= n <= hi

def load(root, pin):
    private(root)
    p = root / "plan.json"
    need(p.is_file() and not p.is_symlink(), "plan file")
    raw = p.read_bytes()
    need(PIN.fullmatch(pin) and sha(raw) == pin, "plan pin drift")
    z = json.loads(raw)
    need(set(z) == {"format","admission_sha256","head","membership_sha256","steps","limits"} and
         z["format"] == "audio-kg-v02-durable-job/1" and
         PIN.fullmatch(z["admission_sha256"]) and PIN.fullmatch(z["membership_sha256"]) and
         re.fullmatch("[0-9a-f]{40}",z["head"]), "plan identity")
    lim = z["limits"]
    need(set(lim) == {"attempts","wall_seconds","output_bytes","min_memory_bytes","min_disk_bytes","file_bytes"}
         and all(integer(v,1,2**50) for v in lim.values()), "aggregate limits")
    ids = set()
    need(isinstance(z["steps"],list) and 0 < len(z["steps"]) <= 128, "bounded steps")
    for s in z["steps"]:
        need(set(s)=={"id","source_sha256","recipe_sha256","argv","verify_argv","input_pins",
                      "attempts","wall_seconds","output_bytes"} and NAME.fullmatch(s["id"]) and
             s["id"] not in ids and PIN.fullmatch(s["source_sha256"]) and PIN.fullmatch(s["recipe_sha256"]),
             "step identity")
        ids.add(s["id"])
        for argv in (s["argv"],s["verify_argv"]):
            need(isinstance(argv,list) and 0 < len(argv) <= 64 and all(isinstance(a,str) and a and "\\x00" not in a for a in argv)
                 and Path(argv[0]).is_absolute(), "absolute trusted argv")
        need(isinstance(s["input_pins"],dict) and s["input_pins"] and all(Path(p).is_absolute() and PIN.fullmatch(h)
             for p,h in s["input_pins"].items()), "input pins")
        need(integer(s["attempts"],1,3) and integer(s["wall_seconds"],1,lim["wall_seconds"]) and
             integer(s["output_bytes"],1,lim["output_bytes"]), "step limits")
    return z

@contextlib.contextmanager
def lease(root):
    fd = os.open(root / "lease", os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "ab") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as ex:
            raise ValueError("job already leased") from ex
        yield f.fileno()

def resources(root, limits):
    mem = int(next(x.split()[1] for x in Path("/proc/meminfo").read_text().splitlines()
                   if x.startswith("MemAvailable:"))) * 1024
    need(mem >= limits["min_memory_bytes"] and shutil.disk_usage(root).free >= limits["min_disk_bytes"],
         "resources unavailable")

def inputs(s):
    for p,h in s["input_pins"].items():
        q = Path(p)
        need(q.is_file() and not q.is_symlink() and digest(q)==h, "input pin drift")

def artifacts(folder, limit):
    out = {}
    total = 0
    for p in sorted(folder.rglob("*")):
        need(not p.is_symlink(), "output symlink")
        if p.is_dir():
            continue
        need(p.is_file(), "nonregular output")
        total += p.stat().st_size
        need(total <= limit and len(out) < 4096, "output budget")
        out[str(p.relative_to(folder))] = {"bytes":p.stat().st_size,"sha256":digest(p)}
    return out

def invoke(argv, folder, fd, seconds, file_bytes, label):
    # The foreground worker inherits the lease, so even SIGKILL of supervisor
    # cannot let a second supervisor overlap with the surviving worker.
    env = dict(os.environ, AUDIO_KG_ATTEMPT_DIR=str(folder), CUDA_VISIBLE_DEVICES="",
               HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
    def limits():
        resource.setrlimit(resource.RLIMIT_FSIZE, (file_bytes,file_bytes))
    tick = time.monotonic()
    with (folder.parent / (label + ".log")).open("ab", buffering=0) as log:
        # A separate GNU timeout process enforces the reserved deadline even
        # if the controller/supervisor dies; it also retains the lease FD.
        watchdog = Path("/usr/bin/timeout")
        need(watchdog.is_file(), "source-local timeout unavailable")
        guarded = [str(watchdog), "--signal=KILL", str(seconds)+"s", *argv]
        p = subprocess.Popen(guarded,cwd=folder,env=env,stdin=subprocess.DEVNULL,
                             stdout=log,stderr=log,start_new_session=True,
                             pass_fds=(fd,),preexec_fn=limits)
        try:
            rc = p.wait(timeout=seconds+2)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.wait()
            rc = 124
    return rc, time.monotonic()-tick

def reserve_attempt(root, s, n, reserve):
    """Publish the entire reservation directory before any worker starts.

    If killed before rename, no worker could have run. Only the supervisor
    holding the lease may remove orphan staging directories. After rename,
    even an attempt with no terminal consumes its reservation.
    """
    stage=root/s["id"]
    stage.mkdir(mode=0o700,exist_ok=True)
    syncdir(root)
    p=stage/str(n)
    need(not p.exists(),"attempt already exists")
    staging=Path(tempfile.mkdtemp(prefix=".reservation-",dir=root))
    try:
        atomic(staging/"reservation.json",reserve)
        (staging/"outputs").mkdir(mode=0o700)
        syncdir(staging)
        os.rename(staging,p)
        syncdir(stage)
        syncdir(root)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    return p

def cleanup_unpublished(root):
    for p in root.glob(".reservation-*"):
        need(p.is_dir() and not p.is_symlink(),"reservation staging drift")
        shutil.rmtree(p)
    syncdir(root)

def history(root,pin,z):
    used = dict(attempts=0,wall_seconds=0,output_bytes=0)
    rows = {}
    for s in z["steps"]:
        seq = []
        stage_dir=root/s["id"]
        if stage_dir.exists():
            need(stage_dir.is_dir() and not stage_dir.is_symlink() and
                 all(x.name in {str(n) for n in range(1,s["attempts"]+1)}
                     for x in stage_dir.iterdir()), "unexpected attempt directory")
        for n in range(1,s["attempts"]+1):
            p = root / s["id"] / str(n)
            if not p.exists():
                continue
            need(p.is_dir() and not p.is_symlink() and n==len(seq)+1, "attempt sequence")
            reserve=read(p/"reservation.json")
            expected=dict(plan_sha256=pin,step=s["id"],attempt=n,
                          attempt_id=sha(canonical([pin,s["id"],n])),
                          wall_seconds=s["wall_seconds"],output_bytes=s["output_bytes"])
            need(reserve==expected,"reservation drift")
            for key,val in (("attempts",1),("wall_seconds",s["wall_seconds"]),("output_bytes",s["output_bytes"])):
                used[key]+=val
            q=p/"terminal.json"
            term=read(q) if q.exists() else None
            if term:
                need(term["reservation_sha256"]==sha(canonical(reserve)) and
                     term["state"] in ("DONE","FAILED","INTERRUPTED"),"terminal binding")
                if term["state"]=="DONE":
                    need(term["artifacts"]==artifacts(p/"outputs",s["output_bytes"]),"completed output drift")
            need(not seq or seq[-1][1] is None or seq[-1][1]["state"]=="INTERRUPTED",
                 "terminal stage cannot retry")
            seq.append((p,term))
        rows[s["id"]]=seq
    need(all(used[k]<=z["limits"][k] for k in used),"aggregate budget drift")
    return used,rows

def run(root,pin):
    z=load(root,pin)
    with lease(root) as fd:
        # All stages share the private source-local plan. No source substitution.
        cleanup_unpublished(root)
        used,rows=history(root,pin,z)
        for s in z["steps"]:
            inputs(s)
            seq=rows[s["id"]]
            if seq and seq[-1][1] and seq[-1][1]["state"]=="DONE":
                continue
            if seq and seq[-1][1] and seq[-1][1]["state"]=="FAILED":
                return "FAILED"
            if seq and seq[-1][1] is None:
                p=seq[-1][0]; reserve=read(p/"reservation.json")
                atomic(p/"terminal.json",dict(state="INTERRUPTED",reservation_sha256=sha(canonical(reserve)),
                                              reason="lease released without durable terminal"))
            n=len(seq)+1
            if n>s["attempts"]:
                return "INTERRUPTED"
            resources(root,z["limits"])
            for k,v in (("attempts",1),("wall_seconds",s["wall_seconds"]),("output_bytes",s["output_bytes"])):
                need(used[k]+v<=z["limits"][k],"aggregate reservation exhausted")
                used[k]+=v
            reserve=dict(plan_sha256=pin,step=s["id"],attempt=n,attempt_id=sha(canonical([pin,s["id"],n])),
                         wall_seconds=s["wall_seconds"],output_bytes=s["output_bytes"])
            p=reserve_attempt(root,s,n,reserve)
            folder=p/"outputs"
            # Worker and verifier share the reserved time, not two full budgets.
            rc,elapsed=invoke(s["argv"],folder,fd,s["wall_seconds"],z["limits"]["file_bytes"],"worker")
            vr=None
            remaining=s["wall_seconds"]-elapsed
            reason=None
            after={}
            if rc==0 and remaining>0:
                try:
                    before=artifacts(folder,s["output_bytes"])
                    need(bool(before),"missing worker output")
                    vr,vtime=invoke(s["verify_argv"],folder,fd,remaining,z["limits"]["file_bytes"],"verify")
                    elapsed+=vtime
                    after=artifacts(folder,s["output_bytes"])
                    need(before==after,"validator mutated output")
                    inputs(s)
                except (ValueError,OSError) as ex:
                    reason=str(ex)
            done=rc==0 and vr==0 and reason is None
            atomic(p/"terminal.json",dict(state="DONE" if done else "FAILED",
                   reservation_sha256=sha(canonical(reserve)),worker_exit=rc,validator_exit=vr,
                   wall_seconds=elapsed,reason=reason,artifacts=after if done else {}))
            if not done:
                return "FAILED"
        return "DONE"

def status(root,pin):
    z=load(root,pin)
    def snapshot(leased):
        used,rows=history(root,pin,z)
        states={}
        for k,v in rows.items():
            states[k]="PENDING" if not v else (v[-1][1]["state"] if v[-1][1] else
                     ("RUNNING_OR_FINALIZING" if leased else "INTERRUPTED"))
        return dict(job_id=pin,states=states,reserved=used,
                    lease="BUSY" if leased else "FREE",
                    consistency="LIVE_SNAPSHOT_NOT_EXECUTION_AUTHORITY" if leased else "EXCLUSIVE")
    # While running, read immutable reservation directories and atomic
    # terminal files only. The snapshot is observational, never permission
    # to start work; a concurrent transition may make it immediately stale.
    fd=os.open(root/"lease",os.O_WRONLY|os.O_CREAT|os.O_NOFOLLOW,0o600)
    try:
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            return snapshot(True)
        return snapshot(False)
    finally:
        os.close(fd)

def launch(root,pin):
    load(root,pin)
    # Child itself acquires exclusive lease. Multiple launch requests cannot
    # duplicate execution; callers query durable status, not PID alone.
    with (root/"supervisor.log").open("ab",buffering=0) as log:
        p=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),"run",str(root),pin],
                           stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True,
                           close_fds=True)
    return p.pid

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=("run","status","launch"))
    parser.add_argument("root",type=Path)
    parser.add_argument("pin")
    a=parser.parse_args()
    os.umask(0o077)
    try:
        result={"run":run,"status":status,"launch":launch}[a.action](a.root.absolute(),a.pin)
        print(json.dumps(result),flush=True)
        return 0 if a.action!="run" or result=="DONE" else 2
    except (ValueError,OSError) as ex:
        print(str(ex),file=sys.stderr,flush=True)
        return 3

if __name__=="__main__":
    sys.exit(main())

