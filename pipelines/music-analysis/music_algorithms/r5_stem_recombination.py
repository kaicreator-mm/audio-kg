"""Offline native-clock stem delta preview, never a route qualification."""
import math
import subprocess

import numpy as np

from .r46_mix_headroom import measure
from .r5_native_output_guard import covered, pcm_pin, seal, spans


# Initial exact-alignment engineering lane: tiny float32 summation residual,
# not a general separator confidence threshold. Longer/unaligned material
# needs explicit alignment and influence mapping, not implicit conversion.
_CLOSURE_MAX_ABS = 2e-6
_ROUNDING_MAX_ABS = 4 * float(np.finfo(np.float32).eps)


def recombine_preview(mix, vocal, accompaniment, revised_vocal, *, rate,
                      clock_id, expected_pins, footprint, editable, protected,
                      unknown, ceiling_db=-1.0):
    """Overlay only the vocal delta on an aligned original stereo mixture.

    Arrays must already share a native zero-origin grid; no resampling, stem
    separation, file intake, rendering dispatch, or source authority. This
    conservative arithmetic preview does not infer independent stem purity or
    permit edits. Every rejection returns the immutable-original copy.
    """
    if not isinstance(mix, np.ndarray):
        raise ValueError('MIX_ARRAY_REQUIRED')

    def hold(reason, **detail):
        return mix.copy(), dict(state='HOLD', reason=reason,
                                execution_authority=False, edit_eligible=False,
                                **detail)

    try:
        if (type(rate) is not int or rate not in (44100, 48000)
                or not isinstance(clock_id, str) or not 0 < len(clock_id) <= 256
                or type(ceiling_db) not in (int, float)
                or not math.isfinite(ceiling_db) or not -6 <= ceiling_db <= -1):
            return hold('NATIVE_CLOCK_OR_CEILING')
        arrays = dict(mix=mix, vocal=vocal, accompaniment=accompaniment,
                      revised_vocal=revised_vocal)
        if (mix.ndim != 2 or mix.shape[1] != 2 or
                not rate <= len(mix) <= 30*rate):
            return hold('NATIVE_GEOMETRY')
        n = len(mix)
        if any(not isinstance(x, np.ndarray) or x.shape != mix.shape
               or x.dtype != np.dtype('<f4') or not np.isfinite(x).all()
               or np.max(np.abs(x)) > 2 for x in arrays.values()):
            return hold('NATIVE_GEOMETRY')
        pins = {name: pcm_pin(x) for name, x in arrays.items()}
        if expected_pins != pins:
            return hold('STEM_PIN')
        fp, allowed, p, u = (spans(v, n) for v in
                             (footprint, editable, protected, unknown))
        if not covered(fp, allowed):
            return hold('FOOTPRINT_NOT_EDITABLE')
        if any(max(a,c) < min(b,d) for a,b in fp for c,d in p+u):
            return hold('PROTECTED_OR_UNKNOWN_INFLUENCE')
        changed = np.any(vocal.view('<u4') != revised_vocal.view('<u4'), axis=1)
        cursor = 0
        for a, b in fp:
            if changed[cursor:a].any():
                return hold('VOCAL_CHANGED_OUTSIDE_FOOTPRINT')
            cursor = b
        if changed[cursor:].any():
            return hold('VOCAL_CHANGED_OUTSIDE_FOOTPRINT')

        # Verify closure of the original decomposition using float64;
        # preserve its tiny residual rather than reconstruct the mix anew.
        residual = mix.astype(np.float64) - vocal - accompaniment
        before = float(np.max(np.abs(residual)))
        if before > _CLOSURE_MAX_ABS:
            return hold('ORIGINAL_MIXTURE_RESIDUAL', residual_max_abs=before)
        output = mix.copy()
        for a, b in fp:
            # Never rewrite even one bit of an unmodified sample, including
            # signed zero, even within declared influence.
            old = vocal[a:b].astype(np.float64)
            new = revised_vocal[a:b].astype(np.float64)
            mask = vocal[a:b].view('<u4') != revised_vocal[a:b].view('<u4')
            z = (mix[a:b].astype(np.float64) + (new-old)).astype('<f4')
            output[a:b][mask] = z[mask]
        if not np.isfinite(output).all() or np.max(np.abs(output)) > 2:
            return hold('OUTPUT_RANGE')
        after_residual = output.astype(np.float64) - revised_vocal - accompaniment
        drift = float(np.max(np.abs(after_residual-residual)))
        if drift > _ROUNDING_MAX_ABS:
            return hold('RECOMBINATION_RESIDUAL_DRIFT', residual_drift_max_abs=drift)
        modified = np.any(output.view('<u4') != mix.view('<u4'), axis=1)
        cursor = 0
        for a,b in fp:
            if modified[cursor:a].any():
                return hold('MIX_CHANGED_OUTSIDE_FOOTPRINT')
            cursor = b
        if modified[cursor:].any():
            return hold('MIX_CHANGED_OUTSIDE_FOOTPRINT')
        if pins != {name: pcm_pin(x) for name,x in arrays.items()}:
            return hold('INPUT_MUTATED')
        count = int(np.count_nonzero(modified))
        peak = None
        if count:
            try:
                peak = measure(output, rate)
            except (ValueError, OSError, subprocess.SubprocessError):
                return hold('OUTPUT_PEAK_UNAVAILABLE')
            value = peak['conservative_peak_db']
            if value is None or value > ceiling_db:
                return hold('OUTPUT_PEAK', measurement=peak)
        receipt = dict(schema='r5-stem-delta-preview-v1',
                       state='CONSISTENT_UNQUALIFIED' if count else 'NO_CHANGE_UNQUALIFIED',
                       native_clock_id=clock_id, geometry=dict(rate=rate,frames=n,channels=2),
                       source_pins=pins, output_pcm_sha256=pcm_pin(output),
                       footprint=fp, protection_map_sha256=seal(dict(editable=allowed,protected=p,unknown=u)),
                       original_residual_max_abs=before, residual_drift_max_abs=drift,
                       changed_frames=count, output_peak=peak,
                       method='ORIGINAL_MIX_PLUS_VOCAL_DELTA',
                       alignment='CALLER_DECLARED_IDENTITY_ONLY',
                       stem_purity='NOT_ASSESSED', quality='NOT_ASSESSED',
                       execution_authority=False, edit_eligible=False)
        receipt['receipt_id'] = seal(receipt)
        return output, receipt
    except (KeyError, TypeError, ValueError, OverflowError):
        return hold('INVALID_DESCRIPTOR')
