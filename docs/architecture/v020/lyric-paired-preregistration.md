# Prospective paired lyric experiment — pre-registration draft (v0.2.0 A2 R9, #206)

Status: DRAFT PRE-REGISTRATION, frozen only when accepted in an independent
review BEFORE any reference label or evaluation prediction is revealed.
Nothing here has been scored: reference truth is NOT_ESTABLISHED (all 44 units
UNANNOTATED, REFERENCE_AUTHOR_REQUIRED). No model was run for this document.

## Question

Does an Omni-first policy with conditional Whisper fallback give non-inferior
Myanmar lyric recognition (CER) on the frozen 44 units compared with
Whisper-only, while reducing Whisper calls, and does it improve coverage and
speed? Secondary: do overlapping-window segmentation with deterministic
stitching, or vocal-stem input, change CER/coverage compared with the
whole-clip mix input?

## Inputs (already frozen, no expansion)

- 44 opaque units x 20 s, 48 kHz PCM16 stereo, blind manifest
  2b2a80e5d60713331a73ed8261e0f65a0e7321eb25e7e655e89895099e4b662d; 8 development /
  3 prospective evaluation songs (prior aggregate exposure acknowledged).
- ASR input derived per unit from the frozen clip with one pinned recipe
  (first stream, 16 kHz mono PCM16, exact sample interval, pinned FFmpeg
  bdf6aabf…); recipe and derived PCM hashes recorded before any inference.
- Stem input: estimated vocal stem from the already admitted separation stage
  when available for the unit's source; separate experiment, never mixed with
  mix-input results.

## Methods (fixed before reveal)

| id | description |
|---|---|
| `omni_whole` | Omni on the whole 20 s unit, existing decoding parameters |
| `whisper_whole` | Whisper large-v3 on the whole unit, existing parameters (my, FP16, temp 0, no conditioning) |
| `dual_oracle` | both models; analysis-only upper reference, never a deployable choice |
| `omni_first_fallback` | Omni first; Whisper only when the accepted route diagnostic (post-#215 population rules, thresholds .8/.65/.25 unchanged) says COMPARE_FALLBACK or VOCAL_REVIEW; choice by the existing lexicographic ranking |
| `omni_seg10_5` | Omni on 10 s windows every 5 s, deterministic stitching (`lyric_segments.py`, IoU >= 0.5 duplicate rule) |
| `whisper_seg10_5` | same for Whisper |
| `omni_stem` / `whisper_stem` | whole unit on the estimated vocal stem |

Segmentation variants are exploratory (hypothesis generating) unless the
reviewer promotes them; the primary comparison is `omni_first_fallback` vs
`whisper_whole`.

## Metrics (existing #189 primitive, unchanged bytes)

- CER pooled micro (sum of edit distances / sum of reference lengths over scored
  units) and track-level macro (unweighted mean of per-song CER).
- Coverage: fraction of the unit's duration covered by letter/mark-bearing
  segments (segment-level proxy, not syllable coverage).
- Repetition: repeated-segment ratio after the #215 normalization.
- Empty-reference false text: output on NO_SINGING references (count and chars).
- Exclusions: UNANNOTATED, UNINTELLIGIBLE, MIXED_LANGUAGE, uncertain/queued units;
  reported, never scored.
- Whisper calls per unit (routing cost) and wall time per unit.

## Proposed margins (PROPOSED — the independent reviewer must set or accept them)

- Non-inferiority of `omni_first_fallback` vs `whisper_whole` on pooled CER:
  delta <= +0.02 absolute (2 extra errors per 100 reference characters).
- Superiority claim requires delta <= -0.02 on both pooled and macro CER.
- With 44 units x 20 s the minimum detectable difference is large; the
  evaluation reports exact CIs (bootstrap over units, 10,000 resamples, seed
  fixed) and declares UNDERPOWERED when the CI crosses both margins.
- Routing benefit: Whisper calls reduced by >= 30 % relative to dual.

## Rules

- Freeze this document, the derived PCM hashes, model receipts, decode
  parameters and seeds BEFORE reference labels exist; compute no prediction
  on evaluation units until the reference freeze receipt is accepted.
- References authored blind by qualified listeners under #204; annotators never
  see predictions, routing or the private map.
- Model output never becomes a reference; empty ASR never implies NO_SINGING.
- Report every unit's state; no post-hoc exclusion other than the pre-declared
  exclusion states; no threshold tuning on evaluation units.
- GPU execution of any method needs its own exact bounded admission
  (Omni/Whisper calls on 44 units) and the shared V100 lease.
