"""Simple host coordination for one bounded foreground batch (#218 decision C).
A public flock set is held through the batch; actual resources are observed
before, between and after phases. No lease state, queue or retry, and no action
on another project's locks, units or processes: busy or unknown means stop.
"""
import os,pathlib,re,shutil,subprocess,time
P=pathlib.Path
try:import fcntl
except ImportError:fcntl=None   # non-POSIX hosts: logic tests only, never a batch
LOCK_ROLES=('shared','mt_pipeline','mt_batch','akg_manual')
FOREIGN_MARKERS=('/.cache/mt-pruning/','/envs/mt-pruning/','/mt-pruning-platform/')
PIPELINE_MARKERS=('stage_major_child.py','/workers.py')
FOREIGN_UNIT=re.compile(r'^(akg-integrated-|mt-|mt_|r\d+[-_])')
MIN_MEM=14*1024**3;MIN_DISK=12*1024**3
def require(ok,msg):
    if not ok:raise ValueError(msg)
class Busy(ValueError):pass
def run(args,timeout=20):
    return subprocess.run(args,check=True,capture_output=True,text=True,timeout=timeout).stdout
class Locks:
    """All locks or none, non-blocking. Lock files are never created or removed."""
    def __init__(self,paths):self.paths={k:P(v) for k,v in paths.items()};self.fds={}
    def acquire(self):
        require(fcntl is not None,'flock host required')
        require(set(self.paths)==set(LOCK_ROLES),'lock roles')
        try:
            for k,p in self.paths.items():
                require(p.is_absolute() and p.is_file(),'lock file missing: '+k)
                fd=os.open(p,os.O_RDONLY|os.O_CLOEXEC)
                try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except OSError:os.close(fd);raise Busy('LEASE_BUSY '+k)
                self.fds[k]=fd
        except BaseException:self.release();raise
    def release(self):
        for fd in self.fds.values():
            try:fcntl.flock(fd,fcntl.LOCK_UN)
            finally:os.close(fd)
        self.fds={}
    def __enter__(self):self.acquire();return self
    def __exit__(self,*a):self.release()
def processes():
    out=[]
    for d in P('/proc').iterdir():
        if not d.name.isdigit():continue
        try:cmd=(d/'cmdline').read_bytes().split(b'\0')
        except OSError:continue
        cmd=b' '.join(cmd).decode('utf-8','replace').strip()
        if cmd:out.append([int(d.name),cmd])
    return out
def snapshot(roots,runner=run,procs=None):
    """Actual host facts at one instant; no judgement is made here."""
    gpu=[r.split(',') for r in runner(['nvidia-smi','--query-gpu=name,memory.used,memory.total,utilization.gpu','--format=csv,noheader,nounits']).strip().splitlines()]
    apps=[r.strip() for r in runner(['nvidia-smi','--query-compute-apps=pid,process_name,used_memory','--format=csv,noheader,nounits']).splitlines() if r.strip()]
    units=[r.split()[0] for r in runner(['systemctl','--user','list-units','--type=service','--type=scope','--state=running','--no-legend','--plain','--no-pager']).splitlines() if r.strip()]
    mem={l.split(':')[0]:int(l.split()[1]) for l in P('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable')}
    procs=processes() if procs is None else procs;me=os.getpid()
    return {'utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
            'gpu':[{'name':n.strip(),'memory_used_mib':int(m),'memory_total_mib':int(t),'utilization_pct':int(u)} for n,m,t,u in gpu],'compute_apps':apps,'running_units':units,
            'mem_available_bytes':mem['MemAvailable']*1024,'disk_free_bytes':{str(r):shutil.disk_usage(r).free for r in roots},'load1':os.getloadavg()[0],
            'foreign_processes':[[p,c[:240]] for p,c in procs if any(m in c for m in FOREIGN_MARKERS)],
            'pipeline_processes':[[p,c[:240]] for p,c in procs if p!=me and any(m in c for m in PIPELINE_MARKERS)]}
def conflicts(s):
    """Reasons the bounded batch must not start or continue; empty when idle."""
    f=[]
    if len(s['gpu'])!=1 or 'V100' not in s['gpu'][0]['name']:f.append('UNEXPECTED_GPU')
    elif s['gpu'][0]['memory_used_mib'] or s['gpu'][0]['utilization_pct'] or s['compute_apps']:f.append('GPU_NOT_IDLE')
    if any(FOREIGN_UNIT.match(u) for u in s['running_units']):f.append('CONFLICTING_UNIT')
    if s['foreign_processes']:f.append('FOREIGN_PROJECT_PROCESS')
    if s['pipeline_processes']:f.append('OTHER_PIPELINE_PROCESS')
    if s['mem_available_bytes']<MIN_MEM:f.append('RAM_LOW')
    if any(v<MIN_DISK for v in s['disk_free_bytes'].values()):f.append('DISK_LOW')
    return f
SETTLE_SAMPLES=40;SETTLE_GAP=.25;IDLE_NEEDED=3
def settled(roots,runner=run,procs=None,samples=SETTLE_SAMPLES,gap=SETTLE_GAP,need=1):
    """Observe the host until the GPU has read idle `need` times in a row, or
    the bound is hit. Memory in use or a compute process is a hard fact: busy
    at once, never waited for. Utilization alone is re-sampled a bounded
    number of times, because NVML reports a time average that can still read
    above zero just after our own phase ended while memory is already zero and
    no process remains (seen once: 0 MiB, 16 %, no apps right after the first
    Demucs phase, which stopped that batch); such a reading restarts the
    count. The producer waits for three idle readings before it loads a model
    (unified.gpu_stage_guard); the guard before a model phase asks for the
    same count, every other guard for one. Observation only: no work is
    retried. Returns the last snapshot and every GPU reading for the
    evidence."""
    seen=[];s=None;streak=0
    for i in range(samples):
        s=snapshot(roots,runner,procs);g=s['gpu']
        seen.append({'utc':s['utc'],'memory_used_mib':[x['memory_used_mib'] for x in g],'utilization_pct':[x['utilization_pct'] for x in g],'compute_apps':len(s['compute_apps'])})
        idle=len(g)==1 and g[0]['memory_used_mib']==0 and g[0]['utilization_pct']==0 and not s['compute_apps']
        hard=bool(s['compute_apps']) or (len(g)==1 and g[0]['memory_used_mib']>0)
        if hard:break
        streak=streak+1 if idle else 0
        if streak>=need:break
        time.sleep(gap)
    return s,seen
def tree_bytes(path):
    total=0
    for d,_,fs in os.walk(path):
        for f in fs:
            try:total+=os.lstat(os.path.join(d,f)).st_size
            except OSError:pass
    return total
