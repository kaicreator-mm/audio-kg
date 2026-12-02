# R23 — executable stage-major entry, exact runtime config and bound supervision

Base R22 e19481157c9d0b2cb030df61be9b6082db116cf6 (#220 accepted the R19
component results). Reuse all accepted CPU, Whisper, Omni and Demucs evidence;
nothing is rerun. This step connects the existing modules into one executable
program and adds what #220 requires before an integrated run. Recorded below
in order: the V100 CPU-only run, the two corrections it forced, three seals,
the independent decisions #221, #222 and #223, and the first complete paired
run `e2e-r23-3` — candidate 119.1 s against baseline 128.2 s, outputs
identical, ratio 1.076 on two synthetic tracks. That pair is a candidate
measurement awaiting its actual-result review; it is not pipeline acceptance.

## Entry

`stage_major_run.py` is the top-level entry. `run` executes one arm
(`stage-major` or `original-isolated`) of one sealed plan: the parent proves
it is the sealed code and runtime, takes the simple public flock set
(non-blocking, all four or none, files never created or removed), makes three
consecutive actual idle checks, then for each of the seven phases writes the
exact request, starts the real child in a transient user unit through the R22
supervisor, and accepts the result through the R21 boundary before the R20
coordinator records the phase. Host facts are re-observed before and after
every phase and at completion; busy or unknown stops the batch and no
completion row is written. There is no retry, resume, model scheduling, lease
state or knowledge admission. `compare` pairs two measured arm reports of one
sealed contract with the R21 comparator and tabulates per-phase timing and
resources. `cpu-validate` is the CPU-only actual validation: both arms run
the four CPU phases as real supervised children while the GPU outputs they
depend on are explicit stand-in fixtures; it writes no completion row and
nothing from it is a pipeline result.

## Exact runtime config

`stage_major_config.py` runs on the target host under the qualified CPU
interpreter. `build` turns the small declarative spec
(`stage-major-spec-r23.json`: host paths, lock files, per-phase limits) into
the `stage-major-runtime/1` config by hashing real bytes: the Git HEAD and
tree of the exact checkout, every executed research script, every file of the
qualified producer's manifest, the tree's own producer copy (which must be
the same bytes as the qualified producer), the unchanged candidate manifest
(runtime identity, candidate code, CPU package versions), the interpreters,
FFmpeg/FFprobe, the pinned producer profile, and the model environments.
Scripts and producer files must equal the blobs of the exact commit, so an
edited or CRLF checkout is refused; model weights and tokenizers are rehashed
against their receipts; GPU package versions are read from each venv's own
interpreter and must equal the receipts. `plan` derives the per-phase runtime
identities from the config hash and binds the fixture manifest. A nominal pin
is never trusted, and sealing a config or plan is not an admission.

## Fixtures

`stage_major_fixtures.py` generates the two deterministic synthetic sources
with integer arithmetic only (no floats, numpy or random state), so the bytes
are identical on any host: `synthetic-a` 4 s and `synthetic-b` 96 s, stereo
44.1 kHz PCM16, both inside the admitted <=120s/64MiB profile. The long track
is intro / A / B / A' so Demucs segments (about two dozen at segment 5 s,
overlap 0.25), Whisper 30 s windows (4), Omni 20 s chunks (5, last one
partial), chord windows and the 4 s repetition summaries are all
multi-segment, and the repeated section exercises recurrence. Tones
follow the absolute sample index, so A' repeats A exactly; only the off-beat
noise hats differ by design. `verify` regenerates independently and compares
every byte. They are test signals, not music and not an accuracy reference.

## Changes to R22 modules

- `stage_major_supervisor.py`: effective limits are now read while the unit
  is alive from inside (wrapper, before the child) and from the supervisor
  side while the child runs, and must equal the request, the manager
  properties and the cgroup files; whole-device GPU memory/utilization and
  private tree size are sampled while the child runs; cgroup `cpu.stat` and
  `pids.peak` are kept; child stdout/stderr go to files instead of the
  journal; a failed child is reported with its exit code and its own unit is
  retired after exit. `telemetry` collects what supervision observed.
  Enforcement is still only claimed for what was read back, not for
  containment against deliberate escape.
- `stage_major_child.py`: writes a timing sidecar next to the strict result
  receipt (pin verification split from phase computation, own and children CPU
  time and max RSS). The original-isolated GPU baseline keeps each original
  worker's log and per-process wall; it reports no internal load/inference
  split because the original worker has none.
- `stage_major_gpu.py`: pass-through timing of model load, per-track inference
  and verification, and Torch allocator peaks. Model calls, parameters and
  outputs are unchanged; the Demucs split wraps the package's own
  `get_model_from_args`/`apply_model` names for the duration of one call.
- `stage_major_cpu.py`: per-track timing of the candidate run, replay
  verification and export, and of transcode, stem analysis and finalization.
  Computations are unchanged.
- `stage_major_host.py` (new): the flock set and the actual host snapshot
  (GPU memory/utilization/compute apps, running units, foreign-project and
  other pipeline processes, RAM, disk) with the conflict rules.
