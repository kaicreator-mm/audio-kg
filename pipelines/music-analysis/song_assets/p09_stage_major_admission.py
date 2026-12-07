"""P09 bounded stage-major admission projection over existing arm ledgers.

No new execution ledger, worker, retry, or GPU lease. The owning controller
serializes a bounded batch; each selected child still needs its own atomic
reserve and current adapter authority. Limits here are conservative reserved
capacity, not measured usage or a global lock.
"""
import json
import sap_v2_contract as c
import pipeline_v2_trial as t
import pipeline_v2_trial_budget as b

LANES={"prepare":"cpu","mix_cpu":"cpu","demucs":"gpu","stem_cpu":"cpu","semantic":"provider"}
RESOURCES=("host_bytes","gpu_bytes","output_bytes")

def select(db,entries,stage,*,slots,capacity,max_batch):
    """Choose explicitly selected children of one phase in input order.
    Entries carry actual arm/path, child bytes, and current authority callbacks.
    A RESERVED child occupies capacity even across restart; no redispatch.
    Scope is all arms in this controller's admitted batch, not all host jobs.
    """
    c.need(not db.in_transaction and stage in LANES and isinstance(entries,list) and 1<=len(entries)<=32,"P09 batch scope")
    c.need(type(max_batch) is int and 1<=max_batch<=32 and set(slots)=={"cpu","gpu","provider"} and all(type(v) is int and 0<=v<=32 for v in slots.values()) and slots["gpu"]<=1,"P09 batch slots")
    c.need(set(capacity)==set(RESOURCES) and all(type(v) is int and v>=0 for v in capacity.values()),"P09 batch capacity")
    used=dict.fromkeys(RESOURCES,0);active=dict.fromkeys(slots,0);seen=set();sources=set();rows=[]
    # Consistent read snapshot; reservation remains a separate atomic step.
    db.execute("BEGIN")
    try:
        for e in entries:
            raw,anchor,path,child=e["arm"],e["anchor"],e["path"],e["child"]
            read=e["read_blob"]
            arm=b._arm(raw,anchor,path,read,e["admit_arm"])
            c.need(arm["format"] in (b.P09_FORMAT,b.AGGREGATE_FORMAT,b.OPTIONAL_FORMAT) and anchor not in seen and arm["source"]["content_sha256"] not in sources,"P09 batch distinct admitted arms")
            if arm["format"]==b.P09_FORMAT:
                # The legacy two-stage local envelope is eligible only in its
                # exact prepare/mix scope; never invent GPU/provider children.
                kinds=[]
                for h in arm["children"]:
                    v=read(h);c.need(isinstance(v,bytes) and b.sha(v)==h,"P09 CPU batch child pin")
                    z=json.loads(v);c.need(z["source"]==arm["source"] and z["authority_sha256"]==arm["authority_sha256"],"P09 CPU batch child authority")
                    kinds.append(z["stage"])
                c.need(sorted(kinds)==["mix_cpu","prepare"] and stage in kinds,"P09 CPU batch coverage")
            seen.add(anchor);sources.add(arm["source"]["content_sha256"])
            head=b._stored(db,anchor,raw)
            chash=b.sha(child);ch=t.authorize(child,chash,path,read_blob=read,admit=e["admit_child"])
            c.need(chash in arm["children"] and ch["source"]==arm["source"] and ch["authority_sha256"]==arm["authority_sha256"] and ch["stage"]==stage,"P09 batch child scope")
            prev=None;number=0;spent=dict.fromkeys(b.KEYS,0);done=set();same=[];over=False;existing=None
            for seq,rh,rraw,state,terminal in db.execute("SELECT sequence,receipt,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=? ORDER BY sequence",(anchor,)):
                r=json.loads(rraw);cost=b.budget(r["reserved"])
                c.need(seq==number+1 and b.sha(rraw)==rh and r["sequence"]==seq and r["previous_sha256"]==prev and r["arm_sha256"]==anchor and r["stage"] in LANES and r["child_sha256"] in arm["children"],"P09 batch reservation chain")
                prev=rh;number=seq
                for k in b.KEYS:spent[k]+=cost[k]
                if r["child_sha256"]==chash:existing=state
                if r["stage"]==stage:same.append((r,state))
                if state=="RESERVED":
                    c.need(terminal is None,"P09 batch pending terminal")
                    active[LANES[r["stage"]]]+=1
                    for k in RESOURCES:used[k]+=cost[k]
                    continue
                c.need(state in ("DONE","FAILED","INTERRUPTED","OVERRUN") and terminal is not None,"P09 batch terminal state")
                term=json.loads(terminal);c.need(term["reservation_sha256"]==rh and term["state"]==state,"P09 batch terminal binding")
                if state=="OVERRUN":over=True
                if state=="DONE" and r["stage"]!="semantic":
                    ev=read(term["evidence_sha256"])
                    c.need(term["requested_state"]=="DONE" and term["observed"] is not None and all(b.budget(term["observed"])[k]<=cost[k] for k in b.KEYS) and isinstance(ev,bytes) and b.sha(ev)==term["evidence_sha256"],"P09 batch native evidence")
                    done.add(r["stage"])
            c.need(prev==head and all(spent[k]<=arm["budget"][k] for k in b.KEYS),"P09 batch head/budget")
            deps=(b.OPTIONAL_DEPENDENCIES if arm["format"]==b.OPTIONAL_FORMAT else b.DEPENDENCIES)[stage]
            reason=None
            if over:reason="OVERRUN"
            elif existing is not None:reason="EXISTING_"+existing
            elif any(s=="RESERVED" for _,s in same):reason="PENDING_STAGE"
            elif not set(deps)<=done:reason="DEPENDENCY"
            elif len(same)>=(2 if stage in ("mix_cpu","demucs","stem_cpu") else 1) or any(r["recipe_sha256"]==ch["recipe_sha256"] for r,_ in same):reason="ATTEMPT_BOUND"
            elif any(spent[k]+ch["budget"][k]>arm["budget"][k] for k in b.KEYS):reason="ARM_BUDGET"
            rows.append(dict(anchor=anchor,child_sha256=chash,expected_head=head,cost=ch["budget"],reason=reason))
        ready=[];blocked=[];lane=LANES[stage]
        for row in rows:
            reason=row["reason"]
            if reason is None and (len(ready)>=max_batch or active[lane]>=slots[lane] or any(used[k]+row["cost"][k]>capacity[k] for k in RESOURCES)):reason="BACKPRESSURE"
            if reason is not None:blocked.append(dict(row,reason=reason));continue
            ready.append(row);active[lane]+=1
            for k in RESOURCES:used[k]+=row["cost"][k]
        return dict(stage=stage,lane=lane,ready=ready,blocked=blocked,reserved_capacity=used,occupied_slots=active)
    finally:db.rollback()

