# R22 — executable phase child, original-worker baseline and actual supervisor probe

Base R21 d79102556abae93b775cff263f5c2c238e34ed63. Reuse accepted #218–#220 component results, no
V100 access or new GPU experiment. This successor is prospective
integrated implementation, not execution admission.

## Implementation

stage_major_child.py is the executable phase-child entry. Takes
exact pinned request and runtime config, arm and private root/work.
Verifies arm/config/phase/runtime/code, exact input artifact roles,
interpreter, script and producer file pins, package versions, model
receipt/file pins, FFmpeg PATH and profile/day. Uses R20 CPU candidate
and replay, original transcode/stem/finalization helpers, R21 resident
model interfaces. GPU model phases run in corresponding distinct
qualified environments; no implicit download, fallback, retry.
Writes canonical child-result.json with exact input request hash,
runtime and per-output artifact refs. External operator must supply
complete runtime config, authenticate plan admission and ensure
foreground resource checks. No new actual qualified child invocation.

Original-isolated arm uses original features.basic/harmonic_structure/
production for each input, and original workers.py subprocess once
per input per GPU model, preserving required four stems, both ASRs,
and shared finalization/validation. Canonicalize raw JSON in both
arms for byte-hash comparison. This is a matched **computation**
baseline, not original unified.track production ledger/knowledge
execution or full original per-track end-to-end scheduler. CPU
baseline calls original algorithms within one CPU phase interpreter,
so no claim of original per-song interpreter startup overhead.
Need complete real common-input source plan and independent baseline
artifact verification. Model workers inside baseline phase are
sequential; per-phase total resource/time limits must cover both
children, not only each worker timeout.

stage_major_supervisor.py implements real retained transient user unit
observer. Type=exec, RemainAfterExit, MemoryAccounting/TasksAccounting,
MemoryMax/SwapMax0/TasksMax/RuntimeMaxSec, KillMode=control-group.
Wrapper runs foreground child, after successful exit reads raw
cgroup v2 effective limit and peak files; requires only wrapper
PID in own cgroup.procs. Observes manager exact invocation and
active/exited state, zero main/control PIDs, success exit code,
effective manager properties, exact cgroup identity and bound
request/result hashes. Verifies owned cgroup empty/removed and
same successful exited unit, retires only that completed unit,
confirms inactive/zero PIDs; no cancellation of live or foreign
unit, no automatic retry. Raw launch/start/end/cgroup/retired
observations in private work directory. On unknown evidence stop
advancing phases, preserve HOLD; no automatic stale recovery.
Cgroup peak captured after worker exit while wrapper still alive:
not exact final service-lifetime peak; wrapper overhead included.
Does not prove exhaustive process containment against deliberate
escape; scoped to ordinary existing trusted workers. No GPU resource
probe or cross-project scheduler in this module: caller must hold
common flock and check real resources before/after every phase.

R21 boundary now binds arm and config SHA in request, so candidate/
baseline cannot exchange nominal request identity. Final config
generator, parent orchestration driver and binding actual supervisor
to stage_major.run remain required. Need complete exact script/file
manifest, profile/source manifest and expected runtime config;
avoid letting caller-supplied nominal pins serve as independent
authority. Actual V100 systemd/cgroup behavior still to qualify.

## Tests and actual relay supervision

job_01M8S4HFXR00GSRQMS79FA1T04 EXIT0: 3/3 mocked original-worker
baseline call/JSON tests. Relay read-only job_01M8S4JR6600D4GG7RYC6JCKN0
EXIT0: systemd255, user manager available, Python3.12.3.
Actual harmless CPU-only probe job_01M8S4KCWZ00E7KMTPDTGTZFGP EXIT0:
retained unit akg-r22-supervisor-probe-WCJieu.service invocation
ce869272efcc4255a1163a8b111e9223, active/exited, MainPID=ControlPID=0,
Result success, ExecMainCode1, ExecMainStatus0, effective 128MiB,
swap0, tasks8,20s. Manager MemoryPeak/MemorySwapPeak [not set],
ControlGroup empty after exit. This is why wrapper reads cgroup
before release, rather than fabricate manager peak. Probe unit
was left in successful exited state, no running process at readback;
not part of integrated experiment. No live process stop.

job_01M8S4N3MT00BK2713R09ANJW3 EXIT0: 5/5 child and supervisor mocked
tests. Actual job_01M8S4PA6400HVX3RJ1Z0PZBMP EXIT0, harmless synthetic
Python process in relay transient unit, invocation
53d6a96631614e7ebb096b4d0bc3467a, actual observed bounds134217728
bytes/0 swap/8 tasks/20000000us, cgroup post-worker peak15474688
bytes, swap peak0, retired inactive, zero PIDs, exit0. Request SHA
a7891c271b412395144d2a085360c548472bf2e9eae203055418d7e06bda752a,
result SHA44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a
(empty JSON object test fixture, NOT pipeline result). This actually
exercises manager/cgroup wrapper, not just mocked status. Final
request pre/post hash guard added after that probe, not rerun in
real unit this turn. Final cumulative job_01M8S4QM0H00E56NGDS0EAFHPT
EXIT0 21/21 (16 inherited R21 +5 new), syntax parse Python3.10,
includes real relay FFmpeg prep; GPU/model/semantic baseline tests
mocked. Exact final source hashes:
stage_major_boundary.py c189c57589931492e4d2fa2acafc833418e2c44b0b0d12fe0db09681d2fde527
test_stage_major_boundary.py ddd3f4f2d2135e151c5f1f71cc20878dfef3c4f29f63152368b3545d8e4cbc94
stage_major_child.py 75a1598f5f6fabe349635f764671268777fadd62b42d1a940b24171136200e5a
test_stage_major_child.py b3cc0c6df11f29e4060adbdb8f2bef16cc9f8bfc2d0e785d7fa5cbf131516547
stage_major_supervisor.py 4980d376b1fc58db07fbc1a56e6b0da08db0b63e37c0dffbfb3f60b8dbfd743b
test_stage_major_supervisor.py c7e48e4fa1e07dfa037103a8844a85a7da29095224f85743cb60b63c6cb03379

Next: bind parent driver to child and supervisor, exact config/plan
and synthetic fixture selection, actual qualified CPU-side and semantic
readback validation, then cumulative end-to-end admission. Do not
repeat isolated model benchmarks. Keep whole-song >120s separate
until short integrated candidate passes. No new claims, browser
verification, real source use, production change or new review.
