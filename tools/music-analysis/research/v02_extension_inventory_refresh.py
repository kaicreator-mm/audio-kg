"""Append-only engineering inventory refresh, not audio worker admission.

Keep original intake, grouping and partition immutable. New paths are hash/probed
only under the authorized existing MM root; new groups touching any prior path/
content/title hint are not eligible. Existing groups never re-cluster or change ID.
"""
import collections,concurrent.futures,json,os,pathlib,sys,unittest
import v02_local_intake as i
import v02_exposure_control as e
import v02_extension_proposal as p
P=pathlib.Path
LIMIT=120
SEED="R82-extension-refresh-01"
def inventory(root,old):
    i.need(root.is_dir() and not root.is_symlink(),"authorized root")
    seen={r["path"] for r in old["rows"]}
    out=[]
    for d,dirs,files in os.walk(root,followlinks=False,onerror=lambda _:i.need(False,"walk error")):
        dirs[:]=[x for x in dirs if not (P(d)/x).is_symlink()]
        for n in files:
            q=P(d)/n
            if q.suffix.lower() in i.EXT and q.is_file() and not q.is_symlink():
                rel=q.relative_to(root).as_posix()
                if rel not in seen:out.append(rel)
    i.need(len(out)==len(set(out)),"path uniqueness")
    return sorted(out,key=lambda rel:i.digest((SEED+":"+rel).encode()))
def merge(old,g,rows):
    prior={r["path"] for r in old["rows"]}
    i.need(len(rows)<=LIMIT and len({r["path"] for r in rows})==len(rows) and not prior.intersection(r["path"] for r in rows),"new paths only")
    historical={h:set(v) for h,v in g["historical_hints"].items()}
    excluded=set(historical)
    all_old_hints=set()
    for r in old["rows"]+old.get("historical_v01",[]):
        hints=e.hints(r);all_old_hints.update(hints)
        if r.get("status")=="READ_OK":
            h=r["source_sha256"];i.need(e.pin(h),"prior content pin");excluded.add(h);historical.setdefault(h,set()).update(hints)
    history_hints=set().union(*historical.values()) if historical else set()
    seen=set(excluded);counts=collections.Counter()
    rows=[dict(r) for r in rows]
    for r in rows:
        if r["status"]!="READ_OK":counts["intake_failed"]+=1;continue
        h=r["source_sha256"];i.need(e.pin(h),"new content pin")
        if h in seen:r["disposition"]="EXACT_DUPLICATE_OR_OLD";counts["exact_duplicate_or_old"]+=1;continue
        seen.add(h);m=r["metadata"]
        r["geometry"]="HISTORICAL_SUPPORTED_METADATA" if m["rate"]==44100 and m["channels"]==2 and 20<=m["duration_metadata_seconds"]<=360 else "COMPATIBILITY_PREFLIGHT_REQUIRED"
        r["disposition"]="CANDIDATE_NOT_SELECTED"
        counts["new_distinct_content"]+=1;counts[r["geometry"]]+=1
    newgroups,gcounts=e.cluster(dict(rows=rows),historical)
    # A failed prior path can still supply a filename collision hint. No synthetic
    # content hashes or modification of original group/historical identity.
    for a in newgroups:
        if any(set(r["hints"]).intersection(all_old_hints-history_hints) for r in a["members"]):
            a["state"]="EXPOSURE_LINK_OR_HINT"
            for r in a["members"]:
                if set(r["hints"]).intersection(all_old_hints):r["historical_hint_collision"]=True
    counts["eligible_new_groups"]=sum(a["state"]=="UNVERIFIED_WORK_GROUP" for a in newgroups)
    counts["excluded_new_groups"]=len(newgroups)-counts["eligible_new_groups"]
    i.need(len({a["group_id"] for a in g["groups"]+newgroups})==len(g["groups"])+len(newgroups),"group identity")
    old_ids={r["source_sha256"] for r in e.source_rows(old)}
    new_ids={r["source_sha256"] for r in rows if r.get("disposition")=="CANDIDATE_NOT_SELECTED"}
    i.need(not old_ids.intersection(new_ids) and len(new_ids)==counts["new_distinct_content"],"append only")
    merged=dict(old,rows=old["rows"]+rows,counts=dict(old["counts"],distinct_new_content_candidates=len(old_ids)+len(new_ids)))
    union=dict(g,groups=g["groups"]+newgroups)
    i.need(merged["rows"][:len(old["rows"])]==old["rows"] and union["groups"][:len(g["groups"])]==g["groups"],"immutable originals")
    return merged,union,dict(counts),newgroups
