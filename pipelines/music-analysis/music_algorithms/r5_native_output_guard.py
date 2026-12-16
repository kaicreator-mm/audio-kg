"""R5 offline native PCM comparison guard; not a renderer or qualification."""
import hashlib
import json
import numpy as np


def seal(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def pcm_pin(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def spans(value, n):
    if not isinstance(value, list):
        raise ValueError('SPANS')
    out = []
    for s in value:
        if (type(s) is not list or len(s) != 2 or any(type(i) is not int for i in s)
                or not 0 <= s[0] < s[1] <= n):
            raise ValueError('SPAN')
        if out and s[0] < out[-1][1]:
            raise ValueError('SPAN_ORDER')
        if out and s[0] == out[-1][1]:
            out[-1][1] = s[1]
        else:
            out.append(s.copy())
    return out


def covered(required, permitted):
    j = 0
    for a, b in required:
        while j < len(permitted) and permitted[j][1] <= a:
            j += 1
        if j == len(permitted) or not permitted[j][0] <= a < b <= permitted[j][1]:
            return False
    return True


def compare_native(original, candidate, *, joined, expected_candidate_sha256,
                   clock_map, editable, protected, unknown):
    """Compare arrays against a sealed HOLD/NO_CHANGE draft and explicit maps.

    This is a consistency witness only. Caller-supplied maps are unqualified;
    identity native mapping only, no scalar-relative or resampled comparison.
    A changed draft candidate can pass comparison but cannot gain eligibility.
    """
    def hold(reason, **extra):
        return dict(state='HOLD', reason=reason, execution_authority=False,
                    edit_eligible=False, **extra)
    try:
        body = dict(joined); jid = body.pop('join_id')
        if (seal(body) != jid or body['schema'] != 'r5-joined-draft-v1'
                or body['state'] not in ('HOLD', 'NO_CHANGE')
                or body['execution_authority'] is not False or body['edit_eligible'] is not False):
            return hold('DRAFT_BINDING')
        g = body['geometry']; n = g['frames']; rate = g['rate']
        if (type(rate) is not int or rate not in (44100, 48000) or type(n) is not int
                or not rate <= n <= 300 * rate or g['channels'] != 2):
            return hold('NATIVE_GEOMETRY')
        for x in (original, candidate):
            if (not isinstance(x, np.ndarray) or x.dtype != np.dtype('<f4') or x.shape != (n, 2)
                    or not np.isfinite(x).all() or np.max(np.abs(x)) > 2):
                return hold('PCM_GEOMETRY_OR_RANGE')
        src, dst = pcm_pin(original), pcm_pin(candidate)
        if src != body['source_pcm_sha256'] or dst != expected_candidate_sha256:
            return hold('PCM_PIN')
        if clock_map != dict(kind='IDENTITY_NATIVE', origin_clock_id=body['clock_id'],
                             origin_pcm_sha256=src, output_pcm_sha256=dst, geometry=g):
            return hold('CLOCK_MAP_UNSUPPORTED')
        fp = spans(body['planned_native_footprint'], n)
        allow, protect, unresolved = (spans(v, n) for v in (editable, protected, unknown))
        # Require all influence, not just the modified samples, to fit the
        # declared editable regions and avoid protected/unresolved ranges.
        if not covered(fp, allow):
            return hold('FOOTPRINT_NOT_EDITABLE')
        if any(max(a, c) < min(b, d) for a, b in fp for c, d in protect + unresolved):
            return hold('PROTECTED_OR_UNKNOWN_INFLUENCE')
        if body['state'] == 'NO_CHANGE' and fp:
            return hold('NO_CHANGE_FOOTPRINT')
        # Bitwise float comparison (including signed zero), not tolerance.
        changed = np.any(original.view('<u4') != candidate.view('<u4'), axis=1)
        count = int(np.count_nonzero(changed))
        cursor = 0
        for a, b in fp:
            if changed[cursor:a].any():
                return hold('OUTSIDE_FOOTPRINT_CHANGED', changed_frames=count)
            cursor = b
        if changed[cursor:].any():
            return hold('OUTSIDE_FOOTPRINT_CHANGED', changed_frames=count)
        if any(changed[a:b].any() for a, b in protect + unresolved):
            return hold('PROTECTED_OR_UNKNOWN_CHANGED', changed_frames=count)
        if body['state'] == 'NO_CHANGE' and count:
            return hold('NO_CHANGE_MUTATED', changed_frames=count)
        witness = dict(schema='r5-native-comparison-v1', state='CONSISTENT_UNQUALIFIED',
                       join_id=jid, source_pcm_sha256=src, output_pcm_sha256=dst,
                       clock_map_sha256=seal(clock_map), protection_map_sha256=seal(dict(editable=allow, protected=protect, unknown=unresolved)),
                       geometry=g, planned_native_footprint=fp, changed_frames=count,
                       comparison='BITWISE_ORIGINAL_OUTSIDE_FOOTPRINT',
                       mapping_evidence='CALLER_DECLARED_IDENTITY_ONLY',
                       peak_and_recombination='NOT_ASSESSED', quality='NOT_ASSESSED',
                       execution_authority=False, edit_eligible=False)
        witness['witness_id'] = seal(witness)
        return witness
    except (KeyError, TypeError, ValueError, OverflowError):
        return hold('INVALID_DESCRIPTOR')
