# R9 tool qualification notes (v0.2.0 A2, #206/#207 R05 continuation)

Candidate discovery only. Licenses below were read from the GitHub API
(`license.spdx_id`) or the project page on 2026-12-01; "UNVERIFIED" means the
fact was not confirmed from an official source. Nothing was installed or run.
No tool is adopted; any real run needs its own exact bounded admission and the
shared V100 lease.

## Lyrics / alignment (#206)

| Tool | License (source) | Myanmar support | V100 (sm70) fit | Pipeline fit / decision |
|---|---|---|---|---|
| Whisper large-v3 (existing) | existing pinned env (torch 2.7.1+cu118, whisper 20250625) | `my` supported; in use | yes, measured | baseline; residency measured in R9 (#208) |
| Omni `omniASR_CTC_1B_v2` (existing) | existing pinned env | in use (CTC, 20 s chunks) | yes | Omni-first candidate; routing diagnostic accepted R5 |
| Dolphin (DataoceanAI) | Apache-2.0, code and weights (repo README) | `my` Burmese and `my-MM` listed in `languages.md`; public models base 0.1B / small 0.4B (medium/large not released) | CUDA; sizes fit 16 GB; untested here | plausible third ASR for a three-way comparison; needs separate env, model receipt, license/asset admission; community Burmese fine-tunes exist but are not official assets |
| faster-whisper (SYSTRAN) | MIT | same Whisper checkpoints | CTranslate2 needs CC >= 3.5 (V100 is 7.0); CT2 >= 4.5.0 needs CUDA >= 12.3 + cuDNN 9, which conflicts with the pinned cu118 runtime | separate cu12x environment required; output equality with the pinned Whisper must be proven before any use |
| WhisperX | BSD-2-Clause | alignment via a CTC model; Myanmar not confirmed | pytorch | candidate for word timing only; Myanmar script coverage of its default aligner is UNVERIFIED |
| torchaudio `forced_align` / MMS_FA | BSD (torchaudio, already in the pinned Whisper env 2.7.1) | MMS uses a Romanized inventory; Myanmar script coverage UNVERIFIED (likely absent) | CPU/GPU | usable only with a CTC model that emits Myanmar tokens (the existing Omni CTC is the natural candidate) |
| Montreal Forced Aligner | UNVERIFIED | needs a Burmese acoustic model/dictionary | CPU, heavy | low priority |

Takeaway: the only tools that can be evaluated without new assets are the two
existing models; Dolphin is the one external candidate worth a scoped admission
later; MMS-based alignment is probably inapplicable to Myanmar script.

## Harmony / structure (#207)

| Tool | License (source) | Notes | Decision |
|---|---|---|---|
| librosa CQT/chroma/HPSS (existing) | existing pinned env | R3/R6/R9 synthetic probes | keep as the research baseline |
| Beat This! (CPJKU) | MIT code (repo); weight license not confirmed from an official source (search summary claims CC BY-NC-SA 4.0 for weights — UNVERIFIED) | deep beat tracker; needs torch | check weight license before any use; beat estimation is the weakest harmony input, so a scoped comparison is justified |
| Chordino / NNLS Chroma | UNVERIFIED (repository moved; historically GPL) | VAMP plugin, C++ | low priority: GPL plugin runtime and no Myanmar-specific benefit shown |
| BTC / autochord | UNVERIFIED | transformer chord recognition | UNVERIFIED license; vocabulary is Western; skip until references exist |
| RMVPE | UNVERIFIED (repository path not confirmed) | robust vocal pitch | candidate for `vocal_pitch` replacement; needs license and asset admission |
| Basic Pitch (Spotify) | Apache-2.0 | note transcription (instrument-oriented) | candidate for melody/accompaniment separation analysis; needs asset admission |
| Sonic Visualiser | UNVERIFIED (GPL per project) | desktop visualisation | annotation aid only, not a pipeline component |
| All-In-One (mir-aidj) | MIT | music structure / segmentation | candidate for boundary/structure research after references exist |

Takeaway: no external harmony tool is installable under the current
"existing assets only" rule; the synthetic defect probe (R9) keeps the
in-repo candidates honest until independent chord references exist.