def run(w,dest,head):
    i.need(dest.parent.resolve()==w.resolve() and not dest.exists(),"fresh output")
    old=e.load_pinned(w/"v02-b0-intake-244-b09fc6d2/intake.private.json",e.PIN)
    g=e.load_pinned(w/"v02-b0-exposure-union-244-5640329e/exposure-union.private.json",p.UNION)
    part=e.load_pinned(w/"v02-b0-clock-244-951b6e2f/partition-candidate.private.json",p.PART)
    root=P(old["root"]);i.need(root==P("/mnt/e/Music/MM"),"same owner-authorized root")
    paths=inventory(root,old)
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:rows=list(ex.map(lambda rel:i.identity(root/rel,rel),paths[:LIMIT]))
    merged,union,counts,groups=merge(old,g,rows)
    # Original partition, including locked final group IDs, must remain identical.
    bound={r["source_sha256"]:a["group_id"] for a in union["groups"] for r in a["members"]}
    i.need(all(bound[h]==part["group_ids"][h] for h in part["dev"]+part["iteration_candidate"]+part["locked_final_candidate"]),"original partition immutable")
    dest.mkdir(mode=0o700)
    m=dict(format="audio-kg-r82-extension-inventory-refresh/1",head=head,original_intake_sha256=e.PIN,original_union_sha256=p.UNION,partition_sha256=p.PART,original100_unchanged=True,scope="ENGINEERING_METADATA_ONLY",seed=SEED,unprobed_paths=len(paths),probed=len(rows),counts=counts,intake_view=merged,union_view=union,group_clearance="NOT_ASSESSED",runtime="NOT_ADMITTED",actual_audio_decodes=0,original_member_path_reads=0,final_access=0,acceptedClaims=0)
    h=i.write_private(dest/"refresh.private.json",m)
    i.need(e.load_pinned(dest/"refresh.private.json",h)==m,"private readback")
    print("EXTENSION_INVENTORY_REFRESH "+json.dumps(dict(head=head,receipt_sha256=h,unprobed_paths=len(paths),probed=len(rows),counts=counts,old_groups=len(g["groups"]),new_groups=len(groups),original100_unchanged=True,original_member_path_reads=0,actual_audio_decodes=0,final_access=0,runtime="NOT_ADMITTED",acceptedClaims=0),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def row(self,n,*,path=None,title=None):
        return dict(status="READ_OK",path=path or "new"+str(n)+".mp3",source_sha256=i.digest(str(n).encode()),metadata=dict(rate=44100,channels=2,duration_metadata_seconds=180,tags=dict(title=title or "new"+str(n))))
    def test_append(self):
        z,g,part=p.Tests().fixture()
        for r in z["rows"]:r.update(status="READ_OK")
        old=z["rows"][0]
        a,b,c,d=[self.row(n) for n in (0,500,501,502)]
        b["metadata"]["tags"]["title"]=old["metadata"]["tags"]["title"]
        c["metadata"]["tags"]["title"]="novel"
        d["metadata"]["tags"]["title"]="novel"
        m,u,count,groups=merge(z,g,[a,b,c,d])
        self.assertEqual(count["exact_duplicate_or_old"],1)
        self.assertEqual(count["eligible_new_groups"],1)
        self.assertEqual(count["excluded_new_groups"],1)
        self.assertEqual(u["groups"][:len(g["groups"])],g["groups"])
        self.assertEqual(len(e.source_rows(m)),128)
        self.assertEqual(len(p.choose(m,u,part)["members"]),20)
    def test_duplicate_path(self):
        z,g,_=p.Tests().fixture()
        with self.assertRaises(ValueError):merge(z,g,[self.row(500,path=z["rows"][0]["path"])])
if __name__=="__main__":
    if sys.argv[1]=="test":unittest.main(argv=[sys.argv[0]],verbosity=2)
    else:run(P(sys.argv[1]),P(sys.argv[2]),sys.argv[3])
