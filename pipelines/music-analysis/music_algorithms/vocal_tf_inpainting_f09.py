"""F09-M01: bounded reference-isolated AR/complex-STFT inpainting."""
import hashlib
import numpy as np
from scipy.signal import lfilter
from scipy.linalg import cholesky_banded, cho_solve_banded
from scipy.sparse.linalg import LinearOperator, cg

FFT, HOP = 256, 64
FLOOR = 1e-12

class TightSTFT:
    """Full orthonormal FFT with real adjoint, including zero-padded edges."""
    def __init__(self, n):
        self.n = n
        self.starts = np.arange(-FFT+HOP, n, HOP)
        self.idx = self.starts[:,None]+np.arange(FFT)
        self.valid = (self.idx>=0)&(self.idx<n)
        self.safe = np.clip(self.idx,0,n-1)
        self.w = np.sqrt(.5-.5*np.cos(2*np.pi*np.arange(FFT)/FFT))/np.sqrt(2.)
    def analysis(self,x):
        return np.fft.fft(x[self.safe]*self.valid*self.w,axis=1,norm="ortho")
    def adjoint(self,z):
        frames=np.fft.ifft(z,axis=1,norm="ortho").real*self.w
        return np.bincount(self.idx[self.valid],weights=frames[self.valid],minlength=self.n)
    def touches(self,a,b):
        return (self.starts<b)&(self.starts+FFT>a)
    def shape(self):
        return len(self.starts),FFT

