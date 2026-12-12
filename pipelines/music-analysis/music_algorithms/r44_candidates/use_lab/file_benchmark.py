"""Fresh-process per-route RSS and wall-time comparison including disk I/O.
Fixture creation excluded, float WAV in scratch, scalar backends, same partition.
"""
import argparse,json,os,resource,subprocess,sys,tempfile,time,statistics
from pathlib import Path
import soundfile as sf
import file_chain as m
import linked_block as l
import workflows as w

def worker(src,dst,expected,route):
    h,s=m.settings();t=time.perf_counter()
    if route=='stream':r=m.render_generated(src,dst,expected,h,s,8192);assert r['selected'];out=r['output']
    elif route=='memory':
        x=sf.read(src,dtype='float32')[0];assert w.fp(x)==expected;y,r=l.run(x,h,s,8192);assert r['selected'];sf.write(dst,y,48000,subtype='FLOAT');out,peak=m.scan(dst,8192);assert out==r['output'];
        with open(dst,'rb') as f:os.fsync(f.fileno())
    else:raise ValueError('route')
    return dict(seconds=time.perf_counter()-t,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,output=out)
def benchmark():
    rows=[]
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);src=d/'24s.wav';fp=m.write_fixture(src,1152001,2)
        for i in range(5):
            row={}
            for route in (('stream','memory') if i%2==0 else ('memory','stream')):
                dst=d/f'{i}-{route}.wav';r=subprocess.run([sys.executable,__file__,'worker',str(src),str(dst),json.dumps(fp),route],capture_output=True,text=True,check=True,timeout=30);row[route]=json.loads(r.stdout);dst.unlink()
            assert row['stream']['output']==row['memory']['output'];rows.append(row)
        long=d/'60s.wav';fp=m.write_fixture(long,2880001,2);r=subprocess.run([sys.executable,__file__,'worker',str(long),str(d/'long-out.wav'),json.dumps(fp),'stream'],capture_output=True,text=True,check=True,timeout=30);long_result=json.loads(r.stdout)
    med={route:{k:statistics.median(x[route][k] for x in rows) for k in ('seconds','rss_kib')} for route in ('stream','memory')}
    return dict(format='audio-kg-r44-file-benchmark/1',scope='GENERATED_FIXTURES_ONLY',execution_authority=False,source_sha256=w.sha((m.HERE/'file_chain.py').read_bytes()),frames=1152001,channels=2,block=8192,rows=rows,median=med,long_stream=long_result,exact_pcm=True,limits='fresh process max RSS includes imports; disk cache uncontrolled; worker timing excludes imports/generation; both readback/fsync, only stream stages and links; not a production benchmark')
if __name__=='__main__':
    if len(sys.argv)>1:print(json.dumps(worker(sys.argv[2],sys.argv[3],json.loads(sys.argv[4]),sys.argv[5])))
    else:print(json.dumps(benchmark(),indent=2,allow_nan=False))
