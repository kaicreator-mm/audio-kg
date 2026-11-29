#!/usr/bin/env python3
"""One GPU stage per subprocess. Trusted official weights only, never untrusted checkpoints."""
import sys, json, os, pathlib, subprocess
from gpu_pipeline import verify_models

def main():
    action,root,src,dst=sys.argv[1:];root=pathlib.Path(root);verify_models(root)
    import torch
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1 or torch.cuda.get_device_capability(0)!=(7,0):raise RuntimeError('required Volta CUDA missing')
    if 'sm_70' not in torch.cuda.get_arch_list():raise RuntimeError('sm70 kernel missing')
    # A real kernel check, not just library import.
    assert (torch.ones(4,device='cuda')*2).sum().item()==8
    torch.backends.cuda.enable_flash_sdp(False);torch.backends.cuda.enable_mem_efficient_sdp(False)
    if action=='separate':
        # Demucs legacy official serialized model includes Python objects. Only this
        # verified provider checkpoint is accepted; no other model path or input.
        os.environ['TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD']='1'
        import demucs.separate
        demucs.separate.main(['--repo',str(root/'models'),'-n','955717e8','-d','cuda','--two-stems','vocals','--segment','5','--shifts','0','-j','0','-o',dst,src])
    elif action=='transcribe':
        import whisper
        model=whisper.load_model(str(root/'models'/'large-v3.pt'),device='cuda')
        x=model.transcribe(src,language='my',task='transcribe',fp16=True,temperature=0.0,condition_on_previous_text=False,verbose=None,word_timestamps=False)
        segments=[{k:s[k] for k in ('start','end','text','avg_logprob','no_speech_prob','compression_ratio')} for s in x['segments']]
        pathlib.Path(dst).write_text(json.dumps({'language':x['language'],'status':'UNVERIFIED_SINGING_ASR_CANDIDATE','segments':segments},ensure_ascii=False,allow_nan=False))
    else:raise ValueError('unknown stage')
if __name__=='__main__':main()
