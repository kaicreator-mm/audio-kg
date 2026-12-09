# R01 CPU feasibility tools

Run from `pipelines/music-analysis` with NumPy 2.3.5 (SciPy 1.17.0 used for retained smoke resampling):

```sh
python -m unittest -v music_algorithms.test_vocal_tf_nmf music_algorithms.test_vocal_r3_research_controls
python -m music_algorithms.evaluate_vocal_r3_cpu
```

`vocal_tf.analyze(pcm)` returns unpadded 16 kHz STFT, time/frequency reassignment coordinates, frequency-only power reassignment and centered complex squeezing; uncentered output is a rejected comparator. `vocal_harmonic_nmf.fit(abs(stft), candidate_hz)` returns nonnegative magnitude activations, relative reconstruction error, candidates. No source identity, selected F0, waveform reconstruction, or inverse SST. Known-answer runner contains 76 cases (27 TF +9 NMF +36 phase +4 cepstrum), deterministic seed; phase/cepstrum are new runner cases not identical to original R3 prototype seed. Real smoke source-local exact prior retained stem arrays; neither sources nor labels are independent. See CPU-FEASIBILITY-RESULT.json. R01 inventory remains open; no R04/R07 formal dispatch or closure.
