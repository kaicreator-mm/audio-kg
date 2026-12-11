"""F06 source-free engineering adapter; no DEV or execution authorization."""
import copy
import hashlib
import json
import numpy as np
from music_algorithms import vocal_context_target_f06 as f06
from r43_key_comparator import compare

SCOPE = 'R43_F06_MATCHED_SYNTHETIC_ENGINEERING_ONLY'
ROUTES = ('BYPASS', 'NEAREST', 'KEY', 'CONTEXT')
PINS = ('8d727afb31161e4b02caffdf1276cbec581be261',
        '38cfd88e7847e14dde95aa8b0369cd754ce3fe28',
        'b664eb38d45cd7e23b8ea78156070204b2c02b71',
        'ff8251384b193176b51eceba0e0d74f17e849c8e')


def binding(x, supports, authority_ref):
    f06.check(x, supports)
    if type(authority_ref) is not str or not authority_ref:
        raise ValueError('explicit scope reference required')
    return dict(scope=SCOPE, input_sha256=f06.sha(x), frames=len(x), rate=48000,
                channels=1, supports=copy.deepcopy(supports), routes=list(ROUTES),
                declared_pins=list(PINS), authority_ref=authority_ref,
                resources=dict(cpu_threads=1, memory_bytes=1073741824, gpu_bytes=0,
                               timeout_seconds=30))


def run(x, supports, *, authority_ref, authorize):
    f06.check(x, supports)
    # Snapshot immutable bytes before invoking caller-supplied authority check.
    source = np.frombuffer(x.tobytes(), dtype='<f4')
    spans = copy.deepcopy(supports)
    seal = binding(source, spans, authority_ref)
    try:
        ok = callable(authorize) and authorize(copy.deepcopy(seal)) is True
    except Exception:
        ok = False
    if not ok:
        raise ValueError('scope authorization unresolved')
    obs = [f06.observe(source, a, b) for a, b in spans]
    centers = tuple(None if o is None else o['center_midi'] for o in obs)
    # Context inference uses centers only; raw rows are renderer-only.
    cobs = [None if m is None else {'center_midi': m} for m in centers]
    ctx, meta = f06.infer(cobs, 'CONTEXT')
    baselines = compare(centers)
    observed = [None if o is None else dict(center_midi=o['center_midi'],
                rows_sha256=f06.sha(o['rows']), f0_sha256=f06.sha(o['f0'])) for o in obs]
    obs_hash = hashlib.sha256(json.dumps(observed, sort_keys=True, allow_nan=False).encode()).hexdigest()
    decisions = {'NEAREST': [r['nearest'] for r in baselines['rows']],
                 'KEY': [r['key'] for r in baselines['rows']], 'CONTEXT': ctx}
    marks = {}
    outputs = {'BYPASS': source.copy()}
    receipts = {'BYPASS': dict(state='IDENTITY', input_sha256=seal['input_sha256'],
                               output_sha256=seal['input_sha256'], observation_sha256=obs_hash,
                               notes=[dict(state='NOT_RUN', target_midi=None) for _ in spans])}
    for route, ds in decisions.items():
        y = source.copy()
        notes = []
        for i, ((a, b), o, d) in enumerate(zip(spans, obs, ds)):
            n = dict(decision=d['state'], state=d['state'], target_midi=d['target_midi'])
            notes.append(n)
            if d['state'] != 'PROPOSE_EDIT':
                continue
            try:
                if i not in marks:
                    marks[i] = f06.track_epochs(source, o['rows'], a+4800, b-4800)
                if marks[i] is None:
                    n['state'] = 'ABSTAIN_EPOCHS'
                    continue
                z, r = f06.correct_center(source, marks[i], o['f0'], f06.hz(d['target_midi']), explicit_dev=True)
                n['renderer'] = r
                if r['render']['route'] == 'NO_CHANGE':
                    n['state'] = 'ABSTAIN_RENDER'
                    continue
                start, stop = r['render']['start'], r['render']['stop']
                if not (z.dtype == source.dtype and z.shape == source.shape and
                        np.isfinite(z).all() and np.max(abs(z)) <= 1 and
                        a <= start < stop <= b and np.array_equal(source[:start], z[:start]) and
                        np.array_equal(source[stop:], z[stop:]) and source[start] == z[start] and
                        source[stop-1] == z[stop-1]):
                    raise ValueError('renderer support/geometry/peak violation')
                y[start:stop] = z[start:stop]
                n['state'] = 'RENDERED' if not np.array_equal(source[start:stop], z[start:stop]) else 'ABSTAIN_NO_EFFECT'
            except (ValueError, RuntimeError) as exc:
                n['state'] = 'FAIL_RENDER'
                n['error'] = str(exc)
        outputs[route] = y
        receipts[route] = dict(state='FAIL' if any(n['state'].startswith('FAIL') for n in notes) else 'ACTUAL',
                               input_sha256=seal['input_sha256'], output_sha256=f06.sha(y),
                               observation_sha256=obs_hash, notes=notes)
    if f06.sha(source) != seal['input_sha256']:
        raise RuntimeError('input mutated')
    return outputs, dict(binding=seal, centers=centers, observation_sha256=obs_hash,
                         observations=observed, context=meta, arms=receipts,
                         actual_dev_pairs=0, quality='NOT_ASSESSED',
                         execution_authority=False, production_authority=False)
