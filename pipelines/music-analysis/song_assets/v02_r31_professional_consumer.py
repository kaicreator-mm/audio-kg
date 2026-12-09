"""Source-bound optional professional descriptor consumer, not SAP publication."""
from music_algorithms.vocal_resonance import describe as resonance
from music_algorithms.vocal_articulation_trajectory import describe as articulation
from v02_r31_role_consumer import prepare_role,build,compile_clip,canonical,sha,need,pin,compile_overlay
from v02_r31_local_handoff import parse,pins,PARENT_FILES
from pipeline_v2_strategy import professional_candidate
from sap_v2_contract import ROLES
def demand(parent,files,expected_sha):
    need(sha(parent)==expected_sha and set(files)==PARENT_FILES,"parent identity")
    z=parse(parent,65536);a=z["anchor"]
    need(z["format"]=="audio-kg-r2-drive-exchange-candidate/1" and z["request_sha256"]==sha(canonical(a)) and z["source_sha256"]==a["source_sha256"] and z["files"]==pins(files) and z["dispatch_authorized"] is False and z["canonical_import"] is False and z["acceptedClaims"]==0,"parent scope")
    e=parse(files["01_EVIDENCE.json"],1048576);need(e["identity"]["source_sha256"]==z["source_sha256"] and e["summary"]["E_CLOCK"]["clock"]==a["clock"],"baseline identity")
    roles=e["summary"]["E_MISSING"]["roles"]
    need(all(k in ROLES for k in ("timbre","expression")) and all(k in roles for k in ("timbre","expression")),"SAP consumer roles")
    gaps={k:roles[k] for k in ("timbre","expression") if roles[k] in ("PARTIAL","NOT_RUN","FAILED","BLOCKED")}
    return {"source_sha256":z["source_sha256"],"clock":a["clock"],"parent_sha256":expected_sha,"gaps":gaps,"requested":bool(gaps),"baseline_evidence_sha256":sha(files["01_EVIDENCE.json"])}

def descriptors(y,e):
    """Actual measured scalar cards with full sample support. No source classification."""
    role=e["source"]["role"];prefix=e["id"];out={}
    def add(ref,metric,value,unit,a,b):
        need(ref not in out and 0<=a<=b<len(y),"descriptor support")
        out[ref]={"role":role,"support_centers":[a,b],"metric":metric,"value":value,"unit":unit,"kind":"DESCRIPTIVE_TIMBRE_CANDIDATE"}
    z=articulation(y)
    if z["median_change_db"] is not None:
        last=(z["frames"]-1)*256+1023
        add(prefix+":articulation/change_db","spectral_envelope_change_db",z["median_change_db"],"dB",0,last)
    windows=0
    for t in range(8000,len(y)-511,16000):
        a,b=t-512,t+511
        # Region median is contextual, not an instantaneous pitch measurement.
        hz=next((r["median_pitch_hz"] for r in e["regions"] if r["start_center"]<=a and b<=r["last_center"] and 65<=r["median_pitch_hz"]<=1200),None)
        q=resonance(y[a:b+1],hz);windows+=1
        if q["state"]=="UNAVAILABLE":continue
        k=prefix+f":resonance:{t}"
        add(k+"/high_band_share","high_band_share",q["high_band_share"],"ratio",a,b)
        # Do not export lag correlation computed using region-average F0 as a calibrated periodicity.
        for j,v in enumerate(q["agreement"]):
            ref=k+f"/pole/{j}"
            add(ref+"/hz","lpc_agreement_resonance_hz",v["hz"],"Hz",a,b)
            add(ref+"/delta","lpc_order_delta_hz",v["order_delta_hz"],"Hz",a,b)
            add(ref+"/bandwidth","lpc_candidate_bandwidth_hz",v["bandwidth_hz"],"Hz",a,b)
    return out,windows

