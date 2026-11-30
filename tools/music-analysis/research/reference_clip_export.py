"""Offline verified clip exporter; caller owns source acquisition/authority/lock.
No remote access, no model inference. Never publish real audio outside private scope.
"""
import hashlib,json,os,pathlib,stat,subprocess,tempfile,wave
from clip_music_probe import RATE,COUNT,command,inspect
from paired_contracts import check,digest
P=pathlib.Path
FFMPEG_SHA='bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def export(items,output,ffmpeg,ffprobe,guard=lambda:None):
    """Exact input identities, opaque units, one decode per source, private atomic bundle."""
    check(1<=len(items)<=11 and output.parent.is_dir() and output.parent.stat().st_mode&0o077==0 and not output.exists() and not output.is_symlink(),'private fresh output')
    check(sha(ffmpeg)==FFMPEG_SHA,'FFmpeg pin drift')
    ids=set();contents=set()
    for item in items:
        check(set(item)=={'source','content_sha','units'} and digest(item['content_sha']) and item['content_sha'] not in contents,'source contract')
        contents.add(item['content_sha'])
        p=P(item['source'])
        check(stat.S_ISREG(p.lstat().st_mode) and 0<p.stat().st_size<=64*1024**2,'source size/type')
        check(sha(p)==item['content_sha'],'source content drift')
        check(len(item['units'])==4,'exact four units')
        last=0
        for u in item['units']:
            check(set(u)=={'unit','start_ms','end_ms'} and digest(u['unit']) and u['unit'] not in ids,'opaque identity')
            a,b=u['start_ms'],u['end_ms']
            check(type(a) is int and type(b) is int and last<=a<b<=600000 and b-a==20000,'interval contract')
            last=b;ids.add(u['unit'])
    with tempfile.TemporaryDirectory(prefix='clip-export-',dir=output.parent) as td:
        t=P(td);bundle=t/'bundle';bundle.mkdir(mode=0o700);blind=bundle/'clips';blind.mkdir(mode=0o700)
        receipts=[]
        for item in items:
            guard();src=P(item['source']);before=sha(src);check(before==item['content_sha'],'source drift')
            q=subprocess.run([str(ffprobe),'-v','error','-select_streams','a:0','-show_entries','stream=channels:format=duration','-of','json',str(src)],capture_output=True,check=True,timeout=30)
            meta=json.loads(q.stdout)
            check(len(meta['streams'])==1 and meta['streams'][0]['channels'] in (1,2) and 80<=float(meta['format']['duration'])<=600,'source duration/channels')
            ch=meta['streams'][0]['channels']
            with tempfile.TemporaryDirectory(dir=t,prefix='decoded-') as scratch:
                full=P(scratch)/'decoded.wav';cmd=command(src,full);cmd[0]=str(ffmpeg)
                subprocess.run(cmd,capture_output=True,check=True,timeout=120)
                with wave.open(str(full),'rb') as w:
                    n=w.getnframes()
                    check(80*RATE<=n<=600*RATE and w.getnchannels()==ch and w.getframerate()==RATE and w.getsampwidth()==2,'decoded extent')
                    for unit in item['units']:
                        guard();start=unit['start_ms']*48
                        check(start+COUNT<=n,'clip outside decoded audio')
                        w.setpos(start);pcm=w.readframes(COUNT)
                        dest=blind/(unit['unit']+'.wav')
                        with wave.open(str(dest),'wb') as out:
                            out.setparams((ch,2,RATE,COUNT,'NONE',''));out.writeframes(pcm)
                        check(inspect(dest,ch,COUNT)==pcm,'clip sample mismatch')
                        receipts.append({'unit':unit['unit'],'sha256':sha(dest),'channels':ch,'sample_rate':RATE,'frames':COUNT})
            check(sha(src)==before,'source changed during decode')
        guard();check(sha(ffmpeg)==FFMPEG_SHA,'FFmpeg changed')
        check(len(receipts)==len(ids)==len(list(blind.iterdir())) and {p.stem for p in blind.iterdir()}==ids,'exact clip output')
        # Contains no content map or predicted labels; caller binds separate private source/version/authority receipts.
        with (bundle/'clip-bytes.private.json').open('x') as f:json.dump({'status':'CLIP_BYTES_VERIFIED_NOT_REFERENCE_TRUTH','clips':sorted(receipts,key=lambda x:x['unit']),'acceptedClaims':0},f,sort_keys=True)
        check(not output.exists() and not output.is_symlink(),'output appeared')
        bundle.rename(output)
    return sha(output/'clip-bytes.private.json')
