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

## Not done, in order

1. Independent review of the delta after the first review head — the readback
   fix, `--admission-sha`, the four input-check defects, the dry run — and of
   the seal above.
2. Under a re-admission on that head and its new identities: the
   long-duration pair first (the #225 batch stopped as recorded), then the
   first real-song batch under the thirteen conditions of #226 — acquisition
   into a private source root, the CPU-side validation on the real contents
   (warm-up), one paired run (stage-major, then original-isolated), the
   operator readback with the comparison against the historical payloads,
   the audio deleted, then evidence and a limited actual-result review.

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
