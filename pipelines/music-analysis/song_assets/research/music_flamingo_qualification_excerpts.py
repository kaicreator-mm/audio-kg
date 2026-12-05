"""Final general music model trial; matched controls and pinned real songs."""
import hashlib,json,time
from pathlib import Path
import torch
from transformers import AutoConfig,AutoProcessor,MusicFlamingoForConditionalGeneration,BitsAndBytesConfig
from bitsandbytes.nn import Linear4bit
root=Path(__file__).resolve().parent
base=root.parents[1];w=root/"weights";moss=root.parent/"moss-music-qualification-v1"
assert torch.cuda.get_device_capability()==(7,0)
assert hashlib.sha256((root/"weights-receipt.json").read_bytes()).hexdigest()=="2da18275d0f377b900071d0a09b6b2b1338e2a2f32a7cc9e11d76f83b428d646"
receipt=json.loads((root/"weights-receipt.json").read_text())
assert receipt["revision"]=="6b5be086d52f65a1e204cb0faf70bf54e2741ecd"
assert all((w/z["file"]).stat().st_size==z["bytes"] for z in receipt["files"])
question=(moss/"blind/question.txt").read_text().strip()
# Use the exact question retained by the previous matched run, not a rewritten prompt.
prior=json.loads((moss/"moss-results.json").read_text())
question=prior["question"]
c=AutoConfig.from_pretrained(w,local_files_only=True)
q=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_compute_dtype=torch.float32,bnb_4bit_use_double_quant=True,llm_int8_skip_modules=["audio_tower","multi_modal_projector","lm_head"])
tick=time.monotonic()
model,info=MusicFlamingoForConditionalGeneration.from_pretrained(w,config=c,dtype=torch.float32,quantization_config=q,device_map={"":0},local_files_only=True,attn_implementation="eager",output_loading_info=True)
model.eval()
assert not any(info.get(k) for k in ("missing_keys","unexpected_keys","mismatched_keys","error_msgs")),info
quant=[n for n,m in model.named_modules() if isinstance(m,Linear4bit)]
assert len(quant)==196 and all(n.startswith("language_model.model.") for n in quant),quant
assert all(m.weight.quant_state is not None for m in model.modules() if isinstance(m,Linear4bit))
for name,m in model.named_modules():
    if isinstance(m,torch.nn.Linear) and not isinstance(m,Linear4bit):
        assert m.weight.dtype==torch.float32,(name,m.weight.dtype)
processor=AutoProcessor.from_pretrained(w,local_files_only=True)
load={"wall_s":time.monotonic()-tick,"quantized_layers":len(quant),"peak_allocated_bytes":torch.cuda.max_memory_allocated(),"peak_reserved_bytes":torch.cuda.max_memory_reserved(),"loading_info":info}
load=json.loads(json.dumps(load,default=lambda v:sorted(v) if isinstance(v,set) else str(v)))
print("LOAD_DONE",json.dumps(load),flush=True)
calls=[]
def observe(mod,args,kwargs):
    calls.append({"input_shapes":[list(v.shape) for v in args if torch.is_tensor(v)]+[list(v.shape) for v in kwargs.values() if torch.is_tensor(v)]})
tower=next(m for n,m in model.named_modules() if n=="audio_tower")
hook=tower.register_forward_pre_hook(observe,with_kwargs=True)
results=[]
control_prompt="What is the capital of France? Answer in one short sentence."
control=processor.apply_chat_template([{"role":"user","content":[{"type":"text","text":control_prompt}]}],tokenize=True,add_generation_prompt=True,return_dict=True,return_tensors="pt").to(model.device)
with torch.inference_mode():
    logits=model(**control,use_cache=False).logits[0,-1]
    finite=bool(torch.isfinite(logits).all())
    print("FP32_TEXT_FINITE",finite,flush=True)
    assert finite
    pred=model.generate(**control,max_new_tokens=12,do_sample=False,use_cache=True)
    answer=processor.batch_decode(pred[:,control["input_ids"].shape[1]:],skip_special_tokens=True)[0]
    print("FP32_TEXT_ANSWER",answer,flush=True)
    assert "paris" in answer.lower()
