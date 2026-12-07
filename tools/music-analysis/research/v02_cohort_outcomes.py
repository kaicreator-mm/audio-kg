"""R8.2 B3 fixed-cohort outcomes; no audio access or runtime dispatch."""
import argparse
import hashlib
import json
import pathlib
import unittest

PLANNED = tuple(range(41, 61))
KNOWN_FAILURES = (46, 47)
ROUTES = ('raw_cqt', 'raw_stft', 'adaptive_cqt', 'hpss_cqt', 'hpss_stft')


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(path, pin):
    raw = pathlib.Path(path).read_bytes()
    need(hashlib.sha256(raw).hexdigest() == pin, 'receipt pin')
    return json.loads(raw)


def reconcile(report, failure_rows, *, terminal=False):
    need(report['format'] == 'audio-kg-r82-b3-capability-feedback/1'
         and report['acceptedClaims'] == 0, 'feedback scope')
    done = report['first_ordinals']
    need(all(type(n) is int and n in PLANNED for n in done)
         and len(set(done)) == len(done) and done == sorted(done), 'source ordinals')
    failed = {}
    for row in failure_rows:
        n = row['ordinal']
        need(type(n) is int and n in KNOWN_FAILURES and n not in failed
             and row['status'] == 'FAILED_STRICT_DECODE'
             and row['reason'] == 'DECODER_FAILED_INVALID_DATA'
             and row['evidence_job'] == 'job_01M98JETHC00HD4CRFA8W2WTSG'
             and row['acceptedClaims'] == 0, 'failure scope')
        failed[n] = row
    need(not set(done) & set(failed), 'completed and failed overlap')
    pending = sorted(set(PLANNED) - set(done) - set(failed))
    if terminal:
        need(not pending and tuple(sorted(failed)) == KNOWN_FAILURES, 'incomplete terminal cohort')
    first = report['first']
    need(first['intervals'] == len(done) and first['seconds'] == 20 * len(done)
         and first['independent_accuracy'] == 'NOT_ASSESSED', 'first denominator')
    need(set(first['coverage']) == set(ROUTES)
         and all(type(v) in (int, float) and 0 <= v <= 1 for v in first['coverage'].values()), 'coverage')
    return dict(format='audio-kg-r82-b3-cohort-outcomes/1',
                status='TERMINAL_WITH_SOURCE_FAILURES' if terminal else 'PARTIAL',
                planned_sources=len(PLANNED), completed_sources=len(done),
                failed_sources=len(failed), pending_sources=len(pending),
                completed_ordinals=done, failed_ordinals=sorted(failed), pending_ordinals=pending,
                source_completion_fraction=len(done)/len(PLANNED),
                planned_first_seconds=20*len(PLANNED), observed_first_seconds=first['seconds'],
                observed_candidate_coverage=first['coverage'],
                delivered_candidate_fraction_of_planned_first_seconds={k:v*first['seconds']/(20*len(PLANNED)) for k,v in first['coverage'].items()},
                source_status=[dict(ordinal=n,status='DONE_SCOPED' if n in done else 'FAILED_STRICT_DECODE' if n in failed else 'PENDING') for n in PLANNED],
                independent_accuracy='NOT_ASSESSED', acceptedClaims=0)


class Tests(unittest.TestCase):
    def report(self, done):
        return dict(format='audio-kg-r82-b3-capability-feedback/1',acceptedClaims=0,first_ordinals=done,
                    first=dict(intervals=len(done),seconds=20*len(done),independent_accuracy='NOT_ASSESSED',coverage=dict.fromkeys(ROUTES,.5)))

    def failures(self):
        return [dict(ordinal=n,status='FAILED_STRICT_DECODE',reason='DECODER_FAILED_INVALID_DATA',evidence_job='job_01M98JETHC00HD4CRFA8W2WTSG',acceptedClaims=0) for n in KNOWN_FAILURES]

    def test_partial(self):
        z=reconcile(self.report([41,42,43,44]),self.failures())
        self.assertEqual((z['completed_sources'],z['failed_sources'],z['pending_sources']),(4,2,14))
        self.assertAlmostEqual(z['delivered_candidate_fraction_of_planned_first_seconds']['raw_cqt'],.1)
        self.assertEqual(z['observed_candidate_coverage']['raw_cqt'],.5)

    def test_terminal(self):
        z=reconcile(self.report([n for n in PLANNED if n not in KNOWN_FAILURES]),self.failures(),terminal=True)
        self.assertEqual((z['completed_sources'],z['failed_sources'],z['pending_sources']),(18,2,0))
        self.assertAlmostEqual(z['delivered_candidate_fraction_of_planned_first_seconds']['raw_cqt'],.45)

    def test_incomplete_terminal(self):
        with self.assertRaises(ValueError):reconcile(self.report([41]),self.failures(),terminal=True)

    def test_overlap_duplicate_outside(self):
        for done in ([41,46],[41,41],[61]):
            with self.assertRaises(ValueError):reconcile(self.report(done),self.failures())

    def test_failure_provenance(self):
        rows=self.failures();rows[0]['reason']='UNKNOWN'
        with self.assertRaises(ValueError):reconcile(self.report([41]),rows)

    def test_wrong_denominator(self):
        r=self.report([41]);r['first']['seconds']=400
        with self.assertRaises(ValueError):reconcile(r,self.failures())


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('--test',action='store_true');p.add_argument('--feedback',nargs=2);p.add_argument('--resume',nargs=2);p.add_argument('--terminal',action='store_true');a=p.parse_args()
    if a.test:unittest.main(argv=['test'],verbosity=2)
    else:
        need(a.feedback and a.resume,'pinned feedback and resume receipts')
        run=read(*a.resume)
        need(run['format']=='audio-kg-r82-dev-waves/1' and run['heldout_decodes']==run['acceptedClaims']==0,'resume scope')
        print(json.dumps(reconcile(read(*a.feedback),run['failed_sources'],terminal=a.terminal),sort_keys=True,allow_nan=False))
