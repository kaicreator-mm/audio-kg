# R8.1 cumulative algorithm test evidence and gap closure

Status: implementation supplement in response to Owner request for strict unit and actual tests. No DAG topology change, no historical task reopening or production qualification. Baseline integrated dc426fb64eea0823f0c4230f1c71e554a2d683ff; P05 first adaptation d1ecde140a731b7ef8c481504c5bf9d762369801; candidate tested 564205eebb91d3a243bbe4c894b55517855d496f.

## Test requirements for each selected implementation version

- L1: executable unit tests: normal input, formula/units/shape/clock, important failure/abstention and bounded resource cases.
- L2: independent known-answer calculation, analytical signal or independently labeled reference; extraction parity is regression evidence, not independent accuracy.
- L3: actual authorized relevant input or retained actual output where the algorithm only consumes that output; distinguish fresh execution, archive replay, synthetic PCM, independent musical truth and reference unavailable.
- L4: actual affected composition, shared intermediate, clock/validity/provenance and fallback, regression against relevant baseline.
- L5: typed output, semantic schema and exact readback by actual consumer when an artifact is delivered.
- Bind test code, implementation version/blob, input/label and recipe identity, environment, expected/observed values, denominators, cost and limits. Classify each level PASS, FAIL, LIMITED, NOT_RUN, NOT_ASSESSED or N/A with reasons; never turn absent labels into pass. No historical negative evidence overwrite. Reuse matching original receipts; rerun only changed implementations and meaningful gaps. No mandatory research rerun, no production grant from unit tests. For real-song recognition, report reference accuracy only with independent labels. Avoid low-value rare-case expansion.
- At R04 compare qualified combinations and check evidence gaps; at P08/S04/V01 validate consumer readback and actual song output. Require relevant L1-L5 for the selected scope, retain explicit PARTIAL for unavailable reference and nonselected algorithms.

## Initial evidence inventory (17 registered independent modules)

This is a registry/receipt review, not an exhaustive test-source or line/branch coverage audit. Listed evidence is limited to what was reported in the inspected historical records.

| Module | Prior evidence | Next material gap |
|---|---|---|
| separation | R01I module parity, synthetic reference metric, retained Demucs readback | independent clean-reference separation quality |
| rhythm | R02AI conditional route/parity, trigger counterexamples | independent route decision controls |
| harmony | R02AI synthetic parity and P04 candidate observations | known labeled chord reference and abstention |
| periodicity | R02AI shared features, P04 candidates | independent tempo/beat ambiguity controls |
| features | actual retained shared CQT/beat features | independent component checks, labeled rhythm/harmony where appropriate |
| structure | actual rule tests | new P05 multitrack known-answer and retained RMS composition (below); no labeled sections |
| pitch | R02BI synthetic 24/24 correct, 15/16 wrong injected candidates rejected; P05 actual 8s windows | changed shared frame version requalification, independent real labels |
| timbre | synthetic parity and real local descriptors, enhanced harmonic envelope failed | selected frame/rights/stability, preserve failure |
| resampling | numerical parity and P02 ledger regression | independent frequency, amplitude and alias tests, exact length |
| encoding | actual synthetic known bytes and S02 adapter | cumulative input/output and native-clock regression |
| waveform | actual synthetic/retained amplitude observations | independent RMS/peak checks where missing |
| alignment | actual sampled stereo reconstruction, zero lag in ten usable windows | known positive/negative shifts, independent stem quality not inferred |
| channel | opposite-phase control and two retained sources | preserve channel cancellation and scope |
| accompaniment | extracted legacy code, actual retained candidate windows | independent known harmony/abstention, no agreement-as-truth |
| recurrence | native mapping and two actual shared-chroma excerpts | independently known repeats/boundaries |
| acoustic_frames | independent known values and actual 20s NPZ readback | cumulative composition, not mastering truth |
| vocal_windows | two actual 8s sources, synthetic tone/silence/cancellation | candidate replacement version and source-bound requalification |

Historical registry state 104 records/24 roles/16 evaluations, 16 integrated and 1 active independent module; all cited registry evidence limited in scope. Do not infer complete testing or code-coverage percentages.

## P05 candidate tests since initial adaptation

