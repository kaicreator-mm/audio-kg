"""Synthetic qualification of a sample-exact blind WAV recipe; no source acquisition."""
import array, hashlib, json, pathlib, shutil, struct, subprocess, sys, tempfile, wave
RATE=16000
COUNT=320000
def recipe(src,dst,start_ms):
    if type(start_ms) is not int or start_ms<0:raise ValueError('integer nonnegative clip start')
    a=start_ms*16;b=a+COUNT
    return ['ffmpeg','-nostdin','-v','error','-n','-i',str(src),'-map','0:a:0','-vn','-sn','-dn',
            '-af',f'aresample=16000,aformat=sample_fmts=s16:channel_layouts=mono,atrim=start_sample={a}:end_sample={b},asetpts=PTS-STARTPTS',
            '-map_metadata','-1','-map_chapters','-1','-fflags','+bitexact','-flags:a','+bitexact','-c:a','pcm_s16le','-f','wav',str(dst)]
def inspect(path):
    raw=path.read_bytes()
    if raw[:4]!=b'RIFF' or raw[8:12]!=b'WAVE' or struct.unpack_from('<I',raw,4)[0]+8!=len(raw):raise ValueError('invalid WAV container')
    pos=12;chunks=[]
    while pos<len(raw):
        if pos+8>len(raw):raise ValueError('truncated WAV chunk')
        typ=raw[pos:pos+4];n=struct.unpack_from('<I',raw,pos+4)[0]
        if typ not in (b'fmt ',b'data') or typ in chunks or pos+8+n>len(raw):raise ValueError('unexpected WAV metadata/chunk')
        chunks.append(typ);pos+=8+n+(n%2)
    if pos!=len(raw) or chunks!=[b'fmt ',b'data']:raise ValueError('WAV layout')
    with wave.open(str(path),'rb') as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes(),w.getcomptype())!=(1,2,RATE,COUNT,'NONE'):raise ValueError('clip sample contract')
        pcm=w.readframes(COUNT)
    return hashlib.sha256(raw).hexdigest(),pcm
def run():
    with tempfile.TemporaryDirectory(prefix='clip-synthetic-') as td:
        d=pathlib.Path(td);src=d/'synthetic.wav'
        data=array.array('h',((i%30001)-15000 for i in range(RATE*81)))
        if sys.byteorder!='little':data.byteswap()
        pcm=data.tobytes()
        with wave.open(str(src),'wb') as w:w.setparams((1,2,RATE,len(data),'NONE',''));w.writeframes(pcm)
        tested=[]
        for i,start in enumerate((0,10001,61000)):
            dst=d/f'clip{i}.wav';subprocess.run(recipe(src,dst,start),check=True,timeout=30)
            h,out=inspect(dst);offset=start*16*2
            assert out==pcm[offset:offset+COUNT*2]
            tested.append({'start_ms':start,'samples':COUNT,'sha256':h})
        dst=d/'too_short.wav';subprocess.run(recipe(src,dst,61001),check=True,timeout=30)
        try:inspect(dst)
        except ValueError:pass
        else:raise AssertionError('short clip accepted')
        try:recipe(src,d/'bad.wav',-1)
        except ValueError:pass
        else:raise AssertionError('negative start accepted')
        binary=pathlib.Path(shutil.which('ffmpeg')).resolve()
        with binary.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
        return {'status':'SYNTHETIC_CLIP_RECIPE_ONLY','ffmpeg_version':subprocess.check_output(['ffmpeg','-version'],text=True).splitlines()[0],'ffmpeg_sha256':h,'rate':RATE,'channels':1,'pcm':'s16le','sample_count':COUNT,'positive_cases':tested,'negative_cases':2,'real_clips':0}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True))
