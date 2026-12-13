"""Existing immutable ACU bundle replay, scoped I01P terminalization.

Caller owns the authoritative, serialized grant resolver and a fresh Lifecycle
per invocation. No new bundle, DSP, registry, or route permission is created.
"""
import copy
import acu_live_consumer as live
from acu_live_cancel import Cancelled, Lifecycle


def replay_existing(store, receipt, pcm, *, lifecycle, grant, authorize):
    """Linearize replay response vs cancellation using the existing lock.

    authorize(grant, ref) must resolve current exact authority; it must not
    reenter Lifecycle or block on a lock held by a canceller. This is not a
    distributed authority lock. I01 owns the actual caller integration.
    """
    if not isinstance(store, live.Store) or not isinstance(lifecycle, Lifecycle):
        raise TypeError("existing Store and fresh Lifecycle required")
    if lifecycle.terminal:
        raise ValueError("terminal Lifecycle cannot be reused")
    receipt, grant = copy.deepcopy(receipt), copy.deepcopy(grant)
    ref = None

    def permitted():
        try:
            return callable(authorize) and authorize(copy.deepcopy(grant), ref) is True
        except Exception:
            return False

    def terminal(status, **fields):
        # No new Store.put: only the response decision is linearized.
        try:
            with lifecycle.commit():
                if status in ("RENDERED", "FAILED") and not permitted():
                    return dict(status="BLOCKED", reason="current grant unresolved")
                return dict(status=status, **fields)
        except Cancelled:
            lifecycle.finish(lambda _: None, None)
            return dict(status="CANCELLED", reason="cancelled before replay terminal")

    try:
        lifecycle.check()
        ref = live.acu.digest(receipt)
        if not permitted():
            return terminal("BLOCKED", reason="current grant unresolved")
        live.need(type(pcm) is bytes and len(pcm) == live.PCM_BYTES
                  and live.sha(pcm) == receipt["output_sha256"], "expected bundle digest")
        try:
            actual = store.get(ref)
            live.need(actual == (receipt, pcm), "existing immutable output mismatch")
        except (OSError, ValueError, TypeError, KeyError, RuntimeError):
            # Expected prior commit could be corrupt/missing. Never delete it
            # or claim rollback; the caller reconciles the expected reference.
            return terminal("FAILED", reconciliation_required=True,
                            possible_committed_ref=ref, reason="existing bundle readback unresolved")
        return terminal("RENDERED", output_ref=ref, replayed=True)
    except Cancelled:
        lifecycle.finish(lambda _: None, None)
        return dict(status="CANCELLED", reason="cancelled before replay readback")
    except (ValueError, TypeError, KeyError, OSError, RuntimeError):
        return terminal("REJECTED", reason="invalid expected bundle")
