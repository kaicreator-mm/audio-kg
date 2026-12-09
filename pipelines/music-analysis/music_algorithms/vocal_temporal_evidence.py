"""Diagnostic temporal evidence; not vocal identity, vibrato or F0 truth."""
import numpy as np


def describe(samples, pitches):
    """One native-aligned 16 kHz second; 28 existing 2048/512 F0 cells.

    Shape changes use gain-normalized broad spectral bands, not formants.
    Pitch transitions never bridge missing candidates or second boundaries.
    """
    x = np.asarray(samples, dtype=np.float64)
    p = np.array([np.nan if v is None else v for v in pitches], dtype=float)
    if x.shape != (16000,) or not np.isfinite(x).all() or p.shape != (28,):
        raise ValueError("expected finite mono second and 28 pitch cells")
    if any(v is not None and (not np.isfinite(v) or v <= 0) for v in pitches):
        raise ValueError("invalid pitch candidate")
    frames = np.stack([x[i*512:i*512+2048] for i in range(28)])
    peaks = np.max(np.abs(frames), axis=1)
    nz = peaks > 0
    normalized = np.divide(frames, peaks[:, None], out=np.zeros_like(frames), where=nz[:, None])
    power = np.abs(np.fft.rfft(normalized*np.hanning(2048)))**2
    hz = np.fft.rfftfreq(2048, 1/16000)
    edges = [0, 250, 500, 1000, 2000, 4000, 8000.1]
    bands = np.stack([power[:, (hz >= a) & (hz < b)].sum(axis=1) for a, b in zip(edges, edges[1:])], axis=1)
    total = bands.sum(axis=1)
    valid = nz & (total > 0)
    shape = np.divide(bands, total[:, None], out=np.zeros_like(bands), where=valid[:, None])
    consecutive = valid[1:] & valid[:-1]
    flux = np.abs(np.diff(shape, axis=0)).sum(axis=1)[consecutive]/2
    voiced = np.isfinite(p)
    pairs = voiced[1:] & voiced[:-1]
    logp = np.zeros(28)
    logp[voiced] = np.log2(p[voiced])
    steps = 1200*np.diff(logp)[pairs]
    return {"spectral_pairs": int(len(flux)), "shape_flux_median": float(np.median(flux)) if len(flux) else None,
            "shape_flux_max": float(np.max(flux)) if len(flux) else None,
            "pitch_pairs": int(len(steps)), "pitch_step_abs_median_cents": float(np.median(np.abs(steps))) if len(steps) else None,
            "octave_like_steps": int(np.sum(np.abs(np.abs(steps)-1200) <= 100)),
            "voiced_runs": int(voiced[0]) + int(np.sum(voiced[1:] & ~voiced[:-1])),
            "identity": "NOT_ASSESSED", "f0_truth": "NOT_ASSESSED"}
