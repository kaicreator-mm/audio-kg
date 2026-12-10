"""R3 local professional-vocal sidecar. Not a replacement for R2 C01.
Numeric echo validation is not musical or provider-truth validation.
"""
import hashlib,json,math
FORMAT="audio-kg-r3-vocal-sidecar/1"
RESPONSE="audio-kg-r3-vocal-sidecar-return/1"
TARGETS=("pitch","onset","modulation","envelope","source_attribution","phoneme_alignment","prompt")
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def need(v,msg):
    if not v:raise ValueError(msg)
def pin(s):return isinstance(s,str) and len(s)==64 and all(c in "0123456789abcdef" for c in s)
def parse(raw,limit):
    need(isinstance(raw,bytes) and 0<len(raw)<=limit,"byte bound")
    def pairs(rows):
        d={}
        for k,v in rows:
            need(k not in d,"duplicate JSON key");d[k]=v
        return d
    def invalid(x):raise ValueError("nonfinite JSON")
    z=json.loads(raw.decode("utf-8"),object_pairs_hook=pairs,parse_constant=invalid)
    canonical(z);return z
def number(x):return type(x) in (int,float) and math.isfinite(x)
def compile_clip(items,*,batch_sha256,clock_witness=None):
    need(pin(batch_sha256) and isinstance(items,list) and 1<=len(items)<=2,"batch identity")
    first=items[0]["source"];src=first["source_sha256"];clip=first["clip_id"]
    need(pin(src) and isinstance(clip,str) and 0<len(clip)<=128,"source identity")
    roles={x["source"]["role"] for x in items}
    need((roles=={"solo_dev"} and len(items)==1) or (roles=={"estimated_vocals","estimated_residual"} and len(items)==2),"role pairing")
    clocks=[];cards={}
    def add(ref,role,a,b,metric,value,unit,kind):
        need(ref not in cards and type(a)==type(b)==int and 0<=a<=b<n,"card support")
        need(number(value) or type(value)==bool,"scalar value")
        cards[ref]={"role":role,"support_centers":[a,b],"metric":metric,"value":value,"unit":unit,"kind":kind}
    for x in sorted(items,key=lambda x:x["source"]["role"]):
        s=x["source"];role=s["role"];c=x["clock"];n=c["length_samples"];prefix=x["id"]
        need(x["format"]=="audio-kg-professional-vocal-evidence/1" and x["claim_scope"]=="DESCRIPTIVE_CANDIDATE_EVIDENCE_ONLY" and x["pitch"]["inference"]=="PINNED_SWIFTF0","real evidence scope")
        need(s["source_sha256"]==src and s["clip_id"]==clip and pin(s["role_sha256"]) and pin(s["pcm_sha256"]),"role identity")
        need(c["rate"]==16000 and type(n)==int and 0<n<=480000,"clip clock")
        need(isinstance(prefix,str) and len(prefix)==24 and all(v in "0123456789abcdef" for v in prefix),"item ID")
        for r in x["regions"]:
            ref=r["id"];a,b=r["start_center"],r["last_center"]
            need(ref.startswith(prefix+":region:") and b-a==(r["frames"]-1)*256,"region binding")
            add(ref+"/median_pitch_hz",role,a,b,"median_pitch_hz",r["median_pitch_hz"],"Hz","PITCH_CANDIDATE")
            for i,m in enumerate(r["modulation_windows"]):
                u,v=m["start_sample"],m["last_sample"];e=m["evidence"];need(a<=u<=v<=b,"modulation support")
                for k,unit in (("slope_cents_per_second","cents/s"),("residual_rms_cents","cents"),("modulation_hz","Hz"),("modulation_amplitude_cents","cents"),("explained_fraction","ratio"),("modulation_candidate","boolean")):
                    if e[k] is not None:add(ref+f"/modulation/{i}/"+k,role,u,v,k,e[k],unit,"MODULATION_CANDIDATE")
            env=r["envelope"]
            if env["state"]=="MEASURED":
                t=env["center_sample"];need(a<=t-1024 and t+1023<=b,"envelope support")
                for k in ("envelope_rms","residual_rms"):
                    add(ref+"/envelope/"+k,role,t-1024,t+1023,k,env["measurement"][k],"log-envelope-relative","SPECTRAL_DESCRIPTOR")
        for q in x["onset_evidence"]:
            t=q["sample"];ref=q["id"];need(ref.startswith(prefix+":onset:"),"onset identity")
            for k,u in (("rise_db","dB"),("normalized_flux","ratio")):
                add(ref+"/"+k,role,t,t,k,q[k],u,"ONSET_CANDIDATE")
        for q in x["boundaries"]:
            ref=q["id"];t=q["sample"];need(ref.startswith(prefix+":boundary:"),"boundary identity")
            add(ref+"/pitch_step",role,t,t,"pitch_step",q["pitch_step"],"boolean","BOUNDARY_CANDIDATE")
        need(sum(r["frames"] for r in x["regions"])==x["pitch"]["voiced_frames"],"region partition")
        clocks.append({"clock":c,"declared_native_frames":s.get("declared_native_frames"),"role":role,"role_sha256":s["role_sha256"],"pcm_sha256":s["pcm_sha256"]})
    need(all(q["clock"]==clocks[0]["clock"] for q in clocks),"paired clock drift")
    clock=clocks[0]["clock"]
    native=None
    if clock["state"]=="NATIVE_SUPPORT_BOUND":
        need(clock_witness is None,"unexpected witness");native={k:clock[k] for k in ("native_start","native_end_exclusive","native_rate")}
    elif clock_witness is not None:
        z=clock_witness
        need(set(z)=={"source_sha256","native_rate","source_frames","clock_receipt_sha256","request_sha256"} and z["source_sha256"]==src and pin(z["clock_receipt_sha256"]) and pin(z["request_sha256"]),"clock witness binding")
        a,b=clocks[0]["declared_native_frames"];r=z["native_rate"]
        need(all(type(v)==int for v in (a,b,r,z["source_frames"])) and 0<=a<b<=z["source_frames"] and r>0 and (b-a)*16000==n*r and all(q["declared_native_frames"]==[a,b] for q in clocks),"native geometry")
        native={"native_start":a,"native_end_exclusive":b,"native_rate":r,"witness":z}
    else:need(clock["state"]=="RELATIVE_ONLY","unknown clock")
    anchor={"format":FORMAT,"batch_sha256":batch_sha256,"source_sha256":src,"clip_id":clip,"roles":clocks,"native_support":native,"inventory_sha256":sha(canonical(cards)),"dispatch_authorized":False}
    request_sha=sha(canonical(anchor))
    metrics=sorted({q["metric"] for q in cards.values()})
    prompt=("仅分析此片段证据附包。没有音频访问授权，不声称听过音频。返回一个 JSON 对象，format="+RESPONSE+
      "，request_sha256="+request_sha+"，claims 为数组，每项仅含 ref、value、role、support_centers，逐字引用 cards 的对应字段；只返回有专业价值的测量或候选。当前可用字段："+",".join(metrics)+
      "。候选不等于音符、人声归属或生理机制真值。support_centers 是16kHz片段相对样本中心，不能当作精确起止音符。native_support 仅提供坐标映射。feedback 为数组，每项含 target、refs、proposal、test；target 从 "+",".join(TARGETS)+
      " 选择，refs 必须指向本包证据；建议不是已验证结论。无法判断时 abstentions 中列出原因。acceptedClaims 必须为0。禁止输出歌词、音素、音符真值、歌手身份或声学参数之外的测量。").encode()
    return {"anchor":anchor,"request_sha256":request_sha,"cards":cards,"prompt":prompt.decode()}
