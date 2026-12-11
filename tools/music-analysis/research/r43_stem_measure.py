"""Independent known-component leakage measurement; never execution authority."""
import hashlib
import math
import numpy as np
from music_algorithms.separation import si_sdr

RATE = 48000
MIN_SINGULAR_RATIO = .1  # engineering identifiability bound, not a quality gate


def _pcm(x):
    if (type(x) is not np.ndarray or x.dtype != np.dtype('<f4') or x.ndim != 1
            or not 1024 <= len(x) <= 30*RATE or not np.isfinite(x).all()
            or np.any(abs(x)>1)):
        raise ValueError('bounded normalized mono PCM')
    return x


def _energy(x):
    return float(np.dot(x,x))


def _db_ratio(old,new):
    if old <= 1e-20:
        return dict(state='ZERO_BASELINE',db=None)
    if new <= 1e-20:
        return dict(state='ZERO_REMAINING',db=None)
    return dict(state='MEASURED',db=10*(math.log10(old)-math.log10(new)))


def measure(dry, other, frozen, candidate, support):
    """Aligned mono48k, evaluator-only supplied components; no inferred truth.

    Signed gains expose polarity/gain harm hidden by scale-invariant SDR.
    Leakage is unavailable for nonidentifiable reference components.
    """
    arrays = tuple(map(_pcm,(dry,other,frozen,candidate)))
    n = len(dry)
    if any(len(x)!=n for x in arrays):
        raise ValueError('same sample clock required')
    if (type(support) is not tuple or len(support)!=2
            or any(type(k) is not int for k in support)
            or not 0<=support[0]<support[1]<=n or support[1]-support[0]<1024):
        raise ValueError('fixed evaluation support')
    a,b = support
    d,o,f,c = (x[a:b].astype(np.float64) for x in arrays)
    de,oe = _energy(d),_energy(o)
    state = 'IDENTIFIABLE'
    ratio = None
    basis = None
    if de <= 1e-20:
        state = 'SILENT_TARGET'
    elif oe <= 1e-20:
        state = 'SILENT_OTHER'
    else:
        # Normalize column energies, then test relative singular values.
        rho = float(np.clip(np.dot(d,o)/math.sqrt(de*oe),-1,1))
        ratio = math.sqrt((1-abs(rho))/(1+abs(rho)))
        if ratio < MIN_SINGULAR_RATIO:
            state = 'NONIDENTIFIABLE'
        else:
            basis = np.column_stack((d/math.sqrt(de),o/math.sqrt(oe)))
    def row(y):
        r = dict(si_sdr=si_sdr(d[:,None],y[:,None]),
                 direct_error_energy=_energy(y-d),
                 relative_direct_error=_energy(y-d)/de if de>1e-20 else None,
                 target_gain=None, target_gain_error=None, leakage_energy=None,
                 unexplained_energy=None)
        if basis is not None:
            z = np.linalg.lstsq(basis,y,rcond=None)[0]
            gain = float(z[0]/math.sqrt(de))
            r.update(target_gain=gain,target_gain_error=abs(gain-1),
                     leakage_energy=float(z[1]**2),unexplained_energy=_energy(y-basis@z))
        return r
    before,after = row(f),row(c)
    bdb,adb = before['si_sdr']['db'],after['si_sdr']['db']
    return dict(rate=RATE,frames=n,support=support,
                pcm_sha256={k:hashlib.sha256(x.tobytes()).hexdigest() for k,x in zip(('dry','other','frozen','candidate'),arrays)},
                reference_state=state,singular_ratio=ratio,minimum_singular_ratio=MIN_SINGULAR_RATIO,
                dry_energy=de,other_energy=oe,baseline=before,candidate=after,
                si_sdr_gain_db=adb-bdb if adb is not None and bdb is not None else None,
                leakage_attenuation=_db_ratio(before['leakage_energy'],after['leakage_energy']) if basis is not None else dict(state=state,db=None),
                outside_frames=n-(b-a),outside_exact=bool(np.array_equal(frozen[:a],candidate[:a]) and np.array_equal(frozen[b:],candidate[b:])),
                quality='NOT_ASSESSED',execution_authority=False)