def augment(side,extra):
    need(not set(side["cards"])&set(extra),"descriptor collision")
    cards=side["cards"]|extra;a=side["anchor"]|{"inventory_sha256":sha(canonical(cards))}
    h=sha(canonical(a));prompt=side["prompt"]
    need(prompt.count(side["request_sha256"])==1,"prompt identity")
    prompt=prompt.replace(side["request_sha256"],h)+"\n附加声乐音色测量：spectral_envelope_change_db 为归一化频带变化，high_band_share 为3kHz以上功率比例；lpc_agreement_resonance_hz、lpc_order_delta_hz、lpc_candidate_bandwidth_hz 仅为双阶LPC共振候选。support_centers 对新增测量表示完整样本支持，不是发音边界。不得推断元音、气声、人声身份、发声生理或高音共振真值。"
    return {"anchor":a,"request_sha256":h,"cards":cards,"prompt":prompt}

def consume(parent,files,receipt_raw,witness,model,*,expected_parent_sha256,expected_receipt_sha256,read_role,authorize,budget):
    d=demand(parent,files,expected_parent_sha256);src=d["source_sha256"];clock=d["clock"]
    need(sha(receipt_raw)==expected_receipt_sha256 and witness["source_sha256"]==src and witness["native_rate"]==clock["sample_rate_hz"] and witness["source_frames"]==clock["frame_count"],"receipt/source clock")
    r=parse(receipt_raw,1048576)
    need(r["format"]=="audio-kg-r2-vocal-paired-dev/1" or r["format"]=="audio-kg-r2-vocal-paired-dev-result/1" or (r.get("acceptedClaims")==0 and r.get("production_adoption")=="NOT_AUTHORIZED"),"receipt candidate scope")
    need(r["acceptedClaims"]==0 and r["gpu"] is False and r["provider_calls"]==0,"receipt authority scope")
    rows=[x for x in r["rows"] if x["clip"]["source_sha256"]==src]
    rows=sorted(rows,key=lambda x:x["clip"]["native_frames"][0])
    need(len(rows)<=2 and len({x["clip"]["id"] for x in rows})==len(rows),"bounded clip selection")
    sizes=[]
    for x in rows:
        a,b=x["clip"]["native_frames"];n,rem=divmod((b-a)*44100,witness["native_rate"])
        need(rem==0 and 0<=a<b<=witness["source_frames"] and 0<n<=44100*30,"clip geometry")
        sizes.extend([n*8]*2)
    p=professional_candidate(source_sha256=src,parent_sha256=expected_parent_sha256,role_receipt_sha256=expected_receipt_sha256,requested=d["requested"],role_bytes=sizes,budget=budget)
    need(callable(authorize) and authorize(d,p) is True,"consumer authority")
    if p["state"]=="NO_CHANGE":return {"demand":d,"plan":p,"state":"NO_CHANGE"}
    groups=[];extra=[];windows=0;recipes=[]
    for row in rows:
        items=[];cards={}
        for role in ("vocals","residual"):
            y,b,m=prepare_role(row,role,read_role(row,role),witness,expected_receipt_sha256)
            v=build(y,b,model);q,n=descriptors(y,v)
            items.append(v);need(not set(cards)&set(q),"descriptor identity");cards.update(q);windows+=n;recipes.append(m)
        groups.append(items);extra.append(cards)
    need(all(x==recipes[0] for x in recipes),"recipe drift")
    batch={"format":"audio-kg-r31-professional-descriptors/1","source_sha256":src,"parent_sha256":expected_parent_sha256,"role_receipt_sha256":expected_receipt_sha256,"items":groups,"extra_cards":extra,"recipe":recipes[0],"scope":"DESCRIPTIVE_CANDIDATE_ONLY"}
    bh=sha(canonical(batch));base=[compile_clip(v,batch_sha256=bh,clock_witness=witness) for v in groups];sides=[augment(s,x) for s,x in zip(base,extra)]
    o=compile_overlay(parent,files,sides,expected_parent_sha256=expected_parent_sha256,expected_sidecar_batch_sha256=bh)
    need(sum(len(canonical(s)) for s in sides)<=budget["output_bytes"],"candidate output cap")
    return {"demand":d,"plan":p,"state":"LOCAL_CANDIDATE","batch":batch,"batch_sha256":bh,"base_sidecars":base,"sidecars":sides,"overlay":o,"windows":windows}