def require_ready(db,arm,anchor,path,child,expected_head,*,read_blob,admit_arm,admit_child):
    """Single-source adapter integration; actual host limits/lease stay in adapter."""
    z=json.loads(child);a=json.loads(arm)
    if a["format"] not in (b.AGGREGATE_FORMAT,b.OPTIONAL_FORMAT):return
    e=dict(arm=arm,anchor=anchor,path=path,child=child,read_blob=read_blob,admit_arm=admit_arm,admit_child=admit_child)
    report=select(db,[e],z["stage"],slots=dict(cpu=2,gpu=1,provider=1),capacity={k:a["budget"][k] for k in RESOURCES},max_batch=1)
    c.need(len(report["ready"])==1 and report["ready"][0]["expected_head"]==expected_head,"P09 stage-major admission "+str([v["reason"] for v in report["blocked"]]))

def run_native_phase(db,entries,stage,*,slots,capacity,max_batch,invoke_child):
    """Bounded foreground serial dispatch of one native phase.

    No new scheduler/worker. The caller owns the batch lock and exact adapters;
    current selection is recomputed before each attempt. A terminal must be
    present in the existing ledger, not merely asserted by the adapter.
    Stops on adapter failure; persisted prior results remain recoverable.
    """
    c.need(stage in ("prepare","mix_cpu","demucs","stem_cpu") and callable(invoke_child),"P09 native phase adapter")
    opts=dict(slots=slots,capacity=capacity,max_batch=max_batch)
    initial=select(db,entries,stage,**opts)
    by={e["anchor"]:e for e in entries}
    completed=[]
    for chosen in initial["ready"]:
        now=select(db,entries,stage,**opts)
        row=next((v for v in now["ready"] if v["anchor"]==chosen["anchor"]),None)
        c.need(row==chosen,"P09 phase selection drift")
        e=by[row["anchor"]]
        # Existing adapter must run the exact authorized child and account cost.
        terminal=invoke_child(e,row)
        rows=db.execute("SELECT receipt,body,state,terminal FROM sap_v2_trial_reservation WHERE arm=?",(row["anchor"],)).fetchall()
        matches=[(h,raw,state,t0) for h,raw,state,t0 in rows if json.loads(raw)["child_sha256"]==row["child_sha256"]]
        c.need(len(matches)==1,"P09 phase actual reservation missing")
        h,raw,state,t0=matches[0];r=json.loads(raw)
        c.need(state=="DONE" and t0==terminal and b.sha(raw)==h and r["previous_sha256"]==row["expected_head"] and json.loads(terminal)["reservation_sha256"]==h,"P09 phase actual terminal")
        # Recheck ledger/evidence without relying on the callback's assertion.
        after=select(db,entries,stage,**opts)
        c.need(any(v["anchor"]==row["anchor"] and v["reason"]=="EXISTING_DONE" for v in after["blocked"]),"P09 phase terminal readback")
        completed.append(dict(anchor=row["anchor"],child_sha256=row["child_sha256"],terminal_sha256=b.sha(terminal)))
    return dict(stage=stage,completed=completed,blocked=select(db,entries,stage,**opts)["blocked"])
