"""Small text-only diagnostic: same model NF4 CUDA vs unquantized CPU reference."""
import gc,json,time,sys
from pathlib import Path
import torch
from transformers import AutoConfig,AutoProcessor,MusicFlamingoForConditionalGeneration,BitsAndBytesConfig
root=Path(__file__).resolve().parent;w=root/"weights"
mode=sys.argv[1];assert mode in ("NF4","FP32")
c=AutoConfig.from_pretrained(w,local_files_only=True)
p=AutoProcessor.from_pretrained(w,local_files_only=True)
prompt="What is the capital of France? Answer in one short sentence."
inputs=p.apply_chat_template([{"role":"user","content":[{"type":"text","text":prompt}]}],tokenize=True,add_generation_prompt=True,return_dict=True,return_tensors="pt")
kwargs={"config":c,"local_files_only":True,"attn_implementation":"eager","output_loading_info":True}
if mode=="NF4":
    kwargs.update(dtype=torch.float16,device_map={"":0},quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_compute_dtype=torch.float16,bnb_4bit_use_double_quant=True,llm_int8_skip_modules=["audio_tower","multi_modal_projector","lm_head"]))
else:
    torch.set_num_threads(4);kwargs.update(dtype=torch.float32,device_map={"":"cpu"})
tick=time.monotonic();m,info=MusicFlamingoForConditionalGeneration.from_pretrained(w,**kwargs);m.eval()
assert not any(info.get(k) for k in ("missing_keys","unexpected_keys","mismatched_keys","error_msgs"))
print("DIAG_LOADED",mode,time.monotonic()-tick,flush=True)
inputs=inputs.to(m.device)
with torch.inference_mode():
    z=m(**inputs,use_cache=False).logits[0,-1].float()
    finite=bool(torch.isfinite(z).all());vals,ids=z.topk(8)
    print("PREFILL",mode,finite,[(int(i),p.tokenizer.decode([int(i)]),float(v)) for i,v in zip(ids,vals)],flush=True)
    out=m.generate(**inputs,max_new_tokens=12,do_sample=False,use_cache=True)
    answer=p.batch_decode(out[:,inputs["input_ids"].shape[1]:],skip_special_tokens=True)[0]
    r={"mode":mode,"prompt":prompt,"finite_logits":finite,"top_tokens":[[int(i),p.tokenizer.decode([int(i)]),float(v)] for i,v in zip(ids,vals)],"answer":answer,"generated_tokens":int(out.shape[1]-inputs["input_ids"].shape[1]),"acceptedClaims":0}
print(json.dumps(r,ensure_ascii=False),flush=True)
(root/("text-diagnostic-"+mode+".json")).write_text(json.dumps(r,ensure_ascii=False,indent=2))
