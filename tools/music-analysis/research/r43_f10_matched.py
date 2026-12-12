"""F10 evaluator-only matched-pair adapter composing two accepted metric modules verbatim.

One frozen digest/rate/support binding; three common immutable snapshots; other is stem-only;
receipt reconciliation; explicit identifiability/silence/zero-scale states. No separator,
no thresholds, no quality/authority, no estimated-stem-as-truth, no new dependencies.
"""
import hashlib
import math
import numpy as np
import r43_stem_measure as stem_metrics
import r43_stem_harm as harm_metrics

RATE = 48000
FORMAT = 'audio-kg-r43-f10-matched-evaluator/1'


def _snapshot(x, tag):
    """Immutable PCM snapshot for the relevant metric family."""
    if (type(x) is not np.ndarray or x.dtype != np.dtype('<f4') or x.ndim != 1
            or not 1024 <= x.size <= 30 * RATE or not np.isfinite(x).all()
            or np.any(np.abs(x) > 1)):
        raise ValueError(f'bounded normalized mono48k float32 PCM required: {tag}')
    snap = np.frombuffer(x.tobytes(order='C'), dtype='<f4')
    snap.setflags(write=False)
    return snap


def _sha(x):
    return hashlib.sha256(x.tobytes(order='C')).hexdigest()


