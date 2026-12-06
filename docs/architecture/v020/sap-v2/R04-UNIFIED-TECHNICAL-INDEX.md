# R04 unified capability and strategy index

Exact registry SHA256: `ff24455bb30a64eb416c915a66288b65bd947b4a12319bff7687bde9cfcc588a`

**Evaluation and readback only. Production dispatchable: none.** This index preserves exact revisions and negative states. Capability mapping is not evidence of role availability.

| State | Count |
|---|---:|
| DEFERRED | 5 |
| DISCOVERED | 55 |
| LIMITED | 28 |
| PRESENT | 42 |
| REJECTED | 1 |

## Scoped strategy configurations

| Combination | Scope | Bindings | Dispatch |
|---|---|---:|---|
| COMBO-R04-MATCHED@1 | RETAINED_LOCAL | 8 | DENIED |
| COMBO-R04-TWO-CHILD@1 | CONSTRUCTED_ORACLE | 8 | DENIED |
| COMBO-R04-CROSS-COMPONENT@1 | RETAINED_CROSS_COMPONENT_READ_ONLY | 26 | DENIED |

## SAP roles

| Role | Exact capabilities | Gaps |
|---|---|---|
| acoustic | CAP-P04-ACOUSTIC-FRAMES@1, CAP-P04-CHANNEL@1, CAP-QUALITY@1, CAP-R04-CROSS-COMPONENT@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| activity | CAP-P05-FEATURE-PAYLOAD@1, CAP-P05-SAP-PROJECTION@1, CAP-P06-AUDIO-PREFLIGHT@1, CAP-P06-MANUAL-AUDIO-REQUEST@1, CAP-P06-SEMANTIC-ADAPTER@1, CAP-P06-SEMANTIC-ADAPTER@2, CAP-R02AI-STRUCTURE@1, CAP-R03Q-COMPONENT-IMPORT@1, CAP-R03Q-PRESEAL@1, CAP-R04-CROSS-COMPONENT@1, CAP-STRUCTURE@1 | P06: No actual provider audio authority, independent semantic quality or production qualification.; R00A: Exact current adapted qualification pending; existing evidence retained.; R03Q: Audio route BLOCKED; interface/retained text only, actual role fitness NOT_ASSESSED. |
| adaptation | CAP-P06-AUDIO-PREFLIGHT@1, CAP-P06-MANUAL-AUDIO-REQUEST@1, CAP-P06-RETAINED-TEXT@1, CAP-P06-SEMANTIC-ADAPTER@1, CAP-P06-SEMANTIC-ADAPTER@2, CAP-R03Q-COMPONENT-IMPORT@1, CAP-R03Q-PRESEAL@1, CAP-R04-CROSS-COMPONENT@1, CAP-SEMANTIC@1 | P06: No actual provider audio authority, independent semantic quality or production qualification.; R00A: Exact current adapted qualification pending; existing evidence retained.; R03Q: Audio route BLOCKED; interface/retained text only, actual role fitness NOT_ASSESSED. |
| beats | CAP-BEATS@1, CAP-R02AI-FEATURES@1, CAP-R02AI-PERIODICITY@1, CAP-R04-CROSS-COMPONENT@1, CAP-R04-MATCHED@1, CAP-R04-TWO-CHILD@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| chords | CAP-HARMONY@1, CAP-P04-ACCOMPANIMENT@1, CAP-R02AI-FEATURES@1, CAP-R02AI-HARMONY@1, CAP-R02AI-RHYTHM@1, CAP-R04-CROSS-COMPONENT@1, CAP-R04-MATCHED@1, CAP-R04-TWO-CHILD@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| dataset_receipt | CAP-DATA@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| embeddings |  | R00A: DEFER-01: no required encoder, MERT/ECAPA candidates only. |
| expression | CAP-P06-AUDIO-PREFLIGHT@1, CAP-P06-MANUAL-AUDIO-REQUEST@1, CAP-P06-SEMANTIC-ADAPTER@1, CAP-P06-SEMANTIC-ADAPTER@2, CAP-PITCH@1, CAP-R03Q-COMPONENT-IMPORT@1, CAP-R03Q-PRESEAL@1 | P06: No actual provider audio authority, independent semantic quality or production qualification.; R00A: Exact current adapted qualification pending; existing evidence retained.; R03Q: Audio route BLOCKED; interface/retained text only, actual role fitness NOT_ASSESSED. |
| intervals | CAP-INTERVAL@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| lyrics | CAP-ASR@1, CAP-P06-AUDIO-PREFLIGHT@1, CAP-P06-MANUAL-AUDIO-REQUEST@1, CAP-P06-SEMANTIC-ADAPTER@1, CAP-P06-SEMANTIC-ADAPTER@2, CAP-R03Q-COMPONENT-IMPORT@1, CAP-R03Q-PRESEAL@1, CAP-SEMANTIC@1 | P06: No actual provider audio authority, independent semantic quality or production qualification.; R00A: Exact current adapted qualification pending; existing evidence retained.; R03Q: Audio route BLOCKED; interface/retained text only, actual role fitness NOT_ASSESSED. |
| metadata | CAP-CLOCK@1, CAP-P02-ENCODING@1, CAP-P02-RESAMPLING@1, CAP-R04-CROSS-COMPONENT@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| notes | CAP-P05-FEATURE-PAYLOAD@1, CAP-P05-SAP-PROJECTION@1, CAP-PITCH@1, CAP-R04-CROSS-COMPONENT@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| pitch | CAP-P05-FEATURE-PAYLOAD@1, CAP-P05-SAP-PROJECTION@1, CAP-P05-VOCAL-WINDOWS@1, CAP-PITCH@1, CAP-R02BI-PITCH@1, CAP-R02BI-PITCH@2, CAP-R04-CROSS-COMPONENT@1 | R00A: Exact current adapted qualification pending; existing evidence retained.; R02BI: Actual real-song pitch fitness remains P05. |
| production | CAP-QUALITY@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| quality | CAP-P03-ALIGNMENT@1, CAP-P03-WAVEFORM@1, CAP-QUALITY@1, CAP-R01I-SEPARATION@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| review | CAP-P06-AUDIO-PREFLIGHT@1, CAP-P06-MANUAL-AUDIO-REQUEST@1, CAP-P06-RETAINED-TEXT@1, CAP-P06-SEMANTIC-ADAPTER@1, CAP-P06-SEMANTIC-ADAPTER@2, CAP-R03Q-COMPONENT-IMPORT@1, CAP-R03Q-PRESEAL@1, CAP-R04-CROSS-COMPONENT@1, CAP-SEMANTIC@1 | P06: No actual provider audio authority, independent semantic quality or production qualification.; R00A: Exact current adapted qualification pending; existing evidence retained.; R03Q: Audio route BLOCKED; interface/retained text only, actual role fitness NOT_ASSESSED. |
| sections | CAP-P04-RECURRENCE@1, CAP-P06-AUDIO-PREFLIGHT@1, CAP-P06-MANUAL-AUDIO-REQUEST@1, CAP-P06-SEMANTIC-ADAPTER@1, CAP-P06-SEMANTIC-ADAPTER@2, CAP-R02AI-STRUCTURE@1, CAP-R03Q-COMPONENT-IMPORT@1, CAP-R03Q-PRESEAL@1, CAP-R04-CROSS-COMPONENT@1, CAP-STRUCTURE@1 | P06: No actual provider audio authority, independent semantic quality or production qualification.; R00A: Exact current adapted qualification pending; existing evidence retained.; R03Q: Audio route BLOCKED; interface/retained text only, actual role fitness NOT_ASSESSED. |
| song_knowledge | CAP-P06-AUDIO-PREFLIGHT@1, CAP-P06-MANUAL-AUDIO-REQUEST@1, CAP-P06-SEMANTIC-ADAPTER@1, CAP-P06-SEMANTIC-ADAPTER@2, CAP-R03Q-COMPONENT-IMPORT@1, CAP-R03Q-PRESEAL@1, CAP-SEMANTIC@1 | P06: No actual provider audio authority, independent semantic quality or production qualification.; R00A: Exact current adapted qualification pending; existing evidence retained.; R03Q: Audio route BLOCKED; interface/retained text only, actual role fitness NOT_ASSESSED. |
| stage_links | CAP-CLOCK@1, CAP-P02-ENCODING@1, CAP-P02-RESAMPLING@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| stem_bass | CAP-R01I-RETAINED-DEMUCS@1, CAP-R04-CROSS-COMPONENT@1, CAP-STEMS@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| stem_drums | CAP-R01I-RETAINED-DEMUCS@1, CAP-R04-CROSS-COMPONENT@1, CAP-STEMS@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| stem_other | CAP-R01I-RETAINED-DEMUCS@1, CAP-R04-CROSS-COMPONENT@1, CAP-STEMS@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| stem_vocals | CAP-R01I-RETAINED-DEMUCS@1, CAP-R04-CROSS-COMPONENT@1, CAP-STEMS@1 | R00A: Exact current adapted qualification pending; existing evidence retained. |
| timbre | CAP-P05-FEATURE-PAYLOAD@1, CAP-P05-SAP-PROJECTION@1, CAP-PITCH@1, CAP-R02BI-HARMONIC-ENVELOPE@1, CAP-R02BI-TIMBRE@1, CAP-R02BI-TIMBRE@2, CAP-R04-CROSS-COMPONENT@1 | R00A: Exact current adapted qualification pending; existing evidence retained.; R02BI: No singer identity or proven enhanced envelope. |

