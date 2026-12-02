# R25 — opt-in stage-major engine, whole-song duration profiles, browser P2 evidence

Base: R23 code e6de650fc5fa54ec5dddce68896d243c965b6bc7 (branch
research/v0.2.0-a2-r23-e2e-execution-candidate). The R23 seal, its actual
CPU-side validation and the G1 review continue on that branch and on that
exact commit; this successor adds the two pieces of work that do not depend on
it, plus the inherited browser item. Everything here was implemented and
tested offline first, while V100 was left to MT-Pruning; after that host was
released the CPU-only parts ran there for real (section "Actual V100
results"). No model was loaded and the GPU was not used in this step.

## A. Opt-in stage-major engine (batch 4 core)

`pipelines/music-analysis/shared_pipeline/stage_major_engine.py`. The default
producer stays byte-unchanged, because its stage and plan identities embed the
digest of its own `SHA256SUMS`: any edit to a pinned file would change every
identity and break the existing ledger. The engine therefore lives outside the
pinned files and reuses the unchanged `unified.batch`/`track` control flow,
ledger, integrity checks, guards and knowledge review. Only the computation
seam is substituted for the duration of one batch: the `features` functions
and `unified.worker` are served from the artifacts of one completed, measured
stage-major arm for the same source bytes.

- `Run` reads the arm report and its private orchestration ledger back from
  real bytes: every artifact is rehashed, observations must digest to the
  readback values, the completion row must bind, and the run must have been
  made with the exact config and model weights the publishing plan's receipts
  declare. A baseline arm, warm-up, drifted artifact or wrong config is
  refused.
- Before any GPU-derived artifact is used, the original `transcode` rebuilds
  `track.wav` and `vocal16.wav` and their bytes must equal the stage-major
  artifacts, which binds the whole chain to the verified source.
- A track without a completed stage-major result fails closed and writes no
  stage row. Original disk and window guards still run; the engine uses no GPU.
- Identical artifact bytes shared by several tracks (same PCM in another
  container, silence) are resolved to the track already in progress; every
  artifact-derived role gives the same output for such tracks.
- Provenance goes to an additive `engine_provenance` side table (engine, run
  plan, config, Git head/tree, run root, stage identities, served roles). It
  changes no stage or plan identity, so stage rows and completions are
  interchangeable with the original engine in both directions and each engine
  reuses the other's stages.
- The research orchestration ledger is never read by the knowledge path.
  Knowledge consumption, applicability and the candidate/verified distinction
  stay the existing `knowledge_consumption` mechanism; there is no second
  adoption path and no admission.

The acceptance criterion is mechanical: on the same source, a fresh ledger
written by the original engine and one written through the engine must have
identical `stage`, `stage_binding`, `stage_origin`, `source` and `source_origin`
rows, and the original `verify_completion` plus `replay.snapshot` must accept
the result. That differential test needs FFprobe/FFmpeg and the real feature
stack; it passed on V100 in CPU mode (section "Actual V100 results").

## B. Whole-song duration profiles (batch 3)

Every CPU feature is computed over the whole decoded track at any duration;
the accepted 120 s figure was only an input cap. The cap is now an explicit
duration profile that is part of the plan identity, with no chunking and no
truncation anywhere:

- Candidate: `shared_pipeline/contracts.py` defines `standard-120` (the
  accepted numbers, the default) and `long-360` (360 s, 192 MiB source, 320
  MiB retained arrays, 6 GiB / 1800 s external limits). The profile reaches
  `SourceSnapshot`, `decode_pcm`, `DecodeContext`, `run_track`, `verify_replay`
  and the CLI; the plan format is `shared-cpu-plan/2` with the profile name,
  so a completion made under one profile is not replayable under another.
- Stage-major chain: plan format `stage-major-synthetic/2` carries `duration`;
  the request carries it to the child; the coordinator, boundary, readback,
  Demucs/Omni adapters and GPU phase functions scale their input caps from it.
  Format `/1` plans keep the accepted <=120 s scope unchanged. The Demucs
  per-segment loop, the Omni 20 s chunk loop and the Whisper windows are the
  original ones.
- Fixtures: the song layout is generalised to intro / alternating 32 s A/B
  blocks / closing A. For 96 s it reproduces the sealed R23 bytes exactly
  (`7d71410533945bcd…`, `dc1ed2c37f686f23…`); `SPECS_LONG` is 152 s and 360 s.
- `long_duration_probe.py` (CPU only, to run inside a bounded transient unit):
  candidate under `long-360` against the original feature functions on the same
  bytes, complete payload equality for all three stages, with wall, stage time,
  peak RSS, cgroup peak, retained arrays and buffered decode bytes.

The probe and the <=120 s re-equality under the new candidate code ran on
V100 (section "Actual V100 results"); the sealed long-duration pipeline run
(GPU) has not.

## C. Browser P2 (inherited) closed with actual evidence

The post-R11 workbench HTML had never been exercised in a real browser; R9 had
verified the older `ce0e3559…`. Real Playwright smoke of the current LF blob
`827a5cc2237929a13132531d9d0cb1c7c58631d55ed252fe0b3f0195d90e6155`:
`SYNTHETIC_BROWSER_SMOKE_PASS`, 12/12 steps each, zero network requests and
zero page errors, headless, on local Chrome 158.0.8127.88 and Edge
158.0.4370.45. The steps cover real File reads, WebCrypto hashing, playback,
save and export, tampered WAV and wrong pin refusal, concurrent loads with the
latest winning, stale errors not overriding, and clip selection not mixed.
Node static contracts (10 + 7 load-generation + 3 async-guard) and the 7
`blind_authoring`/`annotation_progress` structural tests also pass. Scope: tool
usability on synthetic clips only. The 44 real units remain UNANNOTATED
(REFERENCE_AUTHOR_REQUIRED); qualified independent listeners are still needed
before any reference truth exists.

## Corpus authorization fact

The repository holds no Owner authorization text for the Drive corpus: rights
receipts are private (`private-source-rights-scope/2`), and GitHub records
conditional admissions for specific cohorts only, 6 + 3 + 2 = 11 songs
(#196/#197, #200/#201, #202). #203 says to reuse those 11 and not expand the
corpus. Real-song validation therefore has to stay inside those 11 under its
own scoped admission; any larger batch needs new private rights receipts from
the Owner.

## Actual V100 results (06:12–06:23Z)

CPU only, in a separate directory (`operator/research-r25`) from the R23 area
under review; the four public locks taken read-only, non-blocking, and
released; no model load; GPU 0 MiB throughout; tree clean and no unit left
afterwards. Probes ran at 15e01fee4d852a4b2340f6d37736e18e60ce1854, tests at
845ea9f1cdf4381c1532efa7efd49a54ba96a4d1 (tree
f406d4391010976c678ceb5106753811c62f4272); between the two only the engine test
file and the Skill text changed. One deploy attempt stopped itself with
`IDENTITY_MISMATCH` because the host's direct GitHub access was reset by the
peer; the commit was then delivered as a git bundle over SSH with both ends
checking the bundle hash.

Fixtures: the sealed layout reproduces the R23 WAV bytes exactly
(`7d714105…`, `dc1ed2c3…`). The long layout generated and verified:
synthetic-a 152 s `5dcb5fb5…` (26,812,844 bytes), synthetic-b 360 s
`83ae7515…` (63,504,044 bytes), manifest `ac2224257d38cf64cc49d5a26912d773e059e3015e76ff01820e1ee52a6a6bce`. The manifest carries the generator's own hash, so after the fix that writes
it as LF bytes (1e594a6) the same WAV bytes give a new manifest,
`060bd5388ba57c6e812c38c7b2e6795f959456647f424646b5d361d4e18aefa2` (generator
`85100bd6…`): regenerated and verified on the host in a separate directory
(`fixtures-long-2`), WAV hashes equal to the first ones; the copy in the
repository is that manifest, and the first one stays with the probe evidence.
The first sealing attempt stopped on exactly this (`fixture manifest drift`
against the old directory) before any contract was written.

Duration probe, complete payload equality of all three CPU stages against the
original functions on the same bytes, each probe inside a bounded transient
unit:

| profile | track | equal | retained arrays (budget) | max buffered decode | stage compute: candidate vs original |
|---|---|---|---:|---:|---|
| standard-120 | 4 s | yes | 1.0 MiB (96) | 0.0 MiB | 2.47 s vs 0.43 s |
| standard-120 | 96 s | yes | 40.0 MiB (96) | 16.0 MiB | 0.93 s vs 1.49 s |
| long-360 | 152 s | yes | 64.0 MiB (320) | 25.0 MiB | 3.46 s vs 2.15 s |
| long-360 | 360 s | yes | 152.0 MiB (320) | 60.0 MiB | 3.18 s vs 5.05 s |

The <=120 s equality is the required re-proof under the new candidate code
(plan format `shared-cpu-plan/2`). At 152 s and 360 s nothing is chunked or
truncated and the candidate's decode counts stay one mono, one stereo and one
explicit STFT, chroma, onset and centroid per track. Reports `b3ef1bed…`
(standard-120) and `ddb79e47…` (long-360); the whole probe process, candidate
and original in one process, peaked at 994 MiB and 4240 MiB inside 4 GiB and
8 GiB units, swap 0.

These wall figures are observations, not a benchmark, and two of them are
unfavourable: the original ran second in a warm process while the candidate
paid its first-call numba compilation (2.4 s on the 4 s track) and its pin
verification on every track. Stage compute alone is about 1.6x faster for the
candidate at 96 s and 360 s because it decodes once instead of four times, but
for a single 152 s track the candidate's fixed overhead made its wall longer
(4.16 s against 2.14 s). The per-track fixed cost is real and is not hidden
here; whether the multi-track CPU phase of the integrated pipeline nets out is
what the paired run must measure.

Engine row-level differential, now with the real feature stack: PASS. On the
same 3 s source, the unchanged original `track` and the opt-in engine wrote
identical `stage`, `stage_binding`, `stage_origin`, `source` and
`source_origin` rows into two fresh ledgers, the engine recorded its
provenance row, and each engine then found the other's three stages reusable
with nothing recomputed. Getting there took three corrections of the test
itself, none of the engine: the fixture had to use the coordinator's PCM
profile (44.1 kHz stereo PCM16) and duration, a comparison helper ordered by a
third column that two-column tables do not have, and the attempt table is
overwritten in place rather than appended. Engine suite 8/8, Producer suite
139/139, research directory OK.

The same differential with knowledge enabled, as the production profile
`my.json` has it, passed on V100 at 7186fe32e30e367e2266a652975abb3e17ae0f69
on its first run: engine suite 9/9, Producer suite 140/140. The unchanged
`track` ran the method plans and the knowledge review in both ledgers; each
ended with exactly one `knowledge_context` stage and zero completion rows, and
all five ledger tables were again row-identical. That is the row-level form of
the boundary the task demands: the research orchestration's completion never
reaches the knowledge path, and the existing `knowledge_consumption` review
runs unmodified, with no second adoption mechanism.

Not verified by any of this: the engine's GPU-mode path (stems and ASR served
through it); any long-duration GPU phase (Demucs, Omni, Whisper at 152 s or
360 s); any speedup of anything.

## Two corrections carried over from the paired run (2026-12-02)

Both change executed scripts of the stage-major entry, so they take effect
only under a new seal; neither was made between the admission of `e2e-r23-3`
and that run.

- **Three idle readings before a model phase (G1/G1b P2-3).** The producer
  waits for three consecutive idle readings before it loads a model
  (`unified.gpu_stage_guard`: up to 30 samples 2 s apart); the entry's guard
  took one. `settled()` now counts consecutive idle readings, a soft
  utilization reading restarts the count, and the guard before each model
  phase (Demucs, Omni, Whisper) asks for three, as the producer does. Every
  other guard asks for one, as before. If the bound ends on an idle reading
  that is not the third in a row, the guard reports `GPU_NOT_SETTLED` and
  the batch stops, because the last snapshot alone would look idle. Cost:
  about half a second before each of the three model phases, the same in
  both arms.
- **Anonymous and file memory kept apart.** In `e2e-r23-3` the candidate's
  Demucs unit peaked at 4558 MiB where the same code had peaked at 1134 MiB
  in `e2e-r23-2`; the likely cause, file pages of libraries charged to the
  unit, could not be shown because `memory.peak` sums both. Every live
  sample now carries `anon` and `file` from `memory.stat`, and the telemetry
  reports `alive_anon_peak` and `alive_file_peak` next to
  `alive_memory_current_peak`.

- **The CPU-only validation followed the plan's duration everywhere except in
  its stand-ins.** The first CPU-side validation under the `long-360` contract
  on V100 (seal at 7136451, config `cf78e1d8…`, plan `23bb3815…`) stopped after
  28 s with `ValueError: PCM profile`: `stand_ins()` and the final
  `verify_roles()` of `cpu_validate()` still called the artifact check with
  its 120 s default, so a 152 s source was refused. The coordinator and the
  phase adapter were already threaded; only the stand-in path was not, and
  the fake-host tests could not see it because they never touch a real long
  WAV. Both now take the plan's bounds. The test that needs FFmpeg covers a
  152 s source under the long profile and shows the default refusing it.

Tests: the settle sequences (`need=3`, soft reading restarts the count, the
bound without three in a row) and the guard's cases (three model phases
before, one elsewhere, `GPU_NOT_SETTLED` on a short streak) in
`test_stage_major_run.py`; `anon`/`file` in every live sample and the two
peaks in the real transient-unit probe. Local WSL: research 65 OK (5 skipped
for FFmpeg), probe 5 OK, engine 9 OK (3 skipped).

