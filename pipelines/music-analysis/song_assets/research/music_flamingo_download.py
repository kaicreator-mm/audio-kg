import hashlib,json,os,pathlib
from huggingface_hub import snapshot_download
d=pathlib.Path(__file__).resolve().parent
j=json.loads((d/"hf-model.json").read_text())
revision="6b5be086d52f65a1e204cb0faf70bf54e2741ecd"
assert j["sha"]==revision and not j["gated"]
names=["README.md","chat_template.jinja","config.json","generation_config.json","model.safetensors","processor_config.json","tokenizer.json","tokenizer_config.json","static/NVIDIA-OneWay-Noncommercial-License_22Mar2022-academic.docx"]
print("DOWNLOAD_START",revision,flush=True)
w=pathlib.Path(snapshot_download(repo_id="nvidia/music-flamingo-2601-hf",revision=revision,local_dir=d/"weights",allow_patterns=names,max_workers=4))
metadata={s["rfilename"]:s for s in j["siblings"]}
rows=[]
for name in names:
    p=w/name
    f=metadata[name]
    assert p.stat().st_size==f["size"],name
    h=hashlib.sha256();git=hashlib.sha1(b"blob "+str(f["size"]).encode()+b"\0")
    with p.open("rb") as stream:
        for chunk in iter(lambda:stream.read(8*1024**2),b""):h.update(chunk);git.update(chunk)
    if f.get("lfs"):assert h.hexdigest()==f["lfs"]["sha256"],name
    else:assert git.hexdigest()==f["blobId"],name
    rows.append({"file":name,"bytes":f["size"],"sha256":h.hexdigest()})
    print("VERIFIED",name,f["size"],flush=True)
assert next(r["bytes"] for r in rows if r["file"]=="model.safetensors")==16534531504
p=d/"weights-receipt.json";tmp=d/"weights-receipt.tmp.json"
tmp.write_text(json.dumps({"revision":revision,"files":rows},indent=2))
os.replace(tmp,p)
print("DOWNLOAD_COMPLETE",hashlib.sha256(p.read_bytes()).hexdigest(),flush=True)
