# R28 — the integration candidate: the R25 and R27 lines merged, sealed, reviewed, run on the GPU at <=120 s

Parent #203. Candidate only: `acceptedClaims=0`, the default production
pipeline unchanged. This record is the builder's. The candidate's delta
review is audio-kg #232 (`INTEGRATION_DELTA=ACCEPT`, P0=0, P1=0, P2=0), which
also admitted one paired <=120 s GPU run at this head; that run and the
readback are recorded in the last section, and its own actual-result review
is still due.

## What the candidate is

Two successor lines of `7bb94e6` grew in parallel and were each reviewed on
its own head:

- the R25 line (`research/v0.2.0-a2-r25-production-optin`): the opt-in
  stage-major engine with duration profiles, the engine GPU-mode
  differential harness that runs, its record of the harness's first run, and
  the harness's thread binding to the run's children (#227, #231);
- the R27 line (`research/v0.2.0-a2-r27-admitted-content`): admitted real
  contents as stage-major sources, the GPU phases' input checks for long and
  admitted tracks, the entry's admitted path and its fix, the long-duration
  batch (#226, #228, #230).

The candidate merges the R27 head `4c8ea21` into the R25 head `08eb814`
(merge commit `e486c97`). One file conflicted, the harness:
`tools/music-analysis/research/engine_gpu_differential.py`. R27 had changed
its loop to take each source by its manifest name, so that an admitted
original keeps its container suffix — on the unfixed loop, which could not
run (`run.report`; no per-track work root), a path that branch never
exercised. R25 had replaced that loop and bound the numeric environment. The
merged harness keeps R25's `main()` — `run.tracks` in track-id order, the
per-track work root, the thread binding, `--check-only` — and takes R27's
manifest lookup, source message and scope line.

**The executed bytes did not change with the merge.** At the candidate's
CODE_HEAD `914110e` (tree `3f8fc78f…`):

- the fifteen scripts the config pins and the whole Producer directory are
  byte-identical to the R27 head `2a1c8f3`, where the long-duration batch
  ran (`git diff 2a1c8f3 914110e -- <the fifteen> pipelines/music-analysis`
  is empty);
- the Producer directory is byte-identical to the R25 head `502697c`, whose
  harness's second run is asked in #231.

The only executable difference from either parent is the merged harness
itself (sha256 of the CODE_HEAD blob `f648a762…`).

Offline on the merged tree (WSL, Python 3.14.4): harness tests 17 ran, 17
OK; the research suite by module list 187 ran, 180 OK, 7 skipped for FFmpeg;
the engine suite 9 ran, 6 OK, 3 skipped; pyflakes clean; both harness modules
parse as Python 3.10. (Counts as the logs state them; this paragraph first
said "177 OK" for the research suite.) The
harness's `Main` fixture now writes a manifest, as `main()` requires
since R27, and a new test covers an admitted-shaped source name, bytes that
differ from the run under a manifest name, and a run track the manifest does
not name. Logs: `evidence/r28-integration-candidate/offline/`.

## Seal on V100 (20:52:54–20:56:46Z, 2026-12-02)

CPU only; no GPU (hidden); no model loaded; no real song. A fresh clone from
a bundle in `operator/research-r28/`, no remote, clean at CODE_HEAD. The four
public locks held read-only around the tests and the config builds only; the
CPU-side validations ran afterwards without outer locks, because the entry
takes the same locks.

**Tests under the qualified CPU interpreter** (Python 3.13.18), nothing
skipped: research directory 191 OK; engine 9 OK; Producer 140 OK.

**Fixtures.** The ≤120 s pair regenerated with this head's generator into
`fixtures-120`: the same WAV bytes as the R23 fixtures
(`7d714105…`, `dc1ed2c3…`) and a new manifest (`d51fc546…`), because the
manifest carries the generator's own hash and the generator changed since
R23. The long fixtures of `research-r25/fixtures-long-2` verified again with
this head's generator; manifest `060bd538…`, equal to the copy in the
repository.

**Two contracts, sealed from real bytes at CODE_HEAD** (repository copies
under `tools/music-analysis/research/`):

| contract | profile | config sha256 | plan sha256 |
| --- | --- | --- | --- |
| `contract-long` | `long-360` | `1d960b4fcee1a659caa1a0c2248a337a4447f1de3daf7ec587e3e2ec6ff706d8` | `c78fe03b17b7caefd3b3375217cc38bbe5a6a2358a3f4ee9fbfecdff704e881e` |
| `contract-120` | `standard-120` | `a26cffe389691e26dd10329c0d5ecfef92bd7e869988a251ef5771ad0f09f10b` | `e72b718df11633122df7ac6334d8f7d6b8d0254514c541696859d21178343c13` |

The specs are R23's and R27's with only the candidate path changed
(`stage-major-spec-r28.json`, `stage-major-spec-long-r28.json`): the
standard profile keeps its accepted limits (cpu 4 GiB / 600 s), the long
profile its measured ones (cpu 6 GiB / 1800 s).

**CPU-side validation under each contract**, both arms, four CPU phases on
each track, GPU outputs as stand-ins, no completion row.

`long-360`, on the 152 s and 360 s track (driver 83.0 s):

| phase | unit wall c / b | CPU time c / b | unit peak c / b | anon / file peak while alive (c) | alive samples c / b | tree peak c / b |
|---|---:|---:|---:|---:|---:|---:|
| cpu | 9.37 s / 10.18 s | 9.39 s / 11.26 s | 960 / 802 MiB | 863 / 74 MiB | 47 / 51 | 147 / 86 MiB |
| prepare | 0.99 s / 0.99 s | 1.11 s / 1.12 s | 136 / 135 MiB | 42 / 86 MiB | 6 / 6 | 173 / 172 MiB |
| stem_cpu | 6.34 s / 6.34 s | 7.62 s / 7.59 s | 336 / 336 MiB | 316 / 16 MiB | 32 / 32 | 533 / 533 MiB |
| finalize | 1.76 s / 1.75 s | 1.75 s / 1.73 s | 39 / 39 MiB | 37 / 1 MiB | 10 / 10 | 534 / 534 MiB |

`standard-120`, on the 4 s and 96 s track (driver 32.1 s):

| phase | unit wall c / b | CPU time c / b | unit peak c / b | anon / file peak while alive (c) | alive samples c / b | tree peak c / b |
|---|---:|---:|---:|---:|---:|---:|
| cpu | 5.38 s / 4.77 s | 5.13 s / 4.98 s | 352 / 326 MiB | 235 / 16 MiB | 27 / 24 | 33 / 17 MiB |
| prepare | 0.52 s / 0.53 s | 0.54 s / 0.55 s | 65 / 65 MiB | 31 / 17 MiB | 4 / 4 | 34 / 34 MiB |
| stem_cpu | 3.07 s / 3.09 s | 3.32 s / 3.34 s | 201 / 201 MiB | 191 / 3 MiB | 16 / 16 | 104 / 104 MiB |
| finalize | 0.61 s / 0.61 s | 0.59 s / 0.60 s | 36 / 36 MiB | 33 / 0 MiB | 4 / 4 | 104 / 104 MiB |

c = the candidate (stage-major), b = the baseline (original-isolated). Under
each contract `CPU_ONLY_VALIDATION_COMPLETE`, no differences, all fifteen
roles of each track equal between the arms, 21 guard records and no
conflict, swap 0, effective limits equal to the spec's. Reports:
`7f7c6dea…` (long), `a2baceb2…` (120); guards `bf9711ed…`, `e16a9eb6…`.
These walls are one pass with stand-ins for the GPU phases: not a benchmark.
Clone clean afterwards, GPU 0 MiB / 0 %, no unit of ours.

Evidence: `evidence/r28-integration-candidate/seal-1/` (the host transcript,
the three test logs, the fixture records, both contracts with their build
records, both validations with their guards) and `tools/` (the clone and
the seal scripts).

## What this does not show (as it stood when the candidate was built; each
item says what has changed since)

- **No GPU run existed at this head when it was built.** The long-duration
  batch and the first real-song sequence ran at the R27 head, whose executed
  bytes are identical to this head's; the harness's second run was asked for
  the R25 harness, whose Producer bytes are identical. #232 decided the
  transfer for the executed bytes; since then one paired <=120 s GPU run has
  been made at this head (last section).
- **The paired ≤120 s GPU run had been made on other code.** `e2e-r23-3` ran
  at the R23 head `3747a449`. Between that head and this one twenty-one files
  differ under the fifteen pinned scripts and the Producer directory: every
  one of the fifteen scripts (two of them added since: the admitted path),
  four modules of the Producer's `shared_pipeline` (`bounded_input`,
  `candidate`, `context`, `contracts`), and the engine module with its test.
  Whole-input equality across arms on the GPU had been shown only at 152 s
  and 360 s (the long batch) and on the CPU at 4 s and 96 s (the validation
  above, GPU phases as stand-ins). The paired <=120 s run with the GPU phases
  at this head is `e2e-120-r28-1` (last section).