## Engine GPU-mode differential harness (written, not run)

The engine serves GPU-derived artifacts (stems through `separate`, raw ASR
through `whisper` and `omni`) from a completed stage-major run and uses no GPU
itself. Proving that on real artifacts needs the original engine's ledger for
the same sources, and the original engine in GPU mode invokes real workers.
The producer's batch CLI is corpus-driven (rclone from a pinned remote, a
pinned manifest, expected content and plan), which synthetic sources cannot
satisfy, so `tools/music-analysis/research/engine_gpu_differential.py` drives
the unchanged `unified.track` the way the batch drives one source, without the
corpus part: for each track of one completed measured run, two fresh ledgers,
the original engine with its real worker processes (the only GPU use), then
the opt-in engine served from the run; every ledger table row-identical (time
columns of `attempt` and `engine_provenance` excluded), one provenance row in
the served ledger only, then each engine on the other's ledger and on its own
again with every stage reusable. It stops at the first difference and reports
it; it has no retry and no fallback. Guards and locks are external, as for a
stage-major arm. Its tests run without a GPU and without the producer (the
ledger comparison on real sqlite files, the orchestration behind fake
engines); they found two defects of the harness itself (the status column, and
provenance counted before cross reuse). It had not run on V100 at that point
and needed its own delta review before any GPU use (audio-kg #227; its first
run is recorded two sections below).

