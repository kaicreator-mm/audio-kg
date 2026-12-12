# FOCUSED-01 — actual use and composition lab, pass 1

Exact candidate baseline `d2afcfad3b3df34c0ca7cf08fde71778d836cb07`, 248 existing candidates. No new candidate is counted. The three fixed recipes generate music-like PCM locally, call exact previously implemented routes across folders and record the whole experiment in `RESULTS.json`. They do not read any user audio, dispatch ACUs, access external models, register capabilities, or authorize natural-audio use. Quality remains NOT_ASSESSED. No source/rights/runner or active DAG change. Existing canonical EXP and frozen 168-candidate EX successor remain unchanged.

## Reuse entry points

From `r44_candidates/`, on the pinned CPU runtime and single numeric threads:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python use_lab/workflows.py verify
python use_lab/workflow_index.py list
python use_lab/workflow_index.py query repair
python use_lab/workflow_index.py query vocal
python use_lab/workflow_index.py query mix
python run_tests.py --batch 6
```

`workflows.py run` prints a fresh local receipt to stdout; save as a new file, never overwrite prior evidence in ordinary use. `verify` reproduces the exact original metadata/PCM hashes and values in the pinned environment, excluding timing. The fixed fixture recipe is executable and not an arbitrary file/parameter execution service. `Lab.chain` links explicit existing callables, normalizes their result contracts, fingerprints PCM and parameters (arrays by bytes, shape and dtype), validates output geometry and exact identity/refusal, detects input/reference mutations, and stops a branch on non-success. All routes and underlying source blobs are already in the exact candidate association index. There is no silent fallback and no authority inference from a successful render. `workflow_index.py query` is a read-only, evidence-bound advisory entry point; rejects stale baseline/recipe/catalog pins. It returns the three measured cases, conditions and counterexamples, not a ranked global winner. Later catalog changes may require an explicit reviewed successor; preserve this receipt and do not silently regenerate it as historical proof.

## Measured scope

Three 48 kHz mono 48,000-frame fixtures in each workline (9 total); 92 actual calls, 13 distinct existing routes, 83 RENDERED and 9 ABSTAIN. The negative branches stop rather than continue into EQ, compression or dither. Each synthetic reference, algorithm input/output, settings, source entry and result are bound in the receipt. Tone and source trajectories are generated independently of the pitch renderer (closed-form discrete linear chirp). Controls use identical intended downstream EQ or final peak ceiling, and report the absolute retained/lost content. These are mathematically favorable generated examples, not statistical/natural-song generalization.

| Recipe | Compared paths | Finding | Required boundary |
|---|---|---|---|
| Repair | inverse only; inverse→harmonic AM / matrix pencil / short-gap PCHIP→EQ; AM gap→inverse | Three 24/64/128-frame gaps: inverse-only whole RMSE .00636–.00914, inverse→AM 5.12–5.73e-9; reverse .000293–.000368; matched clean-EQ RMSE 5.30–5.83e-9 | Known nonsaturated transfer and valid context. PCHIP supports <=32 frames, not attempted on 64/128. Hidden wanted content cannot be inferred. |
| Vocal | two voiced spans corrected; deess→compression, reverse, compression only | Analytic pitch-target interior RMSE .208–.216→5.96–6.02e-9; generated unvoiced burst unchanged by pitch. Burst attenuation 14.03–14.10dB (deess first), 13.67–13.69dB (reverse), 4.68–4.71dB (compress only). Voiced RMS nearly identical between two orders. | Explicit target and voiced span, no note inference or phonetic correctness claim; fades excluded from target score, desired high-band transients may be altered. |
| Mix/master | budget only vs carve→budget, each with local over-sampled or global scalar headroom→TPDF | On same peak-budget .45 and final finite-grid target .4, nonoverlap 3kHz component increases about 35.8–36.2% with carve. All 12 final 16x-grid peaks <=.4. | Final absolute background still much lower than original .20. Global and local render peaks differ; no loudness-matched aesthetic superiority. Recheck after quantization. |

`PERFORMANCE.json` measures two actual mastering branches with identical output: repeat carve+mix for each tail vs share the common prefix once, 7 interleaved paired trials, median .145314→.135681s (~1.071x), exact PCM equality. Prefix calls 4→2; small total improvement because the limit/quantize tails dominate. Timing excludes receipts and independent output meter, not whole application throughput. Only reuse the same in-memory immutable prefix in one comparison. Do not reuse across changed sources/settings/implementation or introduce unbounded cache.

## Experience delta

Six actual queries to the existing EX successor are preserved in `EX-QUERY.json`; absent context remains unknown, new candidates are read from the live candidate catalog. Three scoped composition experience entries in `PATTERNS.json` are directly linked to the actual call indices and receipt SHA. `QUERY-USE.json` is one actual consumption result, not a synthetic placeholder. The old EX ledger is not edited. The new recipes complement rather than replace the earlier ten historical combination patterns.

Retain `INITIAL-ERROR.txt`: initial recipe tried 128-frame PCHIP against its actual 32-frame limit, rejected by candidate input bounds. Corrected by explicit length strata and applicability, not loosening the algorithm. Unknown harmonic target refuses, hidden high-band loss .0485–.0495 local RMSE remains; exterior matches before EQ but is modified by downstream EQ. Deliberately noisy voiced span and overbudget foreground each refuse; do not continue downstream. A future natural-audio pipeline must additionally resolve rights/admission, actual F0/defect/role observations, independent reference or perceptual criteria, source-clock protection, and the existing ACU execution contract. This implementation does not resolve P06 historical stop or formal DAG activation.

## Use pass 2 — constrained alternatives and protected composition

See [SELECTION-EXPERIENCE.md](SELECTION-EXPERIENCE.md). `selection.py verify` replays 13 generated scenarios; `selection_index.py query repair|vocal|mix` gives evidence-bound rules, measured alternatives and explicit no-feasible cases. Held-out repair selection avoids rendering unused alternatives; explicit support blending protects the actual final PCM; mix selection enforces both peak and retention. This is still a fixed local generated-fixture research harness, not a production dispatcher. No new candidate IDs.

## Pass 3: quality and bounded gain budgets

Run `python quality.py verify` and `python -m unittest -v test_quality` from this folder. `quality_index.py query budget|near-gap|fade` provides advisory evidence. [QUALITY-EXPERIENCE.md](QUALITY-EXPERIENCE.md) records both trade-offs and negative results; compare contracts separately. `quality_benchmark.py` measures shared preprocessing only. Built-in fixtures, no actual song dispatcher.

## Use pass 4 — time-varying mix budget

`temporal_budget.py run|verify` compares constant and bounded piecewise-linear band gains on six generated scenes. `temporal_index.py query temporal-budget|shared-preparation` exposes actual retention, modulation costs and exact shared-preparation evidence. Use the constant route when strict modulation protection is required; no universal winner. See `TEMPORAL-EXPERIENCE.md`. This remains an isolated generated-fixture lab, not a real-source dispatcher.

## Use pass 5 — guarded pitch and envelope compensation

`python vocal_timbre.py run|verify` uses six generated two-note phrases and compares pitch-only with explicit model-based local compensation. `vocal_timbre_index.py query pitch-envelope|support|shared-profile` returns evidence-bound advice, not execution authority. See [VOCAL-TIMBRE-EXPERIENCE.md](VOCAL-TIMBRE-EXPERIENCE.md). Known stationary harmonic/AR model only; mismatch, gain cap and pitch refusal remain explicit. `vocal_timbre_benchmark.py` measures shared observed-window design, not a full pipeline. No natural-song processing or new catalog candidate IDs.

## Use pass 6 — nonuniform transient anchors

`timing.py run|verify` exercises seven generated scenes, comparing the existing WSOLA gap helper and phase vocoder on explicit nonuniform target maps, including exact core preservation, atomic refusal and adaptive fade selection. `timing_index.py query nonuniform-anchors|unmarked-event|shared-center-profile` reads scoped evidence; see [TIMING-EXPERIENCE.md](TIMING-EXPERIENCE.md). `timing_benchmark.py` compares scoring-only shared profiles. No new catalog IDs, inferred anchors or real-source dispatch.

## Use pass 7 — cross-stage timing and local vocal processing

`cross_stage.py run|verify` executes eight generated cross-stage fixtures and an explicit wrong-observation control. Use exact source translation only within copied equal-length gaps; independently supplied output-clock observations are required in changed gaps. Protect the mapped timing cores and validate the final PCM. A timing-only diagnostic rollback is not a selected final artifact. `cross_stage_index.py query output-clock|atomic-protection|shared-timing-prefix` exposes three evidence-bound rules. See [CROSS-STAGE-EXPERIENCE.md](CROSS-STAGE-EXPERIENCE.md). No real-source dispatcher or new candidate IDs.

## Use pass 8 — causal block-state composition

See `use_lab/BLOCK-EXPERIENCE.md` (inside `use_lab`, `BLOCK-EXPERIENCE.md`). From `use_lab`, `python block_chain.py verify`, `python -m unittest -v test_block_chain test_block_index` and `python block_index.py query continuous-state` replay the bounded generated-fixture work. Carry SOS, compressor envelope and causal IR history across blocks; preserve stage dtype, refuse the whole result on late range failure. This is mono in-memory research composition, not a production streaming/file API or real-source dispatch. No new catalog candidates.

## Use pass 9 — linked stereo and faster envelope recurrence

`linked_block.py run|verify` exercises four generated fixtures, including a 12-second stereo clip. `linked_index.py query linked-stereo|optional-jit|stereo-rollback` exposes [LINKED-EXPERIENCE.md](LINKED-EXPERIENCE.md). The explicit optional JIT requires the receipt's available Numba/llvmlite versions; scalar remains usable without JIT. Warm and first-call costs are separate. This is still an in-memory source-free research lab; no actual-source dispatcher.

## Use pass 10 — bounded generated WAV streaming

`python file_chain.py run|verify` executes generated file fixtures only. `python -m unittest -v test_file_chain test_file_index` tests exact same-partition parity, staged no-overwrite publication and cooperative refusal. `python file_index.py query file-state|staged-publication|file-memory` retrieves evidence; `file_benchmark.py` measures fresh-process RSS and file I/O. See [FILE-EXPERIENCE.md](FILE-EXPERIENCE.md). Preinstalled SoundFile, float WAV only; not real-source admission, durable publication/cancellation or arbitrary decoder. No new candidate IDs.