- `stage_major_boundary.py`, `stage_major.py`, `stage_major_compare.py` and
  the accepted `demucs_resident.py`/`omni_resident.py` adapters are unchanged.

## Measurement definitions

Arm `wall_ns` is the parent-side whole foreground batch: source snapshot,
every phase-boundary artifact recheck, supervision launch and retire, all
seven children and the final semantic check. Lock acquisition, idle checks and
report writing are outside it; `driver_wall_ns` includes them. `unit_wall_ns`
is the systemd main process start-to-exit of the supervised unit,
`child_wall_ns` the child as timed by the wrapper. CPU time is the unit
cgroup's `cpu.stat`. Host memory peak is the unit cgroup `memory.peak`, read
after the child exited while the unit was still alive. Whole-device GPU
memory is `nvidia-smi` sampled about every 0.5 s while the child ran; Torch
allocator peaks come from candidate children only and are not device figures.
Model load counts and load/inference times are measured inside the resident
candidate child; the baseline count is the number of original worker
processes. Component speedups are neither added nor inferred.

## Correction found by the first V100 run

The first actual run under the qualified interpreter (after MT-Pruning posted its
R30 wrap-up at 05:24Z and the host stayed idle) deployed the exact commit, found
every runtime equal to its historical pin, passed the Producer's own suite
131/131, and generated and verified the fixtures with the same two WAV hashes
as on the Windows host. The research directory, now with FFmpeg present, failed
the two inherited `test_actual_prepare` tests: the coordinator returned
`HOLD_FAILED` with `phase receipt identity`.

Cause: R23 had added a `timing` key to the return value of the CPU and GPU
phase helpers. The real child path was not affected (`run_child` writes the
strict `child-result.json` and the boundary rebuilds the three-key result), but
the helpers are also usable directly as R20 adapters, which is exactly what
those inherited tests do and what R20/R21 used as their actual-FFmpeg
preparation evidence; the coordinator correctly refused a four-key result.
Local runs could not see it: the only tests on that path need FFmpeg and were
skipped on the WSL host. The transcode itself was fine on FFmpeg 8.0.1
(44100 frames in, 44100 out).

Fix: timing moves to an optional accumulator argument (`timing=None`). Every
helper again returns exactly `{runtime, terminal, outputs}` (the baseline
helpers `{runtime, outputs}`), so the coordinator's strict check stays.
`cpu_phase` now closes its read-only SQLite connection, which R20 left open
(hidden on Linux, a cleanup error on Windows). New
`test_stage_major_contract.py` asserts the adapter contract of prepare,
stem_cpu, finalize and cpu_phase, and the GPU and baseline tests assert it too.
The probe tests pass the no-bytecode flag into their unit, because a transient
unit does not inherit the runner's environment and had written `__pycache__`
into the tree. Unrelated older test: `test_feature_context` needs
`pipelines/music-analysis` on the path.

## Tests

Local WSL Ubuntu (Python 3.14.4, kernel 6.18, systemd 259 user manager,
cgroup v2 with `memory.peak`; CC-LAN200 was left to the MT-Pruning training
per Owner instruction and no FFmpeg is installed there): 58 tests OK, 5
skipped for FFmpeg. After the correction the FFmpeg-dependent contract tests
(prepare, stem_cpu with real FFmpeg 9.0.1, cpu_phase, finalize, stand-in
schema) ran on the Windows host and pass; the two inherited coordinator-level
prepare tests need POSIX mode bits and are rerun on V100.

- Real transient-unit probe (`test_stage_major_supervise_probe.py`): a
  harmless child under MemoryMax 256MiB / swap 0 / TasksMax 16 / RuntimeMaxSec
  20. Invocation, manager terminal, effective limits (request = manager =
  cgroup, read before and during the child), cgroup memory peak 14303232
  bytes, 8 live samples, CPU 72193 us, child 1.22 s, unit 1.33 s, retired
  inactive with zero PIDs. A failing child keeps its evidence and is reported
  with its exit code. systemd 259 reports `MemoryPeak` at exit equal to the
  cgroup value; R22's relay (systemd 255) reported it unset, so the cgroup
  readback remains the authority. `RuntimeMaxSec` is not exposed as a cgroup
  `runtime.max` file; the manager property is the evidence.
- Entry chain with systemd replaced by an in-process fake child: request,
  boundary accept, artifact hashing and the coordinator are real; seven
  phases complete (7 phase rows, 2 completions), the right interpreter and
  device envelope per phase, limits/arm/config bound in every request,
  telemetry per phase. A busy host stops before the next child, a failed
  child or a refused supervision leaves no completion, the arm is bound.
- Locks: all-or-none with real flock, held set refused, missing file refused
  and never created. Conflict rules table (GPU memory, compute app, foreign
  unit, own stale unit, foreign process, other pipeline process, RAM, disk,
  unexpected GPU).
- Config generator on a throwaway Git worktree: real hashes for scripts,
  producer files, models and interpreters; plan derivation bound to the config
  hash; refusals for wrong head/tree, modified worktree, model drift, producer
  pin drift, a tree producer copy that differs from the qualified one, package
  drift, unpinned profile, missing lock file and wrong interpreter or decoder
  path.
