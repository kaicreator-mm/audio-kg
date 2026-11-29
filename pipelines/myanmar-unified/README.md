# Myanmar music unified processing pipeline — PREPARATION ONLY

Successor candidate to the acoustic and vocal/ASR pilots under Issue #155. No model pruning, training, public corpus transfer, claim admission, or GPU execution by preparation. Source archive only; preserve existing schedule and v0.1.0. Existing `acoustic.py` is the exact acoustic pilot source copied from commit `301407927943d69ade4e5e530c6abb80a136e06f` (`pipeline.py`). Original pilots remain independent reference implementations.

## Executable scope

- One refreshed private Rclone inventory, broad deterministic album sampling, one track download per invocation; 64 MiB / 600 s maximum; original byte SHA256, no raw audio export. Remote manifest identity based on path/size/mtime, not a Drive immutable content revision; verify source size and byte hash after download, refresh inventory before run. For strong revision binding, add provider revision/hash evidence before full acceptance.
- CPU: acoustic features (BPM/key/beat-grid candidates, chroma, frequency summaries, stereo/dynamic proxies), triad/chord windows, novelty/repetition boundary candidates, MFCC/chroma handcrafted descriptor. No verified note/chord/section labels.
- GPU: four estimated source categories via official HTDemucs; validate duration and hash. Existing isolated Demucs/Whisper root and receipt required, legacy trusted model pickle limitations remain. Separate subprocess for each GPU backend, no simultaneous model residency/no CPU fallback; explicit idle check, Volta FP16 kernel check, two prior-runner locks. Other projects must cooperate with ownership; idle checks are not an atomic global reservation.
- CPU after stems: estimated instrument-category energy, vocal YIN F0 curve with RMS gate, per-second pitch span, quantized note candidates, text/pitch chunk association. Not robust voiced detector, actual note-level/phoneme/syllable alignment, vibrato/slide/technique classifier or specific-instrument transcription. No source separation quality assurance until real listening/reference tests.
- ASR: selectable original Whisper large-v3 and original Omnilingual CTC 1B v2 in isolated environments; CTC 20 s non-overlap chunks, unconditioned, time spans refer to input chunks only. No hallucination/quality claims. Local asset cards use fixed model and tokenizer, subject to actual fairseq2 0.5.2 asset/API verification. No LLM Unlimited, BuzzASR or neural music embedding integration yet.
- Private SQLite stage cache keyed by source SHA, code and model/package identities, dependency/stem hashes. Failures record type and do not mark a complete plan. Successful stages reused; ephemeral stems/downloads may need regeneration after interruption. Raw files in private per-track temporary directory cleaned normally; abnormal termination can leave an orphan directory, review only pipeline-owned workspace. No cleanup of other projects.
- `aggregate.py`: explicit stage identity, unique-content rows, chord histogram and standardized KMeans on handcrafted descriptors, not style labels or generalized evidence. `evaluate.py`: explicit independent verified-reference content SHA list and per-track ASR stage identities, paired ASR codepoint CER with NFC and whitespace/punctuation normalization, no pseudo-label promotion; reference gaps explicit. Human references and actual source rights/selection isolation required. No public knowledge export.

## Prepare and run later

Prerequisite: rights, official checkpoint identity, GPU ownership and disk preflight. Use existing private roots, not shared project environments. CPU setup creates separate Python3.13 venv, installs pinned requirements and runs tests; GPU legacy `setup-gpu.sh` prepares Demucs and Whisper separately. Omnilingual candidate setup uses Python3.10, PyTorch/torchaudio 2.7.1 cu126, fairseq2 0.5.2 matching binary, exact upstream `81f51e224ce9e74b02cc2a3eaf21b2d91d743455`; verify actual sm70 kernel and model output. The official fairseq2 wheel matrix uses cu126/cu128 for this PyTorch version, not cu118; see https://github.com/facebookresearch/fairseq2#installing-on-linux and https://facebookresearch.github.io/fairseq2/stable/basics/assets.html. No V100 installation, checkpoint download or GPU test in this preparation. Full SHA256s for the two official Omnilingual assets must be independently recorded/approved before using setup (no invented upstream digest).

```
bash setup-cpu.sh "$HOME/audio-kg-mm-unified-runtime"
# separately, after review: bash setup-omni.sh "$HOME/audio-kg-mm-omni" MODEL_SHA256 TOKENIZER_SHA256
# CPU-only night pilot, explicit date in Asia/Yangon:
bash run-night.sh "$HOME/audio-kg-mm-unified-runtime" YYYY-MM-DD cpu --limit 5
# GPU synthetic gate after actual setup and exclusive GPU coordination (no real songs):
"$HOME/audio-kg-mm-unified-runtime/venv/bin/python" unified.py --root "$HOME/audio-kg-mm-unified-runtime" \
  --mode gpu --date YYYY-MM-DD --gpu-root "$HOME/audio-kg-mm-gpu-pilot-v1" \
  --omni-root "$HOME/audio-kg-mm-omni" --asr omni whisper --synthetic-smoke
# GPU pilot only after same-plan synthetic gate:
bash run-night.sh "$HOME/audio-kg-mm-unified-runtime" YYYY-MM-DD gpu \
  --gpu-root "$HOME/audio-kg-mm-gpu-pilot-v1" --omni-root "$HOME/audio-kg-mm-omni" \
  --asr omni whisper --limit 5
```

Synthetic smoke uses a separate temporary DB and requires real CUDA/model success; its exact-plan receipt is required before real GPU batch (not a quality test). Entry window 00:00–06:00 local; checked between stages, not guaranteed hard interruption mid-stage; each subprocess bounded. GPU runner is not automatically scheduled. Stop on disk free <12 GiB or busy/unknown GPU; 50-track maximum, default 5. Initial real GPU run needs preflight and five-track cap. The existing Gateway acoustic schedule remains separate and unmodified. Separate GPU roots are required. Model checkpoint hashes and transitive wheel lock / actual model compatibility still require qualification. No public file contains private titles, audio, lyrics, manifests, references or results.

## Remaining before full corpus and knowledge admission

Actual CUDA smoke and separation/transcription of real songs, comparison of original mixture and stems, independent reference CER, robust F0/notes, syllable/phoneme forced alignment, Myanmar linguistic analysis, chord/section/instrument accuracy, neural embeddings if justified, independent holdout, rights, cross-domain claim evidence and review. These are missing or candidate-only; do not mark them done from mock/synthetic tests. No ASR model training/pruning (deferred #156). The unified pipeline is a preparation artifact, not a frozen v0.2.0 contract or complete music knowledge construction.
