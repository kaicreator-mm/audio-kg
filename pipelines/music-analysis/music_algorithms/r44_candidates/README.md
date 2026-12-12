# R4.4 candidate pool — offline prototypes

This additive research subtree preserves the delivered algorithm candidates, the original tests, experiment scripts, baseline outputs, receipts and experience. It is not the active ACU registry and does not activate R4.4. Existing L1 algorithms remain unchanged. Candidate source code is kept in the individual replay folders; the P01 byte-identical P02/P03 dependency copy is retained to preserve the original P01 test/experiment pins, not counted as a separate algorithm. Do not add a second production implementation of that dependency when adapting the ACU.

## Contents

- `p01/`: spectral pitch shift, narrowband Hilbert expression modulation, original reused dependency.
- `p02_p03/`: cepstral envelope warp, phase vocoder, original pre-optimization comparator.
- `p03_anchored_pv/`: explicit-anchor phase-vocoder composition, locked PCM cores and gap stretching.
- `p04_fir_eq/`: linear-phase parametric FIR EQ.
- `p04_peak_compressor/`: sliding-peak linked-channel compressor.
- `p04_spectral_dynamic_eq/`: centered spectral dynamics with band-RMS detection and bounded attenuation.
- `p04_multiband/`: complementary FIR three-band RMS compression, linked channels, selective FFT optimization.
- `CAPABILITIES.json`: machine-readable candidate IDs, units, exact source digests, input/parameter/geometry contracts, scope, limitations, evidence and historical receipts.
- `AGENT-USAGE.md`: route-selection, invocation and evidence guidance.
- `candidate_catalog.py`: read-only list/describe, verifies code digest; no processing or dispatch.
- `run_tests.py`: fixed local synthetic unit suites, isolated module namespaces, CPU thread caps and timeouts. Original tests and logs are preserved unchanged; `INTEGRATION-TESTS.txt` records this packaging replay. This runner is not a production resource/cancellation guard.

## Replay

Use an isolated environment with CPython 3.13.5 and the already available pinned numeric dependencies in `requirements-replay.txt`. No automatic installs or new download permission. From this directory:

```sh
python candidate_catalog.py list
python candidate_catalog.py describe p04.linear_phase_fir_eq
python run_tests.py
```

The historical experiment entry points are `experiment.py` in P01/P02/P03 and `benchmark.py` in the P04 folders; run from the relevant folder. Read the original experiment scripts and each `EXPERIENCE.md` before replay. Evidence JSON and logs describe original local measurements; timing and RSS are environment-dependent. Do not overwrite historical evidence in a new run.

All source-free candidates have `quality=NOT_ASSESSED`, no execution authority, and no actual DEV, professional, production, or R5 claim. Exact repository duplicate audit, project ACU adaptation and independent integration acceptance remain outstanding. Actual use requires the already-defined activation and admitted scope. No migration or denied operation is attempted by this subtree.

Batch 05 adds `p01/context_notes.py`: explicit-span Viterbi note assignment with the existing spectral pitch renderer, a nearest-note same-renderer control, and a retained passing-note failure. See `p01/CONTEXT-EXPERIENCE.md` and `p01/CONTEXT-EVIDENCE.json`. Ten isolated prototypes, not active ACUs.

Batch 06 adds `p02_reference_timbre/`: stationary reference-conditioned harmonic envelope correction with explicitly supplied source/reference F0, bounded gain and mixed-local-timbre negative witness. Eleven isolated prototypes; no active ACU qualification.

Batch 07 adds `p04_relative_deess/`: relative-energy split-band de-essing with absolute-only paired control and sustained high-tone false positive. Twelve isolated prototypes; not active ACUs.

Batch 08 adds `p04_local_deplosive/`: explicit-span low-frequency correction with sparse local convolution, same-law computational baseline and wrong-span bass attenuation negative. Thirteen isolated prototypes; no active ACU qualification.

Batch 09 adds `p04_breath_target/`: explicit-span RMS target with linked-channel gain, fixed cosine dB fades, attenuation cap and exact outside-support identity. Fourteen isolated candidates, not active ACUs.

Batch 10 adds `p04_block_truepeak/`: finite-grid oversampled detector and guard with base-rate block gain, bounded interpolation slices, six paired synthetic tone cases and negative neighbor-attenuation witness. Fifteen isolated prototypes; not active ACUs.

Batch 11 adds three isolated candidates: `p01/observed_notes.py` (YIN-style observation + key correction), `p02_lpc_transfer/` (reference all-pole envelope transfer), and `p03_anchored_wsola/` (explicit-anchor waveform overlap-add). 18 candidates, not active ACUs. See individual experience/evidence; batch regression log `BATCH11-TESTS.txt`.

