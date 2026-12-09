"""Controlled harmonic envelope experiment, not independent music evaluation."""
import json,time,resource,hashlib
import numpy as np
from vocal_harmonic_envelope import describe,GRID,SIZE,RATE
from vocal_source_filter import describe as cepstral
SHAPES=((350,900,2500),(650,1300,2800),(450,2100,3100))
BW=(90,140,220)
def transfer(f,shape):
    f=np.asarray(f);w=2*np.pi*f/RATE;z=np.exp(-1j*w);a=np.ones_like(z)
    for hz,bw in zip(shape,BW):
        r=np.exp(-np.pi*bw/RATE);a*=1-2*r*np.cos(2*np.pi*hz/RATE)*z+r*r*z*z
    return np.log(1/np.abs(a))
def synth(f0,shape,seed):
    rng=np.random.default_rng(seed);t=np.arange(SIZE)/RATE;f=np.arange(1,int(7600/f0)+1)*f0
    amp=np.exp(transfer(f,shape));amp/=amp.max()
    return np.sum(amp[:,None]*np.cos(2*np.pi*f[:,None]*t+rng.uniform(0,2*np.pi,len(f))[:,None]),axis=0)
def error(v,truth):
    k=(GRID>=1000)&(GRID<=3500);a=np.asarray(v)[k];b=truth[k]
    return float(np.sqrt(np.mean(((a-a.mean())-(b-b.mean()))**2)))
def run():
    begin=time.process_time();rows=[];t=np.arange(SIZE)/RATE
    for i,shape in enumerate(SHAPES):
        truth=transfer(GRID,shape)
        for case,p in [('varied',[420,470,520,570,620,670]),('fixed',[570]*6),('high_varied',[610,650,690,730,770,810]),('leakage',[420,470,520,570,620,670]),('changed',[420,470,520,570,620,670]),('pitch_error',[420,470,520,570,620,670])]:
            x=np.array([synth(f,SHAPES[(i+1)%3] if case=='changed' and k>=3 else shape,100*i+k) for k,f in enumerate(p)])
            if case=='leakage':
                x+=.35*np.sqrt(np.mean(x*x,axis=1))[:,None]*np.sin(2*np.pi*1830*t)
            given=np.array(p)*1.03 if case=='pitch_error' else p
            pooled=describe(x,given);single=[describe(a[None,:],[f]) for a,f in zip(x,given)];cep=[cepstral(a)['log_envelope'] for a in x]
            rows.append({'shape':i,'case':case,'pooled_rmse_log':error(pooled['log_envelope'],truth),'single_mean_rmse_log':float(np.mean([error(q['log_envelope'],truth) for q in single])),'cepstral_mean_rmse_log':float(np.mean([error(q,truth) for q in cep])),'pooled_supported':sum(q['state']=='BRACKETED' for q in pooled['support'] if 1000<=q['hz']<=3500),'single_mean_supported':float(np.mean([sum(q['state']=='BRACKETED' for q in a['support'] if 1000<=q['hz']<=3500) for a in single])),'fit_rms_log':pooled['fit_rms_log'],'pitch_span_hz':pooled['pitch_span_hz'],'truth_scope':'first_shape_only_not_shared_truth' if case=='changed' else 'synthetic_filter'})
    result={'format':'audio-kg-r31-harmonic-envelope-control/1','rows':rows,'cpu_seconds':time.process_time()-begin,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'actual_songs':0,'scope':'LOCAL_SYNTHETIC_ONLY'}
    b=json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False).encode();open('result.json','xb').write(b);print(hashlib.sha256(b).hexdigest(),len(b));print(json.dumps(result))
if __name__=='__main__':run()
