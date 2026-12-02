# R27 — admitted real contents as sources of a stage-major plan

Status: candidate code. Offline-tested, and sealed on the V100 host (test
suites, long-360 contract, CPU-side validation of the synthetic long pair).
No real song has been read by any of this code, nothing of it has run on GPU,
and no admission exists for any real-song use. Branch
`research/v0.2.0-a2-r27-admitted-content`, forked from the R25 review head
`7bb94e6`.

## Why

The research chain accepted in R20–R25 takes exactly one input: the sealed
pair of synthetic fixtures, regenerated and compared byte for byte at every
start. Real songs cannot go through it. The task brief's section on real
Myanmar songs requires that the candidate be shown on real material inside the
authorized scope, and the formal record (#204, #213) holds every real-song GPU
experiment at `HOLD_EXACT_CONDITIONAL_PLAN` until an exact experiment has its
own bounded admission. Two things were missing: a chain that can carry real
contents, and a way for an admission to be part of the exact identity of a run
instead of a document next to it.

## What the formal record allows

- Eleven distinct contents have been technically processed by the original
  path (#197 six, #202/#204 three, #182/#186 two), all on the V100 host, under
  the Owner's private-processing authority (#155). Every admission states the
  same limits: exact frozen objects, private temporary copies, no publication,
  no transfer rights, no wider corpus.
- Their durations, read from the two private observation databases (numbers
  only): 102.6–286.9 s, 1918.07 s in total. All lie inside the `long-360`
  profile. No audio remains under the earlier run roots; the temporary sources
  were removed after processing, as those admissions required.
- The producer that processed the six and the three is the same code as the
  qualified producer of the A2 config (#200/#201: producer unchanged between
  those commits). The original path's outputs for those nine contents exist as
  stage payloads in the private databases.
- 44 reference clips exist and are all `UNANNOTATED` (#214). Reference truth
  needs qualified listeners who are independent of the implementer; nothing
  here touches that.
- The provider revision (Drive `revisions.list`) that earlier admissions
  rechecked before and after a transfer was queried by an authorized operator
  outside this environment. No tool for it exists on this machine or on the
  V100 host. The fetch tool below therefore proves object id, size,
  modification time, MD5 and the SHA256 of the retrieved bytes, and says so.

## Design

1. **The source is the original bytes.** `unified.track` hands the input file
   itself to `features.basic` and takes the content identity from its hash. An
   admitted plan does the same: the `source` role of a track is the exact
   admitted file, with its container suffix, and every consumer decodes it with
   the unchanged bounded decoder. The content identity of a stage-major track
   is therefore the admitted content hash — the same identity the historical
   databases use, and the one the opt-in engine matches in production.
2. **Duration comes from the producer's probe.** A synthetic source carries
   its PCM header; an admitted one does not. `acoustic.probe`, the function
   `unified.track` uses, is applied to each snapshot by the parent and by the
   children that need it. The decoded `separation_input` is then the reference
   for every later WAV artifact (one frame), and lies within the producer's own
   stem bound (0.5 s) of the probed source duration. Nothing is taken from a
   manifest.
3. **The admission is part of the identity.** An admitted plan carries an
   `admission` block (issue, comment id, receipt hash). The receipt is a
   private canonical copy of the formal decision with an exact key set: the
   code head and tree, the sealed config hash, the admitted content hashes and
   the maximum number of tracks. The entry refuses an admitted plan without the
   receipt, refuses a receipt issued for other code or another config, and
   refuses any source that is not one of the admitted contents or more tracks
   than admitted. The plan builder applies the same checks.
4. **One to eleven tracks, in order.** `admitted-01 … admitted-NN`. The
   coordinator, the request and every child require exactly that order.
5. **Synthetic behaviour is unchanged.** A synthetic request, report or
   validation record has the same keys as before; the `source_pcm` flag is
   written into a request only for an admitted plan. `stage_major_fixtures.py`
   is not touched: its own hash is part of every sealed fixture manifest.
6. **Private by construction.** An admitted plan, its manifest, its receipt,
   its arm reports and its validation report name content hashes. They are
   written under `umask 077` in private roots and never leave the authorized
   host. Only counts, durations, per-phase times, peaks and equality verdicts
   are publishable.

## Changes

| File | Change |
| --- | --- |
| `stage_major.py` | `ADMITTED_FORMAT`, `ADMITTED_MAX`, `track_ids`, `track_ids_ok`; `check_plan` accepts `stage-major-admitted/1`; `artifact`/`verify_roles` take `source_pcm`; `check_duration` handles a probed source; `run` takes a `probe` and keeps the source suffix on the snapshot |
| `stage_major_admitted.py` (new) | receipt schema and binding to code/config; source root verification; `load` |
| `stage_major_admitted_fetch.py` (new) | bounded acquisition of the selected admitted objects into a private source root, reusing the accepted eleven-content enumeration and provider stat comparison of `materialize_reference.py` |
| `stage_major_boundary.py` | ordered ids of either kind; `source_pcm` recorded only for admitted plans |
| `stage_major_child.py` | ordered ids of either kind; source kind from the request; baseline CPU duration from the producer's probe |
| `stage_major_cpu.py` | `source_duration`; `cpu_phase` accepts one to eleven tracks; `build_observations` duration |
| `stage_major_gpu.py` | `ordered` accepts admitted tracks |
| `stage_major_compare.py` | track count from the plan |
| `stage_major_config.py` | `make_admitted_plan`; `plan --admission --admission-sha`; two new pinned scripts |
| `stage_major_run.py` | admitted branch of `sealed()`; source kind and probe through the context; `adopt`/`stand_ins`/`cpu_validate`; `--admission`; fractional stand-in spans |
| `engine_gpu_differential.py` | sources looked up by manifest name |
| `stage-major-spec-long-r27.json` (new) | the long spec with the r27 candidate path |
| `stage-major-config-long-r27.json`, `stage-major-plan-long-r27.json` (new) | the sealed long contract of the code head |
| `evidence/r27-offline/`, `evidence/r27-seal/` | offline test logs; the V100 seal, its transcripts and scripts |
| `test_stage_major_admitted.py`, `test_stage_major_admitted_fetch.py` (new) | 13 tests |

## Offline tests (this session, before any commit)

| Host | Scope | Result |
| --- | --- | --- |
| WSL Ubuntu, Python 3.14.4 | every research test module by name except `test_feature_context` (librosa) and `test_reference_clip_export` (FFmpeg, POSIX modes), which that host lacks | 168 tests, OK, 6 skipped, exit 0 |
| WSL Ubuntu | the fourteen stage-major modules | 78 tests, OK, 6 skipped, exit 0 |
| WSL Ubuntu | `test_stage_major_engine` | 9 tests, OK, 3 skipped, exit 0 |
| WSL Ubuntu | `test_engine_gpu_differential` | 5 tests, OK, exit 0 |
| Windows, Python 3.14, FFmpeg | the two new modules, `test_stage_major_contract`, the stand-in schema test | OK, 6 skipped (POSIX file modes, `fcntl`), exit 0 |

What the new tests establish: the sealed pair is refused as an admitted plan and
the reverse; a receipt for other code, another config, other contents, more
tracks or a malformed comment is refused; a source root with an extra file, a
non-admitted content, a wrong order, a changed byte, a symlink, a public mode
or a tampered manifest row is refused; an original-byte source is accepted only
with `source_pcm=False` while WAV roles keep their PCM check; the one-frame
rule for a PCM source is unchanged; the coordinator runs an admitted plan end
to end with fake adapters, stops at the first decoded artifact when the probe
disagrees with the decoded audio, and refuses a probe outside the profile;
stand-in spans follow a fractional duration and validate against the real
observation validators; with a stub provider, one object is stat'ed, copied,
hash-checked and stat'ed again, wrong bytes are refused after the copy and a
changed object before it.

The first run of the new coordinator test found a real defect: `check_duration`
indexed the PCM header of the `source` role, which an admitted source does not
have. It would have stopped every admitted run at the `prepare` phase.

## Seal on the V100 host (17:14–17:18Z, 2026-12-02)

Code head `6026e64e1e45a2108db87921ec8db644805e95b8`, tree
`d7ad05550c9189323243bfedc1cca35cdeb5a79f`, delivered by bundle
(`akg-r27-1.bundle`, SHA256 `b142176d…`, verified at both ends) into a fresh
local clone under `operator/research-r27`. Evidence in
`evidence/r27-seal/`; the three host scripts in `evidence/r27-seal/tools/`.

| Step | Result |
| --- | --- |
| Research suite, qualified CPU interpreter | 172 tests OK (159 + 13 new) |
| Engine suite | 9 OK |
| Producer suite | 140 OK |
| Long fixtures (the r25 seal's `fixtures-long-2`, generator unchanged) | verified; manifest `060bd538…` equals the repository copy |
| Config, long profile, `stage-major-spec-long-r27.json` | `stage-major-config-long-r27.json` = `7f24e4c4e00a3a351f3abdce04a2c38cadab3d60f27d9a574372534cdfeae587`; 15 pinned scripts, 49 producer files |
| Plan, synthetic long pair | `stage-major-plan-long-r27.json` = `79b56098370d892deb50632f44cef829b9d6421aa3284c02375603a06023df60` |
| CPU-side validation of the synthetic long pair under that contract | `CPU_ONLY_VALIDATION_COMPLETE`, no differences; report `843e818e…`, guards `d65cea61…`, 21 guard records |

The first validation attempt was refused before anything was created: the new
`research-r27` directory had been made with `mkdir -p` and was `0755`, and the
entry requires a private parent for its output (`fresh private dir with private
parent: cpu-only-validation-long`). That is the entry working as designed
against an operator slip; the directory was made `0700` and the validation ran
as `cpu-only-validation-long-2`. Both transcripts are kept. No lock was held
around the validation (the entry takes the four locks itself); the GPU stayed at
0 MiB and 0 %; the clone stayed clean.

Validation figures (both arms, CPU phases only, GPU outputs as stand-ins; unit
wall of the child / cgroup memory peak with anon and file apart):

| Phase | stage-major | original-isolated |
| --- | --- | --- |
| cpu | 9.26 s, 945 MiB (anon 771, file 93) | 9.93 s, 794 MiB (anon 728, file 0) |
| prepare | 0.93 s, 135 MiB | 0.93 s, 136 MiB |
| stem_cpu | 6.34 s, 337 MiB | 6.29 s, 336 MiB |
| finalize | 1.69 s, 39 MiB | 1.68 s, 39 MiB |

Same magnitudes as the r25 seal on the same fixtures (cpu 9.08 / 10.08 s, 978 /
795 MiB). This is a warm-up pass, not a measurement: its scratch was cold and
no conclusion is drawn from the times.

## Defect found while preparing the readback (fixed before any admitted run)

The readback of a measured arm, `stage_major_compare.readback`, re-verified
the `source` role with the PCM check. The source of an admitted plan is the
original bytes (MP3 and the like), not PCM, so every measured admitted arm
would have run to completion and then stopped without a report. Found while
adapting the operator readback to admitted plans, proved against the unfixed
module with a 4 s MP3 (`wave.Error: file does not start with RIFF id`;
`evidence/r27-offline/wsl-readback-defect-before-fix.log`), and fixed in the
successor commit `955d4805` after the reviewed head: `readback` derives
`source_pcm` from the plan format for both of its `verify_roles` calls, and
the coordinator test now ends in `readback` (29 tests OK, 3 skipped for
FFmpeg on that host; `wsl-readback-after-fix.log`). The same pass found a
latent isolation bug in `test_stage_major_run.py`, which used
`unittest.mock` without importing it; the import is added.

## Dry run on synthetic MP3 sources (V100, 17:31–17:32Z, 2026-12-02)

Before any real content goes through the admitted path, the path itself was
exercised end to end on synthetic sources, CPU only, in its own directory
(`operator/research-r27-dryrun`; the reviewed `research-r27` area was not
touched), at the fix commit `955d4805dfbae1723368b093174294614fd1f647` (tree
`6f762433932e33e7ab82d1c23474ebebbf901983`). The two sealed short tracks
were encoded to MP3 with the pinned FFmpeg (`libmp3lame`, 192 kb/s; 4.0 s and
96.0 s, 2,403,141 bytes) and placed in a private source root as
`admitted-01.mp3` and `admitted-02.mp3`; a **fixture receipt** (issue 1,
comment 0 — a syntactic fixture, never an admission) binds them to that code
and to a config sealed at that commit in that directory.

| Step | Result |
| --- | --- |
| Research suite under the qualified CPU interpreter | 172 tests OK |
| `plan` with a receipt for another head | refused: `admission is not for this code and config`; no plan written |
| Config | `151c8f983bb4e90e931717ded5d3dc15298404415469bf752d38701fd2588f4b` |
| Fixture receipt / admitted plan | `3ff134e9aded8f308ef51075cc9285e013059e0c0e54f20ebf9ff2462160340f` / `1230f2c32205e550e13847315d04d72c4c49f3826309ab87127e798720711716` |
| CPU-side validation, both arms, on the MP3 sources | `CPU_ONLY_VALIDATION_COMPLETE`, no differences, all roles equal; report `84e77064…`, guards `20cc3821…`, 21 guard records |
| Host afterwards | clone clean (0 modified, 0 untracked), GPU 0 MiB / 0 %, no unit of ours |

The probe-based duration rule worked on a compressed source: the 4.0 s and
96.0 s reported by the Producer's probe matched the decoded `separation_input`
within the 0.5 s bound. Evidence in `evidence/r27-dryrun/`; the driver and the
diagnosis script in `evidence/r27-dryrun/tools/`.

**One timing observation, explained and not a defect.** The candidate's CPU
phase spent 17.50 s in the acoustic stage of its first track (4 s) and 0.66 s
on the second (96 s); the baseline 2.36 s and 0.83 s. This is not a property
of MP3. The dry run ran only the research suite, which wrote 15 of the 76
files of a complete numba cache, so the validation child compiled the other
61 itself (the seal run had also run the engine and Producer suites first and
found the cache warm; a fully warm cache is 76 files on this host, as on the
r23 and r25 hosts). A direct diagnosis in the same cache directory then
measured 0.09 s for the same 4 s MP3. Measured runs warm the cache before the
arms (the completed CPU-side validation of the same contract), as
`e2e-r23-3` did, so nothing changes in the code.

Noted, not changed: the qualified CPU interpreter is a venv whose base
interpreter lives under another project's environment directory
(`~/miniconda3/envs/mt-pruning`), so its standard library is shared with that
project. It has been the qualified interpreter since R10 and is pinned by
version; the dependency is recorded for the final report.

## Review #226 (18:10Z, 2026-12-02): accepted, the first real-song batch admitted — on the head before the fixes below

ACCEPT_SCOPED, P0=0, P1=0, P2=1, and `REAL_SONG_BATCH_ADMISSION=ADMITTED`
with thirteen conditions for CODE_HEAD `6026e64` with `contract-long`
(config `7f24e4c4…`): the three contents of #202, acquisition by the fetch
tool, the admitted-sources CPU-side validation as warm-up, one paired run of
whole songs, the operator readback with the comparison against the
historical payloads, counts and equality verdicts only as publishable
evidence, the audio deleted before the actual-result review and at the latest
24 hours after the run. On the two questions: the Owner's recorded authority
covers this use, so no Owner step is a precondition; a provider-revision
recheck is not a precondition either (an optional readback may be added to
the actual-result review). The one finding, P2-1: `--admission-sha` was
declared and never read (fixed below). Controller check: the verdict file's
sha256 `c7f726f4…` equals the reviewer's stated value, both postings are
byte-equal to it after the three-line prefix, the review worktree is clean
at the review head, the host snapshots before and after the review differ in
their timestamp line only, and P2-1 was re-verified in the code.

**Why nothing of that admitted sequence was started.** Two findings made
after #226 was filed make the admitted head unusable for it, and both are
fixed in this branch:

1. The readback of a measured admitted arm cannot run on that head (section
   above): condition 7 could not have been met with the admitted code.
2. The admitted long-duration run of #225 stopped in the first arm on a
   defect of the GPU phases' input checks (recorded on the R25 branch,
   commit `e9dade6`), and reading those checks showed that the admitted
   contents could not pass the Demucs phase either (next section).

So the sequence needs the head with the fixes, a seal at that head and a
re-admission on the new identities. No content was fetched and no audio was
read.

## `--admission-sha` is read (review #226, finding P2-1)

`admitted_receipt()` in `stage_major_run.py` now binds the receipt twice:
the operator's `--admission-sha` must match the receipt file, the plan's own
pin must equal the same hash, then identity and code/config binding as
before. `test_entry_binds_the_admission_by_both_pins` covers the positive
case and seven refusals.

## The GPU phases' input checks: four defects found by the first long-duration run (fixed here)

The admitted long-duration run of #225 (`long-e2e-r25-1`, 18:12:38Z) stopped
in the Demucs phase of its first arm with `ValueError: WAV file bound`,
before any model load. The prepare phase transcodes each source with FFmpeg,
whose WAV header is 78 bytes, not the bare 44: the 360 s `separation_input`
is 63,504,078 bytes, and the Demucs adapter bounded the file size as
`max(24 MiB, max_seconds × 44100 × 4 + 44)` — thirty-four bytes too few for
a track of exactly the profile's cap. Up to 120 s the 24 MiB floor hid it.
None of the four is reachable by a CPU-only validation, where the GPU phases
run with stand-ins; the #225 and #226 reviews both list these child paths as
never executed.

| Where | What it did | Now |
| --- | --- | --- |
| `demucs_resident.wav_info` | file size at most `max(24 MiB, max_seconds × 44100 × 4 + 44)` | the file is a regular, non-symlink file of at least a header; the cap is the frame count read from the header (at most `max_seconds × 44100`), which was always the real bound |
| `omni_resident.infer` | file size at most `max(4 MiB, max_seconds × 16000 × 2 + 44)` | the same; the decoded frame count (at most `max_seconds × 16000`) is the cap |
| `demucs_resident.validate_tracks` | only the stems `synthetic-a`, `synthetic-b` | those two, or `admitted-01` … `admitted-11` (an input's stem becomes its native output directory name) |
| the same | at most two tracks | at most eleven (`MAX_TRACKS`) |

No inference code, parameter or output path changed: the Demucs CLI
arguments and segment loop, the Omni chunk loop and the Whisper call are as
before.

Tests, run before the fix and after it with the same files (WSL Ubuntu):
`test_track_at_the_profile_cap_with_a_transcoder_header` builds a 360 s
stereo input with a longer header (63,504,086 bytes) — before: `WAV file
bound`; after: accepted at the cap, refused one frame over and one second
under. `test_admitted_track_names` and `test_native_batch_of_admitted_tracks`
— before: `bounded batch`; after: eleven admitted tracks pass, seven wrong
names are refused, a batch of three runs through the native call.
`test_input_at_the_profile_cap_with_a_transcoder_header` (Omni, 11,520,078
bytes) — before: `input pin`; after: accepted at the cap, refused one frame
over. The whole research suite afterwards: 173 tests OK, 6 skipped for
FFmpeg. Logs under `evidence/r27-gpu-input-fix/`.

## Seal at the fixed head (18:24–18:27Z, 2026-12-02)

Code head `3c0bae6510501ae4620eceed0d9d9c61b368fc99`, tree
`983e2d3fb2ebf60df89cf1d09d4eeea9f5d13a12`, delivered by bundle
`akg-r27-3.bundle` (SHA256 `c3656b9c…`, equal at both ends) into the same
clone under `operator/research-r27`. A first bundle based on the previous
review head was refused by git — the host clone had only the previous code
head, not the two document commits after it — and changed nothing. The
first seal, `contract-long` on `6026e64`, stays on the host untouched and
unrun; its two files are kept in the tree as
`evidence/r27-seal/config-long-at-6026e64.json` and
`plan-long-at-6026e64.json`.

| Step | Result |
| --- | --- |
| Research suite, qualified CPU interpreter | 177 tests OK (172 + 5 new) |
| Engine suite / Producer suite | 9 OK / 140 OK |
| Long fixtures (`fixtures-long-2`) | verified; manifest `060bd538…` equal to the repository copy |
| Config, long profile | `stage-major-config-long-r27.json` = `c5d8e9db82c43c0bb8a1003a23fbf1ad5d343fe56a1f5c15604b72bee631a9b3` (15 pinned scripts, the two fixed adapters among them) |
| Plan, synthetic long pair | `stage-major-plan-long-r27.json` = `cf2624f94dac8a3aeeefee26a1e40e2f5ebb9799e7bed7c3fd41794beebc138a` |
| CPU-side validation of the synthetic long pair under that contract | `CPU_ONLY_VALIDATION_COMPLETE`, no differences; report `3334be2e…`, guards `15e72b97…`, 21 guard records, GPU 0 MiB / 0 % throughout |

Both arms, CPU phases only, GPU outputs as stand-ins:

| Phase | stage-major | original-isolated |
| --- | --- | --- |
| cpu | 9.32 s, 958 MiB (anon 867, file 74) | 10.13 s, 803 MiB (anon 773, file 0) |
| prepare | 1.00 s, 135 MiB | 0.99 s, 135 MiB |
| stem_cpu | 6.34 s, 336 MiB | 6.38 s, 336 MiB |
| finalize | 1.76 s, 38 MiB | 1.76 s, 39 MiB |

Same magnitudes as the two earlier seals on the same fixtures. The clone is
clean at the code head. Sealing is not an admission, and this validation
still exercises the GPU phases with stand-ins only: the fixed input checks
are covered by their tests, not by a run. Evidence in `evidence/r27-seal-2/`.

## Review #228 (verdict 19:27Z, 2026-12-02): accepted with two P2; both sequences readmitted on the fixed head

The independent review of the delta after the first review head (#228:
`ACCEPT_SCOPED`, P0=0, P1=0, P2=2) reproduced each of the five fixes at its
base commit and watched its regression test fail before and pass after,
verified the dry run and the second seal against the host files byte for byte,
walked every GPU-phase child path at CODE_HEAD with a 360 s input and an
admitted track without finding anything else that refuses or truncates, and
issued two separate readmissions on CODE_HEAD `3c0bae6` with `contract-long-2`:
the receipt mechanism cannot bind to the synthetic long plan, so one admission
could not cover both sequences (answer C.1).

- `LONG_DURATION_READMISSION=ADMITTED`: one bounded GPU batch under nine
  conditions (#225's carried forward; one evidence amendment from answer C.3:
  for every WAV the prepare phase produces, its byte size and its
  header-declared frame count are recorded without decoding audio).
- `REAL_SONG_BATCH_READMISSION=ADMITTED`: one bounded sequence under thirteen
  conditions (#226's carried forward; `--admission-sha` is enforced; from
  answer C.4 the binding is probed both ways at the code that will run, right
  before the warm-up; and if the long batch failed, its cause is triaged
  against the paths both share before the real songs dispatch).

The two findings and what became of them:

- **P2-1, a record defect of the first seal.** The verdict reports
  `evidence/r27-seal/cpu-only-validation.log` as committed empty. Re-verified
  by the controller: at the review head that file is absent altogether — the
  first seal's record carried the validation's report and guards but never its
  log. The substance and the remedy are the same: the host's
  `cpu-only-validation-long-2.log` (72 bytes, sha256 `a6ffca5c…`, one
  `CPU_ONLY_VALIDATION_COMPLETE` line) is now in `evidence/r27-seal/`. The
  reviewed heads are untouched.
- **P2-2, a bound worth recording.** `stage_major_child.py:94` runs the
  original-isolated arm's per-track worker with `timeout=300`, where the
  producer's own `unified.worker` allows 900 s. Not changed for these
  sequences; measured below: the longest original-isolated worker wall on the
  360 s input was 122.9 s, 41 % of that bound.

The controller's checks of this review: the host after-snapshot of the R27
area equals the before-snapshot except its timestamp line; the review worktree
is clean at the review head; both postings are byte-equal to the verdict file
after the three-line prefix; the session ran 18:31–19:29Z without a provider
error. The P2-1 premise correction is on #228.

## The long-duration batch on the fixed head (19:33–19:44Z, 2026-12-02): complete, outputs equal, whole-arm ratio 1.040×

The readmitted batch (`long-e2e-r27-1`) ran on the V100 host under the nine
conditions of #228's section S1: rehearsal 19:32:32–19:32:57Z (exit 0),
dispatch 19:33:09Z, both arms done 19:43:42Z, operator readback 19:44Z. It is
the first execution of the GPU phases at 152 s and 360 s. Candidate artifacts;
`acceptedClaims=0`.

| Condition | As met, read back by the operator |
| --- | --- |
| 1 identity | The clone at CODE_HEAD `3c0bae6` (tree `983e2d3f…`, clean); `contract-long-2` config `c5d8e9db…` / plan `cf2624f9…`; fixture manifest `060bd538…`; both sealed WAVs re-hashed; fixture verify OK |
| 2 order and serialization | stage-major 19:33–19:38:31Z, then original-isolated to 19:43:42Z; between the arms no `akg-integrated-*` unit, GPU 0 MiB / 0 % / 0 compute apps, the four locks free, no MT unit, timer or process, RAM 59 GiB, disk 385 GiB |
| 3 warm-up and cache | The warm-up is `cpu-only-validation-long-3` (report `3334be2e…`, guards `15e72b97…`); the numba cache held 76 files / 3,658,247 bytes, content digest `8d3a2710…`, at all six points — pre-check, initial, before and after each arm — so the pairing is symmetric; no fresh pass was needed; no `--warmup` |
| 4 limits | The sealed long-360 limits; every child's effective limits equaled its request while it was alive; swap 0 on every child; peaks below |
| 5 guards | 19 guard records per arm, none with a conflict, every record carrying its GPU readings; the entry held the four public locks for each arm |
| 6 evidence | Both arms' reports and guards, the fourteen phase directories' supervision and sample files, the compare record, and the amendment's WAV header record: 28 WAV files; every prepare output has a 78-byte header (`fmt`, `LIST`, `data`) and declares 6,703,200 frames (152.0 s, 26,812,878 bytes) and 15,876,000 frames (360.0 s, 63,504,078 bytes) — the frame cap exactly — with a complete data chunk and no trailing bytes, in both arms |
| 7 readback | `READBACK_CONSISTENT`: 14 invocations, distinct and nonzero; each supervision binds its request and result hashes; all 15 artifact roles and all 10 observation roles equal across the arms; end state idle, the four locks free |
| 8 failures | none |
| 9 scope | two synthetic tracks of 152 s and 360 s; only the statements below |

Measured. Unit wall is systemd start to exit of the supervised unit; the
candidate's `load`/`apply`/`infer` are the resident process's own timing; the
baseline's worker wall is one original worker process per track and includes
its own model load.

| Phase | stage-major | original-isolated | Sealed limit (time / memory) |
| --- | --- | --- | --- |
| cpu | 9.35 s, 953 MiB | 10.07 s, 811 MiB | 1800 s / 6 GiB |
| prepare | 0.99 s, 135 MiB | 0.99 s, 135 MiB | 180 s / 1 GiB |
| demucs | 32.12 s, 2,604 MiB; load 0.37 s; apply 6.47 s / 11.88 s | 32.13 s, 2,050 MiB; workers 11.59 s / 19.26 s | 600 s / 12 GiB |
| stem_cpu | 6.35 s, 334 MiB | 6.41 s, 364 MiB | 900 s / 6 GiB |
| omni | 22.00 s, 7,908 MiB; load 11.34 s; infer 1.27 s / 2.36 s | 21.28 s, 4,858 MiB; workers 10.19 s / 10.78 s | 600 s / 12 GiB |
| whisper | 177.36 s, 6,551 MiB; load 13.17 s; infer 50.30 s / 108.74 s | 188.51 s, 6,849 MiB; workers 65.31 s / 122.88 s | 1800 s / 12 GiB |
| finalize | 1.66 s, 34 MiB | 1.68 s, 34 MiB | 300 s / 4 GiB |

Whole arm (the parent-side foreground batch): stage-major 269.12 s,
original-isolated 279.95 s — ratio **1.040×** (3.9 % less wall). Driver walls,
which also contain lock acquisition, idle checks and report writing: 296.55 s
and 307.39 s. Compare status `PAIRED_EXACT_CANDIDATE_ONLY`.

What the numbers say, and do not say:

- **Outputs are equal.** Every artifact role and every observation role of
  both tracks is byte-identical across the arms at 152 s and 360 s: the
  candidate processes whole long inputs without chunking or truncation and
  produces exactly what the original path produces. On synthetic content,
  that is the support result of the brief's third batch.
- **The speedup at these durations is small: 1.040× whole-arm.** What GPU
  residency saves is the model load it does not repeat per track. With two
  long tracks the baseline also loads each model only twice, and inference
  dominates: the Whisper phase alone is 177 s of the candidate's 269 s (66 %)
  and 189 s of the baseline's 280 s (67 %). Per model phase: the Demucs units
  tie (32.1 s each) although the candidate's load-and-apply is 18.7 s against
  30.9 s of baseline worker walls — the rest of the candidate child's wall is
  its own start-up and output work, which this record does not split further;
  the Omni units tie (22.0 s against 21.3 s: one 11.3 s load against two loads
  inside the workers); Whisper gains 11.2 s, one load, at the same inference
  speed (the candidate infers for 159.0 s; the baseline's worker walls sum to
  188.2 s including two loads). The component ratios measured at ≤120 s
  (Demucs ~2.04×, Omni ~1.80×, Whisper ~2.00×, #218–#220) describe short
  tracks, where the per-track load dominates; they are neither added nor
  multiplied, and they do not transfer to 152–360 s. Likewise the CPU-side
  arm-level gain measured earlier (~2.20×): the four CPU-side phases sum to
  18.4 s of a GPU-dominated arm.
- **Peaks and limits.** The highest candidate memory peak is Omni:
  8,292,663,296 B, 64 % of the 12 GiB cap (anon 4,418,375,680, file
  4,140,916,736 — the resident process keeps the 3.9 GB model file mapped as
  page cache, where the baseline's per-track processes release it; its peak is
  5,094,260,736 B). Whisper peaks at 6,870,159,360 B, 53 % of 12 GiB; the
  tightest margin is whole-device GPU memory during Whisper: 10,159 MiB of
  16,384 MiB. Torch allocator peaks are process-local (Whisper allocated
  9,407,024,640 B inside its process) and are not device figures. Temp disk:
  the artifact root peaked at 559,483,272 B (533.6 MiB) per arm and held
  559,342,939 B at completion. The time limits were not approached (longest
  unit 188.5 s of 1800 s).
- **P2-2 measured.** The original-isolated arm's per-track worker walls were
  at most 122.9 s (Whisper, 360 s track), 19.3 s (Demucs) and 10.8 s (Omni):
  the 300 s child bound was not in play.
- **One benign stderr.** The candidate's Demucs child wrote a 27 KB progress
  bar to stderr; exit 0.

Not claimed: no accuracy, quality or real-song statement; nothing about
durations above 360 s; the ratio is one paired synthetic batch under the
measurement-scope caveats recorded in the compare output. The outcome needs
its own limited actual-result review before anything downstream. The #225
admission closes with this record: its batch stopped on a real defect with
the GPU unused, no GPU-phase measurement at 152 s or 360 s existed before
this run, and that admission never transferred to a retry — this batch ran
under #228's new identities.

Evidence: `evidence/r27-long-e2e-1/` — the driver and its logs, the host
logs, both arms' reports and guards, the fourteen phase directories'
supervision and sample files, the compare record, the readback with its
stdout (and the log of its first invocation, which the operator started with
one argument missing), the WAV header record, and the tools. Hashes:
stage-major report `d34cf95a…`, original-isolated report `cdee2638…`,
compare `0d86e7f1…`, readback `f26b317e…`, WAV header record `39b4c1a7…`.

## The first real-song sequence stopped at its warm-up (19:46–19:48Z, 2026-12-02): fixed, dry run repeated, sealed again

Under the same verdict (section S2), dispatched at 19:46:29Z after a preflight
of its first two read-only steps in a scratch directory:

| Step | Outcome |
| --- | --- |
| Identity | clone at CODE_HEAD `3c0bae6`, clean; `contract-long-2` config `c5d8e9db…` |
| Receipt and selection | the three contents of #202 (24,029,042 bytes), bound to issue #228, the verdict's comment and its sha256, the head, the tree and the config; `max_tracks` 3 |
| Fetch tool, verify mode | `OFFLINE_SCOPE_VERIFIED`, 3 tracks |
| Fetch tool, fetch mode | three objects copied and each verified against its admitted hash; `ADMITTED_SOURCES_FETCHED`; the source root holds three opaque audio files and its manifest (19:47:45Z) |
| Admitted plan and binding probe | the plan was built from the right receipt; a wrong-head copy of the same receipt was refused with `admission is not for this code and config` and wrote no plan |
| Warm-up (the entry's `cpu-validate` on the admitted sources) | **stopped at once**: `NameError: name 'stage_major_admitted' is not defined`, in `sealed()` |
| After the stop | evidence kept, no retry, no parameter change (S2 condition 8); the GPU was never used and no unit of ours existed; the three acquired audio files were deleted at 19:50:00Z (3 files, 24,029,042 bytes; the manifest kept) |

**Cause.** Commit `9653dfa` (the `--admission-sha` fix) moved the import of
`stage_major_admitted` into the new `admitted_receipt()`; `sealed()` kept
using the name directly and no import bound it there. Nothing else reached
that line: the synthetic plans of the seal's validation and of the long
batch take the other branch, every test stopped short of `sealed()` with an
admitted plan, and the first dry run had exercised the entry with an admitted
plan only at `955d480`, before that commit. The binding probe that #228's
answer C.4 asked for right before the warm-up was implemented as plan
construction; it passed while the entry itself was broken, so the warm-up was
the first call of the real entry on an admitted plan. The review of #228
reproduced the tests, as the builder had run them, and could not see it.

**Fix** (`2a1c8f3`, the new CODE_HEAD; tree `5117b4d5…`): the import is made
where the name is used. Two tests now call `sealed()` with an admitted plan —
one with stand-in Producer modules, which runs wherever file modes are POSIX
and fails with the same `NameError` on the unfixed entry, and one with the
real Producer, which runs on the qualified host. pyflakes over the research
scripts and the engine package reports no undefined name at the fix; the
unfixed entry had exactly this one. Offline evidence in
`evidence/r27-fix2/` (stage A unfixed, stage B fixed, pyflakes, the local
research and engine suites). The stop's own record, without any content
hash, is in `evidence/r27-real-1-stop/`.

**The dry run was repeated at the fix head, through the real entry**
(`research-r27-dryrun-2`, 19:59:50–20:01:32Z; `evidence/r27-dryrun-2/`):
same steps as the first dry run — synthetic MP3 sources, a fixture receipt,
a wrong-head receipt refused before any plan, an admitted plan — plus the
entry called with an operator pin that is not the receipt's hash: refused
with `file pin`, no output directory. Then the entry's `cpu-validate` on the
admitted plan: `CPU_ONLY_VALIDATION_COMPLETE` (report `4f573298…`, guards
`30f3316f…`). That is the step the real sequence stopped on.

**Sealed again at the fix head** (20:01:43–20:04:34Z; `evidence/r27-seal-3/`):
under the qualified interpreter the research suite runs 179 tests OK (177
and the two new ones), the engine suite 9 OK, the Producer suite 140 OK;
`contract-long-3` config `f49c1091…` / plan `2ebaeb0e…`; the CPU-side
validation of the synthetic long pair under that contract is complete
(report `ba8b445d…`, guards `2a4409ea…`). The repository copies of the sealed
config and plan now hold this seal; the previous ones are kept in
`evidence/r27-seal-2/` as `config-long-at-3c0bae6.json` and
`plan-long-at-3c0bae6.json`.

What this changes: the real-song sequence needs its own readmission on
CODE_HEAD `2a1c8f3` with `contract-long-3`. The long-duration batch above is
untouched by this defect — it ran the synthetic plan at `3c0bae6` under
`contract-long-2`.

Lesson kept: a dry run has to be repeated at the exact head that will run
whenever the admitted path's code changes, and a plan-construction probe is
not an entry probe.

**Review #230 (verdict 21:46Z, 2026-12-02, comment 7359756624).**
`RESULT_A_DELTA=ACCEPT` (P0=0, P1=0, P2=0): the defect reproduced by the
reviewer from the unfixed blob, the fix read and traced name by name, the two
tests judged, the stop record verified to carry no content hash.
`LONG_DURATION_ACTUAL_RESULT=ACCEPT_SCOPED` (0/0/0): the nine S1 conditions
each met from the evidence; the four statements supported, no number found
wrong. `REAL_SONG_BATCH_READMISSION=ADMITTED`: #228's thirteen S2 conditions
carried forward with the identities amended, plus three amendments — nothing
of the stopped sequence reused; the receipt pinned to the issue, the comment
id and the comment body's sha256; a dispatch precheck — and one more: any
further change to the admitted path's code needs the entry-level dry run
repeated first.

## The second real-song sequence `real-r27-2` (21:50–22:08Z): complete, outputs equal, whole-arm ratio 1.121×, consistent with the historical ledger

Dispatched 21:50:09Z under that readmission, from its receipt step, on
CODE_HEAD `2a1c8f3` with `contract-long-3`. Three admitted contents of the
#202 intake, whole songs; decoded lengths 241.7 s, 243.8 s and 249.6 s
(735.1 s in all), inside the 360 s profile. Candidate artifacts;
`acceptedClaims=0`; nothing per song is published.

| Step | As run |
| --- | --- |
| Dispatch precheck (amendment iii) | clone at CODE_HEAD, clean; `contract-long-3` config `f49c1091…`, plan `2ebaeb0e…`; four locks free; GPU idle; no unit; no MT unit, timer or process |
| Receipt and selection | a fresh private receipt for issue 230, the verdict's comment id and its body's sha256 (recomputed by the controller from the comment); three contents, 24,029,042 bytes |
| Acquisition | the fetch tool in verify mode, then fetch mode: three sources verified against their admitted hashes (21:52:11Z); temporary downloads removed |
| Plan and binding probe | the admitted plan built for this config; the wrong-head copy of the receipt refused with the required reason and no plan written |
| Warm-up | the entry's `cpu-validate` on the admitted sources — the step at which the first sequence stopped — complete 21:53:33Z |
| Cache | 76 files, 3,658,247 bytes, one digest at five points: initial, before and after each arm |
| Arms | stage-major 21:53:33–21:58:07Z, original-isolated to 22:03:12Z; both exit 0; between them GPU 0 MiB / 0 % / no compute app, the four locks free, no unit, no MT work |
| Guards | 19 per arm, none with a conflict; every child's effective limits equal to its request while alive; swap 0 |
| Compare | `PAIRING_CACHE=symmetric`; `COMPARE_EXIT=0`; `PAIRED_EXACT_CANDIDATE_ONLY` |
| WAV header record | 36 WAVs: the three prepare outputs in both arms — 10,660,608 / 10,750,511 / 11,008,419 frames, 42.6 / 43.0 / 44.0 MB, equal in both arms — the twelve stems of each arm and the three `vocal16` of each; every data chunk complete, no trailing bytes |
| Operator readback | first form stopped in its historical comparison (below); second form `READBACK_CONSISTENT`, 14 invocations distinct |
| Audio deleted | 22:08:37Z: 87 files, 2,807,817,318 bytes before, none after; 445 non-audio files remain |

Measured (unit wall is systemd start to exit of the supervised unit; memory
is the unit's cgroup memory peak in MiB as the operator's post script prints
it, truncated; the candidate's `load` and `apply`/`infer` are the resident
process's own timing; the baseline's worker wall is one original worker
process per track, including its own model load):

| Phase | stage-major | original-isolated | Sealed limit (time / memory) |
| --- | --- | --- | --- |
| cpu | 12.83 s, 727 MiB | 15.31 s, 641 MiB | 1800 s / 6 GiB |
| prepare | 1.50 s, 173 MiB | 1.49 s, 173 MiB | 180 s / 1 GiB |
| demucs | 41.59 s, 1,922 MiB; load 1 (0.37 s); apply 9.2 / 8.3 / 8.2 s | 46.97 s, 1,911 MiB; workers 15.0 / 15.1 / 15.0 s | 600 s / 12 GiB |
| stem_cpu | 8.67 s, 294 MiB | 8.53 s, 291 MiB | 900 s / 6 GiB |
| omni | 21.43 s, 5,019 MiB; load 1 (10.3 s); infer 1.8 / 1.3 / 1.6 s | 30.93 s, 4,605 MiB; workers 10.6 / 9.8 / 10.1 s | 600 s / 12 GiB |
| whisper | 154.61 s, 6,353 MiB; load 1 (13.0 s); infer 39.9 / 60.1 / 36.2 s | 170.54 s, 6,795 MiB; workers 53.8 / 68.5 / 47.9 s | 1800 s / 12 GiB |
| finalize | 2.37 s, 49 MiB | 2.19 s, 48 MiB | 300 s / 4 GiB |

Whole arm: stage-major 266.33 s, original-isolated 298.63 s — ratio
**1.121×** (10.8 % less wall). Driver walls 269.67 s and 301.99 s.

What the numbers say, and do not say:

- **Outputs are equal.** Every artifact role and every observation role of
  each of the three tracks is byte-identical across the arms: the operator
  readback recomputed all fifteen artifact roles and all ten observation
  roles from the ledgers and the artifact bytes.
- **Consistent with the historical original path.** For each of the three
  contents and each of the ten observation names, both arms' payloads equal
  the stage payloads that the original pipeline stored for the same contents
  in #202's ledger: 30 of 30 per arm, equal as JSON and by the historical
  payload hash. `knowledge_context`, the eleventh historical stage, has no
  counterpart in the research arms. A consistency observation between two
  runs of the same models on the same bytes — not accuracy, not a quality
  claim.
- **The speedup is 1.121× on three songs of about four minutes.** What
  residency saves is the model load it does not repeat per track: three
  loads instead of nine. Demucs 41.6 s against 47.0 s, Omni 21.4 s against
  30.9 s, Whisper 154.6 s against 170.5 s (the candidate infers for 136.2 s
  in all; the baseline's worker walls sum to 170.2 s including three loads).
  The four CPU-side phases differ by 2.15 s in the candidate's favour, the
  three model phases by 30.81 s. Whisper
  alone is 58 % of the candidate's arm. The component ratios measured at
  <=120 s (#218–#220) are neither added nor multiplied, and the ~2.20× of the
  CPU-only arm describes a CPU-dominated arm.
- **Peaks and limits.** The highest unit memory peak is the baseline's
  Whisper, 6,795 MiB, 55 % of the 12 GiB cap; the candidate's Whisper peaks at
  6,353 MiB and its Omni at 5,019 MiB (4.1 GiB anonymous, 0.9 GiB file). The
  tightest margin is whole-device GPU memory during Whisper: 10,159 MiB of
  16,384 MiB (Omni 3,097; Demucs 1,157). Temp disk: the artifact tree peaked
  at 666 MiB; the arm roots hold 698,496,234 and 698,322,580 bytes at
  completion. The time
  limits were not approached (longest unit 170.5 s of 1800 s); the longest
  baseline worker wall is 68.5 s, below the 300 s child bound (#228 P2-2, now
  measured on real songs as well).
- One benign stderr: the candidate's Demucs child wrote a 39 KB progress
  bar; exit 0.

Not claimed: no accuracy, quality, lyric or per-song statement; nothing about
durations above 360 s; the ratio is one paired batch under the compare
record's measurement-scope caveats, not a speedup claim; the research
orchestration ledger is not knowledge (`acceptedClaims=0`). The outcome needs
its own limited actual-result review.

**The operator readback's second form.** The first form of the readback
(`akg-real-readback.py`) passed every per-arm check and the cross-arm
equality, then stopped: `sqlite3.OperationalError: no such table: stage`. It
had read Producer stage rows out of the arms' orchestration ledgers, which
hold phase receipts and completions, not stage rows; the historical comparison
had never been executed, because the first sequence stopped before it. The
second form (`akg-real-readback2.py`, `bd056c84…`; derived by a recorded
patch, the first form and its failed log kept) compares what the two kinds of
ledger have in common — the ten observation payloads of each track in the
finalize output with the historical stage payloads of the same contents — and
records, for an unequal payload, only the top-level keys affected and the
largest absolute difference of numeric leaves. Lesson kept: a readback tool
that has never run is an unverified claim; run a new readback against a
finished batch before an admission depends on it.

Evidence: `evidence/r27-real-2/` — the batch's evidence files, the thirteen
supervision files of every phase of both arms, the warm-up's report and
guards, the driver's log, the operator's post outputs and the tools. The
committed copies were masked on the host before transfer (every 64-digit
hexadecimal value replaced); the admission, selection and plan files, the
source root, the per-track artifact directories, the ledger databases and all
audio were never read, and `NOT-COPIED.txt` lists what exists on the host and
was not transferred. The host originals: stage-major report `4b147cac…`,
original-isolated report `6171a5af…`, compare `2fa3f8fe…`, readback record
`ab20f5bc…`, WAV header record `a8a32378…`.

## Not done, in order

1. The limited actual-result review of `real-r27-2`: the conditions S2′ as
   met, the outputs' equality across the arms and with the historical ledger,
   the readback's second form; the exact statement the final report may make.
2. The integration candidate R28 (the R25 and R27 lines merged): its delta
   review and the admission of the paired <=120 s run are asked in #232.
3. The engine's GPU-mode differential harness: #231 accepted the first run's
   result and the binding and admitted the second; `harness-2` ended
   identical on the two sealed <=120 s tracks (R25 branch). Not admitted on
   the long tracks or on real songs.
4. Expanding the real-song batch: needs the performance and the result
   quality of this small batch to be read first, and result quality needs
   references (#229).

Done: the limited actual-result review of the long-duration batch and the
review of the fix with the readmission — both in #230.

## Draft of the experiment to be admitted (for the reviewer to amend)

- Contents: a small batch first — the three contents of #202, whose provider
  evidence is the most complete — then, only by a further admission, the six.
- Code: this branch at its reviewed head, with a config sealed on the V100 host
  under the long profile.
- Acquisition: by `stage_major_admitted_fetch.py` under the four-lock set, with
  the provider object stat'ed against the frozen private evidence before and
  after, the retrieved SHA256 equal to the admitted content hash, the MD5 equal
  to the provider's, the temporary download removed.
- Run: `stage_major_run.py run` for each arm, the entry holding the four public
  locks, three idle readings before each model phase, the sealed per-phase
  limits, the whole songs, nothing chunked or truncated.
- Evidence on the authorized host only; published: counts, total seconds,
  per-phase walls, anon and file peaks, temp disk, and equality verdicts.
- Whether an external provider-revision recheck is required for re-acquiring
  already admitted contents is the reviewer's decision. If it is, it is an
  Owner assistance task, because no tool here can perform it.
