"""P07 read-only reuse of #235 independently accepted local ASR observations.
Run on original authorized worker only. Never export text/audio, invoke model,
load weights, authorize training, or interpret decoder output as lyric truth.
"""
import collections,hashlib,json,pathlib,sys,unicodedata,copy
P=pathlib.Path
CONTRACT="f8669f6a567d519ae8812f1f46398fc3ebbbf976a26fb573ed7df61880a2d874"
CONTINUATION="ede27341dd074870ca31925c29d8e6a778e634028ecc1b6f416256d09f44bef1"
INPUT="346bf0a0ad804fceb955622ab9fc218bc5a57de72f701c744e2317f339246f72"
SCOPE="756c421291fdb649a670445d959598d4dc5c53af3d17e7e4f707ef8ee52a2f35"
BUNDLE="3cd15753ac31568ca91e12b6671a51c86b882e4f71feaecf5cdaf8f3c10edd76"
PINS={"omni":("fd06425ad5fc7cc9450f50211d444f5c24d859db562f27821f051a6fc27fb8e9","3be9d7d03517a55f414dd3f0c268a966d01c20f7f9864d935f93f17ffa9ee7ec"),
      "whisper":("82222cc172c9bbdbf2dea23694899f891db5c5db847db266d826a00c6433a0dd","04e4c24ab851de853937e4f697b5ab4720d0b23cd39b746efef1000ee2835882")}
MODEL={"omni":("omniASR_CTC_1B_v2","input_chunk_only","f636c98f8f83ce2ed7b3b2f6ce240ca3a2e35511ae04d98f5fd9308231d8fe40"),
       "whisper":("whisper-large-v3","decoder_segment_candidate","8960ce3107a4ab496175c819f958767f1a1efa7e61d5696900c5f76f02c73b6d")}
def need(v,m):
    if not v:raise ValueError(m)
