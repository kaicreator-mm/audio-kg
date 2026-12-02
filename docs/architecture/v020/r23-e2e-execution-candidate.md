# R23 — executable stage-major entry, exact runtime config and bound supervision

Base R22 e19481157c9d0b2cb030df61be9b6082db116cf6 (#220 accepted the R19
component results; R20–R22 have no independent review yet). Reuse all accepted
CPU, Whisper, Omni and Demucs evidence; nothing is rerun. This step connects
the existing modules into one executable program and adds what #220 requires
before an integrated run. No V100 workload, model load, GPU execution or new
admission here.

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

## Not yet done (order)

1. Actual CPU-side validation on V100 under the qualified runtime, after
   MT-Pruning releases the host (Owner instruction): clone the exact commit,
   re-verify the runtimes, generate and verify the fixtures, run the full
   suite there (FFmpeg present), then `cpu-validate`.
2. Seal config, plan and fixture manifest back to the repository.
3. G1 cumulative independent review of R20–R23 and the end-to-end experiment
   admission. No GPU phase runs before that decision.
4. The paired end-to-end run, whole-song >120s qualification, production
   opt-in integration, real corpus work and the browser P2 remain pending.

Exact source hashes (LF blobs) of this step:
stage_major_host.py 538914bd767a647258018065605eb06cb9c72ab0b6a8d1fa22a2812676ef7607
stage_major_run.py 2d394da946ebfa1045ade8f08b3dedf251bd48849351334b691e6fe80b67b244
stage_major_config.py 515dbf6907b91be31e005ce659d0565ebba8648b47990ad93f0ea4314a7bfc52
stage_major_fixtures.py 11e7f3e2e7016aea4dd4285834fc650f70426edb1ea0d2122e0ac9c17a9753dc
stage_major_supervisor.py e784fba7e388971c96f4bcbe75c0be3260d76499ce4ef7e5e8d46e284120508f
stage_major_child.py 4ac8d382eb41dbe38ff44dfc117b019fd9d83c95220efc61dc3141727b85cf78
stage_major_gpu.py 57dc4695ff36594590b7fb1224802c85344c7673561ad56b132683032a61d650
stage_major_cpu.py 22edef154927096b4ce779aee2200ca5910dd43eeae61f91f368a762703f58b0
stage-major-spec-r23.json db6d260d86aadb9cde78305830bb3a8cd3d84369e5c551d0d5b5cb3b8d5a46be