| Candidate | Actual evidence | Outstanding |
|---|---|---|
| voiced_descriptor | 5/5 synthetic actual pYIN regression, #250/7448139982 | integrate and real song support validation |
| shared pitch and vocal_frames | 6/6 actual pYIN/compatibility/mapping, #250/7448185651 | affected version binding and real-song execution |
| vocal_contour | 6/6 known frame fixtures, #250/7448231877 | actual audio-to-event composition, note references |
| stem_energy | 7/7 known RMS, partial tail, 20dB contrast, single/multitrack, low signal, bad geometry, retained actual RMS composition | actual final adapter/schema and annotated arrangement boundaries if available |

Stem energy extracts the numeric method from song_assets/stem_activity.py (65a5995c58f4ee3995bf111517fdb79e8de66c29 is vocal_runs; stem_activity blob 72b02ab6fdf22acf3a8d4f329c1e5465ec41fed1). Reuses structure.py boundary_candidates unchanged. Candidate only, legacy source unchanged. Actual final transient CPU job job_01M94BNVHJ00HXYGDA14D3VMEW EXIT0, compileall PASS, 7/7 in 0.014s. Tested blobs stem_energy 1323e02a4f596479369ff7859b7cf419e37ee6cd; test 8f659503a8661bf101fb455f9aa7974a1eb04ebd; structure 23bf260e01ed4bdee217ce6bf65f15fa0082d2ac; actual archive 3cd36744a8c7c1c27eb3602b81c3bb87c0ed6827. Two retained eight-second source intervals, 64 one-second RMS rows, 16 four-second aggregates, seven selected track changes and two multitrack boundary candidates; no new PCM processing or section accuracy. Known stereo counts read from the two P03 exact delivery manifests, pinned by delivery SHA in test; no fresh manifest byte replay in final job. Earlier job job_01M94BJ98M00521B57NE8ETG3S passed but emitted file handle ResourceWarning; corrected test re-run job job_01M94BK7M900WWQA6ZVZCDFTMD and final job with ResourceWarning treated as error. Attempted full-manifest packaging exceeded input size before execution; compact pinned test used instead. No GPU/provider/CI, no empirical music-quality EXP or production grant.

## Execution priorities

1. P05 finish actual scoped integration, version pins, notes/energy/harmony consumer tests and NPZ/event readback; verify legacy extraction parity and candidate numerical controls.
2. Cumulative numerical gap tests for core deterministic PCM, clock, alignment, rhythm and harmony using exact current modules and independent controls. Avoid duplicate valid historical tests.
3. Use independently labeled authorized reference data for material music-recognition gaps; if unavailable, mark reference quality NOT_ASSESSED. Distinguish actual songs and labeled quality.
4. Run affected combination checks and cumulative regression before R04/P08 release; no test-only duplicate pipeline or second index. Track missing evidence in existing registry and receipts, not a parallel authority.

Existing active P05 Builder claim remains unchanged; supplement branch is not the authoritative active implementation. No changes to frozen task dependencies.

## Owner-confirmed implementation order: verification is implementation

Owner instruction: first complete material verification gaps, then resume feature implementation; verification is part of implementation, not a separate optional review. Before feature continuation, execute relevant missing L1/L2 controls, actual applicable L3/L4/L5 checks, and record material unresolved reference/authority constraints. Do not label implementation complete if its selected-scope tests are not run, failed, or lack necessary evidence. Preserve existing claim, frozen DAG topology, and negative results. Do not require production-quality labels for purely deterministic arithmetic, or make unavailable musical truth appear passed.

### Executed cumulative reference supplement, batch 1 and 2

