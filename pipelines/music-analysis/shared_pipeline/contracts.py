"""Bounds, canonical identity and explicit rejection codes for the candidate."""
import hashlib,json
SR=22050;HOP=512;N_FFT=2048            # identical to the pinned producer constants
MIN_SECONDS=.5
MAX_SECONDS=120                        # candidate decode bound (producer: 600)
MAX_BYTES=64*1024**2
RETAINED_BUDGET=96*1024**2             # retained immutable arrays, not process RSS
STAGES=('acoustic','harmony_structure','production')
# Exact decode recipe: the producer's FFmpeg argument order with -t carrying the
# candidate bound instead of 600. Part of the plan and every stage identity.
RECIPE={'format':'shared-decode-recipe/2','stream':'0:a:0',
        'ffmpeg_options':['-v','error','-nostdin','-xerror'],
        'input_options':['-map','0:a:0','-t',MAX_SECONDS],
        'mono':['-ac',1,'-ar',SR,'-f','f32le'],'stereo':['-ac',2,'-ar',SR,'-f','f32le'],'output':'-'}
# Enforced outside the process by limits.sh / v100_lease.sh (transient unit),
# never by the Python process itself. Bound into the plan identity.
LIMITS={'memory_max_bytes':2*1024**3,'memory_swap_max_bytes':0,'tasks_max':64,'runtime_max_seconds':600,'threads':1}

class Reject(ValueError):
    """Explicit fail-closed rejection. The candidate has no legacy fallback path."""
    def __init__(self,code,detail=None):
        self.code=code;self.detail=detail
        super().__init__(code+(': '+str(detail) if detail is not None else ''))
def check(ok,code,detail=None):
    if not ok:raise Reject(code,detail)
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def sha_file(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def valid_hash(s):return isinstance(s,str) and len(s)==64 and all(c in '0123456789abcdef' for c in s)
def finite(x):return type(x) in (int,float) and x==x and abs(x)!=float('inf')
