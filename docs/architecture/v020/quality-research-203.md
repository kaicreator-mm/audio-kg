# A2 — Evidence-driven music-analysis research (#203)

Status: research candidate, not producer adoption. Base #202 experience
3a5944e560cbaecc4f9001556ad13a0f730e020c. Eleven actual distinct songs completed
in 2/6/3 cohorts; new three technical evidence #202/7278914649 pending
independent post-execution acceptance. Prior accepted producer and Skill
unchanged. No new model installation/training/pruning, new real source
download or GPU inference in this research batch. No accepted music claims.

Later state (2026-12-03): the status above is that of the first research
batch. Since then the performance line (R03) was built and run for real under
scoped admissions — R10 to R29 on the research branches, each step with its
own independent review — and is delivered as an `ACCEPT_SCOPED` research
candidate in `r29-final-delivery.md` (#233): four paired pipeline runs and the
opt-in integration, with no production adoption. The reference line (R00 to
R02) is frozen with its 44 blind clips unannotated and waits on the Owner's
reference authors (#229); no accuracy figure exists. R04's boundary as built
is one sentence: a research run's completion is never knowledge. R15's exact frozen reference-unit/interval binding and configurable
generalization-threshold record were accepted scoped as a structural research
contract by #234. Caller-side resolution/authentication from the exact pinned
private mapping, blind manifest and clip-byte receipt, plus actual qualified
human references, remain separate future gates (#229); no fact has been
admitted.

## R00–R05 research DAG and exit conditions

| ID | Depends on | Deliverable and exit condition |
|---|---|---|
| R00 | #202 technical evidence | Independently review exact 11-content duration-only reference-unit freeze; authorize private clip materialization, reference authors and paired oracle protocol. Reference truth requires actual listening; never model self-label. |
| R01 | R00 frozen reference and experimental plan | Compare dual baseline, Omni-only, conditional fallback and segmentation variants on identical audio/text units; evaluate paired CER, empty-reference false output, unscored units, performance. |
| R02 | R00, synthetic development probe | Compare STFT, CQT, HPSS, estimated accompaniment, estimated beat windows and qualified Chordino/BTC. Duration-weighted chord metrics with negatives and explicit applicability. |
| R03 | measured historical intervals, R01/R02 output contracts | Instrument actual phase times; qualify isolated persistent workers and bounded CPU/GPU overlap under V100 memory and lock constraints. No production replacement until output equivalence and failure handling. |
| R04 | R00 plus relevant verified R01/R02/R03 observations | Build evidence-to-claim candidate review, validate scope, source rights, counterexamples and independent applicability; separately admit facts. |
| R05 | parallel research, tool-specific qualification | Evaluate tool catalog, pin package/model/license and compatible device, smoke on synthetic data, compare on independently frozen units. |
| R06 | R01–R05 accepted bounded results | Consolidate actual evidence and update Skill only with supported experience; independent cumulative adoption decision. |

Batch R00 + R02/R03/R05 candidate contract review with #202 actual completion.
No unnecessary review of inherited producer/Skill or every synthetic spike.
Require exact new plan/content/device admission for real experiments; no
unbounded corpus expansion. R04 can develop candidate-only schemas and
review queues in parallel, but no automatic claim admission.

## R00 — independent reference protocol

Receipt 8fe57f0ecebc338d696bf4e71ffb9802d711dde18d421eb037aa472b29f6cafc
from job_01M8P9DPNC00YBWF4B2AWR5DTB EXIT0. Private bundle on V100
operator/research-203/reference-freeze. Three externally pinned ASR reports
and expected source/content maps checked; exactly 11 distinct contents.
Same duration-only centered 4x20s strata as #189; floor duration to integer
ms, no signal/prediction-dependent clip selection. 44 units, 880 s.
Anonymous HMAC unit IDs, private mapping contains exact content/plan and
source interval; blind queue contains only unit/duration/unannotated state.
No audio exported or actual references authored. Preserve the frozen
mapping/receipt, do not regenerate anonymized IDs. Earlier 8 tracks
development, later 3 prospective evaluation. Earlier aggregate diagnostics
of all cohorts were seen, so NOT pristine held-out model selection; label
blindness remains possible. Group by whole track, avoid adjacent-window or
artist leakage in future larger cohort.

Next authorized acquisition: exact existing source IDs/bytes only, verify
previous source/rights/version/content pins and locks/guards, export only
selected 20s private WAV clips. Freeze clip byte SHA, decode recipe,
sampling/channel conversion, source content SHA and exact start/end ms.
Never transmit private music to an external service without applicable
authority. Independent annotators get opaque clip IDs/audio only, no model
predictions, title, partition or hypothesis. One qualified Myanmar-language
listener transcribes actual sung text; independent second listener checks
uncertain cases and agreement, adjudicator resolves or marks UNINTELLIGIBLE.
Distinguish sung vs spoken/ad-lib, NO_SINGING, MIXED_LANGUAGE, UNANNOTATED;
never treat uncertain text as silence. Preserve raw Unicode and explicit
NFC/punctuation/whitespace normalization; do not silently translate or
repair from model predictions. CER uses #189 exact reference_metrics
primitives after qualified import, sum edit counts/denominators, report
empty-reference hallucinations and unscored units separately. WER and
syllable metrics require independently justified segmentation.

Music annotator labels chord intervals, root/quality, explicitly NO_CHORD,
OUTSIDE_VOCAB, AMBIGUOUS, NOT_APPLICABLE, UNANNOTATED. Also beat/downbeat
and voice-presence intervals if qualified, F0/voicing/time alignment on
separate bounded units. Do not assume Western 12-TET or meter for every
Myanmar track. Independent adjudication and reference-byte/clip bindings
must precede revealing predictions. Use Audacity/Sonic Visualiser or other
local qualified annotation tool. No fake audio listening by a text agent.
Reference protocol is not a substitute for author skill or rights.

## R01 — lyric routing, alignment and segmentation

Historical shadow route: target-script fraction >=.80, nonempty span
fraction >=.65, repeat fraction <=.25 (exploratory thresholds, not
confidence); missing text/letters -> independent vocal review, never
automatically declare instrumental. 7/11 Omni-only experiment candidates,
3 fallback comparison, 1 independent vocal review. No actual skipped
stage. New three all qualify for candidate only. Existing CTC input chunk
boundaries are not lyric timing. For paired reference experiments, run
both backends on IDENTICAL frozen clips; do not compare naive overlap-cropped
whole-track transcripts as if clip truth. Test current 20s chunks vs bounded
overlap/segmentation with deterministic deduplication and no text hallucination
from overlap stitching. Compare vocal stem and mixture separately.
Fallback candidate must have independent evidence of benefit, not merely
Whisper output; abstain if unresolved. Separate scope for language/dialect.

Prospective gate proposal (not yet frozen independent oracle): report
paired CER per song, micro/macro, insertions/deletions/substitutions, empty
reference false text, uncertainty/coverage, and time. Adopt conditional
route only if held-out reference performance is not materially worse than
dual baseline under independently chosen noninferiority margin, false
outputs/omissions are not increased unacceptably and measured time improves.
No choice of margin after reveal. Small sample supports scoped pilot only.
Omni CTC remains unconditioned, no fake language detection. External CTC
forced alignment (MMS/Omni emissions) requires actual verified lyrics,
language/tokenization/time-boundary qualification, independent timing truth.
No automatic syllable timing from a 20s span.

## R02 — synthetic harmonic factorial experiment

job_01M8P9A0TR00GNVN54T291MV5X EXIT0 initial six methods, SHA
c036159de23f7b2cdbf746cbdf9bffd3592f48ccc9df3bb544be471cb60a80de.
job_01M8P9DPNC00YBWF4B2AWR5DTB EXIT0 eight-method expanded comparison,
SHA 45e3032fde14bfba9e63a0656165bca4f846fe5d8136b56d3dabf0d01caa9c35.
24 triads, 6 progressions with varying 3-beat chord lengths, inversions,
harmonic timbre, strong distractor melody and percussion. Five negative
signals: silence, noise, single tone, diminished and augmented triads.
Same similarity .65/margin .035 for all methods; common 100ms time grid
402 positive, 250 negative, avoids unequal window-count advantage.

| Method | Correct / 402 | Wrong | Abstain | False label / 250 |
|---|---:|---:|---:|---:|
| STFT fixed | 0 | 0 | 402 | 50 |
| STFT estimated beat | 0 | 0 | 402 | 50 |
| CQT fixed | 264 | 78 | 60 | 0 |
| HPSS CQT fixed | 251 | 71 | 80 | 0 |
| CQT oracle accompaniment fixed | 277 | 85 | 40 | 0 |
| CQT estimated beat | 393 | 9 | 0 | 0 |
| HPSS CQT estimated beat | 393 | 9 | 0 | 0 |
| CQT oracle accompaniment + oracle beat | 402 | 0 | 0 | 0 |

Hard constructed synthetic interference defeats STFT; not an estimate of
real chord accuracy. Earlier simpler synthetic triads had different
results (#178). Oracle clean stems/true beats are upper-bound controls,
not deployable. HPSS added no benefit to beat CQT on this fixture and took
longer; prioritize simple CQT+estimated beat before adding HPSS. Compare
estimated bass/other/vocal stems on matched real reference clips, not
oracle stems. Use time-weighted mir_eval and #189 interval containment,
report coverage, wrong labels, abstention, crossing boundaries and negative
false labels. Real full-track candidate windows and beat-level evaluation
must use common time weighting; don't improve apparent accuracy via
excluding more difficult time. Extend chord vocabulary only with distinct
admission and independent reference. No threshold relaxation for coverage.

## R03 — performance and worker design

job_01M8P9J5P1003NN67WW3WV2J4N EXIT0, five tests, exact immutable copies
of three historical DBs with original pins unchanged. Report SHA
4941f1812954fd9befb2df8e11d186ad0e6ed6fb6d34f486a667f8bd0aae6729.
2367.864833 s audio across 11. Completion timestamp intervals excluding
first acoustic and gaps: total 1005.914 s, Whisper 565.658, Omni 181.185,
separation 220.0, remaining 39.071. One GPU lane, one CPU lane and in-order
per-track dependency, modeled 1 inflight 1005.914s vs 2 inflight 970.815s
(~3.49% reduction); does NOT measure true concurrency, first acoustic or
source I/O. Seven hypothetical Omni-only candidates avoid 353.498 s
Whisper intervals if independent quality gate passes. No achieved speedup.
Actual source code launches separate GPU worker process for each stage;
model loads and asset hashes repeated. Prioritize measure phase times,
avoid repeat decode, content-addressed private cache, and model reuse.

New experiment contract: record perf_counter_ns per input pin/transfer,
decode/resample, asset verification, process spawn, model load, H2D/D2H,
inference, validation, persist/replay/guard waits; synchronize CUDA timing
where relevant, measure peak allocated/reserved and device memory, sample
utilization with explicit interval. Cold/warm repeats, identical bytes,
plans/outputs/metrics, median/p95 and actual wall. CPU-first and single
GPU owner; V100 SM70 FP16 only where actual qualified, no BF16/FlashAttention
assumptions. Demucs+Whisper and Omni have separate pinned Python/CUDA
environments. Bounded stage batches 2 tracks (tune from measured storage
and RAM), one GPU active at a time, not all large models permanently
resident. Worker spawn rather than fork with CUDA; version and verified
model receipt bound on handshake and request; source/decoded input digest,
bounded request length/time, monotonically scoped request ID, unique
result and output payload digest; single writer; do not mark completion
before all required stages and replay. Model cache must be invalidated
on asset/config drift. Crash/OOM/timeout/semantic failure stops batch,
preserve completed work, no silent CPU fallback, no blind retry. Only
accepted transient prestart busy behavior may retry. Compare serialized
payload equivalence (or explicitly approved numerical tolerance),
abstention semantics, no new claims, guard behavior, interrupted recovery,
duplicate/missing/incorrect stage rejection. Start synthetic protocol
qualification then real model worker spike after exact conditional
admission. Actual persistent-worker implementation/probe not yet executed.

**Final state at R29 (2026-12-03; `r29-final-delivery.md`).** The cumulative
independent review #233 accepted R03 as `ACCEPT_SCOPED` (G2 + G3; P0=0,
P1=0, P2=2). Residency of each model was measured at component level
(#218–#220); the seven-phase stage-major pipeline ran paired against the
original pipeline four times — synthetic 4 s and 96 s at R23 (1.076×, #224),
synthetic 152 s and 360 s at R27 (1.040×, #230), three admitted real songs
of 241.7–249.6 s at R27 (1.121×, #233), and synthetic 4 s and 96 s at the
integration head (1.063×, #233). Artifact and observation roles were
byte-identical across each pair; the real-song observation payloads also
matched the historical original-path payloads (30/30 per arm). The opt-in
engine is row-identical on the CPU differential; its GPU-mode harness is
accepted scoped on two synthetic tracks, but the original-engine workers
performed GPU work while the opt-in engine served sealed candidate outputs.
This is not independent opt-in GPU inference. Whole-song input is supported
from 4 s to 360 s without chunking or truncation, refused above 360 s. Each
ratio is one paired batch, not a statistically established speedup; nothing
is adopted in production; accuracy against independent reference truth
remains blocked on #229. R06's consolidation into the Skill is E25–E37.

## R04 — observation-to-knowledge

Same observed diagnostics: 110 methods across 11 track contexts, 108
RUN_BOUNDED_CANDIDATE, 2 DEFERRED_MISSING_CANDIDATE_INPUT, zero verified
references. All 11 unresolved NO_INDEPENDENT_REFERENCE, NO_FORCED_ALIGNMENT,
CULTURE_AND_RIGHTS_UNVERIFIED (private processing authority is not cultural
validity/publication license). Reference needed: acoustic measurement;
instrument/voicing; text for both ASRs; syllable/time for both associations;
chord/tuning; calibrated production; clean stem or authorized listening;
voicing/pitch. Do not create 110 knowledge claims from methods.

Extend the existing knowledge_consumption reference/goal contracts rather
than creating a competing admission system. Proposed private candidate
review task: exact source content and interval, plan/profile, context and
stage identities, payload SHA, existing knowledge claim IDs, proposed new
proposition and epistemic type, independent reference SHA and author,
applicability/limits, conflicting and negative evidence, rights, metric
receipt, review decision. Keep unverified proposition as candidate;
require existing origin/snapshot, independent source verification and
separate admission for actual fact. Raw measurements, verified musical
events, bounded single-track interpretation and cross-song cultural
generalization are distinct levels. Population/style assertions require
representative evidence and relevant counterexamples. A model agreement
or embedding cluster does not prove cultural fact. Skill stores
operational experience; domain KG stores professionally validated facts.

### R04 R11 evidence-chain delta — scoped review outcome (#217)

The R11 successor fixes the earlier counterexample-erasure defect: only
distinct supported songs count for one exact shared proposition, conflicting,
counterexample and unresolved members remain visible, underpowered evidence
stays UNKNOWN, and the research helper's `admit()` is disabled. Its focused
independent relay suite passed 9/9. This closes the R9 P1-05 finding only.

P1-06 remains open: a candidate observation still lacks a frozen reference
unit/clip interval, so a same-content reference for an unrelated interval
can be marked SUPPORTED. The synthetic probe used an out-of-scope interval
and reproduced the defect. The next correction must bind the exact opaque
unit, clip hash and interval from the frozen reference manifest to the
observation and require the reference receipt to match. P2-04 also remains:
the effective `min_songs` threshold can be caller-configured but is not
recorded in the generalization result. No reference authoring, listening,
truth verification or knowledge admission occurred; `acceptedClaims=0`.

## R05 — tool inventory and additional probes

Installed CPU environment probe job_01M8P9MRSN00VMC5H89AJ25XTE EXIT0
SHA 17b5cf75315a787e7c7e7f7769c270e8286f5978a96783f4603446e11ad2fedc.
ffmpeg/ffprobe, librosa 0.11.0, NumPy 2.3.5, SciPy 1.17.0,
SoundFile 0.13.1, sklearn present. Other new packages/binaries not found
in scoped CPU env/PATH (not machine-wide inventory). Existing separate
GPU environments qualified for current producer only. No new installs.

Synthetic YIN/RMS vs pYIN: identical 164/164 positives within 50 cents,
negative false periodicity 81/161 vs 38/161, 16 boundary frames excluded;
1.139 vs 3.0631 s includes method startup. Not singing/voice classification.
FFmpeg loudnorm input measurement 1kHz synthetic tone amplitudes .1/.05,
-23.05/-29.05 LUFS, -20.00/-26.02 dBTP. Relative scaling probe only,
no independent standards calibration. Add as candidates, do not replace
required producer fields until separate test and adoption.

| Priority | Tool/source | Capability and gate |
|---|---|---|
| P1 | https://github.com/facebookresearch/omnilingual-asr | Existing CTC1B v2; batch/overlap, version-specific API, separate real reference |
| P1 | https://github.com/DataoceanAI/Dolphin | Eastern multilingual speech candidate; check Burmese exact model/language, license, singing accuracy, SM70 |
| P1 | https://github.com/SYSTRAN/faster-whisper and https://github.com/OpenNMT/CTranslate2 | faster inference candidate; V100 compute type/driver/wheels and output equivalence, no assumed speedup |
| P1 | https://github.com/c4dm/nnls-chroma and https://github.com/jayg996/BTC-ISMIR19 | chord baselines, vocabulary and model license/dependencies |
| P1 | https://github.com/CPJKU/beat_this | beat/downbeat candidate, validate tempo/meter and actual checkpoint |
| P1 | https://github.com/Dream-High/RMVPE | polyphonic F0, compare YIN/pYIN, singing/voicing reference |
| P1 | https://github.com/lucidrains/BS-RoFormer and https://github.com/pymss-project/pymss | vocal separation model alternatives, exact weights and license, SDR with clean stems or blinded listening |
| P1 | https://docs.pytorch.org/audio/stable/pipelines.html | MMS_FA, forced alignment, language/tokenization/actual singing-time validation |
| P1 | https://github.com/mir-evaluation/mir_eval and https://github.com/ismir-mirex/mirex-evaluation | reproducible reference metrics; applicability and version pin |
| P1 | https://sonicvisualiser.org/features.html and https://manual.audacityteam.org/man/importing_and_exporting_labels.html | independent local annotation and export, no model-generated truth |
| P2 | https://github.com/spotify/basic-pitch | lightweight note/MIDI candidate, instrument/source limits |
| P2 | https://github.com/mir-aidj/all-in-one | functional section and beats, dependency/label culture limits |
| P2 | https://github.com/yizhilll/MERT and https://github.com/LAION-AI/CLAP | embeddings/retrieval only, no automatic genres |
| P2 | https://github.com/OpenMOSS/MOSS-Music | 8B music understanding, quantization/SM70 and Burmese unverified; optional difficult-case research, no forced deployment |
| P2 | https://essentia.upf.edu/ | broad MIR and models; check code/weight licenses separately |
| P2 | https://github.com/marl/jams | interchange annotation format; no replacing exact runtime receipts |

Qwen3-ASR official language list excludes Myanmar/Burmese
(https://github.com/QwenLM/Qwen3-ASR); candidate for other supported
languages, not Myanmar main path. Jam-ALT English/French/German/Spanish,
no Myanmar reference substitution (https://audioshake.github.io/jam-alt/).
Research on source separation for lyric transcription
https://arxiv.org/abs/2506.15514 motivates paired stem/mix experiment,
not transfer of published scores. PyTorch CUDA semantics:
https://docs.pytorch.org/docs/stable/notes/cuda.html.
FFmpeg filters reference https://ffmpeg.org/ffmpeg-filters.html.
Sources reviewed 2026-11-30; no unsupported assertion of installed
capability or license approval. All new external assets need exact
revision/hash/license, isolated environment, resource and regression
qualification. No automatic download by research helper.