## All exact technical records

| Revision | Kind | State | Title / limitation | Exact references |
|---|---|---|---|---|
| ALG-ALLINONE@1 | ALGORITHM | DISCOVERED | Joint structure estimator; weight/structure reference unresolved | papers: PAPER-ALLINONE@1 |
| ALG-ASR@1 | ALGORITHM | DISCOVERED | Independent local lyric candidates; existing R00 method family; exact recipe and version qualification pending | papers:  |
| ALG-BEATS@1 | ALGORITHM | DISCOVERED | Periodicity and pulse candidates; existing R00 method family; exact recipe and version qualification pending | papers:  |
| ALG-BEATTHIS@1 | ALGORITHM | DISCOVERED | Transformer beat/downbeat; host dependencies/checkpoint unresolved | papers: PAPER-BEATTHIS@1 |
| ALG-BSROFORMER@1 | ALGORITHM | DISCOVERED | Band-split separation; checkpoint role/license/runtime unresolved | papers: PAPER-BSROFORMER@1 |
| ALG-CLOCK@1 | ALGORITHM | DISCOVERED | Native PCM and clock; existing R00 method family; exact recipe and version qualification pending | papers:  |
| ALG-DATA@1 | ALGORITHM | DISCOVERED | Sealed dataset receipt candidate; existing R00 method family; exact recipe and version qualification pending | papers:  |
| ALG-HARMONY@1 | ALGORITHM | DISCOVERED | CQT / chroma harmony candidates; existing R00 method family; exact recipe and version qualification pending | papers:  |
| ALG-INTERVAL@1 | ALGORITHM | DISCOVERED | Virtual intervals; existing R00 method family; exact recipe and version qualification pending | papers:  |
| ALG-PITCH@1 | ALGORITHM | DISCOVERED | F0, note and timbre candidates; existing R00 method family; exact recipe and version qualification pending | papers: PAPER-PYIN@1 |
| ALG-QUALITY@1 | ALGORITHM | DISCOVERED | Decoded acoustic QA; existing R00 method family; exact recipe and version qualification pending | papers:  |
| ALG-RMVPE@1 | ALGORITHM | DISCOVERED | Learned vocal F0; weight/license/runtime unresolved | papers: PAPER-RMVPE@1 |
| ALG-SEMANTIC@1 | ALGORITHM | DISCOVERED | Source-bound semantic candidates; existing R00 method family; exact recipe and version qualification pending | papers:  |
| ALG-STEMS@1 | ALGORITHM | DISCOVERED | Four-stem baseline; existing R00 method family; exact recipe and version qualification pending | papers:  |
| ALG-STRUCTURE@1 | ALGORITHM | DISCOVERED | Multi-track activity and section candidates; existing R00 method family; exact recipe and version qualification pending | papers:  |
| ALG-WORLD@1 | ALGORITHM | DISCOVERED | F0-adaptive spectrum; not implemented here | papers: PAPER-WORLD@1 |
| CAP-ASR@1 | CAPABILITY | DISCOVERED | Independent local lyric candidates; R00 candidate mapping only; historical evidence referenced, no production promotion | implementations: IMPL-ASR@1 |
| CAP-BEATS@1 | CAPABILITY | DISCOVERED | Periodicity and pulse candidates; R00 candidate mapping only; historical evidence referenced, no production promotion | implementations: IMPL-BEATS@1 |
| CAP-CLOCK@1 | CAPABILITY | DISCOVERED | Native PCM and clock; R00 candidate mapping only; historical evidence referenced, no production promotion | implementations: IMPL-CLOCK@1 |
| CAP-DATA@1 | CAPABILITY | DISCOVERED | Sealed dataset receipt candidate; R00 candidate mapping only; historical evidence referenced, no production promotion | implementations: IMPL-DATA@1 |
| CAP-HARMONY@1 | CAPABILITY | DISCOVERED | CQT / chroma harmony candidates; R00 candidate mapping only; historical evidence referenced, no production promotion | implementations: IMPL-HARMONY@1 |
| CAP-INTERVAL@1 | CAPABILITY | DISCOVERED | Virtual intervals; R00 candidate mapping only; historical evidence referenced, no production promotion | implementations: IMPL-INTERVAL@1 |
| CAP-P02-ENCODING@1 | CAPABILITY | DISCOVERED | Native encoded audio mapping; Local-only actual tests; external processing separately authorized. | implementations: IMPL-P02-ENCODING@1 |
| CAP-P02-RESAMPLING@1 | CAPABILITY | DISCOVERED | RESAMPLING candidate capability; Exact numerical parity and P02 synthetic ledger regression; no production grant. | implementations: IMPL-P02-RESAMPLING@1 |
| CAP-P03-ALIGNMENT@1 | CAPABILITY | LIMITED | ALIGNMENT candidate; Actual local scoped diagnostic/asset evidence only; no production qualification. | implementations: IMPL-P03-ALIGNMENT@1 |
| CAP-P03-WAVEFORM@1 | CAPABILITY | LIMITED | WAVEFORM candidate; Local bounded adaptation observation; no production or independent musical truth. | implementations: IMPL-P03-WAVEFORM@1 |
| CAP-P04-ACCOMPANIMENT@1 | CAPABILITY | LIMITED | ACCOMPANIMENT candidate; Local bounded adaptation observation; no production or independent musical truth. | implementations: IMPL-P04-ACCOMPANIMENT@1 |
| CAP-P04-ACOUSTIC-FRAMES@1 | CAPABILITY | LIMITED | ACOUSTIC-FRAMES candidate; Actual local scoped diagnostic/asset evidence only; no production qualification. | implementations: IMPL-P04-ACOUSTIC-FRAMES@1 |
| CAP-P04-CHANNEL@1 | CAPABILITY | LIMITED | CHANNEL candidate; Local bounded adaptation observation; no production or independent musical truth. | implementations: IMPL-P04-CHANNEL@1 |
| CAP-P04-RECURRENCE@1 | CAPABILITY | LIMITED | RECURRENCE candidate; Local bounded adaptation observation; no production or independent musical truth. | implementations: IMPL-P04-RECURRENCE@1 |
| CAP-P05-FEATURE-PAYLOAD@1 | CAPABILITY | LIMITED | FEATURE-PAYLOAD; Candidate scoped regression only; not production admission. | implementations: IMPL-P05-FEATURE-PAYLOAD@1 |
| CAP-P05-SAP-PROJECTION@1 | CAPABILITY | LIMITED | SAP-PROJECTION; Candidate scoped regression only; not production admission. | implementations: IMPL-P05-SAP-PROJECTION@1 |
| CAP-P05-VOCAL-WINDOWS@1 | CAPABILITY | LIMITED | VOCAL-WINDOWS candidate; Actual local scoped diagnostic/asset evidence only; no production qualification. | implementations: IMPL-P05-VOCAL-WINDOWS@1 |
| CAP-P06-AUDIO-PREFLIGHT@1 | CAPABILITY | LIMITED | Bounded audio request preflight; No actual audio provider dispatch or independent semantic quality/production qualification. | implementations: IMPL-P06-AUDIO-PREFLIGHT@1 |
| CAP-P06-MANUAL-AUDIO-REQUEST@1 | CAPABILITY | LIMITED | Local manual audio request and evidence candidate adapter; Actual provider permission, dispatch, attestation and independent quality not established. | implementations: IMPL-P06-MANUAL-AUDIO-REQUEST@1 |
| CAP-P06-RETAINED-TEXT@1 | CAPABILITY | LIMITED | Retained sealed text candidate import; No actual audio provider dispatch or independent semantic quality/production qualification. | implementations: IMPL-P06-RETAINED-TEXT@1 |
| CAP-P06-SEMANTIC-ADAPTER@1 | CAPABILITY | LIMITED | P06 bounded semantic candidate adapter; No actual provider audio authority, independent semantic quality or production qualification. | implementations: IMPL-P06-SEMANTIC-ADAPTER@1 |
| CAP-P06-SEMANTIC-ADAPTER@2 | CAPABILITY | LIMITED | P06 bounded semantic candidate adapter; No actual provider audio authority, independent semantic quality or production qualification. | implementations: IMPL-P06-SEMANTIC-ADAPTER@2 |
| CAP-PITCH@1 | CAPABILITY | DISCOVERED | F0, note and timbre candidates; R00 candidate mapping only; historical evidence referenced, no production promotion | implementations: IMPL-PITCH@1 |
| CAP-QUALITY@1 | CAPABILITY | DISCOVERED | Decoded acoustic QA; R00 candidate mapping only; historical evidence referenced, no production promotion | implementations: IMPL-QUALITY@1 |
| CAP-R01I-RETAINED-DEMUCS@1 | CAPABILITY | LIMITED | Four-stem retained Demucs baseline candidate; No independent clean reference or acoustic alignment qualification; no new inference, weights rights unresolved. | implementations: IMPL-R01I-RETAINED-DEMUCS@1 |
| CAP-R01I-SEPARATION@1 | CAPABILITY | DISCOVERED | SEPARATION candidate capability; Reference-based stem metric; synthetic known-reference only, not model quality. | implementations: IMPL-R01I-SEPARATION@1 |
| CAP-R02AI-FEATURES@1 | CAPABILITY | LIMITED | Features independent module candidate; Synthetic fixed-aligned comparison; no real-song truth. | implementations: IMPL-R02AI-FEATURES@1 |
| CAP-R02AI-HARMONY@1 | CAPABILITY | DISCOVERED | HARMONY candidate capability; Shared chroma major/minor candidates; synthetic parity, no real-song truth. | implementations: IMPL-R02AI-HARMONY@1 |
| CAP-R02AI-PERIODICITY@1 | CAPABILITY | LIMITED | Periodicity independent module candidate; Candidate periodicity not beat truth; harmonic ambiguity. | implementations: IMPL-R02AI-PERIODICITY@1 |
| CAP-R02AI-RHYTHM@1 | CAPABILITY | DISCOVERED | RHYTHM candidate capability; Conditional window routing; actual trigger counterexamples remain. | implementations: IMPL-R02AI-RHYTHM@1 |
| CAP-R02AI-STRUCTURE@1 | CAPABILITY | LIMITED | Structure independent module candidate; No independently labeled section accuracy. | implementations: IMPL-R02AI-STRUCTURE@1 |
| CAP-R02BI-HARMONIC-ENVELOPE@1 | CAPABILITY | REJECTED | Harmonic envelope default enhancement rejected; Failed clean, bleed and reverb nuisance comparison; no default selection. | implementations: IMPL-R02BI-TIMBRE@1 |
| CAP-R02BI-PITCH@1 | CAPABILITY | DISCOVERED | PITCH candidate capability; Octave diagnostic nonregression; incremental octave benefit NOT_ASSESSED. | implementations: IMPL-R02BI-PITCH@1 |
| CAP-R02BI-PITCH@2 | CAPABILITY | LIMITED | Scoped pitch candidate and optional conflict diagnostic; Natural baseline had no octave error; one deliberately wrong half-F0 accepted. | implementations: IMPL-R02BI-PITCH@2 |
| CAP-R02BI-TIMBRE@1 | CAPABILITY | DISCOVERED | TIMBRE candidate capability; Historical numerical prototype, one-second 16kHz mono, failed clean/reverb gate retained. | implementations: IMPL-R02BI-TIMBRE@1 |
| CAP-R02BI-TIMBRE@2 | CAPABILITY | LIMITED | Grouped spectrum baseline only; Use baseline only as descriptor; harmonic envelope not selected. | implementations: IMPL-R02BI-TIMBRE@1 |
| CAP-R03Q-COMPONENT-IMPORT@1 | CAPABILITY | LIMITED | COMPONENT-IMPORT; Fixture contract and candidate evidence only, no production role or actual audio qualification. | implementations: IMPL-R03Q-COMPONENT-IMPORT@1 |
| CAP-R03Q-PRESEAL@1 | CAPABILITY | LIMITED | PRESEAL; Fixture contract and candidate evidence only, no production role or actual audio qualification. | implementations: IMPL-R03Q-PRESEAL@1 |
| CAP-R04-CROSS-COMPONENT@1 | CAPABILITY | LIMITED | Cross-component partial evidence; Partial candidate readback only; not independent availability or dispatch. | implementations: IMPL-R04-CROSS-COMPONENT@1 |
| CAP-R04-MATCHED@1 | CAPABILITY | LIMITED | R04 MATCHED scoped capability; Actual bounded experimental witness, not production qualification or general accuracy. | implementations: IMPL-R04-MATCHED@1 |
| CAP-R04-TWO-CHILD@1 | CAPABILITY | LIMITED | R04 TWO-CHILD scoped capability; Actual bounded experimental witness, not production qualification or general accuracy. | implementations: IMPL-R04-TWO-CHILD@1 |
| CAP-SEMANTIC@1 | CAPABILITY | DISCOVERED | Source-bound semantic candidates; R00 candidate mapping only; historical evidence referenced, no production promotion | implementations: IMPL-SEMANTIC@1 |
| CAP-STEMS@1 | CAPABILITY | DISCOVERED | Four-stem baseline; R00 candidate mapping only; historical evidence referenced, no production promotion | implementations: IMPL-STEMS@1 |
| CAP-STRUCTURE@1 | CAPABILITY | DISCOVERED | Multi-track activity and section candidates; R00 candidate mapping only; historical evidence referenced, no production promotion | implementations: IMPL-STRUCTURE@1 |
| COMBO-R04-CROSS-COMPONENT@1 | COMBINATION | LIMITED | Retained cross-component partial join; No independent source quality, no production or external audio permission. Quality diagnostic lineage is not quality role availability. | capabilities: CAP-P03-ALIGNMENT@1, CAP-P04-ACOUSTIC-FRAMES@1, CAP-P04-RECURRENCE@1, CAP-P05-FEATURE-PAYLOAD@1, CAP-P06-RETAINED-TEXT@1, CAP-R02AI-FEATURES@1, CAP-R02AI-HARMONY@1, CAP-R04-CROSS-COMPONENT@1 |
| COMBO-R04-MATCHED@1 | COMBINATION | LIMITED | R04 MATCHED limited combination; No production qualification; actual automatic enhancement unavailable. | capabilities: CAP-P04-CHANNEL@1, CAP-R02AI-FEATURES@1, CAP-R02AI-HARMONY@1, CAP-R02AI-PERIODICITY@1, CAP-R02AI-RHYTHM@1, CAP-R04-MATCHED@1 |
| COMBO-R04-TWO-CHILD@1 | COMBINATION | LIMITED | R04 TWO-CHILD limited combination; Independent constructed oracle only; not automatic enhancement. | capabilities: CAP-P04-CHANNEL@1, CAP-R02AI-FEATURES@1, CAP-R02AI-HARMONY@1, CAP-R02AI-PERIODICITY@1, CAP-R02AI-RHYTHM@1, CAP-R04-TWO-CHILD@1 |
| COMBO-RHYTHM-HARMONY@1 | COMBINATION | DISCOVERED | Beat-conditioned harmony; candidate only, matched combination acceptance belongs to R04 | capabilities: CAP-BEATS@1, CAP-HARMONY@1 |
| COMBO-VOCAL-ASSETS@1 | COMBINATION | DISCOVERED | Vocal stem and pitch/timbre; candidate only, requires separation and pitch/timbre conditions | capabilities: CAP-STEMS@1, CAP-PITCH@1 |
| IMPL-ALLINONE@1 | IMPLEMENTATION | DEFERRED | Joint structure estimator; weight/structure reference unresolved | tools: TOOL-ALLINONE@1; algorithms: ALG-ALLINONE@1; papers: PAPER-ALLINONE@1 |
| IMPL-ASR@1 | IMPLEMENTATION | PRESENT | Independent local lyric candidates; Git source present; no new actual runtime or license qualification | tools: TOOL-OMNI@1, TOOL-WHISPER@1; algorithms: ALG-ASR@1; papers:  |
| IMPL-BEATS@1 | IMPLEMENTATION | PRESENT | Periodicity and pulse candidates; Git source present; no new actual runtime or license qualification | tools: TOOL-LIBROSA@1; algorithms: ALG-BEATS@1; papers:  |
| IMPL-BEATTHIS@1 | IMPLEMENTATION | DEFERRED | Transformer beat/downbeat; host dependencies/checkpoint unresolved | tools: TOOL-BEATTHIS@1; algorithms: ALG-BEATTHIS@1; papers: PAPER-BEATTHIS@1 |
| IMPL-BSROFORMER@1 | IMPLEMENTATION | DEFERRED | Band-split separation; checkpoint role/license/runtime unresolved | tools: TOOL-BSROFORMER@1; algorithms: ALG-BSROFORMER@1; papers: PAPER-BSROFORMER@1 |
| IMPL-CLOCK@1 | IMPLEMENTATION | PRESENT | Native PCM and clock; Git source present; no new actual runtime or license qualification | tools: TOOL-FFMPEG@1, TOOL-SOUNDFILE@1; algorithms: ALG-CLOCK@1; papers:  |
| IMPL-DATA@1 | IMPLEMENTATION | PRESENT | Sealed dataset receipt candidate; Git source present; no new actual runtime or license qualification | tools: ; algorithms: ALG-DATA@1; papers:  |
| IMPL-HARMONY@1 | IMPLEMENTATION | PRESENT | CQT / chroma harmony candidates; Git source present; no new actual runtime or license qualification | tools: TOOL-LIBROSA@1; algorithms: ALG-HARMONY@1; papers:  |
| IMPL-INTERVAL@1 | IMPLEMENTATION | PRESENT | Virtual intervals; Git source present; no new actual runtime or license qualification | tools: TOOL-SOUNDFILE@1; algorithms: ALG-INTERVAL@1; papers:  |
| IMPL-P02-ENCODING@1 | IMPLEMENTATION | PRESENT | Native PCM16 WAV encoding; Actual synthetic independent and S02 adapter tests; no provider qualification. | algorithms: ALG-CLOCK@1 |
| IMPL-P02-RESAMPLING@1 | IMPLEMENTATION | PRESENT | RESAMPLING reusable module; Exact numerical parity and P02 synthetic ledger regression; no production grant. | algorithms: ALG-CLOCK@1 |
| IMPL-P03-ALIGNMENT@1 | IMPLEMENTATION | PRESENT | ALIGNMENT independent module; Reused original stereo reconstruction correlation; actual zero lag in ten non-silent channel windows. Individual stem alignment and reference separation quality unassessed. | algorithms: ALG-QUALITY@1 |
| IMPL-P03-WAVEFORM@1 | IMPLEMENTATION | PRESENT | WAVEFORM independent module; Waveform peak, RMS and amplitude diagnostics; actual synthetic and retained inputs. Not separation accuracy. | algorithms: ALG-QUALITY@1 |
| IMPL-P04-ACCOMPANIMENT@1 | IMPLEMENTATION | PRESENT | ACCOMPANIMENT independent module; Existing spectral peak accompaniment triad candidates, extracted without numerical changes; actual two retained excerpts show four added candidate windows, no reference accuracy or acoustic alignment qualification. | algorithms: ALG-HARMONY@1 |
| IMPL-P04-ACOUSTIC-FRAMES@1 | IMPLEMENTATION | PRESENT | ACOUSTIC-FRAMES independent module; Native one-second RMS, peak, sample counts; two actual 20s NPZ assets, independent known-value controls. Not full-song or mastering quality. | algorithms: ALG-QUALITY@1 |
| IMPL-P04-CHANNEL@1 | IMPLEMENTATION | PRESENT | CHANNEL independent module; Explicit mono projection and retained energy; actual opposite-phase control and two retained sources. Not stereo quality truth. | algorithms: ALG-QUALITY@1 |
| IMPL-P04-RECURRENCE@1 | IMPLEMENTATION | PRESENT | RECURRENCE independent module; Shared chroma novelty and repetition candidates, independently tested exact source-native mapping on two retained excerpts. No labeled sections or independent accuracy. | algorithms: ALG-STRUCTURE@1 |
| IMPL-P05-FEATURE-PAYLOAD@1 | IMPLEMENTATION | PRESENT | FEATURE-PAYLOAD; Bounded candidate feature payload and staged SAP projection; two original vocal reference regressions and constructed public-recording fixture; no production, genuine stem or source authority. | algorithms: ALG-PITCH@1 |
| IMPL-P05-SAP-PROJECTION@1 | IMPLEMENTATION | PRESENT | SAP-PROJECTION; Bounded candidate feature payload and staged SAP projection; two original vocal reference regressions and constructed public-recording fixture; no production, genuine stem or source authority. | algorithms: ALG-PITCH@1 |
| IMPL-P05-VOCAL-WINDOWS@1 | IMPLEMENTATION | PRESENT | VOCAL-WINDOWS independent module; Independent bounded vocal window composition; actual two retained 8s intervals and voiced/silence/cancellation control. No reference pitch truth or singer asset fitness. | algorithms: ALG-PITCH@1 |
| IMPL-P06-AUDIO-PREFLIGHT@1 | IMPLEMENTATION | PRESENT | Bounded audio request preflight; Selected intent and current object/recipe/authority/budget gate, synthetic control; no dispatch, P09 owns reservation. | algorithms: ALG-SEMANTIC@1 |
| IMPL-P06-MANUAL-AUDIO-REQUEST@1 | IMPLEMENTATION | PRESENT | Local manual audio request and evidence candidate adapter; Actual local selected intent, encoded P02 audio, R03Q registered prompt/schema and evidence, exact scope preflight and actual SAP staged readback; no real provider call. | algorithms: ALG-SEMANTIC@1 |
| IMPL-P06-RETAINED-TEXT@1 | IMPLEMENTATION | PRESENT | Retained sealed text candidate import; Actual sealed local fixture, original validator, exact source/seal/task/return and current local authority. Historical real replay blocked by transport. | algorithms: ALG-SEMANTIC@1 |
| IMPL-P06-SEMANTIC-ADAPTER@1 | IMPLEMENTATION | PRESENT | P06 bounded semantic candidate adapter; Actual local P02 encoded preseal, R03Q registered byte binding, independently isolated candidate and actual staged SQLite readback. Fixture only. | algorithms: ALG-SEMANTIC@1 |
| IMPL-P06-SEMANTIC-ADAPTER@2 | IMPLEMENTATION | PRESENT | P06 bounded semantic candidate adapter; Versioned successor sharing verified staging and indexed readback with manual route; original fixture route unchanged. | algorithms: ALG-SEMANTIC@1 |
| IMPL-PITCH@1 | IMPLEMENTATION | PRESENT | F0, note and timbre candidates; Git source present; no new actual runtime or license qualification | tools: TOOL-LIBROSA@1; algorithms: ALG-PITCH@1; papers: PAPER-PYIN@1 |
| IMPL-QUALITY@1 | IMPLEMENTATION | PRESENT | Decoded acoustic QA; Git source present; no new actual runtime or license qualification | tools: TOOL-FFMPEG@1, TOOL-LIBROSA@1; algorithms: ALG-QUALITY@1; papers:  |
| IMPL-R01I-RETAINED-DEMUCS@1 | IMPLEMENTATION | PRESENT | Four-stem retained Demucs baseline; Actual original execution plus current 8/8 complete retained readback | algorithms: ALG-STEMS@1 |
| IMPL-R01I-SEPARATION@1 | IMPLEMENTATION | PRESENT | SEPARATION reusable module; Reference-based stem metric; synthetic known-reference only, not model quality. | algorithms: ALG-STEMS@1 |
| IMPL-R02AI-FEATURES@1 | IMPLEMENTATION | PRESENT | Features independent module; Actual shared CQT/beat feature observations at 22050Hz mono | algorithms: ALG-HARMONY@1 |
| IMPL-R02AI-HARMONY@1 | IMPLEMENTATION | PRESENT | HARMONY reusable module; Shared chroma major/minor candidates; synthetic parity, no real-song truth. | algorithms: ALG-HARMONY@1 |
| IMPL-R02AI-PERIODICITY@1 | IMPLEMENTATION | PRESENT | Periodicity independent module; Original spectral flux and autocorrelation source bytes unchanged | algorithms: ALG-BEATS@1 |
| IMPL-R02AI-RHYTHM@1 | IMPLEMENTATION | PRESENT | RHYTHM reusable module; Conditional window routing; actual trigger counterexamples remain. | algorithms: ALG-BEATS@1 |
| IMPL-R02AI-STRUCTURE@1 | IMPLEMENTATION | PRESENT | Structure independent module; Existing multitrack energy boundary ranking; actual rule tests | algorithms: ALG-STRUCTURE@1 |
| IMPL-R02BI-PITCH@1 | IMPLEMENTATION | PRESENT | PITCH reusable module; Octave diagnostic nonregression; incremental octave benefit NOT_ASSESSED. | algorithms: ALG-PITCH@1 |
| IMPL-R02BI-PITCH@2 | IMPLEMENTATION | PRESENT | pYIN and pitch conflict module; Actual one-second 16kHz mono test; no natural octave improvement claim. | algorithms: ALG-PITCH@1 |
| IMPL-R02BI-TIMBRE@1 | IMPLEMENTATION | PRESENT | TIMBRE reusable module; Historical numerical prototype, one-second 16kHz mono, failed clean/reverb gate retained. | algorithms: ALG-PITCH@1 |
| IMPL-R03Q-COMPONENT-IMPORT@1 | IMPLEMENTATION | PRESENT | COMPONENT-IMPORT; Actual synthetic independent child import and staged consumer readback, no canonical event or role promotion. | algorithms: ALG-SEMANTIC@1 |
| IMPL-R03Q-PRESEAL@1 | IMPLEMENTATION | PRESENT | PRESEAL; Actual synthetic S02 request and strict response validation, no dispatch or real source authority. | algorithms: ALG-SEMANTIC@1 |
| IMPL-R04-CROSS-COMPONENT@1 | IMPLEMENTATION | PRESENT | Cross-component retained consumer; Two retained source-local joins; P03 native geometry, P04 20s, P05 8s, P06 text only; no production or truth. | algorithms: ALG-CLOCK@1, ALG-SEMANTIC@1 |
| IMPL-R04-MATCHED@1 | IMPLEMENTATION | PRESENT | R04 MATCHED scoped implementation; Two retained local 20-second source intervals; fixed fallback; no accuracy reference | algorithms: ALG-HARMONY@1, ALG-BEATS@1 |
| IMPL-R04-TWO-CHILD@1 | IMPLEMENTATION | PRESENT | R04 TWO-CHILD scoped implementation; One constructed 8-second reference; oracle supplement mechanism only | algorithms: ALG-HARMONY@1, ALG-BEATS@1 |
| IMPL-RMVPE@1 | IMPLEMENTATION | DEFERRED | Learned vocal F0; weight/license/runtime unresolved | tools: TOOL-RMVPE@1; algorithms: ALG-RMVPE@1; papers: PAPER-RMVPE@1 |
| IMPL-SEMANTIC@1 | IMPLEMENTATION | PRESENT | Source-bound semantic candidates; Git source present; no new actual runtime or license qualification | tools: TOOL-GEMINI@1; algorithms: ALG-SEMANTIC@1; papers:  |
| IMPL-STEMS@1 | IMPLEMENTATION | PRESENT | Four-stem baseline; Git source present; no new actual runtime or license qualification | tools: TOOL-DEMUCS@1, TOOL-FFMPEG@1; algorithms: ALG-STEMS@1; papers:  |
| IMPL-STRUCTURE@1 | IMPLEMENTATION | PRESENT | Multi-track activity and section candidates; Git source present; no new actual runtime or license qualification | tools: TOOL-LIBROSA@1; algorithms: ALG-STRUCTURE@1; papers:  |
| IMPL-WORLD@1 | IMPLEMENTATION | DEFERRED | F0-adaptive spectrum; not implemented here | tools: TOOL-WORLD@1; algorithms: ALG-WORLD@1; papers: PAPER-WORLD@1 |
| PAPER-ALLINONE@1 | PAPER | DISCOVERED | All-In-One metrical and functional structure; weight and useful boundary reference unresolved |  |
| PAPER-BEATTHIS@1 | PAPER | DISCOVERED | Beat This! beat/downbeat tracking; official repository links paper; no local trial |  |
| PAPER-BSROFORMER@1 | PAPER | DISCOVERED | Band-split rotary transformer separation; checkpoint-specific four-stem capability unresolved |  |
| PAPER-PYIN@1 | PAPER | DISCOVERED | pYIN probabilistic pitch estimation; candidate method, prior controls do not establish singing truth |  |
| PAPER-RMVPE@1 | PAPER | DISCOVERED | RMVPE vocal pitch estimation; exact checkpoint/license/runtime unresolved |  |
| PAPER-WORLD@1 | PAPER | DISCOVERED | WORLD publications; research references, not a reproduced implementation |  |
| TOOL-ALLINONE@1 | TOOL | DISCOVERED | All-In-One; candidate; weight/runtime unresolved |  |
| TOOL-BEATTHIS@1 | TOOL | DISCOVERED | Beat This!; candidate; code and published weight license evidence in #269; no runtime qualification |  |
| TOOL-BSROFORMER@1 | TOOL | DISCOVERED | BS-RoFormer; candidate; checkpoint role and license unresolved |  |
| TOOL-DEMUCS@1 | TOOL | DISCOVERED | Demucs; four-stem baseline; weight and current runtime authorization separate |  |
| TOOL-FFMPEG@1 | TOOL | DISCOVERED | FFmpeg; native PCM / ebur128; exact runtime in historical receipts |  |
| TOOL-FORMAL@1 | TOOL | DISCOVERED | formal-tools; finite constraint witness; engine not proven available |  |
| TOOL-GEMINI@1 | TOOL | DISCOVERED | Gemini; authorized semantic input/return only |  |
| TOOL-LIBROSA@1 | TOOL | DISCOVERED | Librosa; CQT, STFT, YIN, pYIN and beat candidates |  |
| TOOL-OMNI@1 | TOOL | DISCOVERED | OmniASR; independent local candidate |  |
| TOOL-RMVPE@1 | TOOL | DISCOVERED | RMVPE; candidate; weight/runtime unresolved |  |
| TOOL-SOUNDFILE@1 | TOOL | DISCOVERED | SoundFile; independent wave header/sample reader |  |
| TOOL-WHISPER@1 | TOOL | DISCOVERED | Whisper; independent local candidate |  |
| TOOL-WORLD@1 | TOOL | DISCOVERED | WORLD; candidate F0-conditioned envelope method; code/runtime unqualified |  |

