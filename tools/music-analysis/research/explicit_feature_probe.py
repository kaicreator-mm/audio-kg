"""Exact baseline comparison on bounded synthetic fixture family."""
import hashlib,json,pathlib,statistics,subprocess,tempfile,time,wave
import numpy as np
import acoustic,features,explicit_features as candidate
from feature_context import Context,verify_runtime,sha
P=pathlib.Path
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def run(p,ff,shared):
    t=time.perf_counter_ns()
    if shared:
        ctx=Context(p,sha(p),ff)
        o={'basic':candidate.basic(ctx),'harmony':candidate.harmonic_structure(ctx),'production':candidate.production(ctx)}
        evidence=ctx.finish()
    else:
        o={'basic':features.basic(p),'harmony':features.harmonic_structure(p),'production':features.production(p)}
        evidence={}
    return {'hash':hashlib.sha256(canonical(o)).hexdigest(),'wall_ns':time.perf_counter_ns()-t}|evidence
def main():
    ff=verify_runtime()
    with tempfile.TemporaryDirectory() as td:
        d=P(td);cases=[]
        for name,sr,ch,seconds,kind in [('stereo',44100,2,12,'tone'),('mono',48000,1,8,'tone'),('silence',22050,1,2,'silence'),('short',44100,2,1,'noise'),('longer',44100,2,60,'tone')]:
            p=d/(name+'.wav');t=np.arange(sr*seconds)/sr
            x=(.12*np.sin(2*np.pi*220*t)+.06*np.sin(2*np.pi*277.18*t)+.04*np.sin(2*np.pi*329.63*t))*(.7+.3*np.sin(2*np.pi*2*t))
            if kind=='silence':x=np.zeros_like(t)
            elif kind=='noise':x=np.random.default_rng(98).normal(0,.02,len(t))
            a=np.column_stack([x,x*.75]) if ch==2 else x
            with wave.open(str(p),'wb') as w:w.setparams((ch,2,sr,len(t),'NONE',''));w.writeframes((a*32767).astype('<i2').tobytes())
            inputs=[p]
            if name=='stereo':
                mp=d/'stereo.mp3';subprocess.run([str(ff),'-v','error','-nostdin','-i',str(p),'-c:a','libmp3lame','-b:a','192k',str(mp)],check=True,timeout=30);inputs.append(mp)
            for p in inputs:
                baseline=run(p,ff,False);other=run(p,ff,True)
                if baseline['hash']!=other['hash']:raise ValueError('output mismatch '+p.name)
                results={'baseline':[],'shared':[]}
                for k in range(3):
                    for shared in ((False,True) if k%2==0 else (True,False)):
                        x=run(p,ff,shared)
                        if x['hash']!=baseline['hash']:raise ValueError('repeat drift')
                        results['shared' if shared else 'baseline'].append(x)
                cases.append({'fixture':p.name,'duration_s':seconds,'hash':baseline['hash'],'median_wall_ns':{k:int(statistics.median(x['wall_ns'] for x in v)) for k,v in results.items()},'counts':other['counts'],'retained_array_bytes':other['retained_array_bytes'],'runs':results})
    print(json.dumps({'status':'SYNTHETIC_EXPLICIT_FEATURE_EQUIVALENCE_ONLY','cases':cases,'acceptedClaims':0,'producer_changed':False},sort_keys=True))
if __name__=='__main__':main()
