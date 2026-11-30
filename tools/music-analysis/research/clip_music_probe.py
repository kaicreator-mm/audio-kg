"""Synthetic-only qualification of a common 48 kHz mono/stereo reference recipe."""
import hashlib,json,pathlib,shutil,struct,subprocess,tempfile,wave,array,sys
RATE=48000
COUNT=RATE*20
def command(src,dst,start_ms=None):
    if start_ms is not None and (type(start_ms) is not int or start_ms<0):raise ValueError('invalid interval')
    filters='aresample=48000,aformat=sample_fmts=s16'
    if start_ms is not None:filters+=f',atrim=start_sample={start_ms*48}:end_sample={start_ms*48+COUNT},asetpts=PTS-STARTPTS'
    return ['ffmpeg','-nostdin','-v','error','-n','-i',str(src),'-map','0:a:0','-vn','-sn','-dn','-af',filters,'-map_metadata','-1','-map_chapters','-1','-fflags','+bitexact','-flags:a','+bitexact','-c:a','pcm_s16le','-f','wav',str(dst)]
def inspect(p,channels,count):
    raw=p.read_bytes()
    if raw[:4]!=b'RIFF' or raw[8:12]!=b'WAVE' or struct.unpack_from('<I',raw,4)[0]+8!=len(raw):raise ValueError('WAV header')
    pos=12;chunks=[]
    while pos<len(raw):
        if pos+8>len(raw):raise ValueError('chunk')
        k=raw[pos:pos+4];n=struct.unpack_from('<I',raw,pos+4)[0]
        if k not in (b'fmt ',b'data') or k in chunks or pos+8+n>len(raw):raise ValueError('metadata or truncated chunk')
        chunks.append(k);pos+=8+n+n%2
    if chunks!=[b'fmt ',b'data'] or pos!=len(raw):raise ValueError('WAV layout')
    with wave.open(str(p),'rb') as w:
        if channels not in (1,2) or (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())!=(channels,2,RATE,count):raise ValueError('sample contract')
        return w.readframes(count)
def main():
    with tempfile.TemporaryDirectory() as td:
        p=pathlib.Path(td);cases=[];negative=0
        for rate,ch,kind in ((48000,1,'wav'),(44100,2,'wav'),(44100,2,'mp3')):
            src=p/f'{rate}-{ch}-{kind}.wav'
            x=array.array('h')
            for i in range(rate*21):
                x.append(i%30001-15000)
                if ch==2:x.append((i*7)%28001-14000)
            if sys.byteorder!='little':x.byteswap()
            with wave.open(str(src),'wb') as w:w.setparams((ch,2,rate,21*rate,'NONE',''));w.writeframes(x.tobytes())
            if kind=='mp3':
                compressed=src.with_suffix('.mp3')
                subprocess.run(['ffmpeg','-nostdin','-v','error','-n','-i',str(src),'-metadata','title=synthetic-test-only','-c:a','libmp3lame','-b:a','192k',str(compressed)],check=True,timeout=30);src=compressed
            full=p/f'{rate}-{ch}-{kind}-full.wav'
            subprocess.run(command(src,full),check=True,timeout=30)
            with wave.open(str(full),'rb') as w:n=w.getnframes()
            ref=inspect(full,ch,n)
            for start in (0,777):
                dest=p/f'{rate}-{ch}-{kind}-{start}.wav';subprocess.run(command(src,dest,start),check=True,timeout=30)
                pcm=inspect(dest,ch,COUNT);a=start*48*ch*2
                assert pcm==ref[a:a+COUNT*ch*2]
                cases.append({'source_rate':rate,'channels':ch,'format':kind,'start_ms':start,'frames':COUNT,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()})
            dest=p/f'{rate}-{ch}-{kind}-short.wav';subprocess.run(command(src,dest,1500),check=True,timeout=30)
            try:inspect(dest,ch,COUNT)
            except ValueError:negative+=1
            else:raise AssertionError('short accepted')
        return {'status':'SYNTHETIC_MUSIC_REFERENCE_RECIPE','format':'48kHz PCM16 preserve mono/stereo','cases':cases,'negative':negative,'real_clips':0,'ffmpeg_sha256':hashlib.sha256(pathlib.Path(shutil.which('ffmpeg')).read_bytes()).hexdigest()}
if __name__=='__main__':print(json.dumps(main(),sort_keys=True))
