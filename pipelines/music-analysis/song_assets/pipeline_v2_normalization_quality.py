"""P08 typed numerical coverage and original text-evidence reference mapping.

No inferred confidence, quality score, audio access or replacement of the
historical evidence namespace. All data is kept source-local.
"""
import collections,hashlib,io,json,zipfile
import numpy as np
import sap_v2_contract as c

def sha(raw):return hashlib.sha256(raw).hexdigest()

def union(spans):
    total=0;end=0
    for a,b in sorted(spans):
        total+=max(0,b-max(a,end));end=max(end,b)
    return total

def arrays(raw,keys):
    c.need(isinstance(raw,bytes) and 0<len(raw)<=4*1024**2,"P08 numeric payload bound")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries=z.infolist()
        c.need(len(entries)==len(keys) and {x.filename for x in entries}=={k+".npy" for k in keys}
            and sum(x.file_size for x in entries)<=16*1024**2,"P08 numeric expanded bound")
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        result={k:z[k] for k in keys}
    c.need(all(v.dtype.kind in "bifu" and np.isfinite(v).all() for v in result.values()),"P08 finite typed arrays")
    return result

def numeric(role,raw,interval,clock):
    c.need(role in ("acoustic","pitch","timbre") and interval is not None,"P08 numeric role")
    c.bounds(*interval,clock);a,b=interval;r=clock["sample_rate_hz"]
    n=(b-a+r-1)//r;c.need(n<=10000 and b<=np.iinfo(np.int64).max-r,"P08 numerical window bound")
    starts=np.arange(a,b,r,dtype=np.int64);ends=np.minimum(starts+r,b)
    spans=np.column_stack((starts,ends))
    if role=="acoustic":
        q=arrays(raw,{"start_frame","end_frame","rms_linear","peak_linear","samples_above_full_scale"})
        c.need(all(v.shape==(n,) for v in q.values()) and all(q[k].dtype==np.dtype("<i8") for k in ("start_frame","end_frame","samples_above_full_scale"))
            and all(q[k].dtype==np.dtype("<f4") for k in ("rms_linear","peak_linear"))
            and np.array_equal(q["start_frame"],starts) and np.array_equal(q["end_frame"],ends),"P08 acoustic geometry")
        c.need(np.all(q["rms_linear"]>=0) and np.all(q["rms_linear"]<=q["peak_linear"])
            and np.all(q["samples_above_full_scale"]>=0) and np.all(q["samples_above_full_scale"]<=(ends-starts)*clock["source_channels"]),"P08 acoustic units")
        return dict(scope=interval,windows=n,valid_windows=n,valid_frames=b-a,abstained_windows=0,
            peak_linear=float(q["peak_linear"].max()),samples_above_full_scale=int(q["samples_above_full_scale"].sum()),
            status="MEASURED_DECODED_SOURCE_ONLY",accuracy="NOT_ASSESSED")
    keys={"frame","hz","valid","rms","native_interval","voiced_coverage"} if role=="pitch" else {"native_interval","valid","descriptor","native_support"}
    q=arrays(raw,keys);mask=q["valid"]
    c.need(mask.dtype==np.bool_ and mask.shape==(n,) and q["native_interval"].dtype==np.dtype("<i8")
           and np.array_equal(q["native_interval"],spans),"P08 mask geometry")
    if role=="pitch":
        c.need(all(q[k].shape==(n,) for k in ("frame","hz","rms","voiced_coverage"))
               and q["frame"].dtype==np.dtype("<i8") and np.array_equal(q["frame"],starts+r//2)
               and all(q[k].dtype==np.dtype("<f4") for k in ("hz","rms","voiced_coverage")),"P08 pitch geometry")
        c.need(np.all(q["hz"][mask]>0) and np.all(q["hz"][~mask]==0) and np.all(q["rms"]>=0)
               and np.all((q["voiced_coverage"]>=0)&(q["voiced_coverage"]<=1)),"P08 pitch mask values")
    else:
        c.need(q["descriptor"].dtype==np.dtype("<f4") and q["descriptor"].shape==(n,24)
               and q["native_support"].dtype==np.dtype("<i8") and q["native_support"].shape==(n,2),"P08 timbre geometry")
        support=q["native_support"]
        c.need(np.all(q["descriptor"][~mask]==0) and np.all(support[~mask]==-1)
               and np.all(support[mask,0]>=starts[mask]) and np.all(support[mask,1]<=ends[mask])
               and np.all(support[mask,1]>support[mask,0]),"P08 timbre support")
    valid=int(mask.sum())
    return dict(scope=interval,windows=n,valid_windows=valid,abstained_windows=n-valid,
        valid_frames=int((ends-starts)[mask].sum()),mask_sha256=sha(mask.tobytes()),
        status="CANDIDATE_VALID_WINDOWS_ONLY" if valid else "ABSTAIN_ALL_WINDOWS",
        accuracy="NOT_ASSESSED",meaning="Window validity, not within-window voicing, singer identity or quality.")

def event_coverage(rows):
    """Count original states; union explicit intervals by track, no point duration."""
    tracks={}
    for track in sorted({r["track"] for r in rows}):
        rr=[r for r in rows if r["track"]==track]
        tracks[track]=dict(interval_frames=union([(r["start_frame"],r["end_frame"]) for r in rr if r["end_frame"] is not None]),
            point_events=sum(r["end_frame"] is None for r in rr),
            candidate_labeled_frames=union([(r["start_frame"],r["end_frame"]) for r in rr if r["kind"]=="chord" and r["value"]["label_state"]=="LABEL" and r["end_frame"] is not None]),
            ambiguous_events=sum(r["state"]=="AMBIGUOUS" for r in rr))
    return dict(count=len(rows),states=dict(collections.Counter(r["state"] for r in rows)),tracks=tracks)

def legacy_text_map(source,clock,brief_raw,task_raw,report_raw,children,*,resolve_artifact):
    """Map original sealed text-task card identities, not an audio-v2 preseal.
    The owning adapter must have validated the sealed package/response first.
    resolve_artifact(id, expected_sha) must verify actual original bytes.
    """
    c.clock_check(clock);brief=json.loads(brief_raw);task=json.loads(task_raw);report=json.loads(report_raw)
    c.need(brief["format"]=="sap-evidence-brief/1" and brief["content_sha256"]==source and
           {k:brief["timeline"][k] for k in clock}==clock and brief["audio_access"]=="NOT_USED","P08 original brief scope")
    c.need(task["format"]=="sap-gemini-drive-task/1" and task["brief_sha256"]==sha(brief_raw)
           and task["request"]["evidence"]==brief and task["profile"]["audio_access"]=="NOT_USED" and task["acceptedClaims"]==0,"P08 original task binding")
    c.need(report["format"]=="audio-kg-p06-retained-text-import/1" and report["source_sha256"]==source
           and report["task_sha256"]==sha(task_raw) and report["seal_sha256"]==task["seal_sha256"]
           and report["audio_access"]=="NOT_USED" and report["provider_attestation"]=="UNRESOLVED"
           and report["acceptedClaims"]==0,"P08 text receipt scope")
    c.need(set(children)=={"raw","review","adaptation"} and all(sha(children[k])==report[h] for k,h in (("raw","response_sha256"),("review","review_sha256"),("adaptation","adaptation_sha256"))),"P08 text child pins")
    review=json.loads(children["review"]);adapt=json.loads(children["adaptation"])
    c.need(json.loads(children["raw"])=={"review":review,"adaptation":adapt} and review["acceptedClaims"]==adapt["acceptedClaims"]==0
           and review["content_sha256"]==adapt["content_sha256"]==source and review["scope"]["audio_access"]=="NOT_USED","P08 original response")
    def key(x):return tuple(x[k] for k in ("artifact_id","locator","start_frame","end_frame"))
    cards={};artifact_pins={}
    c.need(len(brief["cards"])<=512,"P08 historical card bound")
    for x in brief["cards"]:
        k=key(x);h=x["artifact_sha256"];aid=k[0]
        c.need(k not in cards and c.pin(h),"P08 original card identity")
        if aid not in artifact_pins:
            c.need(resolve_artifact(aid,h) is True,"P08 original artifact bytes");artifact_pins[aid]=h
        c.need(artifact_pins[aid]==h,"P08 original artifact pin")
        if k[2] is not None:c.bounds(k[2],k[3],clock)
        else:c.need(k[3] is None,"P08 original locator geometry")
        cid=sha(c.canonical([*k,h]))
        cards[k]=dict(card_id=cid,artifact_id=aid,artifact_sha256=h,locator=k[1],start_frame=k[2],end_frame=k[3],card_sha256=sha(c.canonical(x)))
    refs=[];direct=0
    for kind,items in (("finding",review["findings"]),("plan",adapt["plans"])):
        for item in items:
            for ref in item["evidence"]:
                k=key(ref);c.need(k in cards,"P08 unsupplied historical reference")
                refs.append(dict(kind=kind,owner=item["id"],card_id=cards[k]["card_id"],relation="DIRECT_EVIDENCE"));direct+=1
            if kind=="plan":
                for change in item["changes"]:
                    if change["scope"] is not None:
                        k=key(change["scope"]);c.need(k in cards,"P08 unsupplied historical change scope")
                        refs.append(dict(kind=kind,owner=item["id"],card_id=cards[k]["card_id"],relation="CHANGE_SCOPE"))
    c.need(direct==report["references"] and len(review["findings"])==report["findings"] and len(adapt["plans"])==report["plans"],"P08 reference counts")
    return c.canonical(dict(format="audio-kg-p08-original-text-evidence/1",source_sha256=source,clock=clock,
        namespace="ORIGINAL_SEALED_TEXT_TASK_NOT_AUDIO_PRESEAL",brief_sha256=sha(brief_raw),task_sha256=sha(task_raw),
        report_sha256=sha(report_raw),review_sha256=sha(children["review"]),adaptation_sha256=sha(children["adaptation"]),
        response_sha256=sha(children["raw"]),seal_sha256=task["seal_sha256"],supplied_cards=sorted(cards.values(),key=lambda x:x["card_id"]),
        references=refs,direct_references=direct,later_evidence_can_replace=False,audio_access="NOT_USED",acceptedClaims=0))
