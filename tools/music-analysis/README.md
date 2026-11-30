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

## Research-lead Skill and evidence triage (#198)

See [music-corpus-analysis](../../skills/music-corpus-analysis/SKILL.md).
The read-only `pilot_triage.py` is a candidate adapter scoped to the six-track
Myanmar dual-ASR receipt format. It produces private review queues from the
externally pinned evidence and matching report/DB artifacts. It is not an
inference runner, reference evaluator, or authority to dispatch additional
work. See the Skill's operator workflow for exact input contract.


R2: new cohorts use `verified_triage.py`, 1–50 distinct completed Myanmar
dual-ASR tracks, exact external runtime/profile/expected/DB pins and plan.
It regenerates both reports with full replay, checks every content's exact
stage set, and writes an atomic private report bundle. The historical
six-track adapter remains for reproducibility. See the Skill for CLI.


R3: the verified triage consumer now requires a quiescent sealed SQLite
main-file pin and no nonempty WAL/journal. It copies the externally pinned
bytes to immutable private scratch, verifies original file identity and
pins before publication, and writes a /2 snapshot-policy receipt. No
historical checkpoint/write. The exact-three Drive intake candidate
`intake_three.py` separately validates eight historical content exclusions
and observed provider ID/mtime/size pre/post intake; observed metadata is
not an immutable provider revision. Both require scoped review; see Skill.