def inspect(raw,request,*,expected_request_sha256,expected_response_sha256):
    need(pin(expected_request_sha256) and request["request_sha256"]==expected_request_sha256==sha(canonical(request["anchor"])),"request pin")
    need(request["anchor"]["inventory_sha256"]==sha(canonical(request["cards"])),"inventory pin")
    need(pin(expected_response_sha256) and sha(raw)==expected_response_sha256,"response pin")
    z=parse(raw,131072)
    need(set(z)=={"format","request_sha256","claims","feedback","abstentions","acceptedClaims"} and z["format"]==RESPONSE and z["request_sha256"]==expected_request_sha256 and type(z["acceptedClaims"])==int and z["acceptedClaims"]==0,"response contract")
    cards=request["cards"];seen=set()
    need(isinstance(z["claims"],list) and len(z["claims"])<=256 and isinstance(z["feedback"],list) and len(z["feedback"])<=32 and isinstance(z["abstentions"],list) and len(z["abstentions"])<=32,"response counts")
    for q in z["claims"]:
        need(isinstance(q,dict) and set(q)=={"ref","value","role","support_centers"} and isinstance(q["ref"],str) and q["ref"] in cards and q["ref"] not in seen,"claim reference")
        c=cards[q["ref"]];seen.add(q["ref"])
        need(q["role"]==c["role"] and canonical(q["support_centers"])==canonical(c["support_centers"]) and canonical(q["value"])==canonical(c["value"]),"measurement mismatch")
    for f in z["feedback"]:
        need(isinstance(f,dict) and set(f)=={"target","refs","proposal","test"} and f["target"] in TARGETS,"feedback target")
        need(isinstance(f["refs"],list) and 1<=len(f["refs"])<=16 and all(isinstance(k,str) and k in cards for k in f["refs"]) and len(set(f["refs"]))==len(f["refs"]),"feedback refs")
        need(all(isinstance(f[k],str) and 0<len(f[k])<=2048 for k in ("proposal","test")),"feedback text")
    need(all(isinstance(a,str) and 0<len(a)<=1024 for a in z["abstentions"]),"abstentions")
    return {"checked_measurements":len(seen),"feedback_candidates":len(z["feedback"]),"abstentions":len(z["abstentions"]),"semantic_truth":"NOT_ASSESSED","provider_access":"NOT_ATTESTED","acceptedClaims":0,"canonical_import":False}
