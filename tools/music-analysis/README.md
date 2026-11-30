# R10 read-only completed-plan aggregation candidate (#178)

Scope: fixes selection for the exact R10 runtime and its original persisted observations, without changing producer bytes or old identities. Separate tool from the legacy single-stage selector. Exact R10 module manifest is pinned and every listed file is rehashed before import. An explicit source-ID list (private), exact plan ID, exact profile, and read-only DB are required; the caller must select the intended cohort. Completion source and context bindings, full historical replay, configuration, candidate schema and per-content payload identity are verified before deduplicating. No implicit inclusion of incomplete or unrelated tracks; no cross-plan migration. Local integrity is not a signature against coordinated database replacement.

```sh
python -B tools/music-analysis/aggregate_completed.py --runtime pipelines/music-analysis --db PRIVATE_DB --profile PRIVATE_PROFILE --plan EXACT_PLAN_SHA --sources PRIVATE_SOURCE_ID_ARRAY_JSON --out NEW_PRIVATE_REPORT --clusters 2
python -B tools/music-analysis/test_aggregate_synthetic.py --runtime pipelines/music-analysis
```

Private fixture regression uses `test_aggregate_completed.py` with the same runtime/DB/profile/plan/source arguments plus `--expected PRIVATE_EXPECTED_JSON` (independently recorded descriptor_tracks, chord_windows, unknown_windows). Never commit private inputs/reports. It is a bounded two-track real fixture test, not general corpus accuracy or population evidence.

UNKNOWN diagnostic partitions the current producer's explicit similarity and margin conditions; these are observations of the existing heuristic, not ground truth or a confidence calibration. Keep the thresholds unchanged pending an independently annotated music benchmark. A future candidate should compare harmonic/percussive separation, beat-adaptive windows, bass evidence and sequence consistency; report precision/recall/coverage and unknown abstentions separately, including out-of-vocabulary chords and culturally non-applicable Western assumptions. Two unannotated tracks cannot select an improved algorithm or admit knowledge. No clustering below three valid distinct descriptors, no inferred style labels, no real CER without independently verified reference text.

The candidate is not a release or approval. It is compatible with the exact original R10 runtime only; future runtime/overlay changes require separate qualification. GPU qualification and knowledge migration continue independently.

## Exploratory harmonic chroma spike (not a producer change)

Run with the approved runtime on PYTHONPATH: `python -B tools/music-analysis/harmony_spike.py`. Optional private `--mix --bass --other` inputs are required together. Uses fixed seeded synthetic triads with percussive interference, unchanged score/margin thresholds, and optional same-source retained private audio. Separately counts correct, wrong and abstained synthetic windows. Real results are coverage only, not accuracy. This simple fixture is development evidence, not an independent benchmark or adoption gate. No change to the existing producer, no automatic knowledge claims.
