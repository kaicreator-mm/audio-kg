"""Two already-pinned real songs; actual local NF4 perception, no truth admission."""
import hashlib,json,sys,time
from pathlib import Path
import torch
from transformers import BitsAndBytesConfig
from bitsandbytes.nn import Linear4bit
from src.configuration_moss_music import MossMusicConfig
from src.modeling_moss_music import MossMusicModel
from src.processing_moss_music import MossMusicProcessor,MelConfig
from src.audio_io import load_audio

root=Path(__file__).resolve().parent
base=root.parents[1]
evaluation=base/"operator/gemini-g01-g04-v2-evaluation"
manifest=json.loads((base/"a1-owner-pilot-intake/manifest.private.json").read_text())
expected=json.loads((base/"a1-owner-pilot-intake/expected.private.json").read_text())
sources=[]
for name in ("G01","G02"):
    o=json.loads((evaluation/"results"/name/"observations.json").read_text())
    a=next(x for x in manifest["audio"] if x["path"]==o["source"]["drive_path"].split("Music/MM/audio/",1)[1])
    h=expected[a["id"]]
    p=base/"operator/sap-t05-intake-2eeed70"/(h+".mp3")
    if not p.is_file():p=evaluation/"sources"/(name+".mp3")
    assert p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==h
    sources.append((name,p,h))
w=root/"weights";c=MossMusicConfig.from_pretrained(w,local_files_only=True)
c.language_config._attn_implementation="eager";c.audio_config._attn_implementation="eager"
q=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_compute_dtype=torch.float16,bnb_4bit_use_double_quant=True,llm_int8_skip_modules=["audio_encoder","audio_adapter","deepstack_audio_merger_list","lm_head"])
tick=time.monotonic()
m,info=MossMusicModel.from_pretrained(w,config=c,torch_dtype=torch.float16,quantization_config=q,device_map={"":0},local_files_only=True,attn_implementation="eager",output_loading_info=True)
m.eval()
assert not any(info.get(k) for k in ("missing_keys","unexpected_keys","mismatched_keys","error_msgs"))
assert sum(isinstance(x,Linear4bit) for x in m.modules())==252
p=MossMusicProcessor.from_pretrained(w,local_files_only=True,mel_config=MelConfig(mel_dtype=torch.float16),enable_time_marker=True)
load_s=time.monotonic()-tick
print("REAL_LOAD",load_s,flush=True)
calls=[]
def observe(module,args,kwargs):
    x=kwargs.get("input_features")
    if x is not None:calls.append({"shape":list(x.shape),"dtype":str(x.dtype)})
hook=m.audio_encoder.register_forward_pre_hook(observe,with_kwargs=True)
question="Describe the music in this audio in detail. Focus on the rhythm and tempo, harmony, vocal and instrumental sounds, arrangement changes, and distinctive musical characteristics. Give approximate times for important changes only if supported by the audio."
results=[]
with torch.inference_mode():
    for name,path,h in sources:
        audio=load_audio(str(path),sample_rate=p.config.mel_sr)
        assert 170<len(audio)/p.config.mel_sr<200
        a=p(text=question,audios=[audio],return_tensors="pt").to("cuda:0")
        a["audio_input_mask"]=a["input_ids"]==p.audio_token_id
        a["audio_data"]=a["audio_data"].to(m.dtype)
        assert int(a["audio_input_mask"].sum())>2000
        calls.clear();torch.cuda.reset_peak_memory_stats();tick=time.monotonic()
        try:
            out=m.generate(**a,max_new_tokens=384,do_sample=False,use_cache=True)
            torch.cuda.synchronize()
            n=a["input_ids"].shape[1];answer=p.decode(out[0,n:],skip_special_tokens=True)
            row={"clip":name,"input_sha256":h,"duration_sec":len(audio)/p.config.mel_sr,"audio_tokens":int(a["audio_input_mask"].sum()),"encoder_calls":calls.copy(),"generated_tokens":int(out.shape[1]-n),"wall_s":time.monotonic()-tick,"peak_allocated_bytes":torch.cuda.max_memory_allocated(),"peak_reserved_bytes":torch.cuda.max_memory_reserved(),"raw_response":answer,"status":"COMPLETED"}
        except torch.cuda.OutOfMemoryError as exc:
            row={"clip":name,"input_sha256":h,"status":"OOM","error":str(exc),"duration_sec":len(audio)/p.config.mel_sr,"audio_tokens":int(a["audio_input_mask"].sum()),"encoder_calls":calls.copy()}
        results.append(row)
        print(json.dumps({k:v for k,v in row.items() if k!="input_sha256"},ensure_ascii=False),flush=True)
        tmp=root/"real-song-results.partial.json"
        tmp.write_text(json.dumps({"format":"moss-real-song-perception/1","profile":"NF4 language/FP16 audio","question":question,"load_s":load_s,"results":results,"acceptedClaims":0},ensure_ascii=False,indent=2))
        if row["status"]!="COMPLETED":break
        del a,out
        torch.cuda.empty_cache()
hook.remove()
(root/"real-song-results.partial.json").replace(root/"real-song-results.json")