Batch 12 adds five P05 diagnostic/repair primitives in `p05_repair/repair.py`, with independently callable functions, fixed synthetic benchmark and original full-buffer comparator. See `p05_repair/EXPERIENCE.md`, `evidence.json`, `TESTS.txt`. Cumulative 23 isolated candidates, not registered ACUs or C02 independent replay.

Batch 13: five additional P05 routes in `p05_alternatives/`: robust curvature evidence, noise-profile ratio gate, local quadratic declip, Hermite gap interpolation and two-sided complex AR spectral inpaint. 28 isolated candidate entries; no actual-use authority. See `p05_alternatives/EXPERIENCE.md`.

Batch 14 adds `p01_p04_diverse/` five callable alternatives: harmonic modulation, all-pole LPC warp, locked PV, minimum-phase FIR and causal dynamic EQ. 33 isolated candidates. See the local benchmark, evidence and experience; no P06 extension or formal admission.

Batch 15 adds five bounded source-free routes in `p01_p04_events/`: periodic granular pitch, spectral-noise de-essing, median-relative LF transient correction, broadband noise proxy control, and feedback RMS compression. See `EXPERIENCE.md`, `evidence.json`, `benchmark.py` and the pinned preopt comparator. 38 candidate IDs; no active registry or formal quality change.

Batch 16 adds five independent routes under `p01_p05_composition/`: explicit-F0 harmonic fit pitch, time-aligned local reference spectrum compensation, exact-silence redistribution, uniform finite-grid headroom, and decision-directed Wiener. 43 isolated prototypes; no ACU or execution authority. See evidence and experience for narrow synthetic scope and harms.

Batch 17: `p01_p05_alignment/` adds five callable candidates: explicit narrowband contour correction, reference spectral tilt, fractional delay, highpass sidechain compression, known-frequency harmonic hum projection. See `EXPERIENCE.md` in that folder for scope, measured limits and reproducibility. 48 isolated candidates; not active ACUs. Source-free composed hum suppression and fractional alignment regression is included. Do not infer permission to process real material.

Batch 18 adds five independent conditioning/observation candidates in `p01_p05_conditioning/`: harmonic hypothesis sieve, GCC-PHAT integer alignment, gated RMS level normalization, DC blocker, and zero-run evidence. Two diagnostic functions preserve audio and return observations, not renderers or task authority. Three processing functions retain length; alignment zero-fills lost edges. 53 isolated candidates, not active ACUs. See local benchmark, experience and tests.

## Batch 19: inherited association backfill

All 53 batch-18 candidates now have a verified per-route association record in `ASSOCIATIONS.json`. Use `python candidate_catalog.py related <id>` to retrieve exact signatures, source/test/experiment/evidence/experience links, bounds, alternatives and composition precautions. See `RELATED-CONTENT.md` for five actual cross-folder composition fixtures and replay instructions. The index is read-only and does not change historical quality or admission. For future additions extend `build_associations.py` and regenerate the manifest; test the linkage. Three bounded test groups are available through `run_tests.py --batch 1` (then 2 and 3).

Batch 20 adds five candidates in `p01_p05_utilities/`: NSDF pitch tracking, positive spectral flux, downward expansion, stereo mid-side width and explicit multisine gap reconstruction. Full association index now covers 58 routes; run `python run_tests.py --batch 1` through `--batch 4` and `python run_related_smoke.py --batch 1` through `--batch 4` for bounded replays. See `p01_p05_utilities/EXPERIENCE.md` and `RELATED-CONTENT.md` for limitations, composition and initial failed assertion history.

Batch 21 adds five candidates in `p01_p05_workflow/`: note-run proposals, octave-band shape matching, explicit varispeed map, dual RMS transient shaping and reference spectral subtraction. 63 candidates and 63 association records; note proposals are read-only and varispeed changes local pitch. See local tests, initial failure log, evidence and experience. Four bounded regression groups; no active registry or real-source permission.

Batch 22 adds five candidates in `p01_p05_editing/`: explicit octave-continuity hypothesis path, crossfade deletion, stereo RMS balance, oversampled soft saturation and caller-known narrowband notch. 68 candidates and complete 68-route association records. Crossfade changes coordinates; saturation and stereo balance are support units, not required-unit closure. See local tests, evidence and experience; four bounded runner groups. No active registry or actual-source admission.

Batch 23 adds `p01_p05_render_support/`: explicit inverse tremolo, smoothed reference EQ, correlation-normalized clip join, linked sample-peak limit, calibrated baseline correction; 73 source-free candidate records. See associated evidence and experience; no new ACU or authority.

## Batch 24

