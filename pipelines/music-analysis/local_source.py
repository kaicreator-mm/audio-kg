"""Read-only Linux local disk source adapter; never mutates original files."""
import contextlib,hashlib,os,pathlib,stat
import acoustic
P=pathlib.Path
MAX_ENTRIES=100000
MAX_DEPTH=32
D_FLAGS=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC

def root_path(profile):
    if profile.get('source_kind')!='local' or not profile['remote'].startswith('localdisk:'):
        raise ValueError('local source profile required')
    raw=profile['remote'][len('localdisk:'):];p=P(raw)
    if not p.is_absolute() or p==P('/') or raw.startswith('//') or str(p)!=raw or '..' in p.parts:raise ValueError('explicit canonical local directory required')
    return p

@contextlib.contextmanager
def root_fd(profile):
    p=root_path(profile)
    fd=os.open('/',D_FLAGS)
    try:
        for part in p.parts[1:]:
            nxt=os.open(part,D_FLAGS,dir_fd=fd);os.close(fd);fd=nxt
        yield fd
    finally:os.close(fd)

def path_parts(path):
    if not isinstance(path,str):raise ValueError('relative file path required')
    p=pathlib.PurePosixPath(path)
    if p.is_absolute() or not p.parts or str(p)!=path or '..' in p.parts or any(ord(c)<32 for c in path) or p.suffix.lower() not in acoustic.AUDIO_EXT:
        raise ValueError('invalid local audio path')
    return p.parts

def record(profile,path,st):
    return {'path':path,'size':st.st_size,'mtime':str(st.st_mtime_ns),'id':acoustic.stable_hash(profile['remote']+'\0'+path+'\0'+str(st.st_size)+'\0'+str(st.st_mtime_ns))}

def inventory(profile,max_entries=MAX_ENTRIES):
    if type(max_entries)!=int or not 1<=max_entries<=MAX_ENTRIES:raise ValueError('inventory budget')
    rows=[];visited=0;excluded=0
    with root_fd(profile) as fd:
        dev=os.fstat(fd).st_dev
        def walk(d,prefix,depth):
            nonlocal visited,excluded
            if depth>MAX_DEPTH:raise ValueError('inventory depth budget')
            # Cap enumeration before sorting, even for very large directories.
            with os.scandir(d) as entries:
                names=[]
                for e in entries:
                    visited+=1
                    if visited>max_entries:raise ValueError('inventory entry budget')
                    names.append(e.name)
            for name in sorted(names):
                path=prefix+name
                st=os.stat(name,dir_fd=d,follow_symlinks=False)
                if st.st_dev!=dev or stat.S_ISLNK(st.st_mode):excluded+=1;continue
                if stat.S_ISDIR(st.st_mode):
                    if any(ord(c)<32 for c in name):excluded+=1;continue
                    child=os.open(name,D_FLAGS,dir_fd=d)
                    try:
                        actual=os.fstat(child)
                        if (actual.st_dev,actual.st_ino)!=(st.st_dev,st.st_ino):raise ValueError('directory changed during inventory')
                        walk(child,path+'/',depth+1)
                    finally:os.close(child)
                elif stat.S_ISREG(st.st_mode) and P(name).suffix.lower() in acoustic.AUDIO_EXT:
                    path_parts(path)
                    if 0<st.st_size<=acoustic.MAX_BYTES:rows.append(record(profile,path,st))
                    else:excluded+=1
        walk(fd,'',0)
    return {'profile':'music-acoustic-v2','remote':profile['remote'],'audio':rows}, {'visited_entries':visited,'eligible_files':len(rows),'excluded_entries':excluded}

def read_record(profile,r,destination=None):
    """Read at most MAX_BYTES, validate metadata and stable inode before/after.
    destination, if present, is a fresh private temporary file, not source tree."""
    parts=path_parts(r['path'])
    if type(r['size'])!=int or not 0<r['size']<=acoustic.MAX_BYTES:raise ValueError('local size outside profile')
    with root_fd(profile) as root:
        rootdev=os.fstat(root).st_dev;fd=os.dup(root)
        try:
            for part in parts[:-1]:
                child=os.open(part,D_FLAGS,dir_fd=fd);os.close(fd);fd=child
                if os.fstat(fd).st_dev!=rootdev:raise ValueError('nested mount not authorized')
            f=os.open(parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=fd)
            with os.fdopen(f,'rb') as src:
                before=os.fstat(src.fileno())
                if not stat.S_ISREG(before.st_mode) or before.st_dev!=rootdev or record(profile,r['path'],before)!=r:raise ValueError('local source metadata drift')
                h=hashlib.sha256();total=0
                with contextlib.ExitStack() as stack:
                    out=stack.enter_context(P(destination).open('xb')) if destination is not None else None
                    while True:
                        b=src.read(1024*1024)
                        if not b:break
                        total+=len(b)
                        if total>r['size']:raise ValueError('local source grew')
                        h.update(b)
                        if out:out.write(b)
                    after=os.fstat(src.fileno())
                    current=os.stat(parts[-1],dir_fd=fd,follow_symlinks=False)
                    def binding(st):return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns
                    if total!=r['size'] or binding(before)!=binding(after) or binding(before)!=binding(current):raise ValueError('local source changed during read')
                return h.hexdigest()
        finally:os.close(fd)
