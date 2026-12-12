"""Original scalar block-gain kernel, same-law comparator."""
import numpy as np

def ms_block_gain_scalar(ms,threshold,ratio,block=480):
    out=ms.copy();gains=[]
    for i in range(0,len(ms),block):
        s=ms[i:i+block];db=20*np.log10(np.maximum(np.sqrt(np.mean(s*s,axis=0)),1e-12));g=10**(-np.maximum(db-threshold,0)*(1-1/ratio)/20);out[i:i+block]*=g;gains.append(g.tolist())
    return out,np.array(gains)