The independent review of this successor (audio-kg #225: ACCEPT_SCOPED,
P0=0, P1=0, P2=1) found that `main()` could not run at all, and that the
tests could not see it because they never called `main()`. Fixed in the
successor commit after REVIEW_HEAD; two defects, the second masked by the
first:

1. `main()` iterated `run.report['tracks']`; the engine's `Run` has no
   `report` attribute (the parsed report is a local of its constructor). It
   now iterates `run.tracks`, the engine's own verified read-back table
   (source sha256 -> id, observations, artifacts), in track-id order (the
   #227 review's P2-1: this text and the code comment first said "plan
   order"; the two coincide for `synthetic-a`, `synthetic-b`, and differ
   whenever ids do not sort in plan order).
2. `main()` never created the per-track work directory, and the Producer's
   `open_db` is a plain `sqlite3.connect` that does not create parents; with
   the first defect gone the run would have closed on the first track with
   `unable to open database file`.

Both would have closed the harness before any GPU use, so no wrong result was
possible; the harness simply could not run. Three tests now call `main()` end
to end against a fake Producer and the fake engine above (POSIX only, since
the private directory modes are part of what `main()` checks): identical over
two tracks with one private work root per track, a mismatch reported with a
stop at the first track, and fixture bytes that differ from the run refused.
Run against the unfixed harness and against the first fix alone, the tests
fail with the two errors above; with both fixes 8 tests pass. Logs under
`docs/architecture/v020/evidence/r25-harness-fix/`.

## Seal under the long profile and its CPU-side validation (16:29–16:32Z)

Four attempts on V100, each stopped by its own guard or by a real defect, the
last one complete. CPU only; no model loaded; GPU 0 MiB throughout.