def _hash(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()

def _validate(pcm, support):
    if not isinstance(pcm,np.ndarray) or pcm.dtype!=np.float32 or pcm.ndim!=1 or not FFT<=len(pcm)<=240000 or not np.isfinite(pcm).all() or np.max(np.abs(pcm))>1:
        raise ValueError("normalized mono48k float32")
    if type(support) not in (tuple,list) or len(support)!=2 or any(type(i) is not int for i in support):
        raise ValueError("integer local support")
    a,b=support
    if not FFT<=a<b<=len(pcm)-FFT: raise ValueError("support bounds")
    return a,b

def detect(pcm,support):
    """Independent source-only detector. Returns mask, confidence and reason."""
    a,b=_validate(pcm,support); A=TightSTFT(len(pcm)); z=A.analysis(pcm)
    m=np.zeros(A.shape(),bool); x=pcm[a:b]
    edge=np.flatnonzero(np.diff(np.r_[False,np.abs(x)<1e-7,False].astype(int)))
    runs=[(a+i,a+j) for i,j in zip(edge[::2],edge[1::2]) if j-i>=24]
    if runs:
        for i,j in runs:m[A.touches(i,j),:]=True
        # Multiple gaps or a concurrent sharp attack are uncertain.
        local=np.max(abs(np.diff(x))) if len(x)>1 else 0.
        flank=np.median(abs(np.diff(pcm)))+FLOOR
        conf=.95 if len(runs)==1 and local<15*flank else .5
        return m,conf,"GAP" if conf>.8 else "COMPOUND_UNCERTAIN"
    flank=(A.starts+FFT<=a)&(A.starts+FFT>=a-512) | (A.starts>=b)&(A.starts<=b+512)
    inside=(A.starts>=a)&(A.starts+FFT<=b)
    if not flank.any() or not inside.any():return m,0.,"NO_RELIABLE_NEIGHBORHOOD"
    level=np.median(abs(z[flank])**2,axis=0)
    drop=abs(z[inside])**2<.18*level
    reliable=level>.03*level.max()
    chosen=(np.mean(drop,axis=0)>=.6)&reliable
    chosen=chosen|chosen[(-np.arange(FFT))%FFT]
    if chosen.any():
        m[np.ix_(A.touches(a,b),chosen)]=True
        return m,.85,"SPECTRAL_DROPOUT"
    return m,0.,"NO_DEFECT"

def _fit(x, a,b, current=None):
    # AR fit excludes target from reliable training, with a bounded reconstruction update.
    p=12
    idx=np.arange(p,len(x)); keep=(idx<a)|(idx>=b+p)
    lag=np.column_stack([x[idx-k] for k in range(1,p+1)])
    y=x[idx]
    X=lag[keep]; t=y[keep]
    H=X.T@X; r=X.T@t
    if current is not None:
        ii=np.arange(max(p,a),b)
        L=np.column_stack([current[ii-k] for k in range(1,p+1)])
        H+=.2*(L.T@L);r+=.2*(L.T@current[ii])
    coef=np.linalg.solve(H+1e-5*np.eye(p),r)
    return np.r_[1.,-coef]

def _D(x,c):
    return lfilter(c,[1.],x)
def _Dt(x,c):
    return lfilter(c,[1.],x[::-1])[::-1]

def repair(pcm,support,*,requested=False,authorized=False,oracle_mask=None,route="ALTERNATING"):
    a,b=_validate(pcm,support); A=TightSTFT(len(pcm)); x=pcm.astype(float)
    if route not in ("ALTERNATING","FIXED_AR","SPECTRAL"):
        raise ValueError("route")
    rec={"route":route,"input_sha256":_hash(pcm),"support":[a,b],"fft":FFT,"hop":HOP}
    def out(y,status,**extra):
        y=np.asarray(y,dtype=np.float32)
        return y,{**rec,**extra,"status":status,"output_sha256":_hash(y)}
    if requested is not True:return out(pcm.copy(),"NO_CHANGE")
    if authorized is not True:return out(pcm.copy(),"BLOCKED")
    if oracle_mask is None:
        m,conf,reason=detect(pcm,support);role="ESTIMATED"
    else:
        if not isinstance(oracle_mask,np.ndarray) or oracle_mask.dtype!=bool or oracle_mask.shape!=A.shape():raise ValueError("mask shape")
        m=oracle_mask.copy();conf=1.;reason="EXPLICIT_MASK";role="ORACLE"
    if not np.array_equal(m,m[:,(-np.arange(FFT))%FFT]):raise ValueError("non-Hermitian mask")
    if np.any(m[~A.touches(a,b)]):raise ValueError("mask outside support")
    rec.update(mask_role=role,mask_sha256=_hash(m),mask_count=int(m.sum()),confidence=conf,detector_reason=reason)
    if not m.any():return out(pcm.copy(),"NO_CHANGE")
    if conf<.8 or m.mean()>.35 or np.all(m[A.touches(a,b)]):return out(pcm.copy(),"ABSTAIN_MASK")
    observed=~m; target=A.analysis(x)
    scale=max(np.linalg.norm(target[observed]),FLOOR)
    def residual(y):return float(np.linalg.norm((A.analysis(y)-target)[observed])/scale)
    def finalize(y,trace,ok):
        actual=y.astype(np.float32); res=residual(actual.astype(float))
        if not ok or not np.isfinite(actual).all() or np.max(abs(actual))>1 or res>.015 or not np.array_equal(actual[:a],pcm[:a]) or not np.array_equal(actual[b:],pcm[b:]):
            return out(pcm.copy(),"ABSTAIN_SOLVER",observed_residual=res,trace=trace)
        return out(actual,"REPAIRED" if not np.array_equal(actual,pcm) else "NO_CHANGE",observed_residual=res,trace=trace)
    if route=="SPECTRAL":
        z=target.copy()
        # Interpolate across time, same per-bin mask; never use clean truth.
        for k in range(FFT):
            ii=np.flatnonzero(m[:,k]); jj=np.flatnonzero(~m[:,k])
            if len(ii) and len(jj):
                z[ii,k]=np.interp(ii,jj,z[jj,k].real)+1j*np.interp(ii,jj,z[jj,k].imag)
        candidate=A.adjoint(z); y=x.copy();y[a:b]=candidate[a:b]
        return finalize(y,[],True)
    rho=.3; fixed=x.copy();fixed[a:b]=0.
    y=x.copy(); z=target.copy();u=np.zeros_like(z);trace=[]
    for outer in range(1 if route=="FIXED_AR" else 3):
        c=_fit(x,a,b,None if outer==0 else y)
        def normal(v):
            q=np.zeros_like(x);q[a:b]=v
            return _Dt(_D(q,c),c)[a:b]+rho*v
        N=LinearOperator((b-a,b-a),matvec=normal,dtype=float)
        # Interior local normal is a symmetric positive banded Toeplitz matrix.
        # Factor its exact autocorrelation bands as a bounded CG preconditioner.
        bands=np.zeros((len(c),b-a))
        bands[0]=np.dot(c,c)+rho
        for k in range(1,min(len(c),b-a)):
            bands[k,:b-a-k]=np.dot(c[k:],c[:-k])
        chol=cholesky_banded(bands,lower=True,check_finite=True)
        M=LinearOperator((b-a,b-a),matvec=lambda v:cho_solve_banded((chol,True),v),dtype=float)
        fixed_rhs=_Dt(_D(fixed,c),c)[a:b]
        converged=False
        for inner in range(30):
            rhs=rho*A.adjoint(z-u)[a:b]-fixed_rhs
            solution,info=cg(N,rhs,x0=y[a:b],rtol=1e-6,atol=1e-9,maxiter=30,M=M)
            if info!=0:
                trace.append({"outer":outer+1,"inner":inner+1,"cg_info":int(info)})
                return finalize(y,trace,False)
            y[a:b]=solution
            Ay=A.analysis(y); old=z.copy();z=Ay+u;z[observed]=target[observed];u+=Ay-z
            p=float(np.linalg.norm(Ay-z)/scale)
            d=float(rho*np.linalg.norm(A.adjoint(z-old))/scale)
            obs=residual(y)
            trace.append({"outer":outer+1,"inner":inner+1,"primal":p,"dual":d,"observed":obs,"ar":c.tolist()})
            if inner==29 and p<=.025 and d<=.025 and obs<=.015:
                converged=True;break
        if not converged:return finalize(y,trace,False)
    return finalize(y,trace,True)

