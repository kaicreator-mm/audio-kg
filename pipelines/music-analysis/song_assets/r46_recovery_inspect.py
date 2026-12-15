"""Read-only recovery inspection; never consumes a grant, dispatches or deletes."""
import hashlib
import json
import pathlib
import stat

def sha(b):
    return hashlib.sha256(b).hexdigest()

def inspect(ledger, track, destination):
    """Report evidence only. Caller must supply authenticated current ledger.
    An IN_FLIGHT record never implies that its worker has stopped.
    """
    def result(state, **kw):
        return dict(state=state, retry_allowed=False, execution_authority=False,
                    mutation_allowed=False, **kw)
    try:
        g=ledger["private_experiment_grants"][track]
        claim=g["claim"]; d=g["dispatch"]; status=d["state"]
        c=ledger["concurrency"]
        matches=[(kind,x) for kind in ("pending_claims","completed_claims")
                 for x in c[kind] if x.get("claim")==claim and x.get("task")==537]
        if len(matches)!=1:
            return result("HOLD_CLAIM_BINDING")
        kind,r=matches[0]
        if (r.get("dispatch")!=d or r.get("recipe_sha256")!=g["recipe_sha256"]
                or r.get("state")!=g["state"]):
            return result("HOLD_CLAIM_BINDING")
        if (status=="CONSUMED" and (g["state"]!="CONSUMED" or g["remaining_candidates"]!=0)
            or status in ("READY_ONCE","IN_FLIGHT") and (g["state"]!="RESERVED" or kind!="pending_claims")):
            return result("HOLD_LEDGER_STATE")
        dest=pathlib.Path(destination)
        if (not dest.is_absolute() or str(dest)!=g["destination"] or
                dest.parent.resolve()!=dest.parent or dest.is_symlink()):
            return result("HOLD_DESTINATION")
        if not dest.exists():
            if status=="CONSUMED" and d.get("outcome",{}).get("state")=="COMMITTED_PRIVATE_CANDIDATE":
                return result("HOLD_MISSING_COMMITTED_ARTIFACT")
            return result("HOLD_NO_PUBLISHED_ARTIFACT",dispatch_state=status)
        if not dest.is_dir() or stat.S_IMODE(dest.stat().st_mode)!=0o700:
            return result("HOLD_DESTINATION")
        receipt=dest/"COMMITTED.json"; wav=dest/"candidate.wav"
        if not receipt.exists():
            return result("HOLD_UNPUBLISHED_ARTIFACT",dispatch_state=status)
        if receipt.is_symlink() or wav.is_symlink() or not receipt.is_file() or not wav.is_file():
            return result("HOLD_ARTIFACT_LAYOUT")
        if not 0<receipt.stat().st_size<=65536 or not 0<wav.stat().st_size<=128*1024**2:
            return result("HOLD_ARTIFACT_SIZE")
        raw=receipt.read_bytes(); q=json.loads(raw)
        with wav.open("rb") as f:
            wav_hash=hashlib.file_digest(f,"sha256").hexdigest()
        if (q.get("state")!="COMMITTED_PRIVATE_CANDIDATE" or q.get("recipe_sha256")!=g["recipe_sha256"]
            or q.get("wav_sha256")!=wav_hash or q.get("formal_adoption") is not False):
            return result("HOLD_ARTIFACT_BINDING")
        if status!="CONSUMED":
            return result("HOLD_PUBLISHED_RECONCILIATION",dispatch_state=status,
                          receipt_sha256=sha(raw),wav_sha256=wav_hash)
        outcome=d["outcome"]
        keys=("state","recipe_sha256","source_sha256","wav_sha256","output_pcm_sha256","clock_id","rate","frames","channels","gain_db")
        if any(k not in q or k not in outcome or q[k]!=outcome[k] for k in keys):
            return result("HOLD_TERMINAL_BINDING")
        if kind!="completed_claims":
            return result("HOLD_TERMINAL_ACCEPTANCE_REQUIRED",receipt_sha256=sha(raw),wav_sha256=wav_hash)
        if not r.get("terminal_acceptance") or r.get("artifact_receipt_sha256")!=sha(raw):
            return result("HOLD_ARCHIVE_BINDING")
        return result("ARCHIVED_ARTIFACT_MATCH",receipt_sha256=sha(raw),wav_sha256=wav_hash,
                      source_sha256=q["source_sha256"],output_pcm_sha256=q["output_pcm_sha256"],
                      terminal_acceptance=r["terminal_acceptance"],run_id=d["run_id"])
    except (KeyError,TypeError,ValueError,OSError,AttributeError):
        return result("HOLD_READ_OR_SCHEMA")