- **Row identity of the two engines was not shown when this candidate was
  built** (#231); the second run has since ended
  `ENGINE_GPU_DIFFERENTIAL_IDENTICAL` on the two sealed <=120 s tracks and is
  recorded on the R25 branch (commit `fec94a1`, documents and evidence only,
  after this candidate's R25 parent). **Real songs:** the second real-song
  sequence `real-r27-2` ended complete — outputs equal across the arms and
  consistent with the historical ledger, whole-arm ratio 1.121x on three songs
  of about four minutes — and is recorded on the R27 branch (commit
  `43689a9`, documents and evidence only, after this candidate's R27 parent).
- **Both lines were reviewed after this candidate was built**, with no
  change to either line's code: #230 (comment 7359756624) accepted the fix
  and the long-duration batch's result; #231 (comment 7359691850) accepted
  the first harness run's result and the binding (three P2, documentation
  and evidence level, closed on the R25 branch in `fec94a1`) and admitted
  the second run. The candidate itself was reviewed after that: #232
  (comment 7360446711).
- Sealing is not an admission. The admission #232 gave covers one paired
  <=120 s run at this head and nothing else: no duration above 120 s, no real
  song, no GPU run of the merged harness, no change to the default production
  pipeline.

## The paired ≤120 s run, prepared and rehearsed (21:01Z, 2026-12-02)

Its driver `akg-v100-r28-120-run.sh` (sha256 `e23d73c3…`) is the long
paired run's driver with the identities of this head: `contract-120`,
`fixtures-120`, `cpu-only-validation-120` as the warm-up, CODE_HEAD
`914110e`. Two rehearsals on the host (`PRECHECK_ONLY`; no arm, no GPU):

- `precheck-120-1` stopped at the WAV pin: the derivation had mistyped one
  hash of `synthetic-b.wav` (`…c376686f…` for `…c37f686f…`). The pin did its
  work; the hash is now taken from the fixture record, never typed.
- `precheck-120-2` passed: clone at CODE_HEAD, clean; config, plan, manifest,
  validation report and guards equal to their pins; both WAVs equal to the
  record; fixtures verified with this head's generator; the numba cache of
  the seal unchanged since the validation (76 files, 3,658,275 bytes,
  digest `63237d04…`, nothing newer than the validation's report); four locks
  free; the idle rule satisfied.

Evidence: `evidence/r28-integration-candidate/paired-120-prep/` (the driver
with its launch, fetch and post scripts, the derivation, both rehearsals).

## Review #232 and the paired ≤120 s run `e2e-120-r28-1` (22:18–22:23Z)

**Review #232 (verdict 22:15:37Z, 2026-12-02, comment 7360446711).**
`INTEGRATION_DELTA=ACCEPT` (P0=0, P1=0, P2=0), recomputed by the reviewer:
the merge resolution over the union of the 534 paths changed on either side
since the merge base — exactly two resolved files, the harness and its test
module, nothing of either parent lost; the byte identities against `2a1c8f3`,
`502697c` and `3747a449`; all 64 file pins of the config against CODE_HEAD
blobs; the seal's host files byte-equal to the committed copies; the offline
suites reproduced (harness 17 OK; research 187 ran, 180 OK, 7 skipped; engine
9 ran, 6 OK, 3 skipped). `PAIRED_120_RUN_ADMISSION=ADMITTED` under ten
conditions — #228's S1 carried forward with the identities amended, among
them that the run waits until the second real-song sequence had ended (the
host and the four locks are shared), and that the readback is made with
`akg-long-readback.py`, described as the byte-identical tool the long
batch's readback used. The controller's checks around the review: the host
area `research-r28` byte-identical before and after it (2,378 snapshot
records, no difference), the reviewer's worktree clean at the review head
`76c1a93`,
both posted copies of the verdict byte-equal to the receipt (sha256
`bfaf056a…`); the host idle at 22:16:59Z, the real-song sequence having ended
at 22:08Z.

**The run.** Dispatched 22:18:38Z (driver start 22:18:35Z), the verdict's
comment URL as the admission argument and its body's sha256 recomputed from
GitHub before dispatch, on CODE_HEAD `914110e` under `contract-120`: the two
sealed synthetic tracks, 4 s and 96 s. The driver is the rehearsed one
(`e23d73c3…`, a byte copy at the run position, hash verified by the launcher).

| Step | As run |
| --- | --- |
| Dispatch precheck | GPU 0 MiB / 0 %, no compute app, four locks free, no unit, no MT unit, timer or process; clone at CODE_HEAD, clean; config, plan, manifest, validation report and guards equal to their pins; both WAVs equal to the record; fixtures verified; identity ok 22:18:40Z |
| Cache | unchanged since `cpu-only-validation-120`, which is therefore the warm-up and no further pass ran: 76 files, 3,658,275 bytes, one digest at five points, nothing newer than the validation's report |
| Arms | stage-major first (arm ok 22:20:54Z), original-isolated second (arm ok 22:23:15Z); both exit 0; between them GPU 0 MiB / 0 % / no compute app, the four locks free, no unit, no MT work |
| Guards | 19 per arm, none with a conflict; effective limits equal to the request while alive; swap 0 |
| Compare | `PAIRING_CACHE=symmetric`; `COMPARE_EXIT=0`; `PAIRED_EXACT_CANDIDATE_ONLY`, 2 tracks |
| WAV header record | 28 WAVs: the two prepare outputs of each arm — 176,400 frames (4.0 s, 705,678 bytes) and 4,233,600 frames (96.0 s, 16,934,478 bytes), 78-byte headers, equal in both arms — the eight Demucs stems of each arm, the two `vocal16` of each (78-byte headers) and the two source copies of each (44-byte); every data chunk complete, no trailing bytes |
| Operator readback | the form the admission pinned refused the plan (below); the second form `READBACK_CONSISTENT`, 14 invocations distinct and nonzero |
| End state | `END_STATE idle`: no unit, GPU 0 MiB / 0 %, four locks free |

Measured (unit wall is systemd start to exit of the supervised unit; memory
is the unit's cgroup memory peak in MiB as the operator's post script prints
it, truncated; the candidate's `load` and `apply`/`infer` are the resident
process's own timing; the baseline's worker wall is one original worker
process per track, including its own model load):

| Phase | stage-major | original-isolated | Sealed limit (time / memory) |
| --- | --- | --- | --- |
| cpu | 5.46 s, 373 MiB | 4.84 s, 336 MiB | 600 s / 4 GiB |
| prepare | 0.53 s, 65 MiB | 0.52 s, 65 MiB | 180 s / 1 GiB |
| demucs | 14.51 s, 1,118 MiB; 1 load (0.37 s); apply 1.4 / 3.2 s | 15.42 s, 1,073 MiB; 2 workers 5.8 / 9.2 s | 600 s / 12 GiB |
| stem_cpu | 3.09 s, 192 MiB | 3.07 s, 193 MiB | 600 s / 4 GiB |
| omni | 17.80 s, 4,623 MiB; 1 load (10.7 s); infer 0.2 / 0.6 s | 18.52 s, 4,474 MiB; 2 workers 9.1 / 9.1 s | 600 s / 12 GiB |
| whisper | 73.07 s, 6,353 MiB; 1 load (13.6 s); infer 10.8 / 43.7 s | 79.69 s, 6,373 MiB; 2 workers 23.9 / 55.5 s | 600 s / 12 GiB |
| finalize | 0.60 s, 35 MiB | 0.65 s, 34 MiB | 300 s / 4 GiB |

Whole arm: stage-major 122.888 s, original-isolated 130.631 s — ratio
**1.063×** (5.9 % less wall). Driver walls 130.98 s and 138.75 s.

What the numbers say, and do not say:

- **Outputs are equal.** All fifteen artifact roles and all ten observation
  roles of both tracks are byte-identical across the arms (the operator
  readback, recomputed from the ledgers and the artifact bytes); whole inputs,
  nothing chunked or truncated.
- **The ratio is 1.063× on a 4 s and a 96 s track.** The three model phases
  gain 8.24 s (Demucs 0.9, Omni 0.7, Whisper 6.6); the four CPU-side phases
  lose 0.59 s — the cpu phase takes 5.46 s against 4.84 s, the per-track
  fixed cost the duration probe showed, here on short tracks where it is not
  amortised. The candidate's three model loads take 24.7 s, a fifth of its
  arm, against six loads inside the baseline's workers. Whisper is 59 % of
  the candidate's arm.
- **Against the earlier <=120 s run, no trend is claimed.** `e2e-r23-3` at the
  R23 head measured 119.13 s against 128.23 s (1.076×) on other code. Each is
  one paired measurement under the compare record's scope caveats.
- **Peaks and limits.** The highest unit memory peak is the baseline's
  Whisper, 6,373 MiB, 52 % of the 12 GiB cap; the candidate's Whisper peaks at
  6,353 MiB (52 %) and its Omni at 4,623 MiB (38 %). The tightest margin is
  whole-device GPU memory during Whisper: 10,159 MiB of 16,384 MiB (Omni
  3,097 candidate / 3,033 baseline; Demucs 1,157). Temp disk: the artifact
  tree peaked at 104 MiB; the arm roots hold 109,589,846 and 109,451,114
  bytes. The time limits were not approached (longest unit 79.7 s of 600 s).
- Two benign stderr: the candidate's Demucs child wrote a 6 KB progress bar,
  its Omni child one byte; exit 0.

Not shown (the admission's condition 10): only the two sealed synthetic
tracks; candidate artifacts with `acceptedClaims=0`; no accuracy, CER,
real-song or quality claim; no component ratio, and none added or
multiplied; one paired batch — no repeat, no variance; nothing about the
merged harness on the GPU, which this run does not execute; CPU-only
evidence is not pipeline acceptance; the outcome needs its own limited
actual-result review.

**Disclosed: the readback's second form.** The admission's condition 8 named
`akg-long-readback.py` (`e75fb507…`), the tool of the long-duration batch,
where it had run. Its first plan check demands the `long-360` profile and the
two long fixture hashes; run on this batch it stopped with `ValueError: long
plan` before reading any arm and wrote nothing (the same post script had made
the WAV header record first; the failed log is kept as `readback-stdout.log`).
The readback was then made with a second form, `akg-120-readback.py`
(`7a3d56b4…`), derived by a recorded patch from the pinned form's blob. It
differs only in the plan-specific constants — the profile, the two sealed
track hashes, the scope text, the docstring and one comment — and in a
`readback_tool` field that names the derivation; every check and every
recomputation is the pinned form's. Nothing of the run was repeated. A
substituted operator tool departs from the admission's letter; that is for
the actual-result review to judge — the alternative was a readback that could
not be made.

Lesson, twice in one evening: an operator tool that ran on another batch is
not thereby a tool that runs on this one. An hour earlier the real-song
readback's first form had stopped the same way, on preconditions that named
a ledger the arms do not have. From here on, before every dispatch, each
precondition of each operator tool that names a batch-specific constant is
walked against the sealed inputs of the batch about to run, and the record of
that walk goes to the reviewer with the dispatch.

Evidence: `evidence/r28-integration-candidate/paired-120-run-1/` (256 files:
the batch's evidence, the supervision files and the per-track JSON records of
every phase of both arms under `runs/` — no audio, no ledger database — the
driver with its log and pid, the operator's two post outputs, the second
readback form with its patch and its post script); every fetched file
byte-equal to its host original (258 of 258 by sha256). Host originals:
stage-major report `331ece0d…`, original-isolated report `5599669d…`,
compare `dbe3b88b…`, readback record `ac2064e9…`, WAV header record
`99b0ddfa…`.

## Order from here

1. One cumulative review (G2 and G3 together, by a fresh context): the
   actual results of `e2e-120-r28-1` (this head), `real-r27-2` (R27 branch
   `43689a9`) and `harness-2` (R25 branch `fec94a1`); the opt-in integration
   and the knowledge-consumption boundary; the final cumulative state of A2
   with every P0 and P1 closed and every P2 dispositioned.
2. The final report, with the limits stated as they are.
