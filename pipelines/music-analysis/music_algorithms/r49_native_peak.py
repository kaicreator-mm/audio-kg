"""Isolated native-rate linked peak candidate; synthetic renderer only."""
import hashlib
import json
import numpy as np
from .r44_candidates.p04_block_truepeak.block_truepeak import _chunks, _meter, HALO


def pcm_pin(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def map_pin(rate, frames, source_pin, editable):
    body=dict(rate=rate,frames=frames,channels=2,pcm_sha256=source_pin,editable=editable)
    return hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',', ':')).encode()).hexdigest()


def _regions(mask):
    return [[int(a),int(b)] for a,b in np.flatnonzero(np.diff(np.r_[False,mask,False])).reshape(-1,2)]


def _merge(spans):
    out=[]
    for a,b in spans:
        if out and a<=out[-1][1]:out[-1][1]=max(b,out[-1][1])
        else:out.append([a,b])
    return out


def _covered(spans,allowed):
    i=0
    for a,b in spans:
        while i<len(allowed) and allowed[i][1]<=a:i+=1
        if i==len(allowed) or not allowed[i][0]<=a<b<=allowed[i][1]:return False
    return True


def _envelope(x,rate,cap):
    hop=round(.005*rate);peaks=[]
    for z in _chunks(x,8,hop*128):
        p=np.abs(z).max(axis=1);k=hop*8;full=len(p)//k*k
        peaks.extend(p[:full].reshape(-1,k).max(axis=1))
        if full<len(p):peaks.append(float(p[full:].max()))
    target=np.minimum(1.,cap*10**(-.25/20)/np.maximum(peaks,1e-30))
    left=np.minimum(target,np.r_[target[0],target[:-1]])
    right=np.minimum(target,np.r_[target[1:],target[-1]])
    gain=np.ones(len(x),dtype=np.float64)
    for j,t in enumerate(target):
        a=j*hop;b=min(a+hop,len(x));k=min(hop//2,(b-a)//2)
        gain[a:b]=t
        if k:
            gain[a:a+k]=np.linspace(left[j],t,k,endpoint=False)
            gain[b-k:b]=np.linspace(t,right[j],k+1)[1:]
        elif b>a:gain[a:b]=min(left[j],t,right[j])
    return gain


def render_fixture(x,rate,expected_pcm,editable,expected_map,*,synthetic_fixture=False,ceiling_db=-1.,max_cut_db=3.):
    """No real caller/grant issuer. Unknown ranges must be absent from editable.
    Planned gain support plus interpolation halo is the conservative footprint.
    """
    def hold(reason,**kw):return x.copy(),dict(state='HOLD',reason=reason,execution_authority=False,**kw)
    if synthetic_fixture is not True:return hold('FIXTURE_SCOPE')
    if (type(rate) is not int or rate not in (44100,48000) or not isinstance(x,np.ndarray)
            or x.dtype!=np.dtype('<f4') or x.ndim!=2 or x.shape[1]!=2
            or not rate<=len(x)<=300*rate or not np.isfinite(x).all() or np.max(np.abs(x))>2):
        return hold('GEOMETRY')
    if pcm_pin(x)!=expected_pcm:return hold('SOURCE_PIN')
    if (type(editable) is not list or len(editable)>4096 or not all(
            type(v) is list and len(v)==2 and all(type(k) is int for k in v)
            and 0<=v[0]<v[1]<=len(x) and (i==0 or editable[i-1][1]<=v[0])
            for i,v in enumerate(editable)) or map_pin(rate,len(x),expected_pcm,editable)!=expected_map):
        return hold('MAP_PIN')
    if (type(ceiling_db) not in (float,int) or not -6<=ceiling_db<=-1 or
            type(max_cut_db) not in (float,int) or not 0<=max_cut_db<=3):return hold('BUDGET')
    cap=10**(ceiling_db/20);before=max(_meter(x),float(np.max(np.abs(x))))
    if before<=cap:return x.copy(),dict(state='NO_CHANGE',input_peak=before,execution_authority=False)
    gain=_envelope(x,rate,cap);support=_regions(gain<1.)
    footprint=_merge([[max(0,a-HALO),min(len(x),b+HALO)] for a,b in support])
    cut=float(-20*np.log10(gain.min()))
    if not support or cut>max_cut_db:return hold('GAIN_BUDGET_OR_EMPTY',required_cut_db=cut)
    if not _covered(footprint,_merge(editable)):return hold('PROTECTED_OR_UNKNOWN',footprint=footprint)
    y=(x*gain[:,None]).astype('<f4');after=max(_meter(y),float(np.max(np.abs(y))))
    if (not np.isfinite(y).all() or after>cap or np.any(np.abs(y)>np.abs(x))
            or not np.array_equal(np.signbit(x),np.signbit(y)) or pcm_pin(x)!=expected_pcm):
        return hold('OUTPUT_GUARD',input_peak=before,candidate_peak=after)
    if any(y[a:b].tobytes()!=x[a:b].tobytes() for a,b in _regions(gain==1.)):
        return hold('OUTSIDE_SUPPORT_CHANGED')
    return y,dict(state='RENDERED_FIXTURE',input_peak=before,output_peak=after,max_cut_db=cut,
                  changed_frames=int(np.count_nonzero(np.any(y!=x,axis=1))),support=support,
                  footprint=footprint,execution_authority=False,certified_true_peak=False,quality='NOT_ASSESSED')
