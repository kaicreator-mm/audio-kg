"""Source-bound multi-route structure evidence, not semantic sections or truth."""
import collections,json,math
import sap
import k02_evidence_profile as base

def _read(raw,digest,fmt):
    sap.need(sap.digest(raw)==digest,"supplement exact bytes")
    z=json.loads(raw)
    sap.need(z["format"]==fmt and z["acceptedClaims"]==0,"supplement scope")
    return z

def _support(x,N):
    return isinstance(x,list) and len(x)==2 and all(type(v) is int for v in x) and 0<=x[0]<x[1]<=N

def combine(profile,bridge_raw,bridge_sha,challenger_raw,challenger_sha,*,authorize_evidence):
    b=_read(bridge_raw,bridge_sha,"audio-kg-e08-role-evidence-bridge/1")
    q=_read(challenger_raw,challenger_sha,"audio-kg-e08-retained-structure-challenger/1")
    anchor=profile["anchor"];clock=profile["clock"];N,R=clock["frame_count"],clock["sample_rate_hz"]
    sap.need(profile["acceptedClaims"]==0 and profile["rights"]=="UNKNOWN" and
        b["anchor"]==q["source_anchor"]==anchor and b["clock"]==clock and b["profile_sha256"]==profile["profile_sha256"] and
        q["bridge_sha256"]==bridge_sha and q["ordinal"]==b["ordinal"] and
        callable(authorize_evidence) and authorize_evidence(anchor,bridge_sha,challenger_sha) is True,"supplement identity/authority")
    sap.need(b["canonical_roles_unchanged"] is True and b["rights"]=="UNKNOWN" and
        q["boundary_truth"]==q["repetition_truth"]==b["structure"]["section_truth"]=="NOT_ASSESSED" and
        profile["roles"]["sections"]["status"]=="NOT_RUN" and b["structure"]["canonical_sections"]=="NOT_RUN","no role promotion")
    s=b["structure"];blocks=s["blocks"]
    sap.need(0<len(blocks)<=256 and len(blocks)==q["blocks"] and
        all(_support(v["interval"],N) and type(v["usable"]) is bool for v in blocks),"block geometry")
    idx={tuple(v["interval"]):i for i,v in enumerate(blocks)}
    sap.need(len(idx)==len(blocks) and all(a["interval"][1]<=b0["interval"][0] for a,b0 in zip(blocks,blocks[1:])),"block order")
    nv=s["boundaries"];en=q["energy_boundaries"]
    a=[v["frame"] for v in nv];e=[v["boundary_frame"] for v in en]
    sap.need(a==q["baseline_boundaries"] and len(a)<=256 and len(e)<=8 and len(a)==len(set(a)) and len(e)==len(set(e)) and
        all(type(v) is int and 0<v<N for v in a+e),"boundary identities")
    sap.need(all(math.isfinite(v["novelty"]) for v in nv) and all(
        _support([v["start_frame"],v["end_frame"]],N) and v["start_frame"]<=v["boundary_frame"]<v["end_frame"] and
        math.isfinite(v["score"]) and v["state"]=="MULTITRACK_ENERGY_CHANGE_NOT_SECTION_TRUTH" for v in en),"boundary support")
    # Recompute prior one-to-one nearest greedy comparison, no transitive merge.
    expected=[];ua=set();ue=set()
    for d,i,k in sorted((abs(x-y),i,k) for i,x in enumerate(a) for k,y in enumerate(e) if abs(x-y)<=2*R):
        if i in ua or k in ue:continue
        ua.add(i);ue.add(k);expected.append([a[i],e[k],d])
    sap.need(expected==q["matched_boundaries"],"boundary comparison drift")
    groups=[dict(state="TWO_ROUTE_AGREEMENT_NOT_TRUTH",novelty=nv[a.index(x)],energy=en[e.index(y)],distance_frames=d) for x,y,d in expected]
    groups.extend(dict(state="SINGLE_ROUTE_CANDIDATE",novelty=v,energy=None,distance_frames=None) for i,v in enumerate(nv) if i not in ua)
    groups.extend(dict(state="SINGLE_ROUTE_CANDIDATE",novelty=None,energy=v,distance_frames=None) for i,v in enumerate(en) if i not in ue)
    groups.sort(key=lambda v:min(x for x in [v["novelty"]["frame"] if v["novelty"] else N,v["energy"]["boundary_frame"] if v["energy"] else N]))
    union={}
    orig=s["repetition_pairs"];div=q["energy_diverse_pairs"]
    sap.need(len(orig)<=40 and len(div)<=40,"per route pair cap")
    for v in orig:
        i,k=idx[tuple(v["a"])],idx[tuple(v["b"])]
        sap.need(i<k and blocks[i]["usable"] and blocks[k]["usable"] and math.isfinite(v["similarity"]) and -1<=v["similarity"]<=1 and (i,k) not in union,"original pair support")
        union[i,k]=dict(novelty_similarity=v["similarity"],energy_distance_db=None)
    degree=collections.Counter();seen=set()
    for distance,i,k in div:
        sap.need(type(i) is int and type(k) is int and 0<=i<k<len(blocks) and k-i>=2 and blocks[i]["usable"] and blocks[k]["usable"] and
            math.isfinite(distance) and 0<=distance<=6 and (i,k) not in seen,"energy pair support")
        seen.add((i,k));degree[i]+=1;degree[k]+=1
        union.setdefault((i,k),dict(novelty_similarity=None,energy_distance_db=None))["energy_distance_db"]=distance
    sap.need(max(degree.values(),default=0)<=2,"diverse degree cap")
    pairs=[dict(a=blocks[i]["interval"],b=blocks[k]["interval"],**v,state="TWO_ROUTE_AGREEMENT_NOT_TRUTH" if v["novelty_similarity"] is not None and v["energy_distance_db"] is not None else "SINGLE_ROUTE_CANDIDATE") for (i,k),v in sorted(union.items())]
    shared=sum(x["state"]=="TWO_ROUTE_AGREEMENT_NOT_TRUTH" for x in pairs)
    sap.need(shared==q["baseline_diverse_overlap"] and len(pairs)==len(orig)+len(div)-shared,"recurrence comparison drift")
    state=lambda x,y:"BOTH_ROUTES" if x and y else ("NOVELTY_ONLY" if x else ("ENERGY_ONLY" if y else "ABSTAIN_NO_CANDIDATE"))
    missing=[v["kind"] for v in profile["missing_records"]]
    sap.need("missing_sections" in missing,"original missingness")
    out=dict(format="audio-kg-k02-structure-supplement/1",anchor=anchor,base_profile_sha256=profile["profile_sha256"],clock=clock,bridge_sha256=bridge_sha,challenger_sha256=challenger_sha,
        boundary_route=state(a,e),boundary_groups=groups,recurrence_route=state(orig,div),recurrence_pairs=pairs,
        counts=dict(novelty_boundaries=len(a),energy_boundaries=len(e),agreements=len(expected),singletons=len(groups)-len(expected),novelty_pairs=len(orig),energy_pairs=len(div),shared_pairs=shared,union_pairs=len(pairs)),
        score_semantics={"novelty_similarity":"ORIGINAL_ROUTE_SIMILARITY_ONLY","energy_distance_db":"FOUR_ESTIMATED_TRACK_ENERGY_DISTANCE_ONLY","cross_route_ranking":"NOT_COMPARABLE"},
        canonical_sections="NOT_RUN",original_missing_kinds=missing,professional_state=profile["dimensions"]["structure"]["professional_state"],
        independent_accuracy="NOT_ASSESSED",rights="UNKNOWN",acceptedClaims=0)
    return dict(out,view_sha256=sap.digest(sap.canonical(out)))

def view(root,anchor,bridge_raw,bridge_sha,challenger_raw,challenger_sha,*,authorize,authorize_evidence):
    return combine(base.profile(root,anchor,authorize=authorize),bridge_raw,bridge_sha,challenger_raw,challenger_sha,authorize_evidence=authorize_evidence)

def readback(profile,bridge_raw,bridge_sha,challenger_raw,challenger_sha,expected,*,authorize_evidence):
    # Caller must provide the currently verified base.profile, not arbitrary untrusted JSON.
    actual=combine(profile,bridge_raw,bridge_sha,challenger_raw,challenger_sha,authorize_evidence=authorize_evidence)
    sap.need(actual==expected,"supplement readback drift")
    return actual
