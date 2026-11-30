# Bounded real-pilot operators (#180)

Separate candidates; no changes to #179's pinned producer or live receipts. Review before adoption. `resume_completed.py` requires exact #179 manifest, profile, plan, private manifest and expected source/content mapping. It replays completion bindings and runs one track per child invocation, checking database progress after every invocation. Only an uncaught prestart GPU idle exception with no progress may be retried, bounded to 0–5 additional attempts. Never retry a stage failure or bypass producer guards. The expected content mapping is verified at readback; it is not an immutable remote object lock before download. Existing per-track source hash checks and original receipt integrity remain in effect.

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
