# R3.1 real-reference execution handoff

Purpose: complete the previously pending E08-04/13 actual source replay for X33/X35/X36, in one existing CPU separation pass. Use existing authorized source worker only, not relay compute; do not bypass any execution restriction. This task does not grant access or require any new upload/download/provider call. No automatic retry, no new persistent PCM. Existing exact baseline clips and role hashes must match, otherwise stop and report failure, not a new result.

Run on the user's already authorized source execution environment after normal access is restored. Check out the exact reviewed implementation commit in an isolated worktree. Preserve all existing runtime data. From repo root:

```bash
W="$HOME/audio-kg-full-two-r10/operator/sap-t05-runtime-2eeed70"
D="$W/v02-r3-cpu-models-376-7546381358"
P="$PWD/pipelines/music-analysis"
export PYTHONPATH="$P/song_assets:$P"
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
"$D/venv/bin/python" -B -m unittest -v test_v02_r31_reference_observer
"$D/venv/bin/python" -B -m evaluate_v02_r31_acoustic_reference "$W" "$D/r31-acoustic-reference-actual.json"
```

Verify the exact HEAD/TREE and result digest, source and original PCM hashes, 04/13 four original intervals and eight role hashes, one Demucs CPU load, no persistent scratch, 8 role arrays, 80 planned fixed groups (10 per 8s role) with all unknown states and 5120 tail samples per role. Score only available diagnostics. Record each role's coverage, half difference and leave-one-out denominator, sensitivity and mixture residual; never treat any as separation or F0 truth. Mixture projection results concern waveform perturbation; no claim of improved timbre. Report exact failure if any, resource/CPU/wall and retained receipt. No raw PCM returned to chat. Do not close C03/D01/D02 or adopt new strategy on a successful run alone. Independent evaluation and actual natural reference still required.

New local adapter/quality import tested only; source orchestrator not executed. Use the original source runner's verified pins and cleanup. After source witness, append evidence to X33/X35/X36/X37 rather than adding duplicate rules.
