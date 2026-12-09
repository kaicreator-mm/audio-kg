"""Lossless compact navigation for professional vocal candidate cards."""
import collections,statistics
from v02_r3_vocal_sidecar import canonical,sha,need,parse,number,pin
from v02_r3_vocal_overlay import compile_overlay,condition
def pack_clip(side,cond=None):
    a=side["anchor"];cards=side["cards"]
    need(a["inventory_sha256"]==sha(canonical(cards)) and side["request_sha256"]==sha(canonical(a)),"sidecar pin")
    if cond is not None:need(set(cond["rows"])==set(cards),"conditioning inventory")
    prefixes=sorted({k.split(":",1)[0] for k in cards});groups=collections.defaultdict(list)
    for k,c in sorted(cards.items()):
        prefix,suffix=k.split(":",1)
        need(set(c)=={"role","metric","unit","kind","support_centers","value"} and (number(c["value"]) or type(c["value"]) is bool),"card shape")
        group=tuple(c[x] for x in ("role","metric","unit","kind"))
        row=[prefixes.index(prefix),suffix,*c["support_centers"],c["value"]]
        if cond is not None:row.append(cond["rows"][k])
        groups[group].append(row)
    packed=[]
    for key,rr in sorted(groups.items()):
        vals=[x[4] for x in rr]
        need(all(type(v) is bool for v in vals) or all(number(v) for v in vals),"mixed scalar type")
        stats={"count":len(vals),"true":sum(vals)} if type(vals[0]) is bool else {"count":len(vals),"min":min(vals),"median":statistics.median(vals),"max":max(vals)}
        packed.append({"key":list(key),"rows":rr,"navigation":stats})
    return {"anchor":a,"request_sha256":side["request_sha256"],"prompt":side["prompt"],"prefixes":prefixes,"groups":packed,"conditioning":None if cond is None else {k:v for k,v in cond.items() if k!="rows"}}
def unpack_clip(q):
    cards={};cond=None if q["conditioning"] is None else q["conditioning"]|{"rows":{}}
    prefixes=q["prefixes"]
    for g in q["groups"]:
        role,metric,unit,kind=g["key"]
        for rr in g["rows"]:
            need(len(rr)==(5 if cond is None else 6) and type(rr[0]) is int and 0<=rr[0]<len(prefixes),"row geometry")
            ref=prefixes[rr[0]]+":"+rr[1];need(ref not in cards,"duplicate ref")
            cards[ref]={"role":role,"metric":metric,"unit":unit,"kind":kind,"support_centers":rr[2:4],"value":rr[4]}
            if cond is not None:cond["rows"][ref]=rr[5]
    s={"anchor":q["anchor"],"request_sha256":q["request_sha256"],"prompt":q["prompt"],"cards":cards}
    need(canonical(pack_clip(s,cond))==canonical(q),"compact canonical or navigation drift")
    return s,cond
def compile(parent,files,overlay,sides,conditions,*,parent_sha,original_sha):
    need(pin(original_sha) and len(sides)==len(conditions),"original binding")
    bh=overlay["anchor"]["sidecar_batch_sha256"]
    need(canonical(compile_overlay(parent,files,sides,expected_parent_sha256=parent_sha,expected_sidecar_batch_sha256=bh))==canonical(overlay),"overlay replay")
    q={"format":"audio-kg-r31-compact-vocal/1","source_sha256":overlay["anchor"]["source_sha256"],"parent_sha256":parent_sha,"original_sha256":original_sha,"overlay":overlay,"clips":[pack_clip(s,c) for s,c in zip(sides,conditions)],"lyrics":"HISTORICAL_INTERVAL_CANDIDATE_ONLY" if any(c is not None for c in conditions) else "UNKNOWN_NO_ADMITTED_PROVIDER_RETURN","phonemes":"UNKNOWN_NO_REFERENCE","source_identity":"NOT_ASSESSED","scope":"LOCAL_CANDIDATE_ONLY","dispatch_authorized":False,"acceptedClaims":0}
    q["instructions"]="原12_PROMPT.txt和10_RESPONSE_SCHEMA.json保持不变。此附包仅限列出片段。groups.key依次为role,metric,unit,kind；rows=[prefix索引,冒号后缀,起始支持样本,结束支持样本,原值,可选歌词候选关联]。原ref=prefixes[索引]+冒号+后缀。navigation为本组有限样本描述统计，只用于导航，不作为独立证据引用。按原sidecar.prompt及overlay.prompt返回原始ref和原值，不跨角色或片段外推，不将估计分轨、LPC或周期性当作音素、发音技巧、人声身份真值。没有歌词关联即未知，不表示无歌词。未经授权不调用。"
    return q
def readback(raw,parent,files,*,expected_sha,parent_sha,original_sha):
    need(sha(raw)==expected_sha,"compact pin");q=parse(raw,524288)
    need(q["parent_sha256"]==parent_sha and q["original_sha256"]==original_sha,"original scope")
    pairs=[unpack_clip(c) for c in q["clips"]];sides=[x[0] for x in pairs];conds=[x[1] for x in pairs]
    need(canonical(compile(parent,files,q["overlay"],sides,conds,parent_sha=parent_sha,original_sha=original_sha))==raw,"compact replay")
    return sides,conds
