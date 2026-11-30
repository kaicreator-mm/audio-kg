"""CPU synthetic decode-reuse timing; exact PCM bytes, not full-pipeline speedup."""
import hashlib,json,pathlib,statistics,subprocess,tempfile,time,wave,array,sys
def decode(src):
    return subprocess.check_output(['ffmpeg','-v','error','-nostdin','-i',str(src),'-map','0:a:0','-ac','1','-ar','22050','-f','f32le','-'],timeout=30)
def bench(src,reuse):
    start=time.perf_counter_ns();hashes=[];dt=0
    for i in range(4):
        if not reuse or i==0:
            t=time.perf_counter_ns();pcm=decode(src);dt+=time.perf_counter_ns()-t
        hashes.append(hashlib.sha256(pcm).hexdigest())
    return hashes,time.perf_counter_ns()-start,dt
def main():
    with tempfile.TemporaryDirectory() as td:
        r=pathlib.Path(td);p=r/'synthetic.wav';m=r/'synthetic.mp3'
        x=array.array('h',(i%30001-15000 for i in range(44100*30)))
        if sys.byteorder!='little':x.byteswap()
        with wave.open(str(p),'wb') as w:w.setparams((1,2,44100,len(x),'NONE',''));w.writeframes(x.tobytes())
        subprocess.run(['ffmpeg','-v','error','-nostdin','-i',str(p),'-c:a','libmp3lame','-b:a','192k',str(m)],check=True,timeout=30)
        out={'repeated':[],'reuse':[]};reference=None
        for k in range(5):
            for reuse in ((False,True) if k%2==0 else (True,False)):
                h,wall,dt=bench(m,reuse)
                if reference is None:reference=h
                assert h==reference and len(set(h))==1
                out['reuse' if reuse else 'repeated'].append({'wall_ns':wall,'decode_ns':dt})
        return {'status':'SYNTHETIC_CPU_DECODE_REUSE_ONLY','runs_per_variant':5,'consumers':4,'identical_pcm_hashes':True,'pcm_sha256':reference[0],'median_wall_ns':{k:int(statistics.median(x['wall_ns'] for x in v)) for k,v in out.items()},'measurements':out,'actual_pipeline_speedup':None}
if __name__=='__main__':print(json.dumps(main(),sort_keys=True))