- Fixtures: determinism, PCM format, sealed spec regeneration and tamper
  detection, exact section repetition after whole seconds.
- Original-worker baseline: one original process per track with its log and
  wall, a failing worker stops after that track, no internal split invented.

All stage_major modules parse as Python 3.10 (the GPU children run 3.10).

## Sealed contract and actual CPU-side validation (V100, 05:43–05:59Z)

Precondition: MT-Pruning had posted its R30 wrap-up (mt-pruning-platform #28,
05:24Z) and the host had been idle for twenty minutes. Every step held the
four public locks read-only and non-blocking (all or none) and released them.
No GPU use and no model load anywhere in this section.

Deploy: HEAD 28d273923491fe094e1acffecc952d15895ec6d4, TREE
eccdb6dbc268d33919027fa2f505bf2d39c29c8b, LF. Runtimes equal their historical
pins: FFmpeg `bdf6aabf…`, FFprobe `a6dac1e9…`; CPU interpreter 3.13.18
`dffc511c…` with numpy 2.3.5, scipy 1.17.0, librosa 0.11.0, soundfile 0.13.1,
numba 0.65.1, llvmlite 0.47.0; both GPU venv interpreters `859cbadf…`; the
Demucs/Whisper venv torch 2.7.1+cu118, demucs 4.0.1, openai-whisper 20250625;
the Omni venv torch 2.8.0+cu126, fairseq2 0.5.2, fairseq2n 0.5.2+cu126,
omnilingual_asr 0.2.0 (torch imported with CUDA hidden only).

Tests on V100 under the qualified interpreter: research directory 147 OK
with nothing skipped (FFmpeg present; includes the two inherited prepare tests,
the adapter contract tests and the real transient-unit probe); the Producer's
own suite 131 OK.

Fixtures: manifest `29763cd4…`; synthetic-a `7d714105…`, 4 s, 176400 frames;
synthetic-b `dc1ed2c3…`, 96 s, 4233600 frames; the same hashes as on the
Windows host.

Sealed: config `a7f59c6d6e2bf00c3f60825f0b853fefd9cd9c3a9efd8a4f768612c3339d256a`
whose `cpu_runtime` is `071db197…` and `candidate_code` is `77230ee5…`, the
identities #219 accepted for R17, reproduced from real bytes; plan
`179591709c765c38ed078be25b3073d3639f4c408dcde4741271e9cdc37e2481` (format
/1, tracks bound to the manifest, phase runtime identities derived from the
config hash). Files: `tools/music-analysis/research/stage-major-config-r23.json`,
`stage-major-plan-r23.json`, `stage-major-fixture-manifest-r23.json`; raw
evidence under `docs/architecture/v020/evidence/r23-*` (config/plan build
output, validation report and guards, both test logs, both phase logs).
The config binds code commit 28d2739; the commit that adds these files changes
no executable byte.

Actual CPU-side validation, `stage_major_run.py cpu-validate`, 32.5 s, status
`CPU_ONLY_VALIDATION_COMPLETE`, report `1407671b…`. Eight real supervised
children, each with its own systemd invocation and effective limits read back
while alive:

| arm | phase | alive samples | limit (MiB / tasks) | memory peak | swap | unit wall |
|---|---|---:|---|---:|---:|---:|
| stage-major | cpu | 28 | 4096 / 128 | 387 MiB | 0 | 5.5 s |
| stage-major | prepare | 4 | 1024 / 64 | 64 MiB | 0 | 0.5 s |
| stage-major | stem_cpu | 16 | 4096 / 128 | 201 MiB | 0 | 3.0 s |
| stage-major | finalize | 4 | 4096 / 128 | 35 MiB | 0 | 0.6 s |
| original-isolated | cpu | 25 | 4096 / 128 | 325 MiB | 0 | 4.8 s |
| original-isolated | prepare | 4 | 1024 / 64 | 63 MiB | 0 | 0.5 s |
| original-isolated | stem_cpu | 16 | 4096 / 128 | 192 MiB | 0 | 3.1 s |
| original-isolated | finalize | 4 | 4096 / 128 | 35 MiB | 0 | 0.6 s |

The candidate CPU phase decoded each track once in mono and once in stereo
and computed STFT, chroma, onset and centroid once (4 s track: run 3114 ms
with a cold numba cache, 96 s track: 1462 ms; replay verification 168/174 ms;
export 0–1 ms); the baseline ran the original algorithms. For both tracks all
fifteen artifact roles are byte-identical between the arms, including
acoustic, harmony_structure and production, the transcoded inputs, the
stand-in fed stem analysis and the validated observation file; the parent's
final semantic check passed for both arms. No orchestration completion exists
in either root. Twenty-one host guards, zero conflicts, GPU 0 MiB / 0 %
throughout. Afterwards all four locks were free, the GPU at 0 MiB and no
`akg-integrated-*` unit remained.

