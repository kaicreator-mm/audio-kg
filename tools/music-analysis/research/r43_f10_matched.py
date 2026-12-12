"""F10 evaluator-only matched-pair adapter composing two accepted metric modules verbatim.

One frozen digest/rate/support binding; identical immutable snapshots to both families;
receipt reconciliation; explicit identifiability/silence/zero-scale states. No separator,
no thresholds, no quality/authority, no estimated-stem-as-truth, no new dependencies.
"""
import hashlib
import numpy as np
import r43_stem_measure as stem_metrics
import r43_stem_harm as harm_metrics

RATE = 48000
FORMAT = 'audio-kg-r43-f10-matched-evaluator/1'


def _snapshot(x, tag):
    """Immutable identical snapshot handed to both metric families."""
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
    """Both accepted evaluators run on the same four immutable snapshots.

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

    reconciliation = {
        'rate_agrees': ev['rate'] == ah['rate'] == RATE,
        'frames_agrees': ev['frames'] == ah['frames'] == n,
        'support_agrees': tuple(ev['support']) == tuple(ah['support']) == support,
        'outside_frames_agrees': ev['outside_frames'] == ah['outside_frames'],
        'dry_hash_agrees': ev['pcm_sha256']['dry'] == ah['sha256']['dry'] == _sha(snaps['dry']),
        'frozen_hash_agrees': (ev['pcm_sha256']['frozen'] == ah['sha256']['frozen']
                               == _sha(snaps['frozen']) == expected_frozen_sha256),
        'candidate_hash_agrees': (ev['pcm_sha256']['candidate'] == ah['sha256']['candidate']
                                  == _sha(snaps['candidate'])),
    }
    if not all(reconciliation.values()):
        raise ValueError('receipt reconciliation mismatch')

    other_hash_agrees = ev['pcm_sha256']['other'] == _sha(snaps['other'])
    if not other_hash_agrees:
        raise ValueError('receipt reconciliation mismatch')

    return dict(
        format=FORMAT,
        binding=dict(rate=RATE, frames=int(n), support=list(support),
                     expected_frozen_sha256=expected_frozen_sha256,
                     component_sha256={k: _sha(v) for k, v in snaps.items()},
                     snapshot_writeable={k: bool(v.flags.writeable) for k, v in snaps.items()}),
        si_sdr_metrics=ev,
        peak_dc_metrics=ah,
        reconciliation=reconciliation,
        states=dict(
            reference_state=ev['reference_state'],
            identifiability_ratio=ev['singular_ratio'],
            si_sdr_baseline_state=ev['baseline']['si_sdr']['state'],
            si_sdr_candidate_state=ev['candidate']['si_sdr']['state'],
            leakage_attenuation_state=ev['leakage_attenuation']['state'],
            perfect_scale_samples_candidate=ah['candidate']['full_scale_samples'],
            signed_zero_exterior_note='outside_exact is numeric; outside_byte_exact is byte-level',
        ),
        exterior=dict(numeric_exact=ev['outside_exact'], byte_exact=ah['outside_byte_exact'],
                      outside_frames=int(ev['outside_frames'])),
        quality='NOT_ASSESSED', execution_authority=False,
        estimated_stem_is_truth=False, automatic_harm_threshold=False)
