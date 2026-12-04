"""Controlled MOSS-Music qualification; no external calls or SAP admission."""
import argparse,hashlib,json,time,wave
from pathlib import Path
import numpy as np
REVISION="bf0bacb6ef934296b3cea5d0dd36b2dfbf719c3a"
SOURCE_REVISION="fb6f00169c3b6d469c8c22720df949e047aad1e5"
RATE=16000
QUESTION="""Analyze the supplied audio, if present, without outside sources. Return one JSON object: audio_access (PRESENT/ABSENT/UNKNOWN), duration_sec, vocals (PRESENT/ABSENT/UNKNOWN), tempo_candidates_bpm (array of numbers), chord_candidates (array of {start_sec,end_sec,label}), structure_events (array of {start_sec,end_sec,description}), sound_sources (array of strings), confidence (HIGH/MEDIUM/LOW/UNKNOWN), limitations (array of strings). Distinguish estimates from measurements. If no audio is supplied, use ABSENT, null duration, UNKNOWN vocals and empty musical arrays. For silence, do not invent tempo, harmony or instruments. For synthetic tones, do not invent actual instrument identities. Give only supported candidates. Use English labels and numeric seconds."""
def sha(p):
    h=hashlib.sha256()
    with Path(p).open("rb") as f:
        for b in iter(lambda:f.read(8*1024**2),b""):h.update(b)
    return h.hexdigest()
