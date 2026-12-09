# Joint multi-F0 feasibility

From `pipelines/music-analysis`: `python -m unittest -v music_algorithms.test_vocal_multi_f0` and `python -m music_algorithms.evaluate_vocal_r3_multi_f0`.

`vocal_multi_f0.decode(frames)` consumes up to six pitch candidates with signed inclusion costs per frame, returns anonymous sets of zero to two pitches. `from_activations` converts harmonic NMF activations to heuristic costs. `evaluate_vocal_r3_multi_f0.routes(pcm)` composes existing STFT and NMF tools with three routes on common unpadded 16kHz clock (1024/256). The benchmark uses synthesized waveform mixtures and permutation-invariant 50-cent matching. No voice identity, confidence calibration, real multi-pitch ground truth, or M0TET equivalence. See MULTI-F0-FEASIBILITY-RESULT.json for actual source-host test and benchmark receipts, negative results and scope.
