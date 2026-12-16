"""Known synthetic spectral defects, historical P05 reuse; no media authority."""
import hashlib
import numpy as np
try:
    from .r44_candidates.p05_repair.repair import spectral_inpaint
except ImportError:
    try:
        from r44_candidates.p05_repair.repair import spectral_inpaint
    except ImportError:
        from spectral_exact_subset import spectral_inpaint


def sha(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def rmse(x):
    return float(np.sqrt(np.mean(np.asarray(x, dtype=float)**2)))


def footprint(rect, n):
    _, _, a, b = rect
    return max(0, a*256-512), min(n, (b-1)*256+512)


def render(x, rect, protected, source_pin, *, known_synthetic=False):
    def hold(reason):
        return x.copy(), reason
    if known_synthetic is not True:
        return hold('SCOPE')
    if sha(x) != source_pin:
        return hold('PIN')
    if not isinstance(rect, tuple) or len(rect)!=4 or not all(type(v) is int for v in rect):
        return hold('RECT')
    i,j,a,b=rect; nf=(len(x)+255)//256+1
    if not (1<=i<j<=512 and j-i<=32 and 2<=a<b<nf-1 and b-a<=32):
        return hold('RECT')
    lo,hi=footprint(rect,len(x))
    if any(max(lo,l)<min(hi,r) for l,r in protected):
        return hold('PROTECTED_FOOTPRINT')
    z=spectral_inpaint(x,*rect)
    if z.status!='RENDERED':
        return hold(z.reason)
    y=z.audio
    if y[:lo].tobytes()!=x[:lo].tobytes() or y[hi:].tobytes()!=x[hi:].tobytes():
        return hold('FOOTPRINT_ESCAPE')
    if rmse(y[lo:hi]-x[lo:hi])<1e-5:
        return hold('NO_CHANGE')
    return y,'CANDIDATE'


def fixtures():
    t=np.arange(24000)/48000; f=40*48000/1024
    base=.10*np.sin(2*np.pi*523*t)
    for context, tone in [
        ('stationary',.27*np.sin(2*np.pi*f*t)),
        ('amplitude_modulated',.27*(.65+.35*np.cos(2*np.pi*13*t))*np.sin(2*np.pi*f*t)),
        ('frequency_modulated',.27*np.sin(2*np.pi*f*t+3*np.sin(2*np.pi*8*t))),
    ]:
        clean=(base+tone).astype(np.float32)
        for frames in (4,8,16):
            a=40;b=a+frames;l=a*256;r=b*256
            env=np.hanning(r-l)
            for kind in ('dropout','interferer'):
                x=clean.copy()
                defect=-tone[l:r]*env if kind=='dropout' else .19*np.cos(2*np.pi*(f+93.75)*t[l:r])*env
                x[l:r]+=defect.astype(np.float32)
                yield context,kind,frames,x,clean,(34,48,a,b),(l,r)


def run():
    rows=[]
    for context,kind,frames,x,clean,rect,span in fixtures():
        pin=sha(x); y,status=render(x,rect,[],pin,known_synthetic=True)
        assert sha(x)==pin
        lo,hi=footprint(rect,len(x)); l,r=span
        assert y[:lo].tobytes()==x[:lo].tobytes() and y[hi:].tobytes()==x[hi:].tobytes()
        if status!='CANDIDATE':assert sha(y)==pin
        ratio=rmse(y[lo:hi]-clean[lo:hi])/rmse(x[lo:hi]-clean[lo:hi])
        outside=int(np.count_nonzero(y[:l]!=x[:l])+np.count_nonzero(y[r:]!=x[r:]))
        rows.append((context,kind,status,ratio,outside))
        print(context,kind,frames,status,round(ratio,7),outside)
    for ctx in sorted({r[0] for r in rows}):
        v=[r for r in rows if r[0]==ctx];print('CONTEXT',ctx,'improved',sum(r[3]<1-1e-6 for r in v),'worse',sum(r[3]>1+1e-6 for r in v),'ratios',min(r[3] for r in v),max(r[3] for r in v))
    print('TOTAL',len(rows),'candidates',sum(r[2]=='CANDIDATE' for r in rows),'improved',sum(r[3]<1-1e-6 for r in rows),'worse',sum(r[3]>1+1e-6 for r in rows),'best',min(r[3] for r in rows),'worst',max(r[3] for r in rows),'outside_true_defect_cases',sum(r[4]>0 for r in rows))
    # Wrong rectangle on clean intact signals: explicit negative, not repair permission.
    false_edits=0
    for ctx,kind,frames,x,clean,rect,span in fixtures():
        if kind!='dropout':continue
        y,status=render(clean,rect,[],sha(clean),known_synthetic=True)
        false_edits+=status=='CANDIDATE';print('WRONG_RECT',ctx,frames,status,rmse(y-clean))
    print('WRONG_RECT_TOTAL',9,false_edits)
    x=next(fixtures())[3]; rect=next(fixtures())[5];lo,hi=footprint(rect,len(x)); pin=sha(x)
    cases=[('halo',rect,[(lo,lo+1)],pin,True,'PROTECTED_FOOTPRINT'),('stale',rect,[],'bad',True,'PIN'),('scope',rect,[],pin,False,'SCOPE'),('rect',(0,48,40,44),[],pin,True,'RECT')]
    for name,rr,pr,p,syn,expected in cases:
        y,status=render(x,rr,pr,p,known_synthetic=syn);assert status==expected and sha(y)==pin;print('GUARD',name,status)
    z=np.zeros_like(x);y,status=render(z,rect,[],sha(z),known_synthetic=True);assert status=='NO_BOUNDARY_ENERGY' and sha(y)==sha(z);print('GUARD','silent',status)

if __name__=='__main__':run()
