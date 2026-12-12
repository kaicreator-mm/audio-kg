"""Deterministic source-free comparisons; no natural-audio qualification."""
import json,time,resource,platform
import numpy as np
import scipy
from editing import octave_path,crossfade_remove,stereo_balance,soft_saturate,narrowband_notch
from test_editing import tone,level

def db(a,b):return float(20*np.log10(max(a,1e-15)/max(b,1e-15)))
def scalar_path(h,c,penalty):
    # Independent slow recurrence for the all-valid fixture only.
    logs=np.log2(h);n,k=h.shape;cost=-c[0].copy();back=np.zeros((n,k),int)
    for i in range(1,n):
        new=np.empty(k)
        for j in range(k):
            v=[cost[p]+penalty*abs(logs[i-1,p]-logs[i,j]) for p in range(k)]
            p=int(np.argmin(v));back[i,j]=p;new[j]=v[p]-c[i,j]
        cost=new
    out=np.empty(n);j=int(np.argmin(cost))
    for i in range(n-1,-1,-1):out[i]=h[i,j];j=back[i,j]
    return out

def main():
    o={};rows=[]
    for f in (110,220,330):
        x=tone(f);h=np.tile([f,2*f],(100,1));c=np.tile([.9,.6],(100,1));c[40:42]=[.6,.9];r=octave_path(x,h,c,jump_penalty=.5);rows.append({'f0':f,'independent_wrong':int(np.sum(h[np.arange(100),np.argmax(c,axis=1)]!=f)),'path_wrong':int(np.sum(np.array(r.detail['hz'])!=f)),'pcm_exact':bool(np.array_equal(r.audio,x))})
    o['octave']=rows
    truth=np.full(100,220.);truth[40:42]=440.;h=np.tile([220.,440.],(100,1));c=np.tile([.9,.6],(100,1));c[40:42]=[.6,.9];r=octave_path(tone(220),h,c,jump_penalty=.5);o['negative']={'true_short_octave_missed_frames':int(np.sum(np.array(r.detail['hz'])!=truth))}
    rows=[]
    for f in (250,500,750):
        x=tone(f);a,b=12000,16824;fade=480;r=crossfade_remove(x,[(a,b)],fade);bypass=np.concatenate([x[:a],x[b:]]);rows.append({'hz':f,'output_frames':len(r.audio),'hard_seam_step':float(abs(bypass[a]-bypass[a-1])),'fade_max_step':float(np.max(np.abs(np.diff(r.audio[a-fade-1:a+1])))),'outside_exact':bool(np.array_equal(r.audio[:a-fade],x[:a-fade]) and np.array_equal(r.audio[a:],x[b+fade:]))})
    o['crossfade']=rows
    x=np.full(48000,.2,np.float32);x[20000:]=-.2;r=crossfade_remove(x,[(12000,20000)],480);o['negative']['antiphase_mid_abs']=float(abs(r.audio[11760]))
    rows=[]
    for a,b in ((.4,.2),(.2,.4),(.6,.15)):
        x=np.stack([tone(a=a),tone(a=b)],1);r=stereo_balance(x,max_cut_db=12,tolerance_db=0);rms=np.sqrt(np.mean(r.audio.astype(float)**2,axis=0));rows.append({'input_db':db(a,b),'output_db':db(*rms),'cut_db':r.detail['cut_db']})
    o['balance']=rows;o['negative']['intentional_pan_cut_db']=rows[0]['cut_db']
    rows=[]
    for f in (9000,10000,11000):
        x=tone(f,.9);alias=48000-3*f;a=soft_saturate(x,12,1).audio[4800:-4800];b=soft_saturate(x,12,4).audio[4800:-4800];rows.append({'hz':f,'third_alias_hz':alias,'alias_1x':level(a,alias),'alias_4x':level(b,alias),'alias_reduction_db':db(level(a,alias),level(b,alias)),'fundamental_change_db':db(level(b,f),level(x[4800:-4800],f))})
    o['saturation']=rows
    rows=[]
    for f in (250,500,1000):
        x=tone(f,.3)+tone(1733,.1);r=narrowband_notch(x,[f],30);z=r.audio[24000:];rows.append({'hz':f,'target_cut_db':db(level(x[24000:],f),level(z,f)),'protected_change_db':db(level(z,1733),level(x[24000:],1733)),'first_10ms_target_rms':float(np.sqrt(np.mean(r.audio[:480].astype(float)**2)))})
    o['notch']=rows;o['negative']['same_frequency_wanted_cut_db']=rows[1]['target_cut_db']
    x=tone(500,.2)+tone(733,.1);r=narrowband_notch(x,[500],30);q=crossfade_remove(r.audio,[(12000,16824)],480);o['composition']={'input_frames':len(x),'output_frames':len(q.audio),'residual_500hz':level(q.audio[-24000:],500),'outside_first_support_exact':bool(np.array_equal(q.audio[:11520],r.audio[:11520]))}
    x=tone(220,n=480000);h=np.tile([110.,220.,440.,880.],(4000,1));c=np.random.default_rng(22).uniform(.5,1,h.shape);a=[];b=[]
    for _ in range(5):
        t=time.perf_counter();y=scalar_path(h,c,.5);a.append(time.perf_counter()-t);t=time.perf_counter();z=np.array(octave_path(x,h,c,120,.5).detail['hz']);b.append(time.perf_counter()-t);assert np.array_equal(y,z)
    o['optimization']={'frames':len(h),'scalar_s':a,'vector_s':b,'median_scalar_s':float(np.median(a)),'median_vector_s':float(np.median(b)),'paths_exact':True,'scope':'all-valid 4-candidate path recurrence vs full wrapper; no claim for other geometries'}
    o['runtime']={'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'peak_rss_kib_combined':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    print(json.dumps(o,indent=2,allow_nan=False))
if __name__=='__main__':main()
