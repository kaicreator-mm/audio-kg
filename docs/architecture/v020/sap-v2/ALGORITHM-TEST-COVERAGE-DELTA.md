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
