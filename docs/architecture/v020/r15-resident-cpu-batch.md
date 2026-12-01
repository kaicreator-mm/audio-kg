# R15 — bounded resident CPU batch candidate, parallel to #218

Parent R14 812745f652c3f39179f98d76ae008c42c99b26d2; #218 exact reviewed tree remains unchanged.
This successor is not adopted. If #218 requires remediation, rebase or
reconcile the successor against its accepted exact tree before any
qualified experiment. No production package or candidate-code identity
change. No V100 use, no GPU inference or new model/asset installation.

## Implementation

research/resident_cpu_batch.py outside shared_pipeline, one process and
single serial writer, at most eight distinct local private sources.
Plan pin includes expected full runtime identity, candidate code,
profile, three required runtime pins, ordered source IDs/paths/content
hashes. Strict bounded plan schema, no duplicate track/content/path.
Fresh private output root and batch ledger, durable receipt after each
track, stop on first failure or identity mismatch, no automatic retry.
Each track calls existing run_track unchanged and exact verify_replay;
all three stage identities and payload hashes, measurement, context,
content and runtime must match. Check source, plan/profile/code before
and after; initial Runtime verified, run_track and replay keep existing
runtime verification. No caching or bypass of runtime hashes. A batch
HOLD does not roll back valid track completions in the isolated ledger:
a track may have completed before a later replay/outer guard failure.
The batch receipt remains authoritative for batch eligibility; no
automatic export/adoption from a failed batch. No automatic resume
implemented. Future explicit resume may reuse only validated ledger
rows under the same exact plan, not assume an incomplete receipt is
a successful track. No cross-track feature cache or model residency.

Offline relay first test job_01M8RTGAW60030ZF66H3M5TF7K failed due to
test method name shadowing unittest.run; fixed, 6/6 job
job_01M8RTGT6P00TAXDEQD3PAYCQD EXIT0. Final runtime-identity
regression job_01M8RTHTJP00PYQRSNGFDWQCYF EXIT0 7/7 mocked tests:
serial completion and fresh root, stop on track failure, replay drift,
runtime identity drift, source drift, post-run guard drift, duplicate
content and wrong plan pin. Script SHA
2e798c5278c55167618d4bd3adff8da86f3a5d11bacbe5901c78ac1608d885ec;
test SHA 06830914e0e9f2af42ea13eb228d0e38efc1f3a1eb8f87acbbd801c5ab81872c.
No actual feature pipeline or memory/time measurement in this batch.

## Prospective paired CPU benchmark (not execution admission)

After #218 exact candidate decision, use 4 distinct existing synthetic
fixtures <=120s, exact bytes/pinned producer and candidate, profile and
day, fresh separate ledgers. Compare independent interpreter per track
vs resident serial process, same run_track and verify_replay per track
and same runtime checks; use equivalent per-track vs per-batch overhead
accounting. Measure process-inclusive wall, per-track wall, compute/
decode counts, full cgroup MemoryPeak, CPU, and peak RSS. Alternating
arm order, repeat only a small bounded number of rounds. Separate
output directories, compare same source's complete three payload
hashes and measurement identities; no historical hash equality claim.
Stop on current exact output/replay drift, timeout or resource limit.
2GiB/64 tasks, no swap and one thread, total bounded RuntimeMaxSec
under existing candidate contract. Common flock and real idle checks
through entire bounded foreground batch; coordinate MT legacy locks
until both controllers use common lock. No shared lease/queue. Do not
run while #218 is using V100 or without applicable acceptance.

Only after measured interpreter/import amortization decide whether
further runtime verification amortization is worthwhile. Do not reduce
per-track file/tool/runtime verification without a separately reviewed
immutable deployment and drift contract. Existing R9 synthetic Whisper
residency proof retained; Omni/Demucs real model residency must have
exact separate plan, same decode/inference settings, model hashes,
resource budget and independent bounded admission. No actual audio,
reference or knowledge admission. No additional historical review.
