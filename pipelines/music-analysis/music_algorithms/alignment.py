"""Independent stereo reconstruction lag diagnostics.
Positive lag means reconstruction is delayed. No individual stem truth.
The correlation recipe is unchanged from the existing SAP alignment diagnostic.
"""
import numpy as np
from scipy.signal import correlate,correlation_lags

def correlate_channels(original,reconstruction,lag_bound,start=0):
    original=np.asarray(original);reconstruction=np.asarray(reconstruction)
    if original.ndim!=2 or original.shape!=reconstruction.shape or original.shape[1] not in (1,2) or not 1<=len(original)<=192000 or not np.isfinite(original).all() or not np.isfinite(reconstruction).all():
        raise ValueError("alignment window geometry")
    if type(lag_bound) is not int or not 0<=lag_bound<len(original) or type(start) is not int or start<0:
        raise ValueError("alignment lag bounds")
    W,C=original.shape;result=[]
        for channel in range(C):
            a=original[:,channel];b=reconstruction[:,channel]
            a=a-a.mean();b=b-b.mean()
            norm=float(np.linalg.norm(a)*np.linalg.norm(b))
            if norm<=1e-8:continue
            scores=correlate(b,a,mode="full",method="fft")
            lags=correlation_lags(len(b),len(a),mode="full")
            mask=np.abs(lags)<=lag_bound;v=scores[mask]/norm;ls=lags[mask]
            i=int(np.argmax(v))
            result.append({"start_frame":start,"end_frame":start+W,"channel":channel,
               "peak_lag_frames":int(ls[i]),"peak_correlation":float(v[i]),"zero_lag_correlation":float(v[ls==0][0])})

    return result