def save(p,o):
    Path(p).write_text(json.dumps(o,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
def wav(p,x):
    with wave.open(str(p),"wb") as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(RATE)
        f.writeframes((np.clip(x,-.98,.98)*32767).astype("<i2").tobytes())
def fixtures(root):
    clips=root/"blind";clips.mkdir(parents=True,exist_ok=True);truth={}
    for name,bpm,notes,labels in [
        ("C01",90,[(60,64,67),(65,69,72),(67,71,74),(60,64,67)],["C:maj","F:maj","G:maj","C:maj"]),
        ("C02",140,[(57,60,64),(53,57,60),(60,64,67),(55,59,62)],["A:min","F:maj","C:maj","G:maj"])]:
        beat=60/bpm;n=round(16*beat*RATE);x=np.zeros(n)
        for k,triad in enumerate(notes):
            a,b=round(k*4*beat*RATE),round((k+1)*4*beat*RATE)
            t=np.arange(b-a)/RATE;env=np.minimum(t/.025,1)*np.minimum((t[-1]-t)/.06,1)
            for midi in triad:
                hz=440*2**((midi-69)/12)
                x[a:b]+=(.055*np.sin(2*np.pi*hz*t)+.012*np.sin(4*np.pi*hz*t))*env
        for i in range(16):
            a=round(i*beat*RATE);length=min(round(.075*RATE),n-a)
            t=np.arange(length)/RATE
            gain=(.08 if name=="C02" and i<8 else .24)*(1 if i%4==0 else .7)
            x[a:a+length]+=gain*np.exp(-t/.016)*np.sin(2*np.pi*85*t)
        f=clips/(name+".wav");wav(f,x)
        truth[name]={"duration_sec":n/RATE,"bpm":bpm,"chord_midi":notes,"chord_labels":labels,"chord_start_sec":[k*4*beat for k in range(4)],"pulse_level_change_sec":8*beat if name=="C02" else None,"vocals":"ABSENT","source":"additive synthetic tones and decaying pulses","sha256":sha(f)}
    f=clips/"C03.wav";wav(f,np.zeros(8*RATE))
    truth["C03"]={"duration_sec":8,"vocals":"ABSENT","silence":True,"sha256":sha(f)}
    save(root/"truth.private.json",truth)
    (clips/"question.txt").write_text(QUESTION+"\n",encoding="utf-8")
    print("FIXTURES_READY",[(k,v["duration_sec"]) for k,v in truth.items()],flush=True)
def run(root):
    import sys,torch,transformers,bitsandbytes
    from transformers import BitsAndBytesConfig
    w=root/"weights";receipt=json.loads((root/"weights-receipt.json").read_text())
    if receipt["revision"]!=REVISION:raise ValueError("weight revision")
    for f in receipt["files"]:
        if sha(w/f["file"])!=f["sha256"]:raise ValueError("weight drift")
    if (root/"src"/"revision.txt").read_text().strip()!=SOURCE_REVISION:raise ValueError("source revision")
    sys.path.insert(0,str(root))
    from src.modeling_moss_music import MossMusicModel
    from src.configuration_moss_music import MossMusicConfig
    from src.processing_moss_music import MossMusicProcessor,MelConfig
    if torch.cuda.get_device_capability()!=(7,0):raise ValueError("expected Volta")
    print("LOAD_START",torch.__version__,transformers.__version__,bitsandbytes.__version__,flush=True)
    start=time.monotonic()
    config=MossMusicConfig.from_pretrained(w,local_files_only=True)
    config.language_config._attn_implementation="eager";config.audio_config._attn_implementation="eager"
    quant=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type="nf4",bnb_4bit_compute_dtype=torch.float16,bnb_4bit_use_double_quant=True,llm_int8_skip_modules=["audio_encoder","audio_adapter","deepstack_audio_merger_list","lm_head"])
    from bitsandbytes.nn import Linear4bit
    model,loading_info=MossMusicModel.from_pretrained(w,config=config,torch_dtype=torch.float16,quantization_config=quant,device_map={"":0},local_files_only=True,attn_implementation="eager",output_loading_info=True)
    model.eval()
    if any(loading_info.get(k) for k in ("missing_keys","unexpected_keys","mismatched_keys","error_msgs")):
        raise RuntimeError("checkpoint loading mismatch: "+str(loading_info))
    quantized=[n for n,m in model.named_modules() if isinstance(m,Linear4bit)]
    expected={f"language_model.layers.{i}.{name}" for i in range(config.language_config.num_hidden_layers) for name in ("self_attn.q_proj","self_attn.k_proj","self_attn.v_proj","self_attn.o_proj","mlp.gate_proj","mlp.up_proj","mlp.down_proj")}
    if set(quantized)!=expected or any(m.weight.quant_state is None for m in model.modules() if isinstance(m,Linear4bit)):
        raise RuntimeError("unexpected quantized module coverage")
    for prefix in ("audio_encoder","audio_adapter","deepstack_audio_merger_list","lm_head"):
        if any(p.dtype!=torch.float16 for p in getattr(model,prefix).parameters()):
            raise RuntimeError("excluded module precision: "+prefix)
    load_details={"loading_info":loading_info,"quantized_layers":len(quantized),"excluded_modules_fp16":True}
    print("QUANTIZATION_VERIFIED",load_details,flush=True)
    processor=MossMusicProcessor.from_pretrained(w,local_files_only=True,mel_config=MelConfig(mel_dtype=torch.float16),enable_time_marker=True)
    torch.cuda.synchronize();load_s=time.monotonic()-start
    print("LOAD_DONE",load_s,torch.cuda.memory_allocated(),torch.cuda.max_memory_allocated(),flush=True)
    results=[]
    for name in ["C01","C02","C03","NO_AUDIO"]:
        f=root/"blind"/(name+".wav");audios=[]
        if name!="NO_AUDIO":
            with wave.open(str(f),"rb") as wf:
                if (wf.getframerate(),wf.getnchannels(),wf.getsampwidth())!=(RATE,1,2):raise ValueError("fixture format")
                audios=[np.frombuffer(wf.readframes(wf.getnframes()),dtype="<i2").astype(np.float32)/32768.]
        inputs=processor(text=QUESTION,audios=audios,return_tensors="pt").to("cuda:0")
        if audios:
            inputs["audio_data"]=inputs["audio_data"].to(torch.float16)
            inputs["audio_input_mask"]=inputs["input_ids"]==processor.audio_token_id
            assert inputs["audio_input_mask"].sum().item()>0
        torch.cuda.reset_peak_memory_stats();tick=time.monotonic()
        with torch.inference_mode():
            generated=model.generate(**inputs,max_new_tokens=512,do_sample=False,use_cache=True)
        torch.cuda.synchronize();length=inputs["input_ids"].shape[1]
        text=processor.decode(generated[0,length:],skip_special_tokens=True)
        row={"clip":name,"input_sha256":sha(f) if audios else None,"input_tokens":length,"generated_tokens":int(generated.shape[1]-length),"wall_s":time.monotonic()-tick,"peak_allocated_bytes":torch.cuda.max_memory_allocated(),"peak_reserved_bytes":torch.cuda.max_memory_reserved(),"raw_response":text}
        results.append(row)
        save(root/"moss-results.partial.json",{"revision":REVISION,"source_revision":SOURCE_REVISION,"quantization":"NF4 language linear; FP16 excluded audio and output modules","load_s":load_s,"load_details":load_details,"question":QUESTION,"results":results,"acceptedClaims":0})
        print("CASE_DONE",name,row["wall_s"],row["generated_tokens"],row["peak_reserved_bytes"],flush=True)
    (root/"moss-results.partial.json").replace(root/"moss-results.json")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["fixtures","run"]);p.add_argument("root",type=Path);a=p.parse_args()
    (fixtures if a.mode=="fixtures" else run)(a.root)