1. (14:20Z, code afce811) research, engine and Producer tests passed, then
   `fixture manifest drift` against the long fixtures of the earlier probe:
   the manifest carries the generator's hash, changed by the LF-bytes fix.
   Regenerated in `fixtures-long-2`, same WAV bytes; no contract written.
2. (14:26Z, code 75b6d5c) contract `1ef69bdb…` / `b95bb0d8…` written under
   the locks; the validation that followed could not get them: MT-Pruning had
   taken the lease eleven seconds after their release, and the entry answered
   `LEASE_BUSY` with no side effect. That contract never ran.
3. (14:46Z, code 7136451) contract `cf78e1d8…` / `23bb3815…`; the validation
   stopped after 28 s with `PCM profile`: the stand-ins of the CPU-only
   validation still used the 120 s default (corrected in 2dbf929). That
   contract never completed a validation.
4. (16:29Z, code ed1a422, tree 76d17143…): the one recorded here.

Tests under the qualified interpreter with the four public locks held
read-only (16:29:34–16:30:58Z): research directory 159 OK, nothing skipped
(five of them the harness tests); engine 9 OK; Producer 140 OK; long fixtures
verified, manifest `060bd538…` equal to the copy in the repository. Sealed from
real bytes in `contract-long-3`: config
`9abed14a17243765d04eabf6ed71cac077cb25d8f044fcbe1c4c54150ea4b711`, plan
`72074b5fe0e560a9ec54a8242771fcc8177cc301be904958299e6fec4061d610`, files
`tools/music-analysis/research/stage-major-config-long-r25.json` and
`stage-major-plan-long-r25.json` (`stage-major-synthetic/2`, duration
`long-360`). The two earlier contracts stay on the host, unrun.

CPU-side validation under that contract, both arms, four CPU phases each on
the 152 s and the 360 s track, GPU outputs as stand-ins, no completion row:

| phase | unit wall c / b | CPU time c / b | unit peak c / b | anon / file peak while alive (c) | alive samples c / b |
|---|---:|---:|---:|---:|---:|
| cpu | 9.08 s / 10.08 s | 9.21 s / 11.20 s | 978 / 795 MiB | 806 / 73 MiB | 45 / 50 |
| prepare | 0.98 s / 0.98 s | 1.10 s / 1.11 s | 135 / 135 MiB | 43 / 86 MiB | 6 / 6 |
| stem_cpu | 6.36 s / 6.34 s | 7.61 s / 7.61 s | 366 / 366 MiB | 296 / 16 MiB | 32 / 32 |
| finalize | 1.76 s / 1.74 s | 1.73 s / 1.72 s | 38 / 38 MiB | 37 / 0 MiB | 10 / 10 |

`CPU_ONLY_VALIDATION_COMPLETE`, no differences, all fifteen roles of each
track equal between the arms; 21 guards, no conflict, the GPU never touched
(settle never engaged); swap 0; temp tree peak 533 MiB at `stem_cpu` and
`finalize` (stand-in stems included); every peak far inside the sealed limits
(cpu 6 GiB / 1800 s). Report `8b7811d94b19c1477987a377b759658317253fa7d90235ff474d585d6fe7ac6d`,
guards `2a02e40e…`. The anon/file split of the first real long run is
populated: the candidate's CPU phase is 806 MiB of anonymous memory, not
cache. Where the <=120 s pair showed the candidate's CPU phase 0.43 s slower
on two short tracks, here it is 1.00 s faster on two long ones. Not a
benchmark: one pass, stand-ins for the GPU phases.

Clone clean afterwards, GPU 0 MiB / 0 %, no unit of ours, locks free. Raw
evidence and the four host transcripts under
`docs/architecture/v020/evidence/r25-long-seal/`. Sealing is not an admission:
the GPU phases at these durations have not run.

## The admitted long-duration batch: stopped in the first arm (18:12:38–18:13:43Z, 2026-12-02)

Under the admission of #225 (comment 7353469448), run `long-e2e-r25-1` in the
clone at CODE_HEAD `ed1a422` with `contract-long-3`, exactly as sealed: no
fetch, no checkout; config `9abed14a…`, plan `72074b5f…`, manifest
`060bd538…` and both long WAVs re-hashed before anything ran; the numba cache
of `cpu-only-validation-long-3` unchanged (76 files, none newer than that
validation; content digest `d994413a…` recorded before the arm); the four
locks free, GPU 0 MiB / 0 %, no MT unit, timer or process. The driver ran
detached on the host with the entry in its foreground. A rehearsal of the
same driver on the same host (`PRECHECK_ONLY`) had passed every check
minutes earlier, and had caught three identity checks of its own that
referred to files committed only after CODE_HEAD.

| phase | result |
| --- | --- |
| cpu | complete: child 9.46 s, unit peak 1030 MiB, swap 0 |
| prepare | complete: child 0.93 s, unit peak 141.7 MiB |
| demucs | **child exit 1 after 0.41 s, before any model load** |

`HOLD_FAILED` after 14.59 s of arm wall: `ValueError: phase child failed
with exit code 1`; the child's own error is `ValueError: WAV file bound`
from `demucs_resident.wav_info`. Eight guard records, no conflict; the GPU
stayed at 0 MiB / 0 %; the unit ended `exit-code` with `ExecMainStatus` 1 and
was retired; the driver stopped there — the second arm was not started and
nothing was retried.

