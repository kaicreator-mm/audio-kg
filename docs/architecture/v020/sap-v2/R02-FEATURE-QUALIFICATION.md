# R02 — music feature qualification checkpoint (Builder)

Base 8af549c5366a9b2be823dad609d838570434b95d, #260; R00 cards R02-01 through R02-05. Historical evidence only, no new audio or experiments.

| Roles | Baseline and decision | Existing evidence | Targeted adaptation |
|---|---|---|---|
| quality/acoustic/production | REUSE_EXACT scoped measurements; ADAPT role mapping | EXP13/29/32/38; loudnorm, acoustic_quality, explicit features | P04 preserve LUFS/dBTP/LRA vs sample peak/crest, units and finite mask; do not derive causal mix interpretation; share PCM/FFT only equivalent parameters |
| beats | REUSE historical periodicity candidates; ADAPT native grid | EXP06/24; 70/140, 75/152 half/double ambiguity | P04 preserve independent periodicity vs beat-grid candidate; no forced tempo or meter |
| chords | REUSE CQT/chroma/HPSS mix/estimated accompaniment candidate methods; ADAPT conflict representation | EXP05/23/24: 58 more windows, 8 conflicts; historical 451/595 UNKNOWN; 32 development clips x3=96 candidate results, not labels | P04/P05 same source clock and interval coverage; no UNKNOWN=NO_CHORD or forced triad; retain conflict and abstention |
| pitch/notes/timbre/expression | REUSE existing YIN/explicit_features/vocal_runs; ADAPT typed role output | EXP07/21/29/32/36: historic out-of-range F0 frames and dual-ASR overlap not syllable truth | P05 mask invalid/unvoiced, native time mapping, separate measured F0/dynamics from performance interpretation; no inferred singer identity |
| sections/activity | REUSE stem_activity and recurrence candidate evidence; ADAPT local contrast and interval links | EXP08/04/36: 12 localizable multitrack changes, semantic disagreement | P04/P05 preserve candidate section boundaries/estimated activity, no forced chorus/instrument identity |

Actual code tempo_periodicity.py blob de7ced3666391966fa3a6c715976bce45bbc3426: channel-wise magnitude STFT, bounded 30 s blocks, log flux and autocorrelation peaks in 60–190 BPM; only five candidates and no beat/downbeat guarantee. Hence separate periodicity from event beat-grid authority.

Historical EXP29/32 and R29 shared-feature context: C/F array layout/thread precision may alter identity; 1 vs 16 thread difference 2.4e-7 historically observed; shared context not approved merely because same FFT family. R29 four whole-pipeline paired ratios 1.076/1.040/1.121/1.063, not additive or transferable to this new architecture. R02 returns component recipes, not combined runtime speedup; R04 actual composition later.

All 44 independent reference clips remain UNANNOTATED. CER/chord/beat/F0 accuracy not assessed, no model comparison from agreement. Beat This!, RMVPE, Basic Pitch, All-In-One, Chordino/BTC DEFER: no new weights or license admission, no demonstrated gap requiring them yet. Use retained baseline and predeclared R00 card; only targeted test after explicit missing consumer condition. Method: compare matching input/recipe/time grid, retain distinct evidence rather than average contradictory candidates. No new EXP. Checkpoint; exact retained payload/recipe and focused consumer witness validation still required.
