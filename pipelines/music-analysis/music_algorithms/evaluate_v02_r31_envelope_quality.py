"""Fixed synthetic diagnostic comparison; no fitted threshold or music truth."""
import json,hashlib,time,resource
import numpy as np
from vocal_harmonic_envelope_quality import assess
from vocal_harmonic_envelope import describe,GRID,SIZE,RATE
SHAPES=((480,1150,2650),(320,1950,3050),(720,1550,3350))
BW=(110,170,240)
def transfer(f,shape):
    z=np.exp(-2j*np.pi*np.asarray(f)/RATE);a=np.ones_like(z)
    for hz,bw in zip(shape,BW):
        r=np.exp(-np.pi*bw/RATE);a*=1-2*r*np.cos(2*np.pi*hz/RATE)*z+r*r*z*z
    return -np.log(np.abs(a))
def synth(f0,shape,seed):
    f=np.arange(1,int(7600/f0)+1)*f0;t=np.arange(SIZE)/RATE
    amp=np.exp(transfer(f,shape));amp/=amp.max();rng=np.random.default_rng(seed)
    return np.sum(amp[:,None]*np.cos(2*np.pi*f[:,None]*t+rng.uniform(0,2*np.pi,len(f))[:,None]),axis=0)
def median(values):
    v=[x for x in values if x is not None];return float(np.median(v)) if v else None
def run():
    start=time.process_time();rows=[]
    for i,shape in enumerate(SHAPES):
        for case in ('stable','high','fixed','switch','pitch_error','coherent_interference'):
            p=np.array([440,560,680,470,590,710] if case not in ('high','fixed') else [630,710,790,650,730,810] if case=='high' else [570]*6,dtype=float)
            x=np.array([synth(f,SHAPES[(i+1)%3] if case=='switch' and j>=3 else shape,901+100*i+j) for j,f in enumerate(p)])
            if case=='coherent_interference':
                y=np.array([synth(f,SHAPES[(i+1)%3],1901+100*i+j) for j,f in enumerate(p)])
                x+=.5*y*np.sqrt(np.mean(x*x,axis=1)/np.mean(y*y,axis=1))[:,None]
            given=p*1.03 if case=='pitch_error' else p
            q=assess(x,given);base=describe(x,given);k=(GRID>=1000)&(GRID<=3500);d=np.asarray(base['log_envelope'])[k]-transfer(GRID,shape)[k]
            rows.append(dict(shape=i,case=case,first_shape_rmse_log=float(np.std(d)),first_shape_is_shared_truth=case not in ('switch','coherent_interference'),diagnostics=q))
    z={'format':'audio-kg-r31-envelope-quality-controls/1','rows':rows,'actual_songs':0,'scope':'LOCAL_SYNTHETIC_ONLY','cpu_seconds':time.process_time()-start,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    b=json.dumps(z,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    with open('quality-result.json','xb') as f:f.write(b)
    print('RESULT',hashlib.sha256(b).hexdigest(),len(b),'CPU',z['cpu_seconds'],'RSS',z['peak_rss_kib'])
    for case in dict.fromkeys(r['case'] for r in rows):
        rr=[r for r in rows if r['case']==case];qq=[r['diagnostics'] for r in rr];held=[h for q in qq for h in q['heldout']];sens=[h for q in qq for h in q['pitch_sensitivity']];half=[q['temporal_halves'] for q in qq]
        print(case,json.dumps({'first_shape_rmse_median':median([r['first_shape_rmse_log'] for r in rr]),'fit_median':median([q['base_fit_rms_log'] for q in qq]),'base_support': [q['base_supported_points'] for q in qq],'half_available':sum(h['centered_rmse_log'] is not None for h in half),'half_rmse_median':median([h['centered_rmse_log'] for h in half]),'heldout_available':sum(h['centered_rmse_log'] is not None for h in held),'heldout_rmse_median':median([h['centered_rmse_log'] for h in held]),'sensitivity_available':sum(h['centered_rmse_log'] is not None for h in sens),'sensitivity_median':median([h['centered_rmse_log'] for h in sens])}))
if __name__=='__main__':run()
