"""Research-only exact-length tail reconciliation for a separately rendered PCM.

No renderer invocation, note inference, real-source authority, or quality claim.
For a complete isolated clip, cosine taper to zero at the retained endpoint;
for protected tail coordinates abstain rather than alter the requested support.
"""
import hashlib
import numpy as np

RATE = 48000
MAX_DRIFT = 960
FADE = 240


def _valid(x):
    return (type(x) is np.ndarray and x.dtype == np.dtype('<f4')
            and x.ndim == 1 and 4800 <= len(x) <= 30 * RATE
            and np.isfinite(x).all() and np.max(np.abs(x)) <= 1)


def _sha(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def reconcile(source, rendered, *, tail_edit_allowed):
    """New independent raised-cosine candidate; exact raw on zero drift.

    Caller must explicitly declare terminal editing permissible. No policy or
    authorization is inferred from that declaration. On refusal return source.
    Fade is fixed at 5 ms; no panel-dependent optimization.
    """
    if not _valid(source) or type(tail_edit_allowed) is not bool:
        raise ValueError('bounded mono48k float32 source and explicit tail flag required')
    n = len(source)
    def done(y, state, **details):
        return y, dict(state=state, rate=RATE, source_frames=n,
                       output_frames=len(y), source_sha256=_sha(source),
                       output_sha256=_sha(y), quality='NOT_ASSESSED',
                       execution_authority=False, **details)
    if not _valid(rendered):
        return done(source.copy(), 'ABSTAIN_RENDER_INVALID')
    delta = len(rendered) - n
    info = dict(raw_frames=len(rendered), raw_sha256=_sha(rendered), raw_delta_frames=delta)
    if abs(delta) > MAX_DRIFT:
        return done(source.copy(), 'ABSTAIN_DRIFT', **info)
    if delta == 0:
        return done(rendered.copy(), 'EXACT', **info, edit_support=None)
    if not tail_edit_allowed:
        return done(source.copy(), 'ABSTAIN_TAIL_PROTECTED', **info)
    k = min(n, len(rendered))
    start = k - FADE
    y = np.zeros(n, dtype='<f4')
    y[:k] = rendered[:k]
    ramp = (0.5 + 0.5 * np.cos(np.pi * np.arange(FADE) / (FADE - 1))).astype('<f4')
    ramp[0], ramp[-1] = 1, 0
    y[start:k] *= ramp
    # Canonical endpoint +0; only the declared tail may be touched.
    y[k-1] = 0
    changed = y[start:k].astype(float) - rendered[start:k].astype(float)
    return done(y, 'COSINE_TRIM' if delta > 0 else 'COSINE_PAD', **info,
                edit_support=[start, n], removed_frames=max(delta, 0),
                padded_frames=max(-delta, 0), fade_frames=FADE,
                tail_change_rms=float(np.sqrt(np.mean(changed**2))))
