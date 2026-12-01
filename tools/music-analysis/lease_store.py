"""Cross-project lease journal candidate. No host dispatch or process control.

Caller must use the SAME neutral lock for both controllers and supply verified
post-lock resource/terminal observations. Do not deploy until bilateral
adoption, adapter and historical reconciliation have been independently
accepted. This module never clears ambiguous reservations.
"""
import contextlib,fcntl,hashlib,json,os,pathlib,re,uuid
P=pathlib.Path
PROJECTS=('audio-kg','mt-pruning-platform')
ID=re.compile(r'[A-Za-z0-9_.:-]{1,192}\Z')
HASH=re.compile(r'[0-9a-f]{64}\Z')
def require(ok,msg):
    if not ok:raise ValueError(msg)
def encode(x):return (json.dumps(x,sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(',',':'))+'\n').encode()
def digest(x):return hashlib.sha256(encode(x)).hexdigest()
def parse(raw):
    def pairs(items):
        x={}
        for k,v in items:
            require(k not in x,'duplicate JSON key');x[k]=v
        return x
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('invalid constant')))
def name(x):return isinstance(x,str) and ID.fullmatch(x) is not None
def hash_id(x):return isinstance(x,str) and HASH.fullmatch(x) is not None
def sync_dir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def atomic(p,x):
    tmp=p.with_name(p.name+'.'+uuid.uuid4().hex+'.part')
    try:
        with tmp.open('xb') as f:f.write(encode(x));f.flush();os.fsync(f.fileno())
        os.replace(tmp,p);sync_dir(p.parent)
    finally:
        if tmp.exists():tmp.unlink()
def quiescent(s):
    return isinstance(s,dict) and set(s)=={'gpu_used_mib','gpu_apps','foreign_units','foreign_processes','disk_free_bytes','cpu_ready'} and all(type(s[k]) is int and s[k]==0 for k in ('gpu_used_mib','gpu_apps','foreign_units','foreign_processes')) and type(s['disk_free_bytes']) is int and s['disk_free_bytes']>=12*1024**3 and s['cpu_ready'] is True
def terminal(plan,observations,slice_empty,resources):
    # Adapter must bind exact invocation IDs and complete owned slice inventory;
    # caller-supplied data alone is not proof of real termination.
    if slice_empty is not True or not quiescent(resources) or not isinstance(observations,list):return False
    expected={u['unit']:u['invocation'] for u in plan}
    seen=set()
    for o in observations:
        if not isinstance(o,dict) or set(o)!={'unit','invocation','state','main_pid','control_pid','populated'}:return False
        u=o['unit']
        if u not in expected or u in seen or o['invocation']!=expected[u] or o['state'] not in ('exited','failed','dead'):return False
        if any(type(o[k]) is not int or o[k]!=0 for k in ('main_pid','control_pid','populated')):return False
        seen.add(u)
    return seen==set(expected)
class Store:
    def __init__(self,root):
        self.root=P(root)
        require(self.root.is_dir() and not self.root.is_symlink() and self.root.stat().st_mode&0o077==0,'private existing directory')
        self.lock=self.root/'lease.lock';self.state=self.root/'state-v2.json';self.log=self.root/'history-v2.ndjson'
    @contextlib.contextmanager
    def locked(self):
        # Lock is never deleted. No recursive legacy lock acquisition.
        with self.lock.open('a') as f:
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            yield
    def read(self):
        if not self.state.exists():
            require(not self.log.exists(),'missing state with existing journal')
            return {'format':'v100-lease-state/2','holder':None,'waiters':[],'last_project':None}
        if self.log.exists():
            with self.log.open('rb') as f:
                for line in f:
                    require(line.endswith(b'\n'),'incomplete journal line')
                    event=parse(line)
                    require(isinstance(event,dict) and set(event)=={'format','event','body'} and event['format']=='v100-lease-event/2' and event['event'] in ('queued','reserved','terminal') and isinstance(event['body'],dict),'journal schema')
        x=parse(self.state.read_bytes())
        require(isinstance(x,dict) and set(x)=={'format','holder','waiters','last_project'} and x['format']=='v100-lease-state/2','state schema')
        require(isinstance(x['waiters'],list) and len(x['waiters'])<=2 and x['last_project'] in (None,*PROJECTS),'state queue')
        projects=[]
        for w in x['waiters']:
            require(isinstance(w,dict) and set(w)=={'project','batch'} and w['project'] in PROJECTS and name(w['batch']),'waiter schema')
            projects.append(w['project'])
        require(len(set(projects))==len(projects),'duplicate waiter')
        h=x['holder']
        if h is not None:
            require(isinstance(h,dict) and set(h)=={'project','batch','lease_id','protocol','plan','state'} and h['project'] in PROJECTS and name(h['batch']) and hash_id(h['lease_id']) and hash_id(h['protocol']) and h['state']=='RESERVED_OR_HOLD','holder schema')
            self.plan(h['plan'])
        return x
    def append(self,event,x):
        row={'format':'v100-lease-event/2','event':event,'body':x}
        b=encode(row);require(parse(b)==row,'serialization')
        with self.log.open('ab') as f:f.write(b);f.flush();os.fsync(f.fileno())
        sync_dir(self.root)
    def enqueue(self,project,batch):
        require(project in PROJECTS and name(batch),'waiter')
        with self.locked():
            s=self.read();require(not any(w['project']==project for w in s['waiters']),'one waiter per project')
            w={'project':project,'batch':batch};s['waiters'].append(w)
            atomic(self.state,s);self.append('queued',w)
    @staticmethod
    def plan(units):
        require(isinstance(units,list) and 1<=len(units)<=64,'unit plan')
        require(all(isinstance(u,dict) and set(u)=={'unit','invocation'} and name(u['unit']) and hash_id(u['invocation']) for u in units),'unit identity')
        require(len({u['unit'] for u in units})==len(units),'duplicate unit')
        return units
    def reserve(self,project,batch,protocol,acks,units,postlock_probe):
        # Ack values are expected exact protocol digest from authenticated
        # controller receipts. The adapter must authenticate them externally.
        require(hash_id(protocol) and acks=={p:protocol for p in PROJECTS},'bilateral adoption required')
        units=self.plan(units)
        with self.locked():
            s=self.read();require(s['holder'] is None,'unreconciled reservation')
            require(bool(s['waiters']),'no queued work')
            other=[w for w in s['waiters'] if w['project']!=s['last_project']]
            first=(other or s['waiters'])[0]
            require(first=={'project':project,'batch':batch},'not your turn')
            snap=postlock_probe();require(quiescent(snap),'post-lock resources busy or unknown')
            h={'project':project,'batch':batch,'lease_id':digest({'nonce':uuid.uuid4().hex,'project':project,'batch':batch}),'protocol':protocol,'plan':units,'state':'RESERVED_OR_HOLD'}
            s['holder']=h;s['waiters'].remove(first)
            # Reserve durably before returning; journal failure leaves HOLD.
            atomic(self.state,s);self.append('reserved',{'holder':h,'postlock':snap})
            return h
    def finish(self,lease_id,observations,slice_empty,postlock_probe):
        with self.locked():
            s=self.read();h=s['holder']
            require(h is not None and h['lease_id']==lease_id,'exact reservation')
            snap=postlock_probe()
            require(terminal(h['plan'],observations,slice_empty,snap),'unconfirmed whole-tree terminal; preserve HOLD')
            self.append('terminal',{'holder':h,'observations':observations,'slice_empty':True,'postlock':snap})
            # If this write fails the previous durable reservation stays HOLD.
            s['last_project']=h['project'];s['holder']=None;atomic(self.state,s)
            return True