Batch 24 adds five bounded candidates in `p01_p05_adaptive/`, with 78 total associations. See local EXPERIENCE.md and evidence.json.

Batch 25 extends the isolated pool to 83 candidates: cepstral reference shape, phase-slope alignment, parallel and upward compression, local hum projection. See `p02_p05_mix/EXPERIENCE.md`; full related metadata accompanies each route, not execution authority.

## Batch 26

Batch 26: 88 offline candidates; see `p01_p05_context/EXPERIENCE.md` for robust supplied-track drift, bounded feature DTW, explicit gain automation, repeated donor gap and lower-quantile denoise. Use `related <id>` for replay and contracts.

## Batch 27

Ten additional bounded primitives in `p01_p05_spatial/`, 98 candidates and 98 associations. Two observations, eight processing operations; no mandatory closure credit. Run `run_tests.py --batch 1` through `--batch 5`; representative replay supports the same five groups. See local experience and raw benchmark, including stereo reference contamination, downmix and nonconstant allpass phase delay.

## Batch 28

Batch 28 extends the pool to 108 candidates in 30 algorithm suites. Ten independent functions in `p01_p05_practical/`; three read-only observations, seven processing routes. Five bounded test groups, exact association records. See local EXPERIENCE.md; no active registry or real-source authority.

## Batch 29

Batch 29 adds twenty independent bounded functions in `p01_p05_extended/`: seven read-only observations, thirteen processing functions including a fixed-OLA negative comparison baseline. 128/128 association records. See local EXPERIENCE.md and raw evidence; no real-source authorization.

### Batch 30: mature and complementary routes
20 new candidates (148 total), including actual pinned FFmpeg pitch and atempo, causal biquad/Butterworth, reference cancellation, Hankel repair and RTS smoothing. See `p01_p05_mature/EXPERIENCE.md`. The two FFmpeg adapters require the local exact version and report tail correction; never silently substitute runtime. No active registry or natural quality claim.

## Batch 31

Batch 31 adds 20 source-free candidates (ten actual FFmpeg library adapters and ten native DSP/observations); 168 total. See `p01_p05_library/EXPERIENCE.md` for full-wave versus matched-interior results, actual runtime pin and known limitations. Non-local means has no demonstrated improvement on these fixtures; FFT denoise/declick/declip have full-wave damage. These comparison routes are not automatically selected.

### EX concentrated experience successor
The first frozen 168-candidate knowledge navigation slice is in [experience/README.md](experience/README.md). It references the existing canonical EXP ledger, indexes cross-algorithm constraints, historical paired patterns and kernel measurements, and provides advisory read-only queries and feedback preview. New candidates may continue independently; do not rebuild this historical baseline in-place or infer runtime/quality admission from the experience index.

EX second pass: [experience successor](experience/README.md) adds 97 use families, all 660 same-unit pair dispositions, ten cross-unit leads, four fresh paired witnesses and a source-bound replayable synthetic use-feedback loop. Six scoped supplements are consumed by the new advisory query; original 168 baseline and 34 rules remain unchanged. All nine EX objectives implemented in the limited engineering scope; exhaustive equivalence and authorized real-song feedback remain open research/usage boundaries, not new global gates.


## R4.4 focused implementation plan (Owner-approved work guidance)

Follow [FOCUSED-01](../../../../docs/architecture/v020/v02/r4.4/ALGORITHM-IMPLEMENTATION-PLAN.md) and its JSON companion for subsequent batches: reconcile P06 historical scope, prioritize high-value professional routes, then demand-driven options. Use EX successor before implementation. The 200–220 scale is guidance only, not a quota; reuse and genuine distinctness take priority. Existing admission, evidence and DAG boundaries remain unchanged.


FOCUSED-01 round 1: `p01_p05_focused/` contains 20 additional bounded candidates (14 renders, 6 observation/target helpers), exact controls, matched composition, EX-QUERY.json, and P06-INHERITANCE.json (read-only historical locators, not new P06 credit). `EXPERIENCE.md` records constraints and failures. New total 188; original EX 168 baseline remains immutable and reports additions. Use case-specific bounds; no production or real-song authority.


## FOCUSED-01 round 2 — adaptive controls and compound repair

208 offline candidates. See `p04_p05_focused/EXPERIENCE.md`, `evidence.json`, `test_adaptive_repair.py` and `EX-QUERY.json`. 20 new routes (15 processing/5 observation or parameter estimates), no new P06 or formal adoption. Check current catalog plus immutable EX baseline; new reference-EQ unit absent from baseline query, do not mistake that for absence. Known model and reference provenance required; peak and protected-level objectives may be infeasible or create boundary discontinuities. Compound inverse-softclip→harmonic-AM gap uses matching explicit models only. No actual real-song authority.


