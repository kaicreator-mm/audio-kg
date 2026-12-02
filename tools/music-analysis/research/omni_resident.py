"""Prospective resident Omni adapter derived from workers.py blob ff7e88dc.
No dispatch entrypoint or automatic model download. Actual GPU load requires
an independently admitted synthetic-only plan and pinned deployed worker.
Do not call load on an active GPU batch without applicable authorization.
"""
import hashlib,json,os,pathlib,tempfile,importlib.metadata as md
P=pathlib.Path
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):
    h=hashlib.sha256()
    with P(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def local_card(cache):
    return 'name: mm_local_tokenizer\ntokenizer_family: char_tokenizer\ntokenizer: '+json.dumps((cache/'omniASR_tokenizer_written_v2.model').as_uri())+'\n---\nname: mm_local_ctc\nmodel_family: wav2vec2_asr\nmodel_arch: 1b_v2\ncheckpoint: '+json.dumps((cache/'omniASR-CTC-1B-v2.pt').as_uri())+'\ntokenizer_ref: mm_local_tokenizer\n'
def verify_assets(root,expected_receipt):
    root=P(root).resolve()
    raw=(root/'omni-receipt.json').read_bytes()
    require(hashlib.sha256(raw).hexdigest()==expected_receipt,'receipt drift')
    r=json.loads(raw);card='omniASR_CTC_1B_v2'
    if r['model_card']!=card or r['device']!='cuda' or r['dtype']!='float16' or r.get('upstream_commit')!='81f51e224ce9e74b02cc2a3eaf21b2d91d743455':raise ValueError('wrong profile')
    cache=(root/'cache').resolve()
    for item in r['files']:
        p=(cache/item['path']).resolve()
        if not p.is_relative_to(cache) or sha(p)!=item['sha256']:raise ValueError('asset drift')
    if {i['path'] for i in r['files']}!={'omniASR-CTC-1B-v2.pt','omniASR_tokenizer_written_v2.model'} or len(r['files'])!=2 or not {'torch','fairseq2','fairseq2n','omnilingual_asr','torchaudio','soundfile'}<=set(r['packages']) or any(md.version(k)!=v for k,v in r['packages'].items()):raise ValueError('runtime drift')
    assets=root/'asset-cards'
    require((assets/'local.yaml').is_file() and (assets/'local.yaml').read_text()==local_card(cache),'qualified local card missing or drift')
    return r
def load_omni(root,expected_receipt):
    """Only one model per externally supervised and authorized batch."""
    root=P(root).resolve()
    verify_assets(root,expected_receipt)
    os.environ['FAIRSEQ2_USER_ASSET_DIR']=str(root/'asset-cards')
    os.environ['FAIRSEQ2_CACHE_DIR']=str(root/'fairseq-cache')
    from workers import check_gpu
    torch=check_gpu()
    from omnilingual_asr.models.inference.pipeline import ASRInferencePipeline
    pipeline=ASRInferencePipeline(model_card='mm_local_ctc',device='cuda',dtype=torch.float16)
    verify_assets(root,expected_receipt)
    return pipeline
def infer(p,sf,src,dst,target,expected_input,max_seconds=120):
    """Preserve the original chunk algorithm; bounded predecoded WAV only.
    p and sf are injected for offline tests. No reference/knowledge admission.
    The 20 s chunk loop is unchanged at any duration; only the input cap scales.
    """
    src=P(src);dst=P(dst);card='omniASR_CTC_1B_v2'
    # The cap is the decoded frame count (checked below), not a byte count: a transcoded WAV
    # carries a longer header than the bare 44 bytes, and a byte bound derived from the
    # duration refused an input of exactly the cap (2026-12-02).
    require(src.is_file() and not src.is_symlink() and sha(src)==expected_input,'input pin')
    require(dst.parent.is_dir() and dst.parent.stat().st_mode&0o077==0,'private scratch')
    # input predecoded into 16k mono PCM. Non-overlapping 20s slices, no fake word timing.
    seg=[]
    with sf.SoundFile(src) as f:
        if f.samplerate!=16000 or f.channels!=1 or f.subtype!='PCM_16' or not 8000<=f.frames<=max_seconds*16000:raise ValueError('omni input format')
        expected_frames=f.frames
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
    require(i==expected_frames,'decoded frame drift')
    require(sha(src)==expected_input,'input drift')
    return {'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','language':'UNCONDITIONED','target_language':target,'model':card,'time_kind':'input_chunk_only','segments':seg}

