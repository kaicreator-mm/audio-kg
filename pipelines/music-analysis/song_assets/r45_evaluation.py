"""R4.5 pre-listening protocol and fixed-denominator accounting.

No media, listener identities, quality or permission is inferred here.
Trusted source-local custodians must resolve all evidence callbacks; generated
fixture callbacks are not actual preregistration or listening authority.
"""
import copy
import hashlib
import hmac
import json
from collections import Counter

VARIANTS = ("N", "E", "H")
DIMENSIONS = ("naturalness", "identity_intelligibility", "expression",
              "groove", "hook", "overall", "artifact_absence")
CHOICES = ("candidate", "original", "no_preference", "unable")
GUARDS = ("source_protection", "rights", "clock_geometry", "independent_truepeak",
          "local_whole_no_degradation", "reference_control")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def token(x):
    return isinstance(x, str) and 0 < len(x) <= 256


def sha(x):
    return isinstance(x, str) and len(x) == 64 and all(c in "0123456789abcdef" for c in x)


def exact(obj, keys):
    return type(obj) is dict and set(obj) == set(keys.split())


def verified(callback, *args):
    try:
        return callable(callback) and callback(*copy.deepcopy(args)) is True
    except Exception:
        return False


def validate_manifest(m):
    require(exact(m, "format batch songs seed_commitment"), "manifest fields")
    require(m["format"] == "r45-listening-lock/1" and token(m["batch"])
            and sha(m["seed_commitment"]), "manifest identity")
    require(type(m["songs"]) is list and len(m["songs"]) == 5, "fixed five")
    seen_ids, seen_families = set(), set()
    for s in m["songs"]:
        require(exact(s, "id family original_sha rights_ref has_lyrics language style baseline references slots"), "song fields")
        require(all(token(s[k]) for k in ("id", "family", "rights_ref", "language", "style"))
                and sha(s["original_sha"]) and type(s["has_lyrics"]) is bool, "song identity")
        require(s["id"] not in seen_ids and s["family"] not in seen_families, "duplicate song/family")
        seen_ids.add(s["id"]); seen_families.add(s["family"])
        b = s["baseline"]
        require(exact(b, "state ref") and b["state"] in ("PLANNED", "UNAVAILABLE")
                and token(b["ref"]), "baseline plan/reason")
        refs = s["references"]
        require(type(refs) is list, "reference list")
        roles = set()
        for ref in refs:
            require(exact(ref, "role sha family grant_ref") and ref["role"] in ("score", "guide", "scoring")
                    and sha(ref["sha"]) and token(ref["family"]) and token(ref["grant_ref"])
                    and ref["role"] not in roles, "reference identity/role")
            roles.add(ref["role"])
        generating = [x for x in refs if x["role"] in ("score", "guide")]
        for x in refs:
            if x["role"] == "scoring":
                require(all(x["sha"] != y["sha"] and x["family"] != y["family"]
                            for y in generating), "independent scoring leakage")
        require(type(s["slots"]) is dict and set(s["slots"]) == set(VARIANTS), "fixed slots")
        for v, slot in s["slots"].items():
            require(type(slot) is dict and slot.get("state") in ("PLANNED", "ABSTAIN"), "slot state")
            if slot["state"] == "ABSTAIN":
                require(exact(slot, "state reason") and token(slot["reason"]), "abstain reason")
                continue
            require(exact(slot, "state dimension min_delta_milli roster plan_ref reference_mode"),
                    "comparison fields")
            require(slot["dimension"] in DIMENSIONS and type(slot["min_delta_milli"]) is int
                    and 0 < slot["min_delta_milli"] <= 4000 and token(slot["plan_ref"])
                    and slot["reference_mode"] in ("none", "score", "guide", "combined"), "locked comparison")
            needed = {"none":set(), "score":{"score"}, "guide":{"guide"},
                      "combined":{"score","guide"}}[slot["reference_mode"]]
            require(needed <= roles, "missing selected reference")
            roster = slot["roster"]
            require(type(roster) is list and 3 <= len(roster) <= 100
                    and all(token(i) for i in roster) and len(set(roster)) == len(roster),
                    "fixed independent roster identifiers")
    return digest(m)


def blind_pair(seed, commitment, lock_sha, song_id, variant, scope):
    """Private custodian only; returns opaque codes and private mapping."""
    require(type(seed) is bytes and len(seed) >= 32 and hashlib.sha256(seed).hexdigest() == commitment
            and sha(lock_sha) and token(song_id) and variant in VARIANTS
            and scope in ("local", "whole"), "blind seed/identity")
    def mac(label):
        payload = json.dumps([lock_sha, song_id, variant, scope, label], separators=(",", ":")).encode()
        return hmac.new(seed, payload, hashlib.sha256).hexdigest()
    items = [(mac("A"), "A"), (mac(variant), variant)]
    require(items[0][0] != items[1][0], "blind code collision")
    return sorted(items)  # HMAC order, mapping must remain private until vote lock