Scope limits: the four CPU phases only. The GPU outputs they consumed are
stand-in fixtures, not model output; the Demucs, Omni and Whisper phases of
this entry have never run; inputs are synthetic and within 120 s.

## G1 decision and the first GPU phase execution (06:44–06:54Z)

G1 (#221, a fresh reviewer session with no builder context): ACCEPT_SCOPED,
P0=0 P1=0 P2=2 (the readback's unclosed read-only connection; the fixture
manifest written in text mode), E2E_EXPERIMENT_ADMISSION=ADMITTED under nine
mandatory conditions, among them: stage-major arm first; one `cpu-validate`
warm-up into the run's scratch and no GPU warm-up or `--warmup`; sealed
limits unchanged; MT must have no active or scheduled work; a separate
operator readback; any HOLD stops the run with no retry or change. The
reviewer's own read-only V100 check left every one of the 1705 files of the
evidence area unchanged (before/after snapshots).

The admitted run `e2e-r23-1` started at 06:52:04Z under those conditions. MT's
wrap-up was its last activity and the host was idle: no MT unit, timer or
process, lease history unchanged since 05:22Z. The warm-up passed. The
stage-major arm then ran:

| phase | unit wall | memory peak | whole-device GPU | notes |
|---|---:|---:|---|---|
| cpu | 5.3 s | 350 MiB | not used | |
| prepare | 0.5 s | 65 MiB | not used | |
| demucs | 14.9 s | 1336 MiB | 1157 MiB, 95 % | first real execution of a GPU phase of this entry |

Demucs ran as the native batch: one model load (376 ms), per-track apply
1.64 s (4 s track) and 3.23 s (96 s track), Torch allocator peaks 628764672
and 807403520 bytes, the figures #220 accepted for R19. The child exited 0,
the boundary accepted its result, effective limits equal to the request were
read in 71 alive samples, swap was 0 and the unit was retired inactive.

The guard after that phase then read 0 MiB, 16 % utilization and no compute
apps, and the batch stopped as designed: `HOLD_FAILED`, `HOST_BUSY
demucs/after: GPU_NOT_IDLE`. No completion row was written, the
original-isolated arm never started and every file was kept
(`docs/architecture/v020/evidence/r23-e2e-r23-1-hold/`).

The cause is in the entry, not in the environment. NVML's utilization is a
time average that can still read above zero just after a process exits, while
memory is already zero and no process remains; the original producer handles
that in `unified.gpu_stage_guard` by re-sampling until several consecutive
samples are idle. The new host guard took one instantaneous sample and took
the stale reading for a conflict. No other project was involved.

Correction, as a successor of the seal commit so that the reviewed code and
plan stay what they were: `stage_major_host.settled` observes the host until
the GPU reads idle or a bound is hit. Memory in use or a compute process is a
hard fact and busy at once. A utilization reading above zero with neither is
re-sampled at most 40 times a quarter of a second apart, every reading goes
into the guard evidence, and a reading that never settles means busy.
Observation only; no work is retried. A new test covers a stale reading that
settles, memory appearing mid-way, a reading that never settles, and an
already idle host.

Status of the experiment: not completed. There is no paired result, no ratio
and no cross-arm comparison. The admission is bound to the exact code and
sealed plan, so the corrected code needs a new seal and a new independent
delta admission before the run is repeated; under condition 8 nothing was
retried or changed on the spot. What the HOLD does establish is real: the
Demucs phase, the supervisor and the boundary of this entry work on the GPU.

## Re-seal under the corrected code (07:00–07:04Z)

Corrected code commit c8723f0c156064fab6622851d9fd7b1756767f26, tree
9b46429c9e369f90ebac4659b51e608f9cff346f. Against the previous code commit
28d2739 only `stage_major_host.py`, `stage_major_run.py` and their test
differ; the reviewed first contract was left untouched on the host
(`a7f59c6d…`, `17959170…`). The commit reached the host as a hash-checked git
bundle because the host's direct GitHub access is reset by the peer.

Sealed again from real bytes, in a separate directory: config
`066192eac92ab94dff0dabf403beee75a0e24f85965fd3c9298db5207240c04d`, plan
`1be3b5d642c54891b81dd6805691e08ed712e1d14da81cddc46f199df36aec3f`, files
`tools/music-analysis/research/stage-major-config-r23-2.json` and
`stage-major-plan-r23-2.json`; the fixture manifest is unchanged
(`29763cd4…`) because the generator did not change. `cpu_runtime` and
`candidate_code` are again the #219 identities. Tests under the qualified
interpreter: research directory 148 OK, nothing skipped (one more than before,
the settle test); Producer suite 131 OK. The CPU-side validation under the new
contract: `CPU_ONLY_VALIDATION_COMPLETE`, no differences, report
`0ad64baf17edf719ba9cf7719ea5ebb2f0999c916b439ab2a27f58eb40ddba91`. Raw
evidence under `docs/architecture/v020/evidence/r23-2-*`.

One stumble of mine while sealing: the sealing script took the four public
locks around the whole step and then called `cpu-validate`, which takes the
same locks itself, so the entry answered `LEASE_BUSY akg_manual` with exit 75
and no side effect. That is the entry refusing to nest locks, as it should.
The step was rerun without the outer locks; the entry took its own.

## The re-admitted run `e2e-r23-2` (07:32–07:38Z): candidate arm complete, baseline arm stopped

G1b (#222, again a fresh reviewer session): ACCEPT_SCOPED, P0=0 P1=0 P2=1
(single idle reading where the producer waits for three), experiment
ADMITTED on c8723f0c with contract 2, nine conditions carried forward. The
run started at 07:32:08Z with the host idle and no MT work. The warm-up
passed. No pair resulted: the candidate arm completed, the baseline arm was
stopped by a supervisor defect, and nothing was retried. Evidence under
`docs/architecture/v020/evidence/r23-e2e-r23-2/` (no audio, no databases).

**Stage-major arm: `DONE`, 116.2 s, all seven phases for the first time.**

| phase | unit wall | memory peak | whole-device GPU peak | what ran |
|---|---:|---:|---|---|
| cpu | 5.4 s | 349 MiB | not used | candidate: 3.01 s (4 s track, cold numba) and 1.44 s (96 s), replay 0.17 s each |
| prepare | 0.5 s | 64 MiB | not used | |
| demucs | 14.6 s | 1134 MiB | 1157 MiB, 94 % | one load 0.36 s; apply 1.40 s and 3.24 s |
| stem_cpu | 3.1 s | 201 MiB | not used | |
| omni | 18.5 s | 4506 MiB | 3097 MiB, 91 % | one load 11.14 s; inference 0.33 s and 0.64 s |
| whisper | 68.1 s | 6624 MiB | 10159 MiB, 67 % | one load 13.25 s; transcription 10.37 s (4 s track) and 39.41 s (96 s) |
| finalize | 0.6 s | 35 MiB | not used | |

Every child exited 0 with effective limits equal to the request in every
alive sample (323 samples over the Whisper child), swap 0, unit retired. The
entry's own readback of the ledger passed and the completion rows were
written. Nineteen guard records, no conflict (an earlier version of this
paragraph said eighteen; #223 counted the raw file). The settle rule did what it exists
for: the guard after Whisper read 0 MiB with 78 % and a quarter of a second
later 0 MiB with 0 %. Torch allocator peaks were 628764672 (Demucs),
2451570176 (Omni), the figures #220 accepted for R19, and 9407024640
(Whisper); these are process-local, not device figures. The models ran one
at a time. Whisper took 59 % of the arm on these synthetic tones, with long
decoder output on a 4 s tone track; that is a property of the original
worker's parameters on non-speech input, the same in both arms, and is not a
speed statement.

**Original-isolated arm: `HOLD_FAILED` after 46.1 s.** cpu 4.85 s, prepare
0.52 s, demucs 15.70 s (two worker processes, 6.08 s and 9.19 s, two model
loads) and stem_cpu 3.08 s completed and are in its ledger. Its Omni child
then also completed: two original worker processes, exit 0, 19.3 s. The
supervisor, reading the unit's cgroup a moment after the manager had still
reported it running, found that systemd had already removed the cgroup and
raised `OSError: [Errno 19] No such device … cgroup.procs`. It stopped before
its own terminal handling, so the phase was not accepted, Whisper and
finalize never ran, no completion exists, the comparison was not run, and the
exited unit stayed loaded. That unit showed MainPID 0, ControlPID 0 and
`success`; I retired it by hand at 07:38:23Z because the supervisor could
not, and recorded that.

The defect is in the R22 supervisor, not in the baseline work: a transient
unit's cgroup goes away when its process exits, so a read between the manager
query and the cgroup file can lose that race. Twenty supervised children had
not hit it; the twenty-first did. Correction, again a successor commit:
a cgroup read failing with ENODEV or ENOENT during the poll is recorded as
`cgroup_vanished` and the terminal is observed on the next query; the
post-exit `cgroup.events` read tolerates a gone cgroup; and any
supervisor-side error after launch retires our unit when it has already
exited, never a running one, with every observation kept. Tests: the pure
helpers; a real transient unit whose first cgroup read is made to fail with
ENODEV (supervision still completes normally and records the row); a real
transient unit with a forced supervisor-side error (unit retired inactive,
evidence kept).

Status: still no paired result and no ratio. The candidate arm is complete
and valid on its own under contract 2; the baseline arm is not. As before,
the corrected code needs a new seal and a new independent delta admission
before the pair is run again.

## Re-seal after the supervisor correction (07:44–07:45Z)

Corrected code commit 3747a44947384a411e63e3b4739b96540cb2c390, tree
248cc7262c2b30fa9d379f8c2a79ce3ab0d05d0b. Against the previous code commit
c8723f0c only `stage_major_supervisor.py` and its two test files differ (33,
28 and 11 changed lines); the commit reached the host as a hash-checked git
bundle, as before.

Sealed a third time from real bytes, in a separate directory again: config
`6a9a4edd0dfe15f82d73bb46d598e79bf0d7b75e9fe975b3aa16c4d7ca5fcc6b`, plan
`e31af544f0c03391a2983adb598ed410195d1691d7dba774ff26bd004dcb86c9`, files
`tools/music-analysis/research/stage-major-config-r23-3.json` and
`stage-major-plan-r23-3.json`. Against contract 2 the config differs in the
generation time, the code head and tree, and the supervisor hash
(`77a01fcb…`) only, and the plan in the seven `phase_runtime` values only.
Everything else — the qualified Producer files, the candidate producer copy,
the GPU environment with its rehashed weights, the CPU runtime, FFmpeg and
FFprobe, the fixtures and the limits — is byte-identical, so this seal covers
the supervisor change and nothing else. The two earlier contracts were read
again on the host after the build and are untouched (`a7f59c6d…`,
`17959170…`, `066192ea…`, `1be3b5d6…`).

Tests under the qualified interpreter with the four public locks held
read-only around them (07:44:07–07:45:03Z): research directory 151 OK,
nothing skipped (three more than before: the pure helpers, the unit whose
first cgroup read is made to fail, and the supervisor-side error); Producer
suite 131 OK; the fixtures regenerated and compared byte for byte. The
CPU-side validation ran afterwards under the new contract with the entry's
own locks, the outer ones released first this time:
`CPU_ONLY_VALIDATION_COMPLETE`, no differences, 32.1 s, report
`eac9fa5ee84fee92c6b488c17b74f8f1bf44f8832c88bb0fd2d3d770c7f31ff0`. The
clone was clean afterwards, the GPU at 0 MiB, no unit of ours loaded. Raw
evidence under `docs/architecture/v020/evidence/r23-3-*`.

Status is unchanged: still no paired result and no ratio. The correction
needs its own independent delta admission before the pair is run again.

## The paired run `e2e-r23-3` (13:52–13:57Z): the first complete pair

G1c (#223, again a fresh reviewer session): ACCEPT_SCOPED, P0=0 P1=0 P2=1,
experiment ADMITTED on 3747a449 with contract 3 under nine conditions. The one
P2 is two prose slips of mine in the account above: half of it is right (the
stage-major guard file of `e2e-r23-2` has nineteen records, not eighteen;
corrected above), the other half is the reviewer's conversion slip (6945890304
bytes are 6624.1 MiB, as written). My checks before the run: the reviewer's
worktree clean and at the review head; the host's R23 area byte-identical
before and after the review (3065 file records); the verdict posted verbatim
(#223/7339496629, #203/7339497913).

MT-Pruning had opened a new round (mt-pruning-platform #29) and run two
batches between 08:21Z and 08:37Z. A separate pre-check at 13:51:42Z found its
last lease event to be that release, with no unit, timer or process of it;
the alternating-batch protocol of mt-pruning-platform #27 applies, and
condition 5 held. The run started at 13:52:27Z: V100 at 0 MiB / 0 % / 0
compute apps, the four locks free, no unit of ours, 53 GB RAM available, 458
GB disk. Identity check 13:52:34Z; warm-up (one `cpu-validate` pass, CPU
phases only, no completion) 13:53:07Z; the numba cache listing before each
arm identical, 76 files / 3,658,275 bytes, as in `e2e-r23-2`. Candidate arm
first; between the arms and at the end the host read the same idle facts.

**Result.** Both arms `DONE`. `stage_major_compare`:
`PAIRED_EXACT_CANDIDATE_ONLY`, no role difference: the fifteen artifact roles
and the ten observation roles of each track are byte-identical between the
arms, recomputed by the entry and again by the operator readback. Whole-arm
wall as the arm reports define it (entry start to completion, guards and
settle waits included): candidate 119.13 s, baseline 128.23 s, ratio 1.076,
the candidate 7.1 % less. One pair, two synthetic tone tracks of 4 s and 96 s.

| phase | unit wall c / b | CPU time c / b | host peak c / b | device GPU peak c / b | model loads c / b | inside the candidate child |
|---|---:|---:|---:|---:|---:|---|
| cpu | 5.35 s / 4.92 s | 5.10 s / 5.00 s | 351 / 371 MiB | not used | not used | phase 4.82 s; pin verification 0.09 s |
| prepare | 0.52 s / 0.53 s | 0.53 s / 0.55 s | 65 / 63 MiB | not used | not used | transcode 51 ms and 62 ms |
| demucs | 15.92 s / 15.81 s | 14.87 s / 15.37 s | 4558 / 1155 MiB | 1157 / 1157 MiB, 95 % / 95 % | 1 / 2 | load 0.37 s; apply 1.64 s and 3.24 s; allocator peak 628764672 |
| stem_cpu | 3.08 s / 3.06 s | 3.33 s / 3.31 s | 200 / 192 MiB | not used | not used | pitch 1.20 s and 0.32 s; arrangement 0.22 s and 0.43 s |
| omni | 18.70 s / 18.71 s | 17.54 s / 18.22 s | 6083 / 5666 MiB | 3097 / 2973 MiB, 52 % / 89 % | 1 / 2 | load 11.08 s; inference 0.34 s and 0.64 s; allocator peak 2451570176 |
| whisper | 69.02 s / 78.98 s | 68.59 s / 78.56 s | 8303 / 8584 MiB | 10159 / 10159 MiB, 90 % / 100 % | 1 / 2 | load 13.05 s; transcription 10.49 s and 39.91 s; allocator peak 9407024640 |
| finalize | 0.59 s / 0.60 s | 0.57 s / 0.58 s | 36 / 38 MiB | not used | not used | semantic validation 1.0 ms and 2.3 ms |
| sum, or max | 113.18 s / 122.62 s | 110.54 s / 121.58 s | 8303 / 8584 MiB | 10159 / 10159 MiB | 3 / 6 | tree peak 104 MiB in both arms |

The baseline's original worker processes report no internal split; each
process wall includes its own model load: Demucs 6.13 s and 9.24 s, Omni
9.29 s and 9.19 s, Whisper 24.42 s and 54.33 s. They run one after the
other, and their walls sum to the child wall (15.36 of 15.76 s, 18.47 of
18.65 s, 78.75 of 78.92 s). CPU time is `cpu.stat` of the whole supervised
unit tree; host peak is the unit's `memory.peak`, wrapper included; device
GPU peaks are `nvidia-smi` samples taken while the child ran; allocator
peaks are process-local and not device figures.

Reading the numbers:

- The difference is Whisper's. Of the 9.44 s between the two sums of unit
  walls, Whisper accounts for 9.96 s: one load instead of two and one process
  for both tracks instead of two. The candidate's CPU phase gives 0.43 s back
  and Demucs 0.11 s; the other phases are equal within 0.02 s.
- Why Demucs and Omni stay equal although each model is loaded once. Take
  each candidate child's wall as measured by the wrapper and subtract its
  measured apply or inference time (the model load stays inside the overhead
  on both sides, so that each side keeps its own load): what remains is its
  overhead — importing torch, initializing CUDA, loading the model, verifying
  pins and receipts. Do the same for the baseline's two workers, subtracting
  the candidate's measured apply or inference time for that track, which assumes
  the original worker's model work equals the candidate's (same models and
  parameters; the worker reports no split, so this is by subtraction, not
  measured):

  | phase | candidate overhead | baseline overheads, first + second worker | candidate − baseline |
  |---|---:|---:|---:|
  | demucs | 10.98 s | 4.48 s + 6.00 s = 10.48 s | +0.50 s |
  | omni | 17.66 s | 8.95 s + 8.55 s = 17.50 s | +0.16 s |
  | whisper | 18.56 s | 13.93 s + 14.42 s = 28.34 s | −9.79 s |

  The candidate replaces two sequential worker processes with one, so it
  saves the second worker's overhead and pays its own instead. Its own is
  not smaller than one worker's: in Omni 5.51 s of it is verifying the
  model files against their receipt, done before the load and again after
  the inference; in Whisper 4.84 s. So only where a worker's overhead is
  large, as Whisper's is, does the saving show. (An
  earlier version of this bullet said the baseline workers ran in parallel
  and that a ten-second fixed cost dominated; the worker walls show
  sequential execution, and the ten seconds hold for Demucs only.)
- The candidate's CPU phase is slower for two short tracks, as in the
  duration probe of the successor branch: pin verification and a per-track
  fixed overhead of the candidate, on tracks too short to amortize it.
- Whisper is 58 % of the candidate arm on these tones, with long decoder
  output on a 4 s tone track (10.49 s): a property of the original worker's
  parameters on non-speech input, the same in both arms, not a speed
  statement.
- Nineteen guard records per arm, no conflict. The settle rule engaged five
  times, each at 0 MiB with no compute apps and every reading kept:
  candidate after Demucs 21 % → 0 %, after Omni 39 % → 0 %, after Whisper
  7 %, 71 % → 0 %; baseline after Omni 39 % → 0 %, after Whisper 95 % → 0 %.
- Fourteen children: exit 0, effective limits equal to the request in every
  alive sample, swap 0, units retired inactive. No `cgroup_vanished` row: the
  race of `e2e-r23-2` did not occur in these fourteen.
- Host memory peaks are higher than in `e2e-r23-2` with identical code and
  inputs (candidate Demucs 4558 MiB against 1134 MiB). The alive samples rise
  steeply during the first 3.6 s, while libraries load (the candidate Demucs
  unit is then at 72 % of its peak), and keep rising until between 8.5 s and
  12.7 s: the candidate Demucs unit peaks at 12.7 s, and the candidate Omni
  and Whisper children reach 90 % of their peaks at 10.6 s and 12.7 s. Other
  projects ran 20 GB and 9.6 GB batches on the host between the two runs.
  `memory.peak` counts file pages charged to the unit, so library pages read
  into the unit are the likely cause; `memory.stat` was not sampled, so this
  is consistent with the data and not proven. Every peak is within its sealed
  limit.
- Device GPU peaks are the same in both arms (1157, 3097 against 2973,
  10159 MiB): the models are the same, and at two tracks the candidate saves
  loads, not device memory.

**Operator readback (condition 7).** `READBACK_CONSISTENT`: report hashes;
plan, config and code binding of both reports; guards without conflict;
fourteen distinct non-zero invocation ids; each child's request, result,
supervision and timing bindings; effective limits while alive; peaks within
limits; swap 0; units retired inactive; ledger receipts bound to the plan
with every dependency equal to the upstream output and the source bound to
the sealed fixtures; completion binding recomputed from the two ledgers and
the artifact bytes; fifteen artifact roles and ten observation roles equal
across arms. The operator tool failed three times before that, each time on
a defect of its own and never on the run: it bound the sealed source to a
phase output (the source is an input bound by the plan), then indexed that
key where it is absent, then expected an invocation id in the record taken
after the unit was stopped (that record belongs to an unloaded unit and has
none). I corrected it, ran it offline against the fetched evidence first, and
reran it on the host. The three error files and the first version of the
tool are kept with the evidence.

Evidence: `docs/architecture/v020/evidence/r23-e2e-r23-3/` (254 files: both
arm reports and guards, the comparison, the readbacks, per-phase supervision
and telemetry, the driver and pre-check logs, the operator tool and the
scripts that print the table above and recompute every figure of this section
from the evidence; no audio, no databases). Report hashes on the host and in the repository: candidate
`4dd1d56f…`, baseline `8be1556c…`, comparison `324f518d…`, readback
`93d5fdc5…`. End state: clone clean, GPU 0 MiB / 0 %, no unit of ours, locks
free.

What this is: a candidate measurement of two synthetic tracks ≤120 s, one
pair, `acceptedClaims=0`. What it is not: an accuracy, CER, real-song or
quality statement; a sum or product of the component ratios (2.20x, 2.00x,
1.80x and 2.04x were service-level measurements under their own contracts and
are not reproduced at pipeline level, because on this input the pipeline is
dominated by Whisper, and per process it pays an overhead as large as the
second worker's); pipeline acceptance. How
the ratio moves on real songs, where speech changes the Whisper share, is not
known from this run.

## Review of this pair (#224)

`ACCEPT_SCOPED`, P0=0, P1=0, P2=3 (verdicts #224/7353058743 and
#203/7353062048, review head `a6915c0`): both arms valid under the nine
conditions of #223; the cross-arm equality recomputed by the reviewer from the
host bytes (60/60 artifacts, 20/20 observation digests); every figure
recomputed. Permitted use: exactly one — reporting the outcome as a research
candidate measurement with the caveats above; nothing beyond that until G2.
The three P2 are statements, not figures. The overhead table's prose said the
model load was subtracted (it is not; corrected above). My second correction
comment gave the Demucs unit-wall difference as −0.11 s where candidate minus
baseline is +0.11 s, so the signs disagree for Omni only (corrected on #203).
The alive samples were described as flat after 3.6 s; they keep rising until
8.5–12.7 s (corrected above from the kept samples). The R23 area on the host
was byte-identical before and after the review: 3,506 file records, none
differing in size, time or hash; only the live lock, GPU and lease-history
lines differ.

## Not yet done (order)

1. The three P2 findings carried since #221/#222 (the comparison's unclosed
   read connection, the manifest's text-mode write, a single idle reading
   where the producer waits for three), together with `memory.stat` sampling
   in the supervisor, on a successor commit and under a new seal. Each
   changes a pinned script, so none is made between an admission and its run.
   (They are closed on the successor branch, R25.)
2. Successor branch (`research/v0.2.0-a2-r25-production-optin`): its own
   review, the long-duration seal, the engine's GPU-mode path and the
   long-duration GPU phases, then G2.
3. Real songs: only the eleven admitted ones, under a scoped admission
   (source path written on `research/v0.2.0-a2-r27-admitted-content`, R27).

Exact source hashes (LF blobs) of this step:
stage_major_host.py e1cebb600150727593094a965ed6f3931783bb5efd72250731f3a5b5d72de5c8
stage_major_run.py 202d39d30a8ed1ee8fbb5f187c69547b3fb72b4a1536610857e9f655bbbf0e50
stage_major_config.py 515dbf6907b91be31e005ce659d0565ebba8648b47990ad93f0ea4314a7bfc52
stage_major_fixtures.py 11e7f3e2e7016aea4dd4285834fc650f70426edb1ea0d2122e0ac9c17a9753dc
stage_major_supervisor.py 77a01fcb2540add66abf0d5824b442dd9010ff596047226b8622195090a07610
stage_major_child.py 4ac8d382eb41dbe38ff44dfc117b019fd9d83c95220efc61dc3141727b85cf78
stage_major_gpu.py 57dc4695ff36594590b7fb1224802c85344c7673561ad56b132683032a61d650
stage_major_cpu.py 22edef154927096b4ce779aee2200ca5910dd43eeae61f91f368a762703f58b0
stage-major-spec-r23.json db6d260d86aadb9cde78305830bb3a8cd3d84369e5c551d0d5b5cb3b8d5a46be
