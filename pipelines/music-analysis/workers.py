"""GPU subprocess entry. Local pinned assets after qualification; never CPU fallback."""
import argparse,json,os,pathlib,sys,hashlib,tempfile,importlib.metadata as md
import language_profile as lp
P=pathlib.Path

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def check_gpu():
    import torch
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1 or torch.cuda.get_device_capability(0)!=(7,0) or 'sm_70' not in torch.cuda.get_arch_list():raise RuntimeError('VOLTA_UNAVAILABLE')
    torch.backends.cuda.enable_flash_sdp(False);torch.backends.cuda.enable_mem_efficient_sdp(False)
    x=torch.ones((16,16),device='cuda',dtype=torch.float16)
    if (x@x).mean().item()!=16:raise RuntimeError('FP16_KERNEL_FAILED')
    return torch

def separate(root,src,dst):
    # Reuse existing model receipt verifier and environment, never arbitrary model.
    sys.path.insert(0,str(root));from gpu_pipeline import verify_models
    verify_models(root);check_gpu();os.environ['TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD']='1'
    import demucs.separate
    demucs.separate.main(['--repo',str(root/'models'),'-n','955717e8','-d','cuda','--segment','5','--shifts','0','-j','0','-o',str(dst),str(src)])

def whisper(root,src,dst,language):
    code=lp.LANGUAGES[language][0]
    sys.path.insert(0,str(root));from gpu_pipeline import verify_models
    verify_models(root);check_gpu();import whisper
    model=whisper.load_model(str(root/'models'/'large-v3.pt'),device='cuda')
    x=model.transcribe(str(src),language=code,task='transcribe',fp16=True,temperature=0.0,condition_on_previous_text=False,verbose=None,word_timestamps=False)
    return {'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','language':x['language'],'model':'whisper-large-v3','time_kind':'decoder_segment_candidate','segments':[{k:s[k] for k in ('start','end','text','avg_logprob','no_speech_prob','compression_ratio')} for s in x['segments']]}

def omni(root,src,dst,language):
    target=lp.LANGUAGES[language][1]
    # Qualified official fairseq2 cache and package receipt must exist. No implicit model download.
    r=json.loads((root/'omni-receipt.json').read_text());card='omniASR_CTC_1B_v2'
    if r['model_card']!=card or r['device']!='cuda' or r['dtype']!='float16' or r.get('upstream_commit')!='81f51e224ce9e74b02cc2a3eaf21b2d91d743455':raise ValueError('wrong profile')
    cache=(root/'cache').resolve()
    for item in r['files']:
        p=(cache/item['path']).resolve()
        if not p.is_relative_to(cache) or sha(p)!=item['sha256']:raise ValueError('asset drift')
    if {i['path'] for i in r['files']}!={'omniASR-CTC-1B-v2.pt','omniASR_tokenizer_written_v2.model'} or len(r['files'])!=2 or not {'torch','fairseq2','fairseq2n','omnilingual_asr','torchaudio','soundfile'}<=set(r['packages']) or any(md.version(k)!=v for k,v in r['packages'].items()):raise ValueError('runtime drift')
    # Use explicit local card and tokenizer; avoid relying on first-use remote downloads.
    assets=root/'asset-cards'; assets.mkdir(exist_ok=True)
    (assets/'local.yaml').write_text('name: mm_local_tokenizer\ntokenizer_family: char_tokenizer\ntokenizer: '+json.dumps((cache/'omniASR_tokenizer_written_v2.model').as_uri())+'\n---\nname: mm_local_ctc\nmodel_family: wav2vec2_asr\nmodel_arch: 1b_v2\ncheckpoint: '+json.dumps((cache/'omniASR-CTC-1B-v2.pt').as_uri())+'\ntokenizer_ref: mm_local_tokenizer\n')
    os.environ['FAIRSEQ2_USER_ASSET_DIR']=str(assets)
    os.environ['FAIRSEQ2_CACHE_DIR']=str(root/'fairseq-cache')
    torch=check_gpu();from omnilingual_asr.models.inference.pipeline import ASRInferencePipeline
    import soundfile as sf
    p=ASRInferencePipeline(model_card='mm_local_ctc',device='cuda',dtype=torch.float16)
    # input predecoded into 16k mono PCM. Non-overlapping 20s slices, no fake word timing.
    seg=[]
    with sf.SoundFile(src) as f:
        if f.samplerate!=16000 or f.channels!=1:raise ValueError('omni input format')
        i=0
        while True:
            arr=f.read(320000,dtype='float32');n=len(arr)
            if not n:break
            # Avoid implausible decode on very short/silent chunks. Retain the gap explicitly.
            if n>=1600 and float((arr**2).mean())>=1e-8:
                with tempfile.TemporaryDirectory(dir=dst.parent) as td:
                    chunk=P(td)/'segment.wav';sf.write(chunk,arr,16000,subtype='PCM_16')
                    val=p.transcribe([str(chunk)],batch_size=1)
                if len(val)!=1 or not isinstance(val[0],str):raise ValueError('invalid model result')
                seg.append({'start':i/16000,'end':(i+n)/16000,'text':val[0]})
            else:seg.append({'start':i/16000,'end':(i+n)/16000,'text':'','status':'SKIPPED_SHORT_OR_SILENT'})
            i+=n
    return {'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','language':'UNCONDITIONED','target_language':target,'model':card,'time_kind':'input_chunk_only','segments':seg}

def main():
    a=argparse.ArgumentParser();a.add_argument('action',choices=['separate','whisper','omni']);a.add_argument('root',type=P);a.add_argument('src',type=P);a.add_argument('dst',type=P);a.add_argument('--language',required=True,choices=lp.LANGUAGES);x=a.parse_args()
    if x.action=='separate':separate(x.root,x.src,x.dst);return
    result=whisper(x.root,x.src,x.dst,x.language) if x.action=='whisper' else omni(x.root,x.src,x.dst,x.language)
    x.dst.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False))
if __name__=='__main__':main()