del control,logits,pred
torch.cuda.empty_cache()
def run(name,path,prompt,cap,phase):
    content=[{"type":"text","text":prompt}]
    if path is not None:content.append({"type":"audio","path":str(path)})
    inputs=processor.apply_chat_template([{"role":"user","content":content}],tokenize=True,add_generation_prompt=True,return_dict=True,return_tensors="pt").to(model.device)
    if "input_features" in inputs:inputs["input_features"]=inputs["input_features"].to(torch.float32)
    num=int((inputs["input_ids"]==c.audio_token_id).sum())
    assert (num>0)==(path is not None),(name,num)
    calls.clear();torch.cuda.reset_peak_memory_stats();tick=time.monotonic()
    with torch.inference_mode():
        z=model(**inputs,use_cache=False).logits[0,-1]
        assert bool(torch.isfinite(z).all()),("NONFINITE_PREFILL",name)
        del z
        calls.clear()
        out=model.generate(**inputs,max_new_tokens=cap,do_sample=False,use_cache=True)
    torch.cuda.synchronize()
    n=inputs["input_ids"].shape[1];tokens=int(out.shape[1]-n)
    assert bool(calls)==(path is not None),(name,calls)
    row={"clip":name,"phase":phase,"audio_tokens":num,"encoder_calls":calls.copy(),"generated_tokens":tokens,"truncated":tokens>=cap,"wall_s":time.monotonic()-tick,"peak_allocated_bytes":torch.cuda.max_memory_allocated(),"peak_reserved_bytes":torch.cuda.max_memory_reserved(),"raw_response":processor.batch_decode(out[:,n:],skip_special_tokens=True)[0]}
    if path is not None:row["input_sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
    results.append(row);print("CASE_DONE",json.dumps(row,ensure_ascii=False),flush=True)
    tmp=root/"results-excerpts.partial.tmp";tmp.write_text(json.dumps({"format":"audio-kg-music-flamingo-qualification/1","question":question,"load":load,"results":results,"acceptedClaims":0},ensure_ascii=False,indent=2));tmp.replace(root/"results-excerpts.partial.json")
    del inputs,out;torch.cuda.empty_cache()
# Real bounded excerpt diagnostic; not whole-song analysis or matched Gemini scoring.
import subprocess
evaluation=base/"operator/gemini-g01-g04-v2-evaluation"
manifest=json.loads((base/"a1-owner-pilot-intake/manifest.private.json").read_text())
expected=json.loads((base/"a1-owner-pilot-intake/expected.private.json").read_text())
old=json.loads((moss/"real-song-results.json").read_text())
prompt="Describe the audible music in this clip in detail: rhythm and tempo, harmony, vocal and instrumental sounds, arrangement changes and distinctive characteristics. Give approximate times relative to the clip only when supported by the audio."
for name,start in (("G01",90),("G02",40)):
    o=json.loads((evaluation/"results"/name/"observations.json").read_text())
    a=next(x for x in manifest["audio"] if x["path"]==o["source"]["drive_path"].split("Music/MM/audio/",1)[1])
    h=expected[a["id"]]
    path=base/"operator/sap-t05-intake-2eeed70"/(h+".mp3")
    if not path.is_file():path=evaluation/"sources"/(name+".mp3")
    assert hashlib.sha256(path.read_bytes()).hexdigest()==h==next(x["input_sha256"] for x in old["results"] if x["clip"]==name)
    excerpt=root/(name+"-excerpt-"+str(start)+".wav")
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-n","-i",str(path),"-ss",str(start),"-t","30","-ac","1","-ar","16000","-c:a","pcm_s16le",str(excerpt)],check=True)
    import wave
    with wave.open(str(excerpt),"rb") as f:assert f.getnframes()==480000 and f.getframerate()==16000
    run(name,excerpt,prompt,384,"REAL_EXCERPT")
    results[-1].update({"source_sha256":h,"start_sec":start,"end_sec":start+30,"prompt":prompt})
hook.remove()
tmp=root/"results-excerpts.partial.json"
tmp.write_text(json.dumps({"format":"audio-kg-music-flamingo-excerpts/1","load":load,"results":results,"acceptedClaims":0},ensure_ascii=False,indent=2))
tmp.replace(root/"results-excerpts.json")
