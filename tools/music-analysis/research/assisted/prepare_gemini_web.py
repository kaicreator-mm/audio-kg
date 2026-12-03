"""Private web handoff for 32 development WAVs, no predictions in Drive batch."""
import argparse,hashlib,json,os,pathlib,shutil
from collect_human_returns import resolve_context
from assisted_reference import require,valid_value
from build_human_package import sha
P=pathlib.Path
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2),encoding='utf8')
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser();p.add_argument('--root',type=P,required=True);p.add_argument('--scope',type=P,required=True);p.add_argument('--scope-pin',required=True);p.add_argument('--out',type=P,required=True);p.add_argument('--prompt',type=P,required=True);a=p.parse_args()
    require(a.out.parent.stat().st_mode&0o077==0 and not a.out.exists(),'fresh private output')
    scope,rows,_=resolve_context(a.root,a.scope,a.scope_pin)
    a.out.mkdir(mode=0o700);pub=a.out/'drive';pub.mkdir(mode=0o700);mapping=[]
    for i,u in enumerate(scope['units'],1):
        batch=f'B{(i-1)//8+1:02d}';name=f'G{i:02d}.wav';d=pub/batch;d.mkdir(mode=0o700,exist_ok=True)
        m=rows[u];source=a.root/'operator/reference-clips-204/clips'/m['filename'];dest=d/name;shutil.copyfile(source,dest)
        require(sha(dest)==m['clip_sha256'],'copied WAV hash')
        mapping.append(dict(batch=batch,filename=name,unit=u,clip_sha256=m['clip_sha256']))
    for i in range(1,5):
        batch=f'B{i:02d}';files=[x['filename'] for x in mapping if x['batch']==batch];require(len(files)==8,'batch size')
        (pub/batch/'TASK.txt').write_text('Batch: '+batch+'\nExpected files: '+', '.join(files)+'\nEach file: 20 seconds. Independent direct audio analysis only.\n\n'+a.prompt.read_text(encoding='utf8'),encoding='utf8')
    write(a.out/'alias-map.private.json',dict(format='gemini-web-alias/1',scope_sha256=a.scope_pin,units=mapping,acceptedClaims=0))
    files=list(pub.rglob('*'));require(len([f for f in files if f.suffix=='.wav'])==32 and len([f for f in files if f.name=='TASK.txt'])==4,'delivery scope')
    print(json.dumps(dict(status='GEMINI_WEB_INPUTS_READY',batches=4,clips=32,task_files=4,alias_map_sha256=sha(a.out/'alias-map.private.json'),blind_clips=0,prediction_files=0,acceptedClaims=0)))
if __name__=='__main__':main()