## FOCUSED-01 round 3 — professional production routes

228 offline candidates. See `p04_production/EXPERIENCE.md`, `evidence.json`, `test_production.py`, and preserved EX query failures/recovery. 20 new creative/production processing candidates; optional effects not required-unit closure; dynamic ducked echo replaces redundant sparse static echo. Do not claim natural restoration, certified loudness/truepeak, or new P06 credit. Final signed-grid dither is last; verify peak after it. Finalize associated documents before rebuilding index. Batches dynamically cover all 36 folders. Stage size exceeds guidance (user requested twenty); prioritize actual use and optimization and unresolved real capability gaps next, not counts.

FOCUSED-01 round 4: `p04_p01_mixcraft/` adds 20 mix/creative/context candidates (248 total); joint fit, peak/energy priority and key spectral carve paired, stereo covariance/pan/downmix, explicit creative texture and four context proposals. No P06 or real song execution. See exact `EXPERIENCE.md` and evidence. Normal batch count is not formal coverage.

## FOCUSED-01 use-driven integration — pass 1

Use [use_lab/README.md](use_lab/README.md) and `python use_lab/workflow_index.py query repair|vocal|mix` (select one recipe name) for three measured cross-folder composition recipes. Nine generated music fixtures, 92 actual calls, 13 reused candidates; no new algorithms counted. Compare actual paired results and failure boundaries before proposing a route. `python use_lab/workflows.py verify` replays pinned synthetic evidence only. This is not a real-song or ACU execution route.

FOCUSED-01 use pass 2: [constraint-first recipe selection and protected composition](use_lab/SELECTION-EXPERIENCE.md), using 10 existing candidates; exact 13-case replay and advisory selection index. No additional candidate count or real-source authority.

### Use-driven pass 3 — quality trade-offs

`use_lab/quality.py` implements explicit foreground/background peak budgets, near-context repair validation and protection-constrained fade selection; `quality_index.py` queries evidence. See [quality experience](use_lab/QUALITY-EXPERIENCE.md). Shared request preprocessing preserves exact solver output. Synthetic only, no promotion; strict foreground and bounded foreground are different contracts.

Use pass 4: `use_lab/temporal_budget.py` adds slope-bounded temporal band gain allocation as a composite research route. Compare under the same foreground and finite-grid peak constraints, explicitly check gain modulation and post-dither peak. Query `use_lab/temporal_index.py` before choosing; preserve constant gain when modulation or cost outweighs benefit. See `use_lab/TEMPORAL-EXPERIENCE.md`. Candidate count unchanged (248).

Use-driven pass 5: [guarded local pitch/envelope composition](use_lab/VOCAL-TIMBRE-EXPERIENCE.md), six generated phrases, independent observed-model checks, localized compensation and pitch-only/unchanged fallbacks; existing candidate count unchanged. See `use_lab/vocal_timbre.py verify` and the advisory index.

FOCUSED-01 use pass 6: [nonuniform transient timing composition](use_lab/TIMING-EXPERIENCE.md) reuses two DSP routes, adapts each explicit gap and preserves marked cores; includes measured proxy tradeoffs, atomic refusal and scoring-only profile reuse. No new candidate count or actual-source authority.

Use-driven pass 7 integrates timing and local pitch/envelope processing on the exact output clock. See `use_lab/CROSS-STAGE-EXPERIENCE.md` and `use_lab/cross_stage.py`; shared timing prefix, explicit changed-gap observations, and negative coordinate controls. Candidate count remains 248.

## Use pass 8 — causal block-state composition

See `use_lab/BLOCK-EXPERIENCE.md` (inside `use_lab`, `BLOCK-EXPERIENCE.md`). From `use_lab`, `python block_chain.py verify`, `python -m unittest -v test_block_chain test_block_index` and `python block_index.py query continuous-state` replay the bounded generated-fixture work. Carry SOS, compressor envelope and causal IR history across blocks; preserve stage dtype, refuse the whole result on late range failure. This is mono in-memory research composition, not a production streaming/file API or real-source dispatch. No new catalog candidates.

Use pass 9 extends the causal block lab with linked stereo dynamics and an explicit optional JIT recurrence backend; see `use_lab/LINKED-EXPERIENCE.md` for measured parity, weak-channel tradeoffs and cold/warm costs. No new candidate IDs or execution authority.

Use pass 10: [file-backed causal chain](use_lab/FILE-EXPERIENCE.md) implements bounded generated float-WAV processing, staged readback/no-overwrite output, and per-route memory measurement. No changes to candidate registry or real-source admission.
