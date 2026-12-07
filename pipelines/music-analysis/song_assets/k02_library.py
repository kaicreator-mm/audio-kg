"""K02 representative scoped library queries and explicit work relationships.

A derived view, not a song fact store. Shared proposals are not shared musical
features. Work edges require current external evidence, not metadata similarity.
"""
import json
from collections import defaultdict
from pathlib import Path
import sap
import k02_corpus_consume as consume

def group_proposals(professional):
    groups=defaultdict(list)
    sources={x["anchor"]["source_sha256"] for x in professional}
    for x in professional:
        seen=set()
        for p in x["plans"]:
            v=p["value"];key=(v["kind"],v["target_language"])
            sap.need(v["execution_state"]=="BLOCKED_UNQUALIFIED" and v["record_id"] not in seen,"K02 proposal scope")
            seen.add(v["record_id"])
            groups[key].append(dict(member=x["anchor"],artifact_sha256=x["artifact_sha256"],pointer=p["pointer"],record_id=v["record_id"],finding_record_ids=v["finding_record_ids"]))
    out=[]
    for key,refs in sorted(groups.items()):
        support={r["member"]["source_sha256"] for r in refs}
        out.append(dict(kind=key[0],target_language=key[1],state="SHARED_PROPOSAL_CANDIDATE" if len(support)>1 else "SINGLE_SOURCE_PROPOSAL",supporting_sources=sorted(support),unassessed_sources=sorted(sources-support),denominator=len(sources),evidence=refs,execution_state="BLOCKED_UNQUALIFIED",limits="Retained proposals only; not observed cover, musical recurrence or qualified generation"))
    return out

def coverage_comparisons(records):
    """Compare only same measured window geometry; no correctness ranking."""
    groups=defaultdict(list)
    for x,ref,clock in records:
        if x["kind"] not in ("pitch_window_coverage","timbre_window_coverage") or x["state"]!="MEASURED_SCOPE":continue
        v=x["value"];lo,hi=x["interval"]
        sap.need(v["windows"]>0 and v["valid_windows"]+v["abstained_windows"]==v["windows"],"K02 measured coverage")
        key=(x["kind"],clock["sample_rate_hz"],lo,hi,v["windows"])
        groups[key].append(dict(ref=ref,valid_windows=v["valid_windows"],abstained_windows=v["abstained_windows"],windows=v["windows"]))
    out=[]
    for key,rows in sorted(groups.items()):
        if len({x["ref"]["source_sha256"] for x in rows})<2:continue
        rows.sort(key=lambda x:x["ref"]["source_sha256"])
        out.append(dict(kind=key[0],scope=list(key[1:]),state="MEASURED_COVERAGE_CONTRAST",observed_denominator=len({r["ref"]["source_sha256"] for r in rows}),rows=rows,limits="Coverage difference, not verified pitch or timbre accuracy"))
    return out

def work_edges(members,edges,*,read_receipt,authorize_edge):
    """Explicit external relation evidence, never infer from proposal or title.
    A missing relation is unassessed, not a negative relation.
    """
    sap.need(isinstance(edges,list) and len(edges)<=256 and callable(read_receipt) and callable(authorize_edge),"K02 work edge scope")
    pins={x["source_sha256"]:x for x in members};seen=set();out=[]
    for e in edges:
        sap.need(isinstance(e,dict) and set(e)=={"from_member","to_member","kind","receipt_sha256"},"K02 work edge fields")
        a,b=e["from_member"],e["to_member"];kind=e["kind"];h=e["receipt_sha256"]
        sap.need(a["source_sha256"]!=b["source_sha256"] and pins.get(a["source_sha256"])==a and pins.get(b["source_sha256"])==b and kind in ("COVER_OF","TRANSLATION_OF","VARIANT_OF","ARRANGEMENT_OF"),"K02 work edge members")
        key=(a["source_sha256"],b["source_sha256"],kind)
        sap.need(key not in seen,"K02 duplicate work edge");seen.add(key)
        raw=read_receipt(h) if sap.pin(h) else None
        expected=dict(format="audio-kg-k02-work-edge/1",from_member=a,to_member=b,kind=kind)
        sap.need(isinstance(raw,bytes) and sap.digest(raw)==h and raw==sap.canonical(expected) and authorize_edge(e,raw) is True,"K02 work edge authority")
        out.append(dict(e,state="EXTERNALLY_BOUND_RELATION_CANDIDATE"))
    return sorted(out,key=sap.canonical)

def library(root,members,*,authorize,edges=(),read_receipt=lambda _:None,authorize_edge=lambda *a:False):
    v=consume.query(root,members,authorize=authorize);records=[]
    for a in sorted(members,key=lambda x:x["source_sha256"]):
        m=consume.Member(root,a,authorize=authorize)
        for x,ref in m.records.values():
            if x["kind"] in ("pitch_window_coverage","timbre_window_coverage"):
                m.resolve(ref);records.append((x,ref,m.member["clock"]))
    relation=work_edges(members,list(edges),read_receipt=read_receipt,authorize_edge=authorize_edge)
    out=dict(format="audio-kg-k02-library/1",query_sha256=v["query_sha256"],members=v["members"],transition_patterns=v["patterns"],creative_patterns=group_proposals(v["professional"]),coverage_contrasts=coverage_comparisons(records),work_edges=relation,work_family_scope="EXTERNAL_RELATION_CANDIDATES_ONLY" if relation else "NOT_ASSESSED",acceptedClaims=0)
    return dict(out,library_sha256=sap.digest(sap.canonical(out)))

def readback(root,members,view,**kw):
    actual=library(root,members,**kw);sap.need(actual==view,"K02 library drift");return actual