def measure_matched(dry, other, frozen, candidate, support, *, expected_frozen_sha256):
    """Both evaluators share dry/frozen/candidate; other is stem-only.

    Reconciliation covers rate/frames/support, all component hashes, the frozen
    digest binding and the two distinct exterior semantics (numeric vs byte).
    Silence/nonidentifiable/zero-baseline states pass through explicitly; this
    composition adds no threshold, quality judgment or execution authority.
    """
    snaps = {k: _snapshot(v, k) for k, v in
             (('dry', dry), ('other', other), ('frozen', frozen), ('candidate', candidate))}
    n = snaps['dry'].size
    if any(s.size != n for s in snaps.values()):
        raise ValueError('aligned sample clocks required')
    if (type(support) is not tuple or len(support) != 2
            or any(type(k) is not int for k in support)
            or not 0 <= support[0] < support[1] <= n or support[1] - support[0] < 1024):
        raise ValueError('fixed evaluation support required')
    if (type(expected_frozen_sha256) is not str
            or bytes.fromhex(expected_frozen_sha256).hex() != expected_frozen_sha256
            or _sha(snaps['frozen']) != expected_frozen_sha256):
        raise ValueError('frozen comparator digest mismatch')

    ev = stem_metrics.measure(snaps['dry'], snaps['other'], snaps['frozen'],
                              snaps['candidate'], support)
    ah = harm_metrics.measure(snaps['dry'], snaps['frozen'], snaps['candidate'], support,
                           sample_rate=RATE,
                           expected_frozen_sha256=expected_frozen_sha256)

    a, b = support
    expected_outside = n - (b - a)
    try:
        for receipt in (ev, ah):
            if (type(receipt) is not dict
                    or type(receipt['rate']) is not int or receipt['rate'] != RATE
                    or type(receipt['frames']) is not int or receipt['frames'] != n
                    or type(receipt['support']) is not tuple or receipt['support'] != support
                    or any(type(k) is not int for k in receipt['support'])
                    or type(receipt['outside_frames']) is not int
                    or receipt['outside_frames'] != expected_outside
                    or type(receipt['quality']) is not str
                    or receipt['quality'] != 'NOT_ASSESSED'
                    or receipt['execution_authority'] is not False):
                raise ValueError('receipt geometry or scope mismatch')
        frozen_pcm, candidate_pcm = snaps['frozen'], snaps['candidate']
        numeric_exact = bool(np.array_equal(frozen_pcm[:a], candidate_pcm[:a])
                             and np.array_equal(frozen_pcm[b:], candidate_pcm[b:]))
        byte_exact = (frozen_pcm[:a].tobytes() == candidate_pcm[:a].tobytes()
                      and frozen_pcm[b:].tobytes() == candidate_pcm[b:].tobytes())
        if ev['outside_exact'] is not numeric_exact or ah['outside_byte_exact'] is not byte_exact:
            raise ValueError('receipt exterior mismatch')
        for hashes, keys in ((ev['pcm_sha256'], ('dry', 'other', 'frozen', 'candidate')),
                             (ah['sha256'], ('dry', 'frozen', 'candidate'))):
            if type(hashes) is not dict or any(type(hashes[k]) is not str for k in keys):
                raise ValueError('malformed component hashes')
        reconciliation = {
            'rate_agrees': True, 'frames_agrees': True, 'support_agrees': True,
            'outside_frames_agrees': True,
            'dry_hash_agrees': ev['pcm_sha256']['dry'] == ah['sha256']['dry'] == _sha(snaps['dry']),
            'frozen_hash_agrees': (ev['pcm_sha256']['frozen'] == ah['sha256']['frozen']
                                   == _sha(snaps['frozen']) == expected_frozen_sha256),
            'candidate_hash_agrees': (ev['pcm_sha256']['candidate'] == ah['sha256']['candidate']
                                      == _sha(snaps['candidate'])),
        }
        if not all(reconciliation.values()) or ev['pcm_sha256']['other'] != _sha(snaps['other']):
            raise ValueError('receipt reconciliation mismatch')
        ref = ev['reference_state']
        ratio = ev['singular_ratio']
        unavailable = ('SILENT_TARGET', 'SILENT_OTHER', 'NONIDENTIFIABLE')
        if type(ref) is not str or ref not in ('IDENTIFIABLE', *unavailable):
            raise ValueError('invalid reference state')
        if ref in unavailable[:2]:
            if ratio is not None:
                raise ValueError('silent reference ratio must be unavailable')
        elif (type(ratio) not in (int, float) or not 0 <= ratio <= 1
              or not math.isfinite(ratio)
              or (ratio >= stem_metrics.MIN_SINGULAR_RATIO) != (ref == 'IDENTIFIABLE')):
            raise ValueError('invalid identifiability ratio')
        sdr_states = ('SILENT_REFERENCE', 'SILENT_ESTIMATE', 'NO_PROJECTION',
                      'PERFECT_SCALE_MATCH', 'MEASURED')
        for key in ('baseline', 'candidate'):
            state = ev[key]['si_sdr']['state']
            if type(state) is not str or state not in sdr_states:
                raise ValueError('invalid SI-SDR state')
        attenuation = ev['leakage_attenuation']['state']
        allowed = ('ZERO_BASELINE', 'ZERO_REMAINING', 'MEASURED') if ref == 'IDENTIFIABLE' else (ref,)
        if type(attenuation) is not str or attenuation not in allowed:
            raise ValueError('invalid leakage attenuation state')
        count = ah['candidate']['full_scale_samples']
        if type(count) is not int or not 0 <= count <= b - a:
            raise ValueError('invalid full-scale sample count')
        states = dict(
            reference_state=ev['reference_state'], identifiability_ratio=ev['singular_ratio'],
            si_sdr_baseline_state=ev['baseline']['si_sdr']['state'],
            si_sdr_candidate_state=ev['candidate']['si_sdr']['state'],
            leakage_attenuation_state=ev['leakage_attenuation']['state'],
            perfect_scale_samples_candidate=ah['candidate']['full_scale_samples'],
            signed_zero_exterior_note='outside_exact is numeric; outside_byte_exact is byte-level',
        )
    except (KeyError, TypeError) as exc:
        raise ValueError('malformed evaluator receipt') from exc

    return dict(
        format=FORMAT,
        binding=dict(rate=RATE, frames=int(n), support=list(support),
                     expected_frozen_sha256=expected_frozen_sha256,
                     component_sha256={k: _sha(v) for k, v in snaps.items()},
                     snapshot_writeable={k: bool(v.flags.writeable) for k, v in snaps.items()}),
        si_sdr_metrics=ev,
        peak_dc_metrics=ah,
        reconciliation=reconciliation,
        states=states,
        exterior=dict(numeric_exact=numeric_exact, byte_exact=byte_exact,
                      outside_frames=expected_outside),
        quality='NOT_ASSESSED', execution_authority=False,
        estimated_stem_is_truth=False, automatic_harm_threshold=False)
