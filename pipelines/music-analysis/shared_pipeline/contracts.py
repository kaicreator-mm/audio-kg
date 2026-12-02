"""Bounds, canonical identity and explicit rejection codes for the candidate."""
import hashlib,json
SR=22050;HOP=512;N_FFT=2048            # identical to the pinned producer constants
MIN_SECONDS=.5
MAX_SECONDS=120                        # candidate decode bound (producer: 600)
MAX_BYTES=64*1024**2
RETAINED_BUDGET=96*1024**2             # retained immutable arrays, not process RSS
STAGES=('acoustic','harmony_structure','production')
# Complete decode to EOF with strict errors and bounded PCM output.
# Part of the plan and every stage identity.
RECIPE={'format':'shared-decode-recipe/3','stream':'0:a:0',
        'ffmpeg_options':['-v','error','-nostdin','-xerror'],
        'input_options':['-map','0:a:0'],
        'mono':['-ac',1,'-ar',SR,'-f','f32le'],'stereo':['-ac',2,'-ar',SR,'-f','f32le'],'output':'-'}
# Enforced outside the process by limits.sh / v100_lease.sh (transient unit),
# never by the Python process itself. Bound into the plan identity.
LIMITS={'memory_max_bytes':2*1024**3,'memory_swap_max_bytes':0,'tasks_max':64,'runtime_max_seconds':600,'threads':1}

# Explicit duration profiles (whole-song support). Every feature is computed
# over the whole decoded track at any duration; a profile only sets the input
# caps, the retained-array budget and the external limits, and its name is part
# of the plan identity. The default profile keeps the accepted <=120s numbers.
# A longer profile is an explicit opt-in that must be qualified by measurement
# and complete-output equality before any use; nothing is chunked or truncated.
DURATION_PROFILES={'standard-120':{'max_seconds':MAX_SECONDS,'max_bytes':MAX_BYTES,'retained_budget_bytes':RETAINED_BUDGET,'limits':LIMITS},
                   'long-360':{'max_seconds':360,'max_bytes':192*1024**2,'retained_budget_bytes':320*1024**2,
                               'limits':{'memory_max_bytes':6*1024**3,'memory_swap_max_bytes':0,'tasks_max':64,'runtime_max_seconds':1800,'threads':1}}}
STANDARD_DURATION='standard-120'
def duration_profile(name):
    if name not in DURATION_PROFILES:raise Reject('DURATION_PROFILE_UNKNOWN',name)
    return {'name':name}|DURATION_PROFILES[name]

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
