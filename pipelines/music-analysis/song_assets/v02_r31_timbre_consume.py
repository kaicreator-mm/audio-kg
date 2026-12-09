"""Demand-bound scalar selection from retained actual timbre receipts."""
from v02_r3_vocal_sidecar import canonical,sha,need,number,pin
from v02_r31_professional_consumer import augment
GRID=(500,1000,2000,3500)
def select(side,item,receipt_sha):
    a=side["anchor"];n=a["native_support"];c=item["clip"]
    need(pin(receipt_sha) and c["id"]==a["clip_id"] and c["source_sha256"]==a["source_sha256"] and c["native_frames"]==[n["native_start"],n["native_end_exclusive"]],"source clip")
    by={r["role"]:r for r in a["roles"]};rs=item["envelope_reference"]
    need(len(rs)==2 and {r["role"] for r in rs}==set(by),"roles")
    cards={};counts={}
    for r in rs:
        role=r["role"];b=by[role];q=r["analysis"];comp=q["complementary"]
        need(r["role_sha256"]==b["role_sha256"] and r["pcm_sha256"]==b["pcm_sha256"] and r["native_clip_frames"]==c["native_frames"] and r["native_rate"]==n["native_rate"],"role pins")
        need(q["relative_rate"]==16000 and q["samples"]==128000 and q["group_samples"]==12288 and q["tail_samples"]==comp["tail_samples"]==5120 and len(q["groups"])==len(comp["groups"])==10,"geometry")
        pref=sha(canonical([receipt_sha,c["id"],role,r["pcm_sha256"]]))[:24]
        counts[role]={"unknown_groups":0,"selected_frames":0,"cards":0}
        def add(ref,key,val,unit,support):
            need(number(val) and ref not in cards and 0<=support[0]<support[1]<=128000,"scalar support")
            cards[ref]={"role":role,"metric":key,"value":val,"unit":unit,"kind":"DESCRIPTIVE_TIMBRE_CANDIDATE","support_centers":[support[0],support[1]-1]}
            counts[role]["cards"]+=1
        for i,(g,h) in enumerate(zip(q["groups"],comp["groups"])):
            lo=i*12288;hi=lo+12288
            need(g["relative_start"]==h["relative_start"]==lo and g["relative_end_exclusive"]==h["relative_end_exclusive"]==hi and g["state"]==h["harmonic_state"] and len(h["frames"])==len(g["pitches_hz"])==6,"group binding")
            if g["diagnostic"] is not None:continue
            need(g["state"]=="UNKNOWN_PITCH_OR_SUPPORT","unknown state")
            counts[role]["unknown_groups"]+=1
            for j,f in enumerate(h["frames"]):
                a0=lo+j*2048;cs=[a0,a0+2048];ls=[a0+512,a0+1536]
                need(f["cepstral_support"]==cs and f["resonance_support"]==ls and f["pitch_hz"]==g["pitches_hz"][j],"frame binding")
                ref=pref+f":complement/{i}/{j}/";ce=f["cepstral"];lc=f["resonance"]
                before=len(cards)
                if ce is not None:
                    need(ce["grid_hz"]==list(range(250,4001,250)),"envelope grid")
                    for k in ("envelope_rms","residual_rms"):add(ref+k,"cepstral_"+k,ce[k],"log-envelope-relative",cs)
                    for hz in GRID:add(ref+f"grid/{hz}",f"cepstral_log_envelope_{hz}hz",ce["log_envelope"][ce["grid_hz"].index(hz)],"log-envelope-relative",cs)
                if lc["state"]=="DESCRIPTIVE_ONLY":
                    add(ref+"high_band_share","complement_high_band_share",lc["high_band_share"],"ratio",ls)
                if len(cards)>before:counts[role]["selected_frames"]+=1
    return cards,counts
def extend(side,item,receipt_sha,batch_sha):
    cards,counts=select(side,item,receipt_sha)
    s=augment(side,cards);a=s["anchor"]|{"batch_sha256":batch_sha,"timbre_complement":{"receipt_sha256":receipt_sha,"original_sidecar_sha256":sha(canonical(side)),"policy":"UNKNOWN_HARMONIC_GROUPS_ONLY_SCALAR_GRID_V1","counts":counts}}
    h=sha(canonical(a));s["prompt"]=s["prompt"].replace(s["request_sha256"],h)+"\n互补音色字段仅来自原谐波未知组：倒谱形态和RMS使用2048样本支持，high_band_share使用中心1024样本；4个固定频点只是描述采样，不是共振频率。原未知状态保持；不将描述性证据当作F0、声源、共振或发音真值。完整系数和LPC极点留在原始收据，禁止外推。"
    s["anchor"]=a;s["request_sha256"]=h
    return s,counts
