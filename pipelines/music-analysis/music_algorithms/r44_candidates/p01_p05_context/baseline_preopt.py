"""Same-law original recurrence for benchmark only."""
import numpy as np
def dtw_baseline(a,b,band,penalty):
    """Banded squared-distance DTW; fixed tie order diagonal, up, left."""
    n,m=len(a),len(b); costs=np.full((n+1,m+1),np.inf);prev=np.zeros((n+1,m+1),np.uint8);costs[0,0]=0
    for i in range(1,n+1):
        center=1+(i-1)*(m-1)/(n-1); l=max(1,int(np.ceil(center-band)));r=min(m,int(np.floor(center+band)))
        local=np.sum((b[l-1:r]-a[i-1])**2,axis=1)
        for j,d in zip(range(l,r+1),local):
            vals=(costs[i-1,j-1],costs[i-1,j]+penalty,costs[i,j-1]+penalty);k=int(np.argmin(vals));costs[i,j]=d+vals[k];prev[i,j]=k
    if not np.isfinite(costs[n,m]):return None,float('inf')
    i,j=n,m; path=[]
    while i and j:
        path.append((i-1,j-1));k=prev[i,j];i-=k!=2;j-=k!=1
    if i or j:return None,float('inf')
    return path[::-1],float(costs[n,m])
