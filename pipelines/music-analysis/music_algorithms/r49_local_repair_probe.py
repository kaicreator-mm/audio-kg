"""Synthetic-only stereo short-span interpolation. No detector or media grant."""
import hashlib
import numpy as np
from scipy.interpolate import CubicSpline


def digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def predict(x,a,b,ch,method):
    ix=np.arange(a,b)
    if method=='linear':
        return np.interp(ix,[a-1,b],[x[a-1,ch],x[b,ch]])
    k=np.r_[a-4:a,b:b+4]
    return CubicSpline(k,x[k,ch].astype(float),bc_type='natural')(ix)


def render(x,sr,mask,protected,source_pin,*,synthetic=False):
    def refuse(reason):return x.copy(),{'state':'ABSTAIN','reason':reason}
    if synthetic is not True:return refuse('SYNTHETIC_ONLY')
    if not isinstance(x,np.ndarray) or x.ndim!=2 or x.shape[1]!=2 or x.dtype!=np.dtype('<f4') or sr not in (44100,48000) or not np.isfinite(x).all():return refuse('GEOMETRY')
    if digest(x)!=source_pin:return refuse('SOURCE_PIN')
    def valid(z):return isinstance(z,tuple) and len(z)==3 and all(type(k) is int for k in z) and 0<=z[0]<z[1]<=len(x) and z[2] in (0,1)
    if not valid(mask) or not all(valid(z) for z in protected):return refuse('MASK')
    a,b,ch=mask;n=b-a
    if n>32 or a<512+n or b+512+n>len(x):return refuse('SUPPORT')
    if any(c==ch and max(a,l)<min(b,r) for l,r,c in protected):return refuse('PROTECTED')
    # Independent intact local spans, not the inserted-defect ground truth.
    witnesses=[a-256-n,a-128-n,b+128,b+256]
    scores={}
    for method in ('linear','cubic'):
        scores[method]=max(float(np.sqrt(np.mean((predict(x,l,l+n,ch,method)-x[l:l+n,ch])**2))) for l in witnesses)
    method=min(scores,key=scores.get)
    level=float(np.sqrt(np.mean(x[a-128:a,ch].astype(float)**2)))
    if level<.001 or scores[method]>max(.0001,.04*level):return refuse('WITNESS')
    p=predict(x,a,b,ch,method)
    if not np.isfinite(p).all() or np.max(np.abs(p))>1:return refuse('PEAK')
    y=x.copy();y[a:b,ch]=p.astype('<f4')
    if y[:a].tobytes()!=x[:a].tobytes() or y[b:].tobytes()!=x[b:].tobytes() or y[:,1-ch].tobytes()!=x[:,1-ch].tobytes():return refuse('MASK_ESCAPE')
    before=float(np.max(abs(np.diff(x[a-1:b+1,ch].astype(float)))))
    after=float(np.max(abs(np.diff(y[a-1:b+1,ch].astype(float)))))
    change=float(np.sqrt(np.mean((y[a:b,ch].astype(float)-x[a:b,ch])**2)))
    if before<.08 or after>.5*before or change<max(.03,5*scores[method]):return refuse('LOCAL_WITNESS')
    return y,{'state':'RENDERED_SYNTHETIC','method':method,'witness_rmse':scores,'mask':mask,'before':before,'after':after,'source_sha256':source_pin,'output_sha256':digest(y),'execution_authority':False}


def run():
    total=accepted=improved=0;reasons={};methods={};ratios=[]
    for sr in (44100,48000):
        t=np.arange(sr//2)/sr
        for freq in (110,440,3000,7000):
            bed=.2*np.sin(2*np.pi*freq*t)+.05*np.sin(2*np.pi*173*t)
            clean=np.column_stack((bed,.7*bed)).astype('<f4')
            for n in (1,4,16,32):
                a=sr//4;b=a+n;ch=(n+freq)%2
                x=clean.copy();x[a:b,ch]+=(.45*(-1.)**np.arange(n)).astype('<f4');pin=digest(x)
                y,r=render(x,sr,(a,b,ch),[],pin,synthetic=True);total+=1
                assert digest(x)==pin
                e0=float(np.sqrt(np.mean((x[a:b,ch]-clean[a:b,ch])**2)))
                e1=float(np.sqrt(np.mean((y[a:b,ch]-clean[a:b,ch])**2)))
                if r['state']=='RENDERED_SYNTHETIC':
                    accepted+=1;improved+=int(e1<e0);ratios.append(e1/e0);methods[r['method']]=methods.get(r['method'],0)+1
                else:
                    assert digest(y)==pin;reasons[r['reason']]=reasons.get(r['reason'],0)+1
                print(sr,freq,n,r['state'],r.get('method',r.get('reason')),f'{e1/e0:.8f}')
    # Explicit refusal witnesses on known synthetic source.
    sr=48000;t=np.arange(sr//2)/sr;z=np.column_stack([.2*np.sin(2*np.pi*440*t)]*2).astype('<f4');p=sr//4;z[p,0]+=.5;pin=digest(z)
    cases=[('protected',(p,p+1,0),[(p,p+1,0)],pin,True,'PROTECTED'),('stale',(p,p+1,0),[],'bad',True,'SOURCE_PIN'),('scope',(p,p+1,0),[],pin,False,'SYNTHETIC_ONLY'),('edge',(1,2,0),[],pin,True,'SUPPORT'),('oversize',(p,p+33,0),[],pin,True,'SUPPORT'),('invalid',(p,p+1,2),[],pin,True,'MASK')]
    for name,m,pr,ps,syn,want in cases:
        y,r=render(z,sr,m,pr,ps,synthetic=syn);assert r['reason']==want and digest(y)==pin;print('REFUSAL',name,want)
    # Intentionally incorrect masks on legitimate short synthetic pulses.
    false_edits=0; negatives=0
    for sr in (44100,48000):
        t=np.arange(sr//2)/sr; bed=.2*np.sin(2*np.pi*440*t); p=sr//4
        for width in (.6,1.2,3.,8.):
            z=np.column_stack((bed,.7*bed)).astype('<f4'); k=np.arange(-32,33); z[p+k,0]+=.5*np.exp(-.5*(k/width)**2); pin=digest(z)
            for n in (1,4,16,32):
                a=p-n//2; y,r=render(z,sr,(a,a+n,0),[],pin,synthetic=True); negatives+=1
                false_edits+=int(r['state']=='RENDERED_SYNTHETIC'); assert digest(z)==pin
                print('WRONG_MASK',sr,width,n,r['state'],r.get('reason'),float(np.max(abs(y-z))))
    print('WRONG_MASK_TOTAL',negatives,'FALSE_EDITS',false_edits)
    print('TOTAL',total,'ACCEPTED',accepted,'IMPROVED',improved,'REFUSALS',reasons,'METHODS',methods,'WORST_RATIO',max(ratios,default=None),'GUARD_CASES',len(cases))

if __name__=='__main__':run()
