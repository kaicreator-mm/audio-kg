# R25 — opt-in stage-major engine, whole-song duration profiles, browser P2 evidence

Base: R23 code e6de650fc5fa54ec5dddce68896d243c965b6bc7 (branch
research/v0.2.0-a2-r23-e2e-execution-candidate). The R23 seal, its actual
CPU-side validation and the G1 review continue on that branch and on that
exact commit; this successor adds the two pieces of work that do not depend on
it, plus the inherited browser item. Nothing in this step ran on V100, loaded a
model or used the GPU: V100 was left to MT-Pruning per Owner instruction. All
of it is implemented and offline-tested only.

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
stack and has not run yet; it runs on V100 first.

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

Not done: the probe itself, the <=120 s re-equality under the new candidate
code, and the sealed long-duration pipeline run (GPU) are all V100 work.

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

## Tests

Local WSL Ubuntu (Python 3.14.4, systemd 259, cgroup v2): 55 stage_major tests
OK, 3 skipped for FFmpeg; 8 engine tests OK, 2 skipped for FFprobe/FFmpeg (the
differential and fail-closed track tests). New coverage: duration profile
refusals and plan binding, long layout plans, identical-artifact lookup,
served payloads are private copies, seam restoration on error, model identity
binding, run readback against real bytes. All modules parse as Python 3.10.

## Not yet done (order)

1. V100 after MT-Pruning releases the host: R23 actual CPU-side validation and
   seal on the R23 branch (see r23-e2e-execution-candidate.md), then here the
   engine differential test and the long-duration probe under the qualified
   runtime, including <=120 s re-equality under the new candidate code.
2. G1 review of R20–R23 with the end-to-end experiment admission.
3. Paired <=120 s run, then a sealed long-duration run, then G2.
4. Real songs: only the 11 admitted ones, under a scoped admission.