Candidate source head 2c11b83612404363cc796bead94a85723e4b57b2. Actual local ChatGPT CPU Python, NumPy 2.3.5, SciPy 1.17.0, librosa 0.11.0; OpenBLAS thread count 1. Syntax compileall PASS. Batch 1 test_algorithm_reference_core.py blob 9d6be49bed0bea7289618ec9b9d03045a721d24c: 11/11 unittest PASS 0.244s. Batch 2 test_algorithm_reference_music.py blob 21a440a697f4d4be7ecf4c07e8dcf4d483b460ec: 8/8 unittest PASS 14.178s. Both exact executed test blobs read back from Git. No new algorithms in this slice. Core tests:
- PCM16 exact independently expected integer samples including ties-even, saturation and byte cap.
- Resampling 20 geometry/identity cases using rational independent rounding; 48kHz to 16kHz 440Hz passband relative RMS error 0.0007340354662601136 and 12kHz alias residual/reference RMS 0.000406085964644982, compared to analytic signals excluding edges; both under pre-test 0.01 bounds.
- Waveform RMS/peak and over-range, acoustic tail 17 samples, channel energy ratio 1/0/.5 and silence.
- Known signed stereo lags +13/-21 frames, silent channel exclusion; SI-SDR analytic 20dB with three scales and zero/perfect states; swapped stems perfectly reconstruct mixture but fail role reference.
- All 24 ideal triad chroma templates and silence/flat/empty abstentions; five rhythm routes/reasons; actual anti-phase stereo synthetic pulse PCM gives 120.030 BPM and 60.015 BPM candidates (ambiguity preserved), silence no candidate.
- Actual synthesized C major/minor accompaniment and known bass C; monophonic/silent abstention; actual CQT->C:maj; recurrence exact known repeated block and unusable gap; structure ranking/spacing/cap.
- Actual pYIN 110/220/440Hz within 40 cents and >=90% coverage plus known pitch diagnostic and silence. Analytic Hann-window impulse descriptor all 24 expected values; silent harmonic envelope None does not rehabilitate historically rejected enhancement. Legacy vocal_windows steady tone and cancellation; previous leading-silence defect remains in legacy and candidate replacement is not yet integrated.
- Actual synthesized 44.1kHz waveform -> resampling -> shared pYIN frames -> descriptor/contour -> native clock, notes MIDI57 and 69, observed analysis intervals [3328,15104) and [32768,47104), no bridging silence. These are candidate hop-cell intervals not annotated true note boundaries.

All 17 registered module names covered by these controls, with pitch tested at candidate changed blob rather than historical registered pitch@2; vocal_frames, voiced_descriptor and vocal_contour also exercised. No line/branch coverage estimate. Other original module blobs identical to fetched repository blobs:
encoding f5cca416a28372785a8e1c8aa9936b5e39092ec7; separation 7ba22ed8e289966bccf898d465f30d33f5e4b929; periodicity de7ced3666391966fa3a6c715976bce45bbc3426; rhythm 0482670501ee03943521a6acf8064b96cd337fc9; harmony 89838deccdbf6934ccbd18cf7457439ab98ca3c9; resampling d96eca083cd9f488d1d1aebdd499c725bfd4d4fd; alignment df935b0b49d43fee5b1f9b6dfaf3c3aabe00e6ee; waveform 0ed2d3de7bf71037b5381289f1ed1c04c693475d; acoustic_frames 58322a60a9a1f064857aaa533304deb3326233bf; channel 4f588475968c61fce026d21c648eb781efcdac7d; features 44a28f0e42cf32230380feccebdcf7f6012a341f; accompaniment 143183492193223139c75b863028404db50ac6ac; recurrence ecdbb723cf6f7ba94cea34b37233a922c483f1f7; structure 23bf260e01ed4bdee217ce6bf65f15fa0082d2ac; timbre 3cfab459cb49eb1f1d5eb78adaf0a3ff8f11ee9e; vocal_windows 4086774a4ce4a3033dd9332ec94fa1473e5434d7. Candidate pitch 962495e5316a2c63ff2fbb78abc7754473b31bd7; vocal_frames a66f37997c1fef628087fdc91a500775809a3c36; voiced_descriptor e4733314b87e55f1cd1a8a8be0726577c16890ae; vocal_contour 9a38221c9a5f8127396be1b136cc8ec986c1a79d. Exact local Git hashes checked against fetched/prior pinned files. Default aliyun-sg Python and inspected other project venv had no NumPy; used local CPU rather than modifying server. No GPU, CI, actual natural-song new execution, or production qualification.

Remaining verification before new feature work: actual authorized labeled reference evaluation for key music recognition/separation where available (not only ideal synthetic signals), retained-song P05 changed-recipe integration and native-clock event/NPZ semantic readback, affected cumulative regression and versioned capability/evidence binding. Existing limited historical actual-source receipts remain reusable for unchanged scope. No repeat of historical valid tests merely to enlarge counts. If independent reference unavailable, explicitly retain NOT_ASSESSED and limited eligibility; do not promote. Keep new feature implementation paused pending material test gaps or explicit scoped disposition; no new architecture review.
