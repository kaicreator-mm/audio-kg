"""Generate deterministic synthetic PCM fixtures for prospective residency tests.
No models, network, GPU, or real-song input. Never overwrite an existing root.
"""
import hashlib,json,pathlib,struct,wave,sys
P=pathlib.Path
SPECS=(('omni','synthetic-a.wav',16000,1,4,False),('omni','synthetic-b.wav',16000,1,21,True),('demucs','synthetic-a.wav',44100,2,4,False),('demucs','synthetic-b.wav',44100,2,7,False))
def sha(p):
    with p.open('rb') as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
        return h.hexdigest()
def sample(i,rate,freq,amp):
    phase=(i*freq)%rate
    return ((4*min(phase,rate-phase)*amp)//rate)-amp
def generate(root):
    root=P(root);root.mkdir(mode=0o700)
    rows=[]
    for kind,name,sr,ch,seconds,tail in SPECS:
        p=root/kind/name;p.parent.mkdir(mode=0o700,exist_ok=True)
        with wave.open(str(p),'wb') as w:
            w.setparams((ch,2,sr,sr*seconds,'NONE',''))
            for second in range(seconds):
                data=bytearray()
                for j in range(sr):
                    i=second*sr+j
                    v=0 if tail and second>=20 else sample(i,sr,220+second*3,6000)+sample(i,sr,330,2000)
                    data.extend(struct.pack('<h',v))
                    if ch==2:data.extend(struct.pack('<h',sample(i,sr,275+second*5,4500)+sample(i,sr,440,1500)))
                w.writeframesraw(data)
        rows.append({'kind':kind,'file':kind+'/'+name,'sha256':sha(p),'bytes':p.stat().st_size,'sample_rate':sr,'channels':ch,'frames':sr*seconds})
    manifest={'format':'gpu-residency-synthetic-fixtures/1','synthetic_only':True,'files':rows}
    (root/'manifest.json').write_text(json.dumps(manifest,sort_keys=True,separators=(',',':'))+'\n')
    return manifest
if __name__=='__main__':
    root=P(sys.argv[1]);generate(root);print(sha(root/'manifest.json'))
