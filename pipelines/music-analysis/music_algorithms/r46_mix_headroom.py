"""Native-rate linked headroom proposal; real-song use is read-only.
Generated engineering renderer only. No clipping repair or perceptual claim.
"""
import hashlib, re, shutil, subprocess
import numpy as np
from .r44_candidates.p04_block_truepeak.block_truepeak import _meter


def digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def _valid(x,rate):
    return (type(rate) is int and rate in (44100,48000) and isinstance(x,np.ndarray)
            and x.dtype==np.dtype('<f4') and x.ndim==2 and x.shape[1]==2
            and rate<=len(x)<=300*rate and np.isfinite(x).all() and np.max(np.abs(x))<=2)


def _db(v):
    return float(20*np.log10(v)) if v>0 else None


def measure(x,rate):
    """Reuse finite-grid P04 interpolation, compare independent FFmpeg EBU estimate."""
    if not _valid(x,rate):raise ValueError('native stereo float32 geometry')
    ff=shutil.which('ffmpeg')
    if not ff:raise ValueError('FFmpeg unavailable')
    p=subprocess.run([ff,'-hide_banner','-nostdin','-nostats','-threads','1','-f','f32le',
                      '-ar',str(rate),'-ac','2','-i','pipe:0','-af','ebur128=peak=true:framelog=verbose',
                      '-f','null','-'],input=x.tobytes(),capture_output=True,timeout=90,check=True)
    report=p.stderr.decode('utf-8','replace').rsplit('Summary:',1)[-1]
    m=re.findall(r'True peak:\s*\n\s*Peak:\s*(-?\d+(?:\.\d+)?|-inf)\s*dBFS',report)
    if len(m)!=1:raise ValueError('EBU report unavailable')
    e=float(m[0]); e=e if np.isfinite(e) else None
    sample=_db(float(np.max(np.abs(x)))); grid=_db(_meter(x))
    if e is None and grid is not None:raise ValueError('EBU peak unavailable for nonzero PCM')
    values=[v for v in (sample,grid,e) if v is not None]
    return dict(sample_peak_dbfs=sample,grid16_peak_db=grid,ebu_peak_dbtp=e,
                conservative_peak_db=max(values) if values else None,
                rate=rate,frames=len(x),channels=2,pcm_sha256=digest(x),
                ebu_rounding_db=.1,certified_true_peak=False)


def propose(x,*,rate,clock_id,expected_pcm_sha256,ceiling_db=-1.,max_cut_db=3.,protected=(),read_only=False):
    def no(reason,**kw):return dict(state='ABSTAIN',reason=reason,execution_authority=False,**kw)
    if read_only is not True:return no('READ_ONLY_REQUIRED')
    if not _valid(x,rate):return no('GEOMETRY')
    if not isinstance(clock_id,str) or not 0<len(clock_id)<=256 or digest(x)!=expected_pcm_sha256:return no('SOURCE_OR_CLOCK')
    if type(ceiling_db) not in (float,int) or not np.isfinite(ceiling_db) or not -6<=ceiling_db<=-1:return no('CEILING')
    if type(max_cut_db) not in (float,int) or not np.isfinite(max_cut_db) or not 0<=max_cut_db<=3:return no('BUDGET')
    if not isinstance(protected,(list,tuple)) or not all(isinstance(s,(list,tuple)) and len(s)==2 and all(type(i) is int for i in s) and 0<=s[0]<s[1]<=len(x) for s in protected):return no('PROTECTION')
    try:m=measure(x,rate)
    except (ValueError,OSError,subprocess.SubprocessError):return no('MEASUREMENT')
    peak=m['conservative_peak_db']; common=dict(clock_id=clock_id,measurement=m,ceiling_db=ceiling_db,execution_authority=False)
    if peak is None or peak<=ceiling_db-.1:return dict(state='NO_CHANGE',gain_db=0.,**common)
    cut=max(0.,peak-ceiling_db+.2)
    if cut>max_cut_db:return dict(state='ABSTAIN',reason='GAIN_BUDGET',required_cut_db=cut,**common)
    if protected:return dict(state='ABSTAIN',reason='PROTECTED_GLOBAL_GAIN',required_cut_db=cut,**common)
    return dict(state='PROPOSAL',gain_db=-cut,route='LINKED_UNIFORM_GAIN',**common)


def render_generated(x,*,rate,clock_id,expected_pcm_sha256,authorize,protected=(),generated_dev=False,ceiling_db=-1.,max_cut_db=3.):
    if generated_dev is not True:return x.copy(),dict(state='ABSTAIN',reason='GENERATED_SCOPE_REQUIRED',execution_authority=False)
    p=propose(x,rate=rate,clock_id=clock_id,expected_pcm_sha256=expected_pcm_sha256,ceiling_db=ceiling_db,max_cut_db=max_cut_db,protected=protected,read_only=True)
    if p['state']!='PROPOSAL':return x.copy(),p
    try:ok=callable(authorize) and authorize(p.copy()) is True
    except Exception:ok=False
    if not ok:return x.copy(),dict(state='ABSTAIN',reason='AUTHORITY',execution_authority=False)
    y=(x.astype(float)*10**(p['gain_db']/20)).astype('<f4')
    try:m=measure(y,rate)
    except (ValueError,OSError,subprocess.SubprocessError):return x.copy(),dict(state='ABSTAIN',reason='FINAL_MEASUREMENT',execution_authority=False)
    if (m['conservative_peak_db'] is None or m['conservative_peak_db']>ceiling_db
            or y.shape!=x.shape or not np.array_equal(np.signbit(x),np.signbit(y))):
        return x.copy(),dict(state='ABSTAIN',reason='FINAL_GUARD',execution_authority=False)
    return y,dict(state='RENDERED_GENERATED',proposal=p,output_measurement=m,execution_authority=False,quality='NOT_ASSESSED')