**Cause: a defect of the duration profile, found by the run.** The prepare
phase transcodes each source with FFmpeg, whose WAV header is 78 bytes, not
the bare 44: the 360 s `separation_input` is 63,504,078 bytes. The Demucs
adapter's input check bounded the file size as `max(24 MiB, max_seconds ×
44100 × 4 + 44)` — 63,504,044 bytes for 360 s, thirty-four bytes too few for
a track of exactly the profile's cap. Up to 120 s the 24 MiB floor hid it.
Reading the adapter and its sibling for the same class found three more that
no CPU-only validation could reach, because the GPU phases ran with
stand-ins:

1. `omni_resident.infer` bounds `vocal16.wav` the same way (11,520,044 bytes
   for 360 s against 11,520,078 actual): the Omni phase would have stopped on
   the same track.
2. `demucs_resident.validate_tracks` accepted only the names `synthetic-a`
   and `synthetic-b`: every admitted real content (`admitted-01`…) would have
   been refused there.
3. The same function accepted at most two tracks: the admitted batch of
   three could not pass.

All four are fixed and tested on the successor branch
`research/v0.2.0-a2-r27-admitted-content` — the cap is the frame count read
from the header, names are the sealed pair or `admitted-01`…`admitted-11`,
up to eleven tracks — with the research suite green offline; that delta, a
seal at that head and the re-admission of the long-duration run go to one
review. **No measured result exists for the GPU phases at 152 s or 360 s.**

Evidence: `evidence/r25-long-e2e-1-hold/` — the driver's files and log, the
precheck and both rehearsals, the arm's report and guards, the three phase
children's supervision records, and the tools.

## The harness's first run: a mismatch at the first track, traced to the BLAS thread count (19:48:56–19:50:16Z, 2026-12-02)

Under the admission of #227 (comment 7355012778: ACCEPT_SCOPED, P2=1; one
bounded GPU batch under nine conditions), run `harness-1` on V100 against the
candidate arm of `e2e-r23-3`. A rehearsal of the same driver on the same host
(`PRECHECK_ONLY`: host, idle, identity and lock code, imports, no invocation;
`host/driver-precheck-2.log`, 18:56:18Z) had passed every check.

| condition | as recorded |
| --- | --- |
| identity (D.1) | clone at CODE_HEAD `162602c`, tree `17052eed…`, clean, no remote; harness `1eb32b3f…`, engine module `e9bfe511…`, Producer `SHA256SUMS` `9d022832…`, overlay `393d1845…`, run report `4dd1d56f…`, config `6a9a4edd…`, manifest `29763cd4…`, both WAVs `7d714105…`/`dc1ed2c3…`, profile `3c38dd68…`, model receipts `8960ce31…`/`f636c98f…`, CPU interpreter `dffc511c…` (Python 3.13.18), each re-hashed from bytes and equal to its pin; 51 modules parse under the 3.10 grammar |
| locks and idle state (D.5) | four locks free, then all four held by the driver from 19:48:56Z; three idle checks: GPU 0 MiB, 0 compute apps, utilization readings `[0]`; 0 `akg-integrated-*` unit, 0 MT unit, timer or process; 59 GiB RAM and 383 GiB disk available |
| cache (D.3) | this run's own numba cache, empty before the run (0 files) |
| shape (D.2) | one invocation in its own session (pid = pgid = sid) at 19:49:01Z |

**Result: `ENGINE_GPU_DIFFERENTIAL_MISMATCH`, exit 3, 75 s after its start.**
One track entry (`synthetic-a`); `synthetic-b` never started; no retry and no
parameter change; locks released 19:50:16Z; at the end GPU 0 MiB / 0 % / 0
compute apps, no unit of ours. Harness report
`e5d3b19d4d3f8cb34d36e3a5e9ffeebf8d74e4cb04632f2a6f3f01a3ae90e9ba`.

Operator readback (D.7; `evidence/r25-harness-first-run/tools/akg-r25h-readback.py`,
independent of the harness's claims, sqlite opened read-only): the report's
hash equals the stdout summary line; every pin equals its file; the served
ledger holds exactly one provenance row, the original none, and the row binds
the run's plan `e31af544…`, config `6a9a4edd…` and git `3747a449…`/`248cc726…`
(the R23 run's code, correctly not the harness's); both ledgers pass
`integrity_check`; 11 stage rows and 11 attempts on each side, all DONE;
`source`, `source_origin`, `attempt`, `completion`, `completion_binding` equal;
**`stage`, `stage_binding` and `stage_origin` differ**. Cross reuse never ran
(D.7's "all REUSED" is not reached by a mismatch), and the between-tracks
snapshot was not due.

**The difference.** Row by row and payload by payload
(`akg-ledger-diff.py`, `akg-payload-diff.py`): `acoustic` is identical.
`harmony_structure` has the same identity and **one differing payload key,
`vector`** — elements 12 and 25: −3.2584969997 against −3.2584972382 and
1.8743007183 against 1.8743008375 (largest absolute difference 2.4e-7,
relative 7.3e-8). The payload of every other stage is byte-equal:
`arrangement`, `asr_omni`, `asr_whisper`, `association_omni`,
`association_whisper`, `knowledge_context` apart from the identities below,
`production`, `separation`, `vocal_pitch`. The identities of nine stages
differ all the same, because each embeds the payload hashes of its priors
(`prior_measurements`, `asr`, `pitch`); `knowledge_context.review_rules`
carries eighteen such identities. One numeric root, and a cascade of
identities.

**Cause: the two engines ran under two numeric environments.** Diagnosis on
the host (`driver/akg-v100-hs-repro.sh`, `tools/akg-hs-repro.py`; CPU only,
the synthetic fixture, no lock, no GPU; outputs in `diag-hs/`). The Producer's
`features.harmonic_structure` on `synthetic-a.wav`, three times in each of
three environments, identical within each:

| environment | OpenBLAS 0.3.30 threads | vector sha256 | element 12 | element 25 |
| --- | ---: | --- | ---: | ---: |
| plain process, the driver's environment | 16 | `c3175a71…` | −3.2584969997 | 1.8743007183 |
| the five thread variables set to 1 | 1 | `d1938d4c…` | −3.2584972382 | 1.8743008375 |
| a user unit with the sealed CPU limits, no thread variable | 16 | `c3175a71…` | −3.2584969997 | 1.8743007183 |

The first vector is the harness's "original" row, the second its "served"
row (`diag-hs/harness-vectors.txt`). The sealed entry launches every phase
child with one thread per pool — `OMP`, `OPENBLAS`, `MKL`, `NUMBA` and
`NUMEXPR_NUM_THREADS` set to 1, recorded in each phase's
`manager-launch.json` — and the harness computed the original engine's CPU
features in its own process, with the host's default of sixteen. The
resource limits of a unit do not change it. So the harness compared two
engines under two thread counts, and the mismatch says nothing about the
serving of artifacts: the served rows are the run's own artifacts, read back
as they were made.

**What this shows, and what it does not.**

- A property of the *original* engine: its CPU-feature rows are not
  bit-reproducible across BLAS thread counts, and the stage identities built
  on them are not either. Ledgers made under different thread environments
  cannot reuse each other's harmony-dependent stages. The candidate's
  children are pinned to one thread, and within a batch its arms agree (all
  fifteen artifact roles and ten observation roles, in the paired and in the
  long batch).
- Not shown: row identity of the two engines. The first track mismatched, the
  second never ran, cross reuse never ran. The GPU memory during the
  harness's own work was not sampled (the driver samples before, between
  tracks and after; the original engine's workers are not supervised units).
- Two earlier attempts of the readback script itself failed for the script's
  reasons, and their logs are kept: it took the report's `source_id`
  (`source`) as the track key, and it compared two things that are not alike
  (the run report's `git`, which also carries a `worktree` path, with a
  two-key dict; the provenance row's eleven stage names with the engine's
  eight served roles). Corrected; the final log is `harness-1-readback-stdout.log`.

Evidence: `evidence/r25-harness-first-run/` — the driver and its post
scripts, the tools, the host's evidence files and both driver logs, the
harness report, the diagnosis outputs (its nine `.err` files were empty).

## The harness binds its numeric environment to the run's children (successor commit; not run)

The harness now reads the five thread variables from the run's own launch
records (`phase-*/manager-launch.json` of the run root, one per phase; the
phases must agree), adopts them into its process before the Producer is
imported, loads numpy under them itself (the Producer imports numpy lazily,
inside `unified.track`; a BLAS pool is sized when its library loads), and
verifies with `threadpoolctl` that every BLAS/OpenMP pool it has loaded runs
with the count the run's children had. Its worker processes inherit the same
variables. It refuses to run without a launch record, with phases that
disagree, with a variable that is not a positive count, without `threadpoolctl`,
or without pools that follow. What it adopts is the thread count only: GPU
visibility, the numba cache directory and the import path remain the driver's.
The report records the adopted variables, the phases they came from and the
pools found; the run report's bytes are hashed before its `root` is read.
**A guarantee boundary (review #231, P2-B1):** the binding cannot notice a
launch record that is missing or duplicated — a phase directory without its
record is simply not read, and two records in one phase directory overwrite
each other — so it binds to the records that are there and agree. For a run
of the sealed entry the record set is complete by construction (one record
per phase; the engine's run readback checks the ledger's seven phase rows,
and the second run's readback prints the phases it compared); a corrupted run
root would have to be caught there, not by the binding.
`--check-only` stops there — everything `main()` does before the first track
(identity, binding, pool check, the run read back, the plan) — and creates no
output directory: the rehearsal of the entry itself.

**The first form would have refused on the host.** A CPU-only rehearsal of
the binding on V100 at the first form (`9ab712b4…`,
`evidence/r25-harness-thread-binding/host-rehearsal-1/`) found the run's seven
phase launch records in agreement on the five variables, adoption in effect,
and the Producer imported from the clone — but **no pool loaded**: numpy is
first imported inside `unified.track`, so after the Producer import
`threadpoolctl` sees nothing, and `main()` would have stopped at its own pool
check before any track. The same rehearsal computed one CPU feature through
the binding, `features.harmonic_structure` on `synthetic-a.wav`: the served
vector of the first run (`d1938d4c…`), not the original's (`c3175a71…`). The
harness now loads numpy itself, and its rehearsal is `main()` in
`--check-only` mode with the driver's arguments.

**Rehearsed on the host at CODE_HEAD `502697c` (harness `7b0e6594…`).** Two
CPU-only rehearsals, no lock, GPU hidden (`CUDA_VISIBLE_DEVICES=''`), GPU 0
MiB before and after, clone clean:

1. `main()` itself with the driver's arguments in `--check-only` mode
   (`evidence/r25-harness-thread-binding/host-rehearsal-2/`):
   `ENGINE_GPU_DIFFERENTIAL_CHECK_ONLY`, exit 0, no output directory; every
   pin equal (run report `4dd1d56f…`, config `6a9a4edd…`, profile
   `3c38dd68…`, Producer `9d022832…`, engine `e9bfe511…`); the run's seven
   phase launch records in agreement on the five variables; pools: OpenBLAS,
   1 thread; plan identity `da254b3a…`, the first run's. Then, in the same
   process, `features.harmonic_structure` on `synthetic-a.wav`: `d1938d4c…`,
   the served vector of the first run.
2. The second run's driver in rehearsal mode (`PRECHECK_ONLY`;
   `evidence/r25-harness-second-run-prep/precheck-h2-1/`, 20:34:34Z):
   identity at `502697c` / `16b3b63d…`, the four locks acquired and released,
   the idle rule, the imports, and the entry's `--check-only`: exit 0, no
   output directory.

The second run's driver
(`evidence/r25-harness-second-run-prep/driver/akg-v100-r25h2-run.sh`,
sha256 `b0cabdf9bddf254ecce11c345e352b57dfb9cbb22f54ee2b857cfb42b04d0edb`)
is the first run's driver with four differences: no clone step (the same
directory, advanced from a bundle); the entry's `--check-only` pass under
the locks before the invocation, anything but exit 0 stopping the run; GPU
memory, utilization and compute apps sampled every ~0.5 s while the harness
is alive; and the harness report's thread environment checked against the
expected one after the run. Its operator readback
(`akg-r25h2-readback.py`) reads the run's launch records itself and compares
them with what the harness reports, and expects one provenance row on each
side after cross reuse. The numba cache of the first run (76 files) is where
the second run starts; the driver records its listing, size and digest
before the run, as before.

Tests (`test_engine_gpu_differential.py`, 16): the record reader (thread
variables only, every phase must agree, none without a record), adoption
(all five, positive counts, missing refused), the pool rule (the first run's
condition refused), and `main()` end to end — adopted, then numpy loaded under
the adopted variables, then the engine first used, all recorded in the
report; no record, disagreeing phases, a pool at sixteen and a missing
`threadpoolctl` each refused before any track; a report whose bytes are not
the pinned ones refused; `--check-only` stopping before the first track with
nothing created and the same refusals. A probe
(`evidence/r25-harness-thread-binding/tools/akg-harness-thread-probe.py`)
runs `main()` through the same fake Producer on both harnesses: at
`1eb32b3f…` the engine is first used under whatever the host has (eight
threads in the probe's environment; sixteen on V100) and the report says
nothing about it; at `7b0e6594…` under the run's five variables, recorded.
The probe as first committed here lacked its second shim line (for
`load_pools`), so it could not run against the harness before the change,
although both committed logs had been produced with that line; review #231
found it (P2-B3). The committed tool is again the version that produced both
logs.
Offline: the research suite by module list ran 166 tests — 161 OK, 5 skipped
for FFmpeg (this sentence first said "157 OK"; review #231 found the
undercount, P2-B2); pyflakes clean; both modules parse as Python 3.10. Logs
under `evidence/r25-harness-thread-binding/`.

**Not shown by the binding alone: that the two engines' rows are identical.**
The second run needed a new admission (the harness bytes changed); it was
given (review #231, next section) and the run was made.

## Review #231 and the harness's second run `harness-2` (21:45:17–21:48:48Z, 2026-12-02)

**Review.** audio-kg #231, comment 7359691850, by a reviewer in a fresh
context: `HARNESS_FIRST_RUN_ACTUAL_RESULT=ACCEPT_SCOPED` (P0=0, P1=0, P2=0),
`HARNESS_BINDING_DELTA=ACCEPT` (P0=0, P1=0, P2=3),
`HARNESS_SECOND_RUN_ADMISSION=ADMITTED` under nine conditions. The reviewer
recomputed the two vectors of the first run from its two ledgers, read the
run's seven launch records, reproduced the thread dependence with the
evidence tool (twice, as the rules of that review allowed), ran the tests
and verified every rehearsal file against the host. The three P2 are all
documentation or evidence level and are closed in the commit that adds this
section: the binding's guarantee boundary for a missing or duplicated launch
record (recorded two sections above, P2-B1); the research-suite count, which
this document understated as "157 OK" where the log says 166 tests ran,
161 OK, 5 skipped (P2-B2); and the committed probe, which had lost one shim
line and is again the version that produced its logs (P2-B3).

**`harness-2`**, dispatched under the admission's nine conditions:

| What | As run |
| --- | --- |
| Identity | clone at CODE_HEAD `502697c` (tree `16b3b63d…`, clean, no remote); harness `7b0e6594…`; every pin equal; the entry's `--check-only` under the locks: exit 0, no output directory |
| Shape | one harness invocation in its own session (21:45:22–21:48:44Z); the four public locks held by the driver around it; three idle checks after acquisition |
| Binding | adopted: the five thread variables at 1, from the run's seven launch records; pools OpenBLAS, 1 thread — in the harness report, and checked by the driver against the expected environment (`THREAD_ENVIRONMENT_OK`) |
| Result | `ENGINE_GPU_DIFFERENTIAL_IDENTICAL`, exit 0, two tracks; report sha256 `1ecb62a7…` |
| Between tracks | the harness group frozen at the first entry of the second track (21:46:43Z): GPU 0 MiB / 0 % / no compute app — idle; resumed in the same second |
| GPU samples | 361 samples, one every ~0.5 s while the harness was alive (the driver's summary says 722: it counts each sample's trace line as well); memory in use in 200 of them, in ten stretches; at most one compute app at any time; highest reading 10,159 MiB |
| Cache | the first run's numba cache: 76 files, 3,658,227 bytes, listing digest `679cd2b9…` before and after the run |
| Operator readback | `akg-r25h2-readback.py`: exit 0; 24 checks, all true |

Per track (the operator readback's row and payload diffs; all four ledgers
pass `integrity_check`, no WAL remnants): the nine tables equal before and
after cross reuse; the eleven stages of each ledger — acoustic, arrangement,
asr_omni, asr_whisper, association_omni, association_whisper,
harmony_structure, knowledge_context, production, separation, vocal_pitch —
equal in identity, payload, payload hash, inputs and origin; the two payloads
compared leaf by leaf, `harmony_structure` and `knowledge_context`, with no
differing leaf; one provenance row on each side, binding the run's plan
`e31af544…`, its config `6a9a4edd…` and the R23 run's code `3747a449…`; every
attempt REUSED in both directions.

The ten stretches of GPU use: per track the three model phases of the
original engine (Demucs 1,157 MiB; Omni 2,453 MiB on the 4 s track and
3,033 MiB on the 96 s track; Whisper 10,159 MiB), then two short
Demucs-sized stretches. Those two fall in the cross-reuse step, where the
original engine is called twice more per track (on its own ledger and on the
served one) and every stage is then REUSED: a call of the original engine
uses the GPU briefly even when it reuses everything. This record states the
observation and does not split that call further. The gap of the first run
is closed: the GPU use of a harness run is evidence now.

**What `harness-2` shows.** For the two sealed synthetic tracks, at the
pinned heads, on this host: the opt-in stage-major engine and the original
engine produce row-identical nine-table ledgers with the same content
identity, and each engine finds all of the other's stages reusable in both
directions — when the original engine runs bound to the run's numeric
environment, one thread per pool, which the pool check and the readback
against the run's own launch records establish.

**What it does not show.** The original engine's CPU-feature rows are not
reproducible under another thread count (the first run is the
counterexample), and a ledger made by the original engine outside the
one-thread environment must not be assumed to reuse the harmony-dependent
stages of a sealed run: reuse across numeric environments is never to be
attempted. Nothing about other tracks, the long tracks, real songs, accuracy
or quality; wall numbers are not a result (the time columns are dropped from
the comparison). The run's outcome needs its own limited actual-result
review.

Evidence: `evidence/r25-harness-second-run/` — the harness report; the
driver's log and evidence files (identity, guard snapshots, the GPU samples,
both cache listings, the readback's output, the row and payload diffs, the
driver's post-run summary); the hashes of the four ledgers, which stay on
the host; the launch, post and fetch scripts.

## Tests

Local WSL Ubuntu (Python 3.14.4, systemd 259, cgroup v2): 60 stage_major tests
OK, 5 skipped for FFmpeg; 9 engine tests OK, 3 skipped for FFprobe/FFmpeg (the
differential, knowledge-enabled differential and fail-closed track tests). On V100 under the qualified
interpreter nothing is skipped: research directory OK, engine 9/9, Producer
suite 140/140. Raw logs under `docs/architecture/v020/evidence/r25-*` (the engine log there is from the 8/8 run; the 9/9 run is recorded in the V100 directory `research-r25/tests-engine.log`). New
coverage: the R20 adapter contract of every phase helper, duration profile
refusals and plan binding, long layout plans, identical-artifact lookup,
served payloads are private copies, seam restoration on error, model identity
binding, run readback against real bytes, row-level ledger identity and
cross-reuse. All modules parse as Python 3.10.

## Not yet done (order)

1. Independent review of this successor as it stands: the code delta against
   the R23 branch, the CPU results above, the seal under the `long-360` spec
   and its CPU-side validation on 152 s and 360 s inputs, with the admission
   of one bounded GPU batch: the long-duration stage-major run. **Done
   2026-12-02:** audio-kg #225, ACCEPT_SCOPED (P0=0, P1=0, P2=1; the P2 is
   the harness defect fixed above), LONG_DURATION_RUN_ADMISSION=ADMITTED for
   one bounded GPU batch on CODE_HEAD `ed1a422` with `contract-long-3` under
   nine mandatory conditions (#225 comment 7353469448). The paired
   <=120 s run on the R23 branch is done (`e2e-r23-3`, candidate 119.1 s
   against baseline 128.2 s, outputs equal); its actual-result review is
   audio-kg #224 (ACCEPT_SCOPED, P2=3, closed on the R23 branch).
2. Under that admission: the long-duration stage-major run on V100 (Demucs,
   Omni and Whisper at 152 s and 360 s) with real peak memory, temp disk and
   per-phase time, then its actual-result review, then limits adjusted by
   measurement. **State 2026-12-02:** the first attempt (`long-e2e-r25-1`)
   stopped in the Demucs phase of the first arm on a real defect of the
   duration profile (section above); the fix is on the R27 successor branch
   and needs its own delta review, a seal at that head and a re-admission.
3. The engine GPU-mode differential harness above, as a delta review that
   admits its run: first on the two sealed <=120 s tracks against the
   `e2e-r23-3` candidate arm's run, then on the long tracks against the
   long-duration run. Then G2. **State 2026-12-02:** audio-kg #227
   (ACCEPT_SCOPED, P2=1) admitted the first run; it mismatched at the first
   track because the harness computed the original engine under another
   BLAS thread count than the run's children (two sections above). The
   harness now binds its numeric environment to the run's launch records and
   refuses to run unbound; row identity of the two engines is still not
   shown. The second run needs a new admission of the changed harness and
   its own actual-result review. **20:34Z:** the changed harness and its
   driver are rehearsed on the host (two sections above); the review that
   admits the second run is asked in audio-kg #231. **21:48Z:** #231
   accepted the first run's result and the binding (P2=3, closed) and
   admitted the second run; `harness-2` ended
   `ENGINE_GPU_DIFFERENTIAL_IDENTICAL` on both sealed tracks with every stage
   REUSED in both directions (the section before "Tests"). Its limited
   actual-result review is still due; the harness on the long tracks and on
   real songs is not admitted.
4. Real songs: only the 11 admitted ones, under a scoped admission.