def sha(p):
    with P(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def load(p,pin):
    need(sha(p)==pin,"retained object drift");return json.loads(P(p).read_bytes())
def check_row(backend,x,y,z,m,project):
    need(x["unit"]==y["unit"]==z["unit"]==m["unit"] and x["clip_sha256"]==y["clip_sha256"]==z["clip_sha256"]==m["clip_sha256"] and y["pcm_sha256"]==z["pcm_sha256"],"source/PCM binding")
    raw=y["raw"];model,time_kind,_=MODEL[backend]
    need(raw["status"]=="UNVERIFIED_SINGING_ASR_CANDIDATE" and raw["model"]==model and raw["time_kind"]==time_kind,"model/granularity binding")
    if backend=="omni":need(raw["language"]=="UNCONDITIONED" and raw["target_language"]=="mya_Mymr","Omni context")
    else:need(raw["language"]=="my","Whisper context")
    val,status=project(raw)
    need(val==x["value"] and status==y["projection_status"],"candidate projection")
    return status
def run(base):
    k=load(base/"continuation-47f318e/contract.private.json",CONTINUATION)
    c=load(k["original_contract"],CONTRACT);need(k["original_contract_sha256"]==CONTRACT and c["input_sha256"]==INPUT and c["scope_sha256"]==SCOPE,"execution contract")
    code=P(c["code_dir"])
    for n,h in c["sources"].items():need(sha(code/n)==h,"historical source drift")
    sys.path.insert(0,str(code))
    from local_lyrics_candidates import project,pcm
    need(P(sys.modules["local_lyrics_candidates"].__file__).resolve()==(code/"local_lyrics_candidates.py").resolve(),"exact projection import")
    root=P(c["root"]);manifest=load(root/"operator/reference-clips-204/blind-manifest.private.json",c["manifest_sha256"])
    scope=load(c["scope"],SCOPE);inp=load(P(c["inputs"])/"inputs.private.json",INPUT)
    units=scope["units"];m={x["unit"]:x for x in manifest["units"]}
    need(len(units)==len(set(units))==32 and [z["unit"] for z in inp["units"]]==units,"scope order")
    need(len(m)==44 and all(x["reference_status"]=="UNANNOTATED" for x in m.values()),"independent reference scope")
    need(inp["scope_sha256"]==SCOPE and inp["manifest_sha256"]==c["manifest_sha256"] and inp["acceptedClaims"]==0,"input contract")
    for z in inp["units"]:
        q=m[z["unit"]];need(z["filename"]==q["filename"] and z["clip_sha256"]==q["clip_sha256"],"clip identity")
        a=root/"operator/reference-clips-204/clips"/q["filename"];b=P(c["inputs"])/z["filename"]
        need(a.is_file() and b.is_file() and not a.is_symlink() and not b.is_symlink() and sha(a)==z["clip_sha256"] and sha(b)==z["pcm_sha256"],"audio input drift")
        pcm(b)
    out=P(k["output"]);bundle=load(out/"lyrics-bundle.private.json",BUNDLE)
    need(bundle["acceptedClaims"]==0 and [x["unit"] for x in bundle["units"]]==units,"bundle scope")
    rows=[];allc={};neg=[]
    def reject(label,fn):
        try:fn()
        except ValueError:neg.append(label)
        else:raise AssertionError(label)
    for backend,(cp,rp) in PINS.items():
        cand=load(out/backend/"candidate.private.json",cp);raw=load(out/backend/"raw.private.json",rp)
        need([x["unit"] for x in cand["units"]]==[x["unit"] for x in raw["rows"]]==units,"provider scope")
        model,gran,receipt=MODEL[backend]
        need(cand["provider"]==raw["backend"]==backend and cand["model"]==model and cand["manifest_sha256"]==c["manifest_sha256"] and raw["input_pin"]==INPUT and raw["acceptedClaims"]==0 and c["environments"][backend]["receipt_sha256"]==receipt,"provider identity")
        statuses=collections.Counter()
        for x,y,z in zip(cand["units"],raw["rows"],inp["units"]):statuses[check_row(backend,x,y,z,m[z["unit"]],project)]+=1
        x,y,z=cand["units"][0],raw["rows"][0],inp["units"][0]
        reject(backend+"_cross_source",lambda:check_row(backend,x,dict(y,clip_sha256="0"*64),z,m[z["unit"]],project))
        reject(backend+"_wrong_granularity",lambda:check_row(backend,x,dict(y,raw=dict(y["raw"],time_kind="word_truth")),z,m[z["unit"]],project))
        rows.append(dict(backend=backend,model=model,model_receipt_sha256=receipt,context="UNCONDITIONED_TARGET_mya_Mymr" if backend=="omni" else "my_transcribe_no_previous_text",granularity=gran,raw_sha256=rp,candidate_sha256=cp,rows=len(cand["units"]),projection=dict(statuses),qualification="CANDIDATE_ONLY"))
        allc[backend]=(cand,cp)
    def norm(v):return (v["state"]," ".join(unicodedata.normalize("NFC",v["text"]).split()) if v["state"]=="TEXT" else v["text"])
    agreement=collections.Counter()
    for i,u in enumerate(bundle["units"]):
        need(len(u["candidates"])==2 and {v["provider"] for v in u["candidates"]}==set(PINS),"provider set")
        for v in u["candidates"]:
            cand,pin=allc[v["provider"]];x=cand["units"][i]
            need(u["unit"]==x["unit"] and u["clip_sha256"]==x["clip_sha256"] and v["value"]==x["value"] and v["input_sha256"]==pin and v["model"]==cand["model"] and v["run_id"]==cand["run_id"],"aggregate binding")
        state="AGREE" if len({norm(v["value"]) for v in u["candidates"]})==1 else "DISAGREE"
        need(u["agreement"]==state,"agreement drift");agreement[state]+=1
    print("P07_RETAINED",json.dumps(dict(scope_sha256=SCOPE,input_sha256=INPUT,manifest_sha256=c["manifest_sha256"],bundle_sha256=BUNDLE,original_contract_sha256=CONTRACT,continuation_sha256=CONTINUATION,source_clips_verified=32,pcm_inputs_verified=32,unannotated_manifest_units=44,providers=rows,agreement=dict(agreement),negative_tests=neg,actual_inference_calls=0,external_transfers=0,acceptedClaims=0,quality="NOT_ASSESSED",training="NOT_AUTHORIZED"),sort_keys=True),flush=True)
if __name__=="__main__":run(P(sys.argv[1]))
