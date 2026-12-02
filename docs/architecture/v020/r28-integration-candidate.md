# R28 — the integration candidate: the R25 and R27 lines merged, sealed, not run on the GPU

Parent #203. Candidate only: `acceptedClaims=0`, nothing admitted, the
default production pipeline unchanged. This record is the builder's; its
independent review is asked separately.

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

## What this does not show

- **No GPU run exists at this head.** The long-duration batch and the first
  real-song sequence ran at the R27 head, whose executed bytes are identical
  to this head's; the harness's second run is asked for the R25 harness,
  whose Producer bytes are identical. Whether those results transfer to this
  head by byte identity is for the review to decide, not for this record.
- **The paired ≤120 s GPU run was made on other code.** `e2e-r23-3` ran at
  the R23 head `3747a449`. Between that head and this one twenty-one files
  differ under the fifteen pinned scripts and the Producer directory: every
  one of the fifteen scripts (two of them added since: the admitted path),
  four modules of the Producer's `shared_pipeline` (`bounded_input`,
  `candidate`, `context`, `contracts`), and the engine module with its test.
  The current bytes have shown whole-input equality across arms on the GPU
  only at 152 s and 360 s (the long batch), and on the CPU at 4 s and 96 s
  (the validation above, GPU phases as stand-ins). A paired ≤120 s run with
  the GPU phases at this head has not been made; it needs its own admission.
- **Row identity of the two engines was not shown when this candidate was
  built** (#231); its second run has since ended
  `ENGINE_GPU_DIFFERENTIAL_IDENTICAL` on the two sealed <=120 s tracks, and
  is recorded on the R25 branch (commit `fec94a1`, documents and evidence
  only, after this candidate's R25 parent). No real-song result existed when
  this candidate was built (#230); the second real-song sequence is running
  under #230's readmission while this is written, on the R27 head, and its
  outcome is not part of this record.
- **Both lines were reviewed after this candidate was built**, with no
  change to either line's code: #230 (comment 7359756624) accepted the fix
  and the long-duration batch's result; #231 (comment 7359691850) accepted
  the first harness run's result and the binding (three P2, documentation
  and evidence level, closed on the R25 branch in `fec94a1`) and admitted
  the second run. What each verdict carried to the heads it reviewed, this
  candidate has only through the byte identities above.
- Sealing is not an admission, and this candidate is not reviewed.

## The paired ≤120 s run, prepared and rehearsed (21:01Z, 2026-12-02); not admitted, not run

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

## Order from here

1. The verdicts of #230 and #231 — given on 2026-12-02 (21:46Z and 21:43Z),
   neither requiring a change to either line's code; the runs they admit:
   `harness-2` done (identical), `real-r27-2` dispatched at 21:50Z; each
   with its own actual-result review.
2. A delta review of this candidate: the merge, the byte identities above,
   the seal; with the admission of one paired ≤120 s GPU run at this head
   under `contract-120`.
3. Then the final report, with the limits stated as they are.
