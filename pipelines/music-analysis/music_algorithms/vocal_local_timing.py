"""Local explicit time-map WSOLA candidate. Nominal anchors are not event truth."""
import hashlib
import numpy as np

def edit_local_timing(pcm, source_anchor=None, target_anchor=None, start=None, stop=None, *, explicit_dev=False):
    x=np.asarray(pcm)
    if x.dtype!=np.dtype("<f4") or x.ndim!=1 or not 4800<=len(x)<=1440000 or not np.isfinite(x).all() or np.max(np.abs(x))>1:
        raise ValueError("bounded normalized 48k mono PCM")
    if explicit_dev is not True:
        return x.copy(),{"route":"NO_CHANGE"}
    if any(type(k) is not int for k in (start,stop,source_anchor,target_anchor)):
        raise ValueError("integer sample anchors")
    if not 0<=start<source_anchor<stop<=len(x) or not start<target_anchor<stop or not 24000<=stop-start<=144000:
        raise ValueError("bounded local region")
    shift=target_anchor-source_anchor
    if shift==0:return x.copy(),{"route":"NO_CHANGE"}
    if abs(shift)!=1920 or min(source_anchor-start,stop-source_anchor,target_anchor-start,stop-target_anchor)<9600:
        raise ValueError("bounded explicit +/-40ms anchor")
    n=stop-start; src=source_anchor-start; dst=target_anchor-start
    seg=x[start:stop].astype(float)
    half=960; hop=480; search=480
    w=np.hanning(2*half+1); offsets=np.arange(-half,half+1)
    pad=half+search+hop
    padded=np.pad(seg,(pad,pad),mode="reflect")
    acc=np.zeros(n); weight=np.zeros(n); previous=None; max_offset=0
    for t in range(0,n+hop,hop):
        nominal=int(round(np.interp(t,[0,dst,n],[0,src,n])))
        lo=max(-half,-t); hi=min(half+1,n-t)
        if hi<=lo:continue
        idx=np.arange(lo,hi)+half; pos=t+np.arange(lo,hi)
        mask=(weight[pos]>.2)&(w[idx]>.05)
        chosen=nominal
        if np.count_nonzero(mask)>=240:
            rel=offsets[idx[mask]]
            template=acc[pos[mask]]/weight[pos[mask]]
            template-=template.mean(); norm=np.linalg.norm(template)
            def select(candidates):
                f=padded[candidates[:,None]+pad+rel].copy()
                f-=f.mean(axis=1,keepdims=True)
                den=np.linalg.norm(f,axis=1)*norm
                corr=np.divide(f@template,den,out=np.full(len(candidates),-1.),where=den>1e-8)
                score=corr-.015*np.abs(candidates-nominal)/search
                return int(candidates[np.argmax(score)])
            if norm>1e-8:
                c=np.arange(max(0,nominal-search),min(n,nominal+search)+1,8,dtype=int)
                best=select(c)
                chosen=select(np.arange(max(0,nominal-search,best-7),min(n,nominal+search,best+7)+1,dtype=int))
        if previous is not None and chosen<previous:
            chosen=max(previous,nominal)
        previous=chosen
        max_offset=max(max_offset,abs(chosen-nominal))
        acc[pos]+=padded[chosen+pad+offsets[idx]]*w[idx];weight[pos]+=w[idx]
    if np.min(weight)<1e-6:raise ValueError("overlap coverage")
    v=acc/weight
    fade=960;g=np.ones(n);edge=.5-.5*np.cos(np.pi*np.arange(fade)/(fade-1))
    g[:fade]=edge;g[-fade:]=edge[::-1]
    y=x.copy();y[start:stop]=((1-g)*seg+g*v).astype("<f4")
    if not np.isfinite(y).all() or np.max(np.abs(y))>1:raise ValueError("unsafe output")
    return y,{"route":"DEV_LOCAL_WSOLA","start":start,"stop":stop,"source_anchors":[start,source_anchor,stop],"target_anchors":[start,target_anchor,stop],"nominal_map_only":True,"input_frames":len(x),"output_frames":len(y),"fade_frames":fade,"window_frames":1921,"hop_frames":hop,"search_frames":search,"max_actual_search_offset":max_offset,"input_sha256":hashlib.sha256(x.tobytes()).hexdigest(),"output_sha256":hashlib.sha256(y.tobytes()).hexdigest(),"natural_timing":"NOT_ASSESSED"}
