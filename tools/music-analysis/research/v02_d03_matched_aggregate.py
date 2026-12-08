"""Aggregate frozen paired pitch receipts without new audio or model computation."""
import hashlib,json,pathlib,sys
P=pathlib.Path
FIELDS=("frames","pyin_candidates","spectral_candidates","both_candidate","pyin_only","spectral_only","both_abstain","within_50_cents","octave_difference","other_difference")
def need(v,msg):
    if not v:raise ValueError(msg)
def pin(p,h):
    raw=p.read_bytes();need(not p.is_symlink() and hashlib.sha256(raw).hexdigest()==h,"exact receipt")
    return json.loads(raw)
def safe(root,rel):
    p=P(rel);need(not p.is_absolute() and ".." not in p.parts,"relative root")
    q=root/p;need(q.resolve(strict=True).is_relative_to(root.resolve(strict=True)),"runtime scope")
    return q
def counts(z):
    need(z["truth"]=="NOT_ASSESSED" and all(type(z[k]) is int and z[k]>=0 for k in FIELDS),"count scope")
    n=z["frames"];b=z["both_candidate"]
    need(n==858 and z["pyin_candidates"]==b+z["pyin_only"] and z["spectral_candidates"]==b+z["spectral_only"] and n==b+z["pyin_only"]+z["spectral_only"]+z["both_abstain"] and b==z["within_50_cents"]+z["octave_difference"]+z["other_difference"],"paired count partition")
    return {k:z[k] for k in FIELDS}
def aggregate(root,descriptor,expected):
    d=pin(descriptor,expected);need(d["format"]=="audio-kg-matched-aggregate-request/1" and d["acceptedClaims"]==0,"aggregate scope")
    a=pin(safe(root,d["a02"]["path"]),d["a02"]["sha256"])
    f=pin(safe(root,d["freeze"]["path"]),d["freeze"]["sha256"])
    members={x["ordinal"]:x for x in f["members"]};ar={x["ordinal"]:x for x in a["rows"]}
    need(len(members)==len(f["members"])==6 and f["membership_sha256"]==a["membership_sha256"] and f["a02_sha256"]==d["a02"]["sha256"] and f["truth"]=="NOT_ASSESSED","frozen scope")
    rows=[];seen=set();tot={k:{f:0 for f in FIELDS} for k in ("mix","vocal")};total_time={k:{a:0. for a in ("pyin","spectral")} for k in tot}
    for w in d["waves"]:
        s=pin(safe(root,w["stem"]["path"]),w["stem"]["sha256"])
        pr=safe(root,w["pitch"]["path"]);q=pin(pr,w["pitch"]["sha256"])
        need(s["membership_sha256"]==a["membership_sha256"] and q["wave_sha256"]==w["stem"]["sha256"] and q["pitch_freeze_sha256"]==s["pitch_freeze_sha256"]==d["freeze"]["sha256"] and q["truth"]=="NOT_ASSESSED" and q["acceptedClaims"]==q["model_calls"]==q["new_decode_calls"]==q["provider_calls"]==0,"wave scope")
        st={x["ordinal"]:x for x in s["rows"]}
        need(len(st)==len(s["rows"]) and q["actual"]==len(q["rows"]) and {x["ordinal"] for x in q["rows"]}==set(st)&set(members),"matched wave members")
        for row in q["rows"]:
            n=row["ordinal"];need(n not in seen and n in members and st[n]["state"]=="DONE","unique frozen member")
            x=pin(pr.parent/("%02d.json"%n),row["receipt_sha256"]);fr=members[n]
            need(x["ordinal"]==n and x["native_interval"]==fr["native_interval"] and x["clock"]["sample_rate_hz"]==fr["rate"]==ar[n]["rate"] and x["analysis_rate"]==22050 and x["model_excerpt_rate"]==44100 and x["source_terminal_sha256"]==ar[n]["terminal_sha256"] and ar[n]["clock_sha256"]==fr["clock_sha256"] and x["stem_result_sha256"]==st[n]["result_sha256"] and x["stem_terminal_sha256"]==st[n]["terminal_sha256"] and x["truth"]=="NOT_ASSESSED" and x["acceptedClaims"]==0,"source receipt binding")
            result=dict(ordinal=n,rate=fr["rate"],receipt_sha256=row["receipt_sha256"])
            for k in tot:
                need(x[k]["summary"]==row[k] and x[k]["truth"]=="NOT_ASSESSED" and x[k]["seconds"]==row["seconds"][k] and len(x[k]["frames"])==row[k]["frames"],"aggregate member drift")
                result[k]=counts(x[k]["summary"])
                for key,num in result[k].items():tot[k][key]+=num
                for method in total_time[k]:
                    val=row["seconds"][k][method];need(type(val) in (int,float) and 0<=val<120,"timing");total_time[k][method]+=val
            rows.append(result);seen.add(n)
    need(seen==set(members),"incomplete frozen controls")
    return dict(format="audio-kg-d03-matched-aggregate/1",actual=len(rows),freeze_sha256=d["freeze"]["sha256"],descriptor_sha256=expected,rows=sorted(rows,key=lambda x:x["ordinal"]),totals=tot,elapsed_seconds=total_time,truth="NOT_ASSESSED",model_calls=0,new_decode_calls=0,acceptedClaims=0)
if __name__=="__main__":
    result=aggregate(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3]);out=P(sys.argv[4])
    raw=json.dumps(result,sort_keys=True,separators=(",",":")).encode();need(not out.exists(),"fresh aggregate");out.write_bytes(raw)
    print("MATCHED_AGGREGATE "+json.dumps(dict(checkpoint_sha256=hashlib.sha256(raw).hexdigest(),**result),sort_keys=True))