## Evaluation receipts

| Evaluation | Result | SHA256 |
|---|---|---|
| P02:encoded-audio-1 | LIMITED | `de689e48263508d0a7a3f9a33270f968686ea5bf8d7ab0df64e14abac910c41d` |
| P02:module-parity-1 | LIMITED | `db5ae27592bc344cef2f21d9ffa306e74055d1ac3b44814a4391b8de388f592d` |
| P03:native-asset-delta-1 | LIMITED | `de547b0b967241062233224deec01d469f58d1a0f0424a496110ef747dcddfe5` |
| P03:retained-adaptation-1 | LIMITED | `1068f5e22e78406a2d9db3e6e9d3040f3c967d80152c369155a1f92f49e0ed3e` |
| P04:accompaniment-delta-1 | LIMITED | `4df99218c3dd70efff88039a8534b8f89ef7684f8aff0d0ab7ccbdd9501d319a` |
| P04:native-asset-delta-1 | LIMITED | `fe40b180ac136fc39f8492aa2f79d13c8afe61e1efa929833f3ac994aac759c3` |
| P04:retained-adaptation-1 | LIMITED | `fe97e94c035353733dfd2febe8d54e4df87cf09fa67ae395e149db882fc9dbfb` |
| P04:shared-structure-1 | LIMITED | `780ab4ea17fa894517e343aba82199f2ec19905ae001f262274dea873ed47edd` |
| P05:candidate-version-isolation-1 | LIMITED | `085b9f7055d5bdfab757d795b93175cb7f78021ebbe41600d83cd12fabf2962b` |
| P05:first-adaptation-1 | LIMITED | `7cb4e95febe7f06bf0693fe6ca225ac4c47c1a4b94ff68effca090e20c1cba46` |
| P06:manual-route-1 | LIMITED | `6164f3d2e8a268804d7da01fe274a9efdae4824494edcd9d084c3f88f47edc56` |
| P06:route-interface-1 | LIMITED | `904cd8b15852501b9133f60e01097ca942c854fb3976de7959b66b4edefe3d7c` |
| P06:semantic-interface-1 | LIMITED | `b6c2be1c47479995e5d4da893ed0943e80f15eb8f9197992f01f8e1c0375ddf5` |
| R01I:module-parity-1 | LIMITED | `9c4982263c94981ed6fa3b8172702e6878413d924cd758ae2785fba32bd1b028` |
| R01I:retained-demucs-1 | LIMITED | `9d7f1e67f67bf4805d6e9979187695edb72c785004a49fd4813bf700571d5517` |
| R02AI:module-parity-1 | LIMITED | `c8da00a92a6ecf8cd8e0682c7954fb1ead17d6ee018ed7352b584ef874dda178` |
| R02AI:shared-features-1 | LIMITED | `f680881e406b460758e05106b8de46f184e85e6a8360d4ba632e89f431bc0944` |
| R02BI:harmonic-envelope-negative-1 | FAIL | `69e87325df369984448ca0bbc3548f1365ce8b9d04764cd356bb0ce45df7118d` |
| R02BI:module-parity-1 | LIMITED | `e9deb08fdfdc2cb95ce08c61b0a99224f1bc5a203f22c073cf8ddd8c7a77d7cf` |
| R02BI:timbre-octave-1 | LIMITED | `69e87325df369984448ca0bbc3548f1365ce8b9d04764cd356bb0ce45df7118d` |
| R03Q:component-import-1 | LIMITED | `010df4bb931b235f0e9e3de2047918fe5d0301721c669c0ea7a7541b23a6a1b5` |
| R03Q:preseal-interface-1 | LIMITED | `552da6d0f160d002453f2a79e8e4bd123090af4e1704fdc020d48f7c04d74a86` |
| R04:cross-component-1 | LIMITED | `cd0a5b3060dc77917874007825c14ae0d0869c127e45e3f1b5c39abab0e5f742` |
| R04:matched-1 | LIMITED | `0ebf0f04afbdecf02c4ba1aea171efca7ca756d1f5311904bb0a5462f0cf32bd` |
| R04:two_child-1 | LIMITED | `e34a22aa5d5f6d46ef394da129f61c57f031ff77eaa458b20ed59a1fcd475ecd` |

Original 44 EXP and 12 cards remain in R00-EVALUATION-REGISTRY.json. Original 21 unique receipt locators are in R04-EVIDENCE-LOCATORS.json. R04 successor receipts and content-addressed adaptations are in this directory.