def evaluate(m, lock_sha, records, *, verify_lock, verify_vote, verify_guard):
    """Account only prelocked comparisons; no callback implies no trusted result.

    verify_lock resolves real membership, rights, independent humans, blind lock
    chronology, family isolation/B5 exclusion and source-local preregistration.
    verify_vote resolves identity/independence, language/style suitability,
    authenticated primary scores and preference after blind vote lock.
    verify_guard resolves actual technical/listening-copy evidence and selected
    reference controls; booleans in submitted data alone confer no trust.
    """
    m, records = copy.deepcopy(m), copy.deepcopy(records)
    require(validate_manifest(m) == lock_sha, "manifest drift")
    require(type(records) is list, "records")
    by_slot = {}
    allowed = {(s["id"], v) for s in m["songs"] for v in VARIANTS}
    for rec in records:
        require(exact(rec, "song variant guard votes"), "record fields")
        k = (rec["song"], rec["variant"])
        require(k in allowed and k not in by_slot, "unregistered/duplicate comparison")
        by_slot[k] = rec
    if not verified(verify_lock, m, lock_sha):
        return dict(status="HOLD", reason="actual preregistration unresolved",
                    songs=5, slots=15, improved=0, quality="NOT_ASSESSED", results=[])
    results = []
    for s in m["songs"]:
        for v in VARIANTS:
            slot = s["slots"][v]; rec = by_slot.get((s["id"],v))
            out = dict(song=s["id"], variant=v, improved=False)
            if slot["state"] == "ABSTAIN":
                require(rec is None, "post-lock abstain replacement")
                results.append(dict(out, status="ABSTAIN", reason=slot["reason"]))
                continue
            roster = slot["roster"]; n = len(roster)
            out.update(roster_denominator=n, valid=0, familiar=0, improvement_votes=0)
            if rec is None:
                results.append(dict(out, status="NOT_ASSESSED", missing=n, reason="missing comparison"))
                continue
            g = rec["guard"]
            require(exact(g, "checks local_lu_milli whole_lu_milli evidence_ref"), "guard fields")
            require(type(g["checks"]) is dict and set(g["checks"]) == set(GUARDS)
                    and all(x in ("PASS","FAIL","NOT_ASSESSED") for x in g["checks"].values())
                    and token(g["evidence_ref"]), "guard states")
            guard_trusted = verified(verify_guard, lock_sha, s, v, g)
            lu = [g["local_lu_milli"], g["whole_lu_milli"]]
            require(all(x is None or type(x) is int for x in lu), "LU numeric")
            guard_fail = guard_trusted and ("FAIL" in g["checks"].values()
                          or any(x is not None and abs(x)>200 for x in lu))
            guard_pass = guard_trusted and all(x=="PASS" for x in g["checks"].values()) and all(x is not None and abs(x)<=200 for x in lu)
            require(type(rec["votes"]) is list, "votes")
            counts=Counter(); used=set(); whole_sum=local_sum=0
            for vote in rec["votes"]:
                require(exact(vote, "listener choice local_a local_v whole_a whole_v language_familiar style_familiar evidence_ref"), "vote fields")
                i=vote["listener"]
                require(i in roster and i not in used, "unregistered/duplicate voter")
                used.add(i)
                require(vote["choice"] in CHOICES and type(vote["language_familiar"]) is bool
                        and type(vote["style_familiar"]) is bool and token(vote["evidence_ref"]), "vote identity")
                ratings=[vote[k] for k in ("local_a","local_v","whole_a","whole_v")]
                if vote["choice"]=="unable" or not all(type(x) is int and 1<=x<=5 for x in ratings) or not verified(verify_vote, lock_sha, s, v, vote):
                    counts["invalid"]+=1; continue
                counts["valid"]+=1
                counts[vote["choice"]]+=1
                if vote["style_familiar"] and (vote["language_familiar"] or not s["has_lyrics"]):
                    counts["familiar"]+=1
                local_sum+=vote["local_v"]-vote["local_a"]
                whole_sum+=vote["whole_v"]-vote["whole_a"]
            valid=counts["valid"]; good=counts["candidate"]
            out.update(valid=valid,familiar=counts["familiar"],improvement_votes=good,
                       original_votes=counts["original"],no_preference=counts["no_preference"],
                       invalid=counts["invalid"],missing=n-len(used),
                       whole_delta_sum=whole_sum,local_delta_sum=local_sum,
                       guard="FAIL" if guard_fail else "PASS" if guard_pass else "NOT_ASSESSED")
            if guard_fail:
                status="REJECTED"
            elif not guard_pass or valid<3 or counts["familiar"]<1:
                status="NOT_ASSESSED"
            elif 2*good>n and 1000*whole_sum>=slot["min_delta_milli"]*valid and local_sum>=0:
                status="IMPROVED";out["improved"]=True
            else:
                status="NOT_IMPROVED"
            results.append(dict(out,status=status))
    improved=len({x["song"] for x in results if x["improved"]})
    terminal = sum(x["status"] != "NOT_ASSESSED" for x in results)
    assessed = sum(x["status"] in ("IMPROVED", "NOT_IMPROVED", "REJECTED") for x in results)
    target = ("EXPLORATORY_TARGET_MET" if improved >= 3 else
              "HOLD" if terminal < 15 else "EXPLORATORY_TARGET_NOT_MET")
    return dict(status=target, songs=5, slots=15, improved=improved,
                terminal_slots=terminal, assessed_slots=assessed,
                evidence_complete=terminal == 15,
                quality="EXPLORATORY_ONLY" if assessed else "NOT_ASSESSED", results=results)
