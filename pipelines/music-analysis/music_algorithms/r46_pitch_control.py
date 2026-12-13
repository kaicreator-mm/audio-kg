"""R46 E03: conservative note-center candidate for generated 48 kHz mono DEV.
Existing PSOLA is intentionally restricted to +/-50 cents; no arbitrary shift,
formant guarantee, source authority or real-song qualification is implied.
"""
import numpy as np
from .vocal_local_pitch_edit import edit_local_pitch

def plan_note(f0, confidence, target_hz, *, independent_agreement=False):
    """Separate robust center and expressive residual in log-frequency space."""
    f = np.asarray(f0, dtype=float)
    c = np.asarray(confidence, dtype=float)
    def refuse(reason):
        return {"state": "ABSTAIN", "reason": reason}
    if f.ndim != 1 or f.size < 12 or c.shape != f.shape or not np.isfinite(f).all() or not np.isfinite(c).all() or np.any((f < 80) | (f > 600)) or np.any((c < .85) | (c > 1)):
        return refuse("UNQUALIFIED_OBSERVATION")
    if independent_agreement is not True:
        return refuse("INDEPENDENT_AGREEMENT_REQUIRED")
    if isinstance(target_hz, (bool, np.bool_)) or not isinstance(target_hz, (int, float, np.integer, np.floating)) or not np.isfinite(target_hz) or not 80 <= target_hz <= 600:
        return refuse("EXPLICIT_TARGET_REQUIRED")
    offset = 1200 * np.log2(f / target_hz)
    center = float(np.median(offset))
    residual = offset - center
    # Do not mistake a transition, octave conflict, or multi-note region for a note.
    if np.max(np.abs(residual)) > 150 or np.max(np.abs(np.diff(offset))) > 100:
        return refuse("UNSTABLE_OR_MULTI_NOTE")
    if abs(center) <= 10:
        return {"state": "NO_CHANGE", "center_cents": center}
    # Only select an already supported backend magnitude, never quantize arbitrary
    # requests to a supported shift. More general strengths need another renderer.
    shift = -50 if center > 0 else 50
    if abs(center + shift) > 10:
        return refuse("NO_QUALIFIED_SHIFT")
    return {"state": "CANDIDATE", "center_cents": center, "shift_cents": shift,
            "target_hz": float(target_hz), "residual_cents": residual.tolist(),
            "route": "EXISTING_DEV_PSOLA", "formant": "NOT_ASSESSED"}

def render_note(pcm, marks, pitch_rows, confidence, target_hz, *, editable, protected=(), independent_agreement=False, generated_dev=False):
    """Render only an explicitly admitted generated candidate, with exact rollback."""
    x = np.asarray(pcm)
    if x.dtype != np.dtype("<f4") or x.ndim != 1 or not 4800 <= len(x) <= 1440000 or not np.isfinite(x).all() or np.max(np.abs(x)) > 1:
        raise ValueError("invalid PCM")
    def refuse(reason):
        return x.copy(), {"state": "ABSTAIN", "reason": reason}
    if generated_dev is not True:
        return refuse("GENERATED_SCOPE_REQUIRED")
    p = np.asarray(pitch_rows, dtype=float)
    m = np.asarray(marks)
    if p.ndim != 2 or p.shape[1] != 2 or len(p) < 12 or not np.isfinite(p).all() or np.any(np.diff(p[:,0]) <= 0) or np.max(np.diff(p[:,0])) > 1200:
        return refuse("INVALID_PITCH_CLOCK")
    if m.ndim != 1 or m.dtype.kind not in "iu" or len(m) < 12 or len(m) > 2400 or np.any(m < 0) or np.any(m >= len(x)):
        return refuse("INVALID_MARKS")
    m = m.astype(np.int64)
    d = np.diff(m)
    if np.any((d < 80) | (d > 960)) or np.any(np.abs(np.diff(d)) > .25*d[:-1]) or p[0,0] > m[0] or p[-1,0] < m[-1]:
        return refuse("MARK_GEOMETRY")
    support = (int(m[1]), int(m[-2]))
    def span(v):
        return isinstance(v, (tuple,list)) and len(v)==2 and all(type(i) is int for i in v) and 0 <= v[0] < v[1] <= len(x)
    if not span(editable) or not isinstance(protected, (tuple,list)) or not all(span(v) for v in protected):
        return refuse("INVALID_PROTECTION")
    if support[0] < editable[0] or support[1] > editable[1] or any(a < support[1] and b > support[0] for a,b in protected):
        return refuse("PROTECTION_OVERLAP")
    pred = np.interp((m[:-1]+m[1:])/2, p[:,0], p[:,1])
    if np.any(pred <= 0) or np.max(np.abs(1200*np.log2((48000/d)/pred))) > 100:
        return refuse("MARK_F0_CONFLICT")
    plan = plan_note(p[:,1], confidence, target_hz, independent_agreement=independent_agreement)
    if plan["state"] != "CANDIDATE":
        return x.copy(), plan
    try:
        y, receipt = edit_local_pitch(x, m, plan["shift_cents"], explicit_dev=True)
    except ValueError:
        return refuse("BACKEND_REFUSAL")
    a,b = support
    if y.shape != x.shape or y.dtype != x.dtype or not np.isfinite(y).all() or y[:a].tobytes()!=x[:a].tobytes() or y[b:].tobytes()!=x[b:].tobytes():
        return refuse("BACKEND_GEOMETRY_OR_PROTECTION")
    return y, {"state":"RENDERED_GENERATED", "plan":plan, "render":receipt, "real_quality":"NOT_ASSESSED"}
