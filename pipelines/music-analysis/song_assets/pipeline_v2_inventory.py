"""P01 source inventory using the existing unified manifest format.

This is a read-only inventory and planning seam, not a downloader or new DB.
"""
import pipeline_v2_intent as p
import sap_v2_contract as c

def inventory(manifest_path, manifest_sha, content_path, content_sha,
              profile, local_paths, groups):
    import unified
    rows=unified.validated_manifest(unified.pinned_json(manifest_path,manifest_sha),profile)
    expected=unified.pinned_json(content_path,content_sha)
    ids={r["id"] for r in rows}
    c.need(isinstance(expected,dict) and 1<=len(expected)<=50
           and set(expected)==ids==set(local_paths)==set(groups)
           and all(c.pin(x) for x in expected.values()),"source inventory scope")
    out=[]
    for row in rows:
        key=row["id"]
        source=p.source_identity(local_paths[key],expected[key],key,groups[key])
        c.need(source["bytes"]==row["size"],"manifest source size drift")
        out.append(source)
    # Distinct source identities may share bytes; expose reuse groups, never
    # silently drop tracks or infer work/recording identity from equal hashes.
    by_hash={}
    for s in out:
        by_hash.setdefault(s["content_sha256"],[]).append(s["source_ref"])
    return c.canonical({"format":"audio-kg-source-inventory/2",
                        "manifest_sha256":manifest_sha,"expected_content_sha256":content_sha,
                        "sources":out,"content_groups":by_hash})

def plan_inventory(raw, expected_sha, profile_name, budgets, **options):
    import json,hashlib
    c.need(c.pin(expected_sha) and hashlib.sha256(raw).hexdigest()==expected_sha,
           "inventory anchor")
    obj=json.loads(raw)
    c.need(obj.get("format")=="audio-kg-source-inventory/2" and c.canonical(obj)==raw,
           "inventory bytes")
    # The inventory anchor belongs to the authorized caller; actual bytes
    # are revalidated by owning stage before dispatch. Each plan is a draft.
    return [p.draft(s,profile_name,budgets,**options) for s in obj["sources"]]
