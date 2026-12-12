# Batch 27 — spatial, harmonic and repair candidates

All evidence is generated on CPU, 48 kHz normalized float32, with synthetic stationary and explicitly declared references. No actual-use permission, waveform-quality qualification or historical acceptance follows. Two observation primitives and eight processing primitives; panning, polarity and shelf are supporting operations, not new mandatory ACU closures.

| Route | Measured positive boundary | Negative / composition consequence |
|---|---|---|
| Cepstral F0 | 120/180/240 Hz harmonic stacks: maximum error 0.619 Hz, source PCM exact | Sparse tone refuses; even-only partials at nominal 120 Hz report 240.233 Hz. Central 8192-frame observation is not a track or verified note. |
| Explicit harmonic gains | Three stacks; requested -6/+3/0 dB, maximum absolute gain error <5e-8 dB | End-window coefficient disagreement refuses. Middle-only changes can be missed; not arbitrary vowel restoration or a general F0 estimator. |
| First-order allpass | 100/1000/8000 Hz steady magnitude changes <2e-7 dB | Phase delay 0.500005/0.500536/0.536737 frames for nominal DC 0.5; not exact wideband alignment. Zero initial state and cropped tail. |
| RMS envelope lag | Three shifts -2400/+1440/+5760 frames at 480-frame resolution recovered exactly | Flat envelopes refuse. A repeated envelope may be ambiguous; matching envelopes do not establish waveform phase or source identity. No PCM edit. |
| Equal-power pan | Three positions, channel squared-sum maximum error 7.45e-9 | Unscaled mono sum of center pan rises 3.0103 dB; downmix and peak policies must be explicit. Mono-to-stereo geometry. |
| Explicit polarity | Three known antiphase pairs restore mono signal; inversion round-trip exact | Applying to normal coherent stereo makes mono sum zero. No automatic polarity diagnosis. |
| Complementary shelf | Low shelf cuts at 100 Hz -2.837/-5.529/-10.039 dB; 8 kHz changes <0.014 dB | Finite-frequency response differs from asymptotic target, causal phase/startup behavior. Do not treat as a peaking filter. |
| Mid-side compressor | Three mid cuts 4.67–8.69 dB, protected low side level changes <3e-7 dB | Independent gains change stereo intent; rectangular 480-frame blocks can produce boundary steps. Not a limiter or streaming implementation. |
| Stereo covariance denoise | Three ideal common-mode target / antiphase interference cases: RMSE .03536–.14142 to 1.11e-9–5.23e-9 | Clean target as noise reference completely suppresses target. Stationary global covariance, no general separation or natural audio claim. No P06 extension. |
| Explicit median click | Three 1-sample injected impulses at symmetric zero-crossings restored to numerical precision, outside samples exact | High-frequency context refuses; wrong clean 3-sample mask changes PCM by .002589. Not a detector or arbitrary gap renderer. |

Composition: covariance denoise → mid-side compression, comparing to clean audio with the same compressor. The direct noisy compressed comparator RMSE .13086947 becomes 3.6921e-9, 48000 stereo frames, minimum mid gain .5732 confirms non-neutral compression. Ideal orthogonal source geometry, not equal-quality comparison on natural audio. Verify reference rights, independence, geometry, intermediate states, final peak and final stereo/downmix behavior in any separately admitted use.

Performance: same-law scalar vs vectorized Mid-Side block-gain kernel, 480000 stereo frames / 480 block, seven interleaved trials. Median 29.8378 → 12.1601 ms (~2.45x); output and gain max difference 0, including partial-block equivalence tests. Kernel-only speedup, not end-to-end runtime or memory improvement. Peak RSS of combined benchmark 191504 KiB. Preserve original scalar comparator in `baseline_preopt.py`; see `evidence.json` and `benchmark.py` for exact raw trials and fixtures. Initial 20/20 tests; final 22/22 includes kernel equivalence and zero-noise refusal. CPython 3.13.5, NumPy 2.3.5, SciPy 1.17.0. No GPU or local agent.
