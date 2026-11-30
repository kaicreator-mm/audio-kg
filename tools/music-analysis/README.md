# Bounded real-pilot operators (#180)

Separate candidates; no changes to #179's pinned producer or live receipts. Review before adoption. `resume_completed.py` requires an exact admitted pilot-candidate manifest, profile, plan, private manifest and expected source/content mapping. It replays completion bindings and runs one track per child invocation, checking database progress after every invocation. Only an uncaught prestart GPU idle exception with no progress may be retried, bounded to 0–5 additional attempts. Never retry a stage failure or bypass producer guards. The #184 successor passes byte SHA256 pins, expected mapping and exact plan into the child; the child verifies downloaded bytes before processing. Historical runtimes are verify-only. Original completion replay and post-readback checks remain in effect.

```sh
python -B tools/music-analysis/resume_completed.py --runtime PINNED_RUNTIME --root PRIVATE_RUN --profile PRIVATE_PROFILE --manifest PRIVATE_MANIFEST --expected PRIVATE_SOURCE_HASH_MAP --plan EXACT_PLAN --gpu-root GPU_ROOT --asr whisper --date LOCAL_DATE --verify-only
```

Remove `--verify-only` only for explicitly authorized bounded real execution after the exact-plan synthetic receipt exists. The runtime handles GPU lock and source/observation integrity. This operator additionally uses the shared manual lock; external projects still require resource coordination.

`prepare_runtime.py` defaults to verification only. An explicit `--prepare` may initialize/resume only its separately owned private setup root. Never use that mode on an existing unrelated pilot. For Whisper, require a separately qualified full Demucs SHA256 (the official filename provides only a short prefix, not independent full-hash authority). For Omni, require full model/tokenizer and official fairseq2/fairseq2n wheel hashes; no model deserialization in setup. Explicit CUDA wheel variants, pip 26.3, SoundFile and direct Fairseq2 variant address real deployment failures. Interrupted assets retain .part and are promoted only after full SHA256. Corrupt partial/existing files fail closed, not silently replaced.

```sh
python -B tools/music-analysis/prepare_runtime.py --root PRIVATE_EXISTING_GPU_ROOT --kind whisper
python -B tools/music-analysis/prepare_runtime.py --root PRIVATE_EXISTING_OMNI_ROOT --kind omni
(cd tools/music-analysis && python -B -m unittest -v test_prepare_runtime test_resume_completed)
```

Verification checks receipt/package/asset consistency and actual CPU import/audio I/O, not GPU execution or singing accuracy. Verification of an existing receipt is not independent supply-chain approval. Fresh setup is still a candidate until independently validated end-to-end on a new environment. No automatic knowledge admission or private data publication.

# Exact-manifest read-only completed-plan aggregation candidate (#178)

Scope: fixes selection for explicitly listed R10, #179 and stage-guard #180 runtime manifests and their own persisted observations, without changing producer bytes or old identities. Separate tool from the legacy single-stage selector. Exact runtime module manifest is pinned and every listed file is rehashed before import. An explicit source-ID list (private), exact plan ID, exact profile, and read-only DB are required; the caller must select the intended cohort. Completion source and context bindings, full historical replay, configuration, candidate schema and per-content payload identity are verified before deduplicating. No implicit inclusion of incomplete or unrelated tracks; no cross-plan migration. Local integrity is not a signature against coordinated database replacement.

```sh
python -B tools/music-analysis/aggregate_completed.py --runtime pipelines/music-analysis --db PRIVATE_DB --profile PRIVATE_PROFILE --plan EXACT_PLAN_SHA --sources PRIVATE_SOURCE_ID_ARRAY_JSON --out NEW_PRIVATE_REPORT --clusters 2
python -B tools/music-analysis/test_aggregate_synthetic.py --runtime pipelines/music-analysis
```

Private fixture regression uses `test_aggregate_completed.py` with the same runtime/DB/profile/plan/source arguments plus `--expected PRIVATE_EXPECTED_JSON` (independently recorded descriptor_tracks, chord_windows, unknown_windows). Never commit private inputs/reports. It is a bounded two-track real fixture test, not general corpus accuracy or population evidence.

UNKNOWN diagnostic partitions the current producer's explicit similarity and margin conditions; these are observations of the existing heuristic, not ground truth or a confidence calibration. Keep the thresholds unchanged pending an independently annotated music benchmark. A future candidate should compare harmonic/percussive separation, beat-adaptive windows, bass evidence and sequence consistency; report precision/recall/coverage and unknown abstentions separately, including out-of-vocabulary chords and culturally non-applicable Western assumptions. Two unannotated tracks cannot select an improved algorithm or admit knowledge. No clustering below three valid distinct descriptors, no inferred style labels, no real CER without independently verified reference text.

The candidate is not a release or approval. It is compatible only with its explicit manifest allowlist; future runtime/overlay changes require separate qualification. GPU qualification and knowledge migration continue independently.

## Exploratory harmonic chroma spike (not a producer change)

Run with the approved runtime on PYTHONPATH: `python -B tools/music-analysis/harmony_spike.py`. Optional private `--mix --bass --other` inputs are required together. Uses fixed seeded synthetic triads with percussive interference, unchanged score/margin thresholds, and optional same-source retained private audio. Separately counts correct, wrong and abstained synthetic windows. Real results are coverage only, not accuracy. This simple fixture is development evidence, not an independent benchmark or adoption gate. No change to the existing producer, no automatic knowledge claims.

## ASR quality diagnostics (#181)
The read-only diagnostic requires explicit expected source/content mapping, plan and profile; it replays each completion before reporting target-script evidence, repetition, nonempty span union and association semantics. No reference implies no CER; script coverage is not language ID or correctness. Use each plan with its own exact runtime. No lyrics or per-track private reports are committed.

#184 source binding: historical manifests are read-only; only the exact successor producer supports new controller execution, subject to independent admission. Do not reuse a historical run root.

## Local-first workflow (#193)

Private Linux source profile `source_kind=local`, `remote=localdisk:/absolute/MM/audio`.
Use `local_prepare.py` with exact runtime, profile SHA256, private output root,
date and a fresh output directory, action `inventory` for metadata only. Select
explicit 1–50 IDs from that frozen inventory; use action `select` with raw SHA256
pins for inventory, selected-ID JSON array, and known-content SHA256 array (empty
only when there truly are no prior contents). It creates an exact selected
manifest and expected content hash map; no model, decoder, network or audio
publication. A prior known content history must include earlier accepted hashes
to prevent cross-batch duplicates. No automatic selection/whole-corpus admission.
Use existing exact-plan synthetic smoke and controller for new GPU batches,
with a fresh root per selected plan/cohort, same common manual lock; CPU mode uses
unified.py with the same explicit input pins and limit. Local storage identity,
mount and ownership must be established externally; local metadata IDs are not
equivalent to prior Drive IDs. Link observations by verified content SHA, never
by path or title. Preserve old DBs as historical evidence. No rights proof from
hashes, no actual quality acceptance from technical completion.


For local execution, `local_plan.py` computes the exact plan from the pinned
profile and selected manifest/map (not a grant of authority). Supply `--mode cpu`
or `--mode gpu --asr whisper omni --gpu-root ... --omni-root ...`, raw SHA256
pins for `--profile`, `--manifest`, `--expected`, plus `--runtime`, private
`--root`, fresh `--out` and local `--date`. The output plan JSON holds the
configuration and input pins; its ID is the producer/controller expected plan.
Compute new plans for different modes/backends/cohorts and use distinct run
roots. The legacy `run-night.sh` is remote-only, not a local source runner.
