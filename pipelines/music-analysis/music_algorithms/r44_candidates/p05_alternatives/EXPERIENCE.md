# Batch 13: five P05 alternatives

These are new isolated source-free research functions, not an independent C02 replay or an active ACU. All contracts use 48 kHz normalized mono float32, 0.25–10s. Explicit caller annotation is not evidence of correctness or source rights. Preserve input on refusal and never promote synthetic performance to natural quality.

| Function | Useful scope | Negative / refusal boundary |
|---|---|---|
| click_innovations | Sparse isolated curvature maxima; robust 31-sample median scale | Intentional impulse flagged at sample 20000. Not a click classifier; read-only evidence. |
| noise_profile_gate | Explicit same-source stationary noise-only interval, soft spectral ratio gate | Contaminated calibration attenuates desired tone (MSE .034299). Never infer noise-only from low energy. |
| local_quadratic_declip | Known shallow smooth clipping, four intact samples per side | Heavy clipping refused; short adjacent or edge runs unsupported; no wideband or true amplitude guarantee. |
| hermite_declick | Explicit 1–32-sample gap with smooth local endpoints | Wrong 32-sample annotation on clean 1kHz tone yields local MSE .019371. No automatic prediction quality guard. |
| ar_spectral_inpaint | Explicit bounded rectangle with coherent adjacent complex spectra | Noise fixture refuses; time-varying partials and wrong mask can harm; no STFT consistency guarantee. |

## Actual source-free tests and evidence

`TESTS.txt`: 16 test methods passed. `benchmark.py` prints a new evidence object without overwriting the historical one. `evidence.json`: 3 paired fixtures per algorithm, independent known synthetic clean signal for waveform MSE where applicable. Curvature 6/6 injected centers, no hits on three unmodified tones. Gate MSE improvement 9.045–9.441 dB. Quadratic declip 19.395–39.332 dB on extremely shallow clipping; unchanged unmasked samples. Hermite 45.353–80.313 dB against isolated eight-sample high-amplitude corruption; lower MSE than linear interpolation 3/3, not a natural quality score. Complex AR STFT 14.351–14.425 dB on stationary exact-bin tone dropouts, exact outside synthesis support. Comparisons are not matched cross-batch comparisons or historical C02 replay. Preserve negative results and denominators.

## Optimization

Cache quadratic fit/predict matrix by integer run length within one call; no audio-dependent state reused. `baseline_preopt.py` computes identical matrix on each run. Five interleaved 10s trials on 150Hz .81 peak signal clipped to .8: uncached median .297659737s, cached .089319333s (~3.33x), PCM delta zero. Entire benchmark process RSS 161072 KiB, not a memory improvement measurement. Actual CPython 3.13.5, NumPy 2.3.5, SciPy 1.17.0, CPU. Fixture-dependent speedup; cache not a production resource guard.

## Use-driven evolution

Compare defect evidence with existing plateau route rather than treating evidence as diagnosis. Prefer short smooth interpolation for shallow clipping or short clicks; retain projected and AR alternatives for independently admitted paired evaluation. Use ratio gate and Wiener independently with a known noise-only profile. Complex AR predicts coherent narrowband dynamics rather than bridging two spectral endpoints; refuse unreliable context. Do not infer wider applicability from these narrow fixtures. Exact duplicate audit, integration, source/rights, cancellation and actual-use qualification remain outside this package. No GPU, real material or independent C02 validation performed.
