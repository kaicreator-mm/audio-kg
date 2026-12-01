# R12 — actual off-device input regression and durable shared lease contract

R11 exact base 761611b3f13a795683077629b33db8afe707fb61; inherit #217/7297290130 split verdict and accepted
R9 GPU/CPU evidence without rerunning it. No V100 dispatch or live changes.

## CPU input integrity (P1-04)

Extract the actual candidate SourceSnapshot and bounded FFmpeg input path
into shared_pipeline/bounded_input.py. Context consumes the same tested
functions, not a test-only decoder. Recipe v3 decodes to EOF with strict
error handling, capped output bytes rather than silent -t clipping;
checks frame alignment, duration and lossless sample-timed declared frame
count (one output sample rounding allowance), snapshot hash, original
source verification and mono/stereo agreement in Context. No claim that
arbitrary damaged compressed streams can always be detected: complete
source authenticity still needs trusted source bytes and receipt.

Relay Python3.12.3, FFmpeg n9.0.1-30-g9258bacca5-20260915; not the
qualified V100 runtime. job_01M8RR06DB00X60Q4R105V960D EXIT0 4/4,
successor job_01M8RR45DN008CD2ZBSRD215HY EXIT0 4/4 with nonzero stereo
tone. Actual WAV/FLAC/MP3 mono+stereo bytes equal original -t600
decoder on each synthetic 1s input. One-third truncated WAV rejected
during snapshot; mismatched declared frame count rejected.
No production code changed outside candidate, no real audio, feature
matrix, original exact historical truncated fixture, qualified runtime,
external hardlimit or SQLite completion verification. Those targeted
gates remain pending. Historical truncated.wav expectation in original
differential harness is RECORD_BEHAVIOR; successor review must make
candidate rejection mandatory with explicit failure code and no
completion, not consider equality or arbitrary failure a pass.

## Shared lease durable state contract (P1-01..03)

New lease_store.py is the proposed shared persistence component (not a
replacement live runner). Uses one neutral flock for transitions, strict
JSON including duplicate-key rejection, fsynced atomic state and
append-only journal, explicit persistent holder, bounded two-project
queue with turn to other waiting project, required bilateral exact
protocol digest, and callback post-lock resource check. No automatic
clear of prior reservation. Terminal requires all expected unit
identities, zero main/control PIDs and populated counts, complete empty
owned slice and post-lock quiescence. Unknown/malformed or write failure
before terminal state publication holds the reservation. Invalid v2
journal line blocks dispatch transition. Test fixtures use temporary
directories and mocked observations; no actual host process control.

First relay job_01M8RR35D100SEGMWTEGGRJS14 EXIT0 7/7. Final
job_01M8RR45DN008CD2ZBSRD215HY EXIT0 8/8, covering alternating queue,
lock contention, missing acknowledgement, unknown post-lock resources,
child still live/missing/wrong identity, persistent HOLD, injected journal
write failure on reserve and terminal, malformed state/ledger. Exact
lease_store.py SHA 891a24c82c9ce7b05cb787ac011c9655e6f03b01204a6b8a612befb162f4a77c.

### Prospective bilateral adapter contract — NOT adopted

Both controllers must authenticate explicit acknowledgement bound to
same protocol version, neutral lock path and actual host, and check
durable holder on every dispatch. This store holds the neutral flock
only for atomic transitions; persisted holder excludes cooperating
dispatchers between transitions. No recursive lock acquisition: each
project owns its own legacy locks inside its adapter, no cross-project
legacy lock acquisition under neutral lock. Migration requires both
old controllers quiescent, no outstanding old reservation and
independent reconciliation; no parallel v1/v2 dispatch. A noncooperating
legacy dispatcher is not excluded.

Use a dedicated per-batch owned systemd slice and declare exact unit
names before dispatch, bind launch nonce to actual systemd InvocationID
and unit/cgroup at start; child/sibling transient units must use same
owned slice or be explicitly tracked. Store plan invocation digests are
fixtures today; real adapter must implement and authenticate launch
binding (actual InvocationID not known before systemd start), refuse
unregistered children, and prove full owned slice inventory/emptiness.
Caller-supplied acknowledgement strings, unit digests and observations
are not independently authenticated authority. No live runner or
systemd adapter is implemented here. No deletion of ambiguous holder,
no automatic stale recovery; reconciliation separately authorized with
actual receipt evidence. Historical v1 history.ndjson remains unchanged
and its malformed lines/unconfirmed releases remain unresolved.
Queue registration is explicit, not polling. Bounded batches and no
forced interruption; if both wait, other project receives next turn.
No deployment before accepted joint protocol and actual safe CPU-only
demonstration; no historical GPU experiment rerun. MT#27 remains
unacknowledged at entry. Existing MT admissions unaffected.

Next: complete actual controller adaptation/acknowledgement, targeted
qualified CPU matrix and stage replay, permitted browser regression,
then one cumulative delta review. Do not infer independent closure
from this builder receipt.
