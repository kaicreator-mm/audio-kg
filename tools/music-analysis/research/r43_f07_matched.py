"""Source-free matched F07 engineering; no recorded-material or quality authority."""
import copy
import hashlib
import numpy as np
from r43_pitch_degradation import degrade, STRATA
from music_algorithms import vocal_harmonic_envelope_f07 as f07

ROUTES = ('BYPASS', 'EXACT_X41', 'FULL_BIN', 'HARMONIC')
PINS = ('fbae40a9bb3062289b57bd60f16a83ccdb83c8c3',
        'd5d7fc703cb9c3315e1ead8eebf00b6fa420d162',
        '329164bc01d4318d451a8eb860dd87c2b04cec5f')
SCOPE = 'R43_F07_MATCHED_SYNTHETIC_ENGINEERING_ONLY'


def sha(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def _need(ok, msg):
    if not ok:
        raise ValueError(msg)


def run(original, given_reference, cents, support, *, authority_ref, authorize):
    """One degradation; restoration sees only its output and given reference.

    Distinct bytes do not establish independent provenance. Scoring truth is
    deliberately not an argument. External rights/role admission is separate.
    """
    _need(f07.valid(original) and f07.valid(given_reference) and
          original.shape == given_reference.shape and 18000 <= len(original) <= 144000,
          'bounded aligned mono48k')
    _need(type(cents) is int and cents in STRATA, 'frozen signed stratum')
    _need(type(support) is tuple and len(support) == 2 and
          all(type(i) is int for i in support), 'explicit support')
    a,b = support
    _need(0 <= a < b <= len(original) and b-a >= 9600, 'bounded restoration support')
    _need(type(authority_ref) is str and bool(authority_ref), 'explicit authority reference')
    x = np.frombuffer(original.tobytes(), dtype='<f4')
    ref = np.frombuffer(given_reference.tobytes(), dtype='<f4')
    _need(sha(x) != sha(ref), 'given reference must not be original bytes')
    seal = dict(scope=SCOPE, original_sha256=sha(x), reference_sha256=sha(ref),
                rate=48000, frames=len(x), cents=cents, support=support,
                routes=ROUTES, pins=PINS, authority_ref=authority_ref)
    try:
        ok = callable(authorize) and authorize(copy.deepcopy(seal)) is True
    except Exception:
        ok = False
    _need(ok, 'scope authorization unresolved')
    outputs = dict.fromkeys(ROUTES)
    arms = {r: dict(state='NOT_RUN', output_sha256=None) for r in ROUTES}
    receipt = dict(binding=seal, degradation=None, degraded_sha256=None, arms=arms,
                   actual_dev_pairs=0, quality='NOT_ASSESSED', execution_authority=False)
    try:
        y,d = degrade(x,cents)
        receipt['degradation'] = d
        _need(f07.valid(y) and y.shape == x.shape and d['input_sha256'] == sha(x)
              and d['output_sha256'] == sha(y) and d['cents'] == cents,
              'degradation binding')
        if d['state'].startswith('ABSTAIN'):
            return outputs, receipt
        _need(d['state'] == ('NO_CHANGE' if cents == 0 else 'RENDERED'), 'degradation state')
        _need((sha(x) == sha(y)) == (cents == 0), 'degradation effect')
    except (ValueError,RuntimeError,KeyError,TypeError) as exc:
        receipt['degradation_failure'] = str(exc)
        return outputs, receipt
    src = np.frombuffer(y.tobytes(), dtype='<f4')
    digest = sha(src)
    receipt['degraded_sha256'] = digest
    outputs['BYPASS'] = src.copy()
    arms['BYPASS'] = dict(state='IDENTITY', input_sha256=digest, output_sha256=digest)
    for route in ROUTES[1:]:
        # Bind exact nested call, not caller's blanket authority callback.
        expected = f07.binding(src,ref,a,b,route,1,authority_ref)
        try:
            z,q = f07.run(src,ref,a,b,route,1,authority_ref=authority_ref,
                          authorize=lambda candidate: candidate == expected)
            _need(f07.valid(z) and z.shape == src.shape and
                  z[:a].tobytes() == src[:a].tobytes() and z[b:].tobytes() == src[b:].tobytes() and
                  z[a:a+1].tobytes() == src[a:a+1].tobytes() and
                  z[b-1:b].tobytes() == src[b-1:b].tobytes(), 'restoration geometry/support')
            _need(q['route'] == route and q['source_sha256'] == digest and
                  q['reference_sha256'] == sha(ref) and q['output_sha256'] == sha(z) and
                  q['support'] == [a,b] and q['frames'] == len(src) and q['ratio'] == 1,
                  'restoration receipt binding')
            state = q['state']
            _need(state in ('RENDERED','ABSTAIN','NO_CHANGE') and
                  (sha(z) != digest) == (state == 'RENDERED'), 'restoration effect/state')
            outputs[route] = z.copy()
            arms[route] = dict(state=state, input_sha256=digest, output_sha256=sha(z), detail=q)
        except (ValueError,RuntimeError,KeyError,TypeError) as exc:
            arms[route] = dict(state='FAIL', input_sha256=digest, output_sha256=None, error=str(exc))
    return outputs, receipt
