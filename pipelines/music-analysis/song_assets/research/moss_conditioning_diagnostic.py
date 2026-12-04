"""Diagnose trained MOSS audio conditioning after controlled JSON abstentions."""
import json,time,sys
from pathlib import Path
import torch
from transformers import BitsAndBytesConfig
from src.configuration_moss_music import MossMusicConfig
from src.modeling_moss_music import MossMusicModel
from src.processing_moss_music import MossMusicProcessor,MelConfig
from src.audio_io import load_audio
from bitsandbytes.nn import Linear4bit

root=Path(__file__).resolve().parent
w=root/"weights"
c=MossMusicConfig.from_pretrained(w,local_files_only=True)
c.language_config._attn_implementation="eager";c.audio_config._attn_implementation="eager"
q=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_compute_dtype=torch.float16,bnb_4bit_use_double_quant=True,llm_int8_skip_modules=["audio_encoder","audio_adapter","deepstack_audio_merger_list","lm_head"])
tick=time.monotonic()
m,info=MossMusicModel.from_pretrained(w,config=c,torch_dtype=torch.float16,quantization_config=q,device_map={"":0},local_files_only=True,attn_implementation="eager",output_loading_info=True)
m.eval()
assert not any(info.get(k) for k in ("missing_keys","unexpected_keys","mismatched_keys","error_msgs"))
assert sum(isinstance(x,Linear4bit) for x in m.modules())==252
p=MossMusicProcessor.from_pretrained(w,local_files_only=True,mel_config=MelConfig(mel_dtype=torch.float16),enable_time_marker=True)
print("DIAG_LOADED",time.monotonic()-tick,flush=True)
records=[]
enc_calls=[]
def observe(module,args,kwargs):
    x=kwargs.get("input_features")
    if x is not None:enc_calls.append({"shape":list(x.shape),"dtype":str(x.dtype),"finite":bool(torch.isfinite(x).all().item())})
handle=m.audio_encoder.register_forward_pre_hook(observe,with_kwargs=True)
def inputs(name,question):
    aud=[] if name=="NO_AUDIO" else [load_audio(str(root/"blind"/(name+".wav")),sample_rate=p.config.mel_sr)]
    x=p(text=question,audios=aud,return_tensors="pt").to("cuda:0")
    x["audio_input_mask"]=x["input_ids"]==p.audio_token_id
    if aud:x["audio_data"]=x["audio_data"].to(m.dtype)
    return x
question="Describe the sounds and musical characteristics of the provided audio."
def save():
    (root/"conditioning-diagnostic.private.json").write_text(json.dumps({"scope":"actual trained NF4 model; diagnostic follow-up after JSON rejection, not matched blind benchmark","records":records,"acceptedClaims":0},indent=2,ensure_ascii=False))
with torch.inference_mode():
    # Same prompt, identical token geometry, same input audio shape. Compare
    # actual conditioned prefill logits after replacing real waveform with zero.
    a=inputs("C01",question);sil=p(text=question,audios=[load_audio(str(root/"blind/C01.wav"),sample_rate=p.config.mel_sr)*0],return_tensors="pt").to("cuda:0")
    sil["audio_input_mask"]=sil["input_ids"]==p.audio_token_id;sil["audio_data"]=sil["audio_data"].to(m.dtype)
    assert torch.equal(a["input_ids"],sil["input_ids"])
    z=[]
    for x in (a,sil):
        enc_calls.clear()
        e,deep=m.get_audio_features(x["audio_data"],x["audio_data_seqlens"])
        assert torch.isfinite(e).all() and all(torch.isfinite(t).all() for t in deep)
        log=m(**x,use_cache=False).logits[0,-1].float()
        assert torch.isfinite(log).all()
        z.append((e.float(),log,enc_calls.copy()))
    r={"test":"same_geometry_real_vs_zero","audio_tokens":int(a["audio_input_mask"].sum()),"mel_abs_difference_mean":float((a["audio_data"].float()-sil["audio_data"].float()).abs().mean()),"embedding_abs_difference_mean":float((z[0][0]-z[1][0]).abs().mean()),"prefill_logit_abs_difference_mean":float((z[0][1]-z[1][1]).abs().mean()),"prefill_logit_max_difference":float((z[0][1]-z[1][1]).abs().max()),"encoder_calls":[z[0][2],z[1][2]]}
    records.append(r);print(json.dumps(r),flush=True);save()
    del a,sil,z,e,deep,log
    for name,question in [("C01",question),("C02",question),("C03",question),("C01","What is the chord progression of this music?"),("NO_AUDIO",question)]:
        enc_calls.clear()
        a=inputs(name,question)
        tick=time.monotonic()
        torch.cuda.reset_peak_memory_stats()
        out=m.generate(**a,max_new_tokens=160,do_sample=False,use_cache=True)
        torch.cuda.synchronize()
        n=a["input_ids"].shape[1];text=p.decode(out[0,n:],skip_special_tokens=True)
        r={"clip":name,"question":question,"audio_tokens":int(a["audio_input_mask"].sum()),"encoder_calls":enc_calls.copy(),"generated_tokens":int(out.shape[1]-n),"wall_s":time.monotonic()-tick,"peak_reserved_bytes":torch.cuda.max_memory_reserved(),"response":text}
        records.append(r);print(json.dumps(r,ensure_ascii=False),flush=True);save()
handle.remove()
