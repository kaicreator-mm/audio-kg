"""Shared frame-level vocal candidates. No note or singer identity truth."""
import numpy as np
from music_algorithms.channel import mean_mono
from music_algorithms.pitch_frames import pyin_frames
from music_algorithms.voiced_descriptor import select
from music_algorithms import local_voicing


def observe(samples, rate, *, minimum_rms=0.0, voicing_policy=None):
    """One pYIN call per eligible second; preserve separate validity masks.

    Frame supports are half-open analysis-rate sample intervals, not source
    clock timestamps or note boundaries. No interpolation through abstention.
    The caller may declare a source-appropriate absolute RMS floor; default
    zero preserves existing behavior for unspecified PCM precision.
    """
    if (isinstance(minimum_rms, bool) or not isinstance(minimum_rms, (int, float))
            or not np.isfinite(minimum_rms) or not 0 <= minimum_rms <= 1):
        raise ValueError("minimum RMS in linear full-scale units")
    x = np.asarray(samples)
    if (type(rate) is not int or rate != 16000 or x.ndim != 2
            or x.shape[1] not in (1, 2) or x.dtype != np.dtype('<f4')
            or not rate <= len(x) <= 30*rate or len(x) % rate
            or not np.isfinite(x).all()):
        raise ValueError('complete bounded 16kHz vocal windows required')
    if voicing_policy not in (None, local_voicing.POLICY):
        raise ValueError('unknown voicing policy')
    floor = local_voicing.interval_floor(mean_mono(x)[0]) if voicing_policy else None
    rows, descriptors, pitch_valid, descriptor_valid = [], [], [], []
    for a in range(0, len(x), rate):
        mono, projection = mean_mono(x[a:a+rate])
        ratio = projection['retained_energy_ratio']
        if ratio is None or ratio < .1:
            hz, mask = np.zeros(28), np.zeros(28, dtype=bool)
            reason = 'SILENCE_OR_MONO_CANCELLATION'
        elif projection["mean_square_mono"] <= minimum_rms**2:
            hz, mask = np.zeros(28), np.zeros(28, dtype=bool)
            reason = "BELOW_MINIMUM_RMS"
        else:
            hz, mask = pyin_frames(mono, rate)
            reason = 'CANDIDATE' if mask.mean() >= .5 else 'INSUFFICIENT_VOICING'
        raw_mask = mask.copy()
        evidence = None
        if voicing_policy:
            mask, evidence = local_voicing.verify(mono, hz, raw_mask, floor)
            if reason in ('CANDIDATE', 'INSUFFICIENT_VOICING'):
                reason = 'CANDIDATE' if mask.mean() >= .5 else 'INSUFFICIENT_VOICING'
        coverage = float(mask.mean())
        pv = coverage >= .5
        d, interval = select(mono, mask) if pv else (None, None)
        dv = d is not None
        support = [a+interval[0], a+interval[1]] if dv else None
        frames = [dict(start_frame=a+i*512, end_frame=a+i*512+2048,
                       f0_hz=float(hz[i]) if ok else None, valid=bool(ok))
                  for i, ok in enumerate(mask)]
        rows.append(dict(start_frame=a, end_frame=a+rate,
                         f0=float(np.median(hz[mask])) if pv else None,
                         voiced_coverage=coverage, reason=reason,
                         projection=projection, minimum_rms=float(minimum_rms), pitch_valid=pv,
                         descriptor_valid=dv, descriptor_support=support,
                         frames=frames))
        if voicing_policy:
            rows[-1].update(voicing_policy=voicing_policy, local_rms_floor=floor,
                            raw_voiced_coverage=float(raw_mask.mean()))
            for i, fr in enumerate(frames):
                local = evidence[i]
                if local is not None:
                    local = dict(local, interval=[a+v for v in local['interval']])
                fr.update(raw_f0_hz=float(hz[i]) if raw_mask[i] else None,
                          raw_valid=bool(raw_mask[i]), local_voicing=local)
        descriptors.append(d if dv else np.zeros(24))
        pitch_valid.append(pv); descriptor_valid.append(dv)
    return (rows, np.asarray(descriptors, dtype='<f4'),
            np.asarray(pitch_valid, dtype=bool), np.asarray(descriptor_valid, dtype=bool))


def native_support(interval, native_start, native_end, native_rate):
    """Map analysis support to enclosing native sample interval, no filter equivalence."""
    if (type(native_rate) is not int or native_rate <= 0
            or type(native_start) is not int or type(native_end) is not int
            or not 0 <= native_start < native_end):
        raise ValueError('native clock')
    if interval is None:
        return None
    a, b = interval
    if (type(a) is not int or type(b) is not int or not 0 <= a < b
            or b*native_rate > (native_end-native_start)*16000):
        raise ValueError('analysis interval outside native scope')
    return [native_start+a*native_rate//16000,
            native_start+(b*native_rate+15999)//16000]
