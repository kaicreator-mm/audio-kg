# R4.4 P01 independent source-free prototypes

## Scope and reuse
Two isolated callable functions, not registered ACUs or native task dispatch. `p02_p03_reused.py` is the unchanged prior sandbox P02/P03 module (#402/7651561072). No new dependencies besides prior NumPy/SciPy. Existing TD-PSOLA and FFmpeg routes remain independent. Exact repository-wide duplicate audit, runtime contracts, actual use and independent scoped acceptance remain outstanding. No project repository write or formal capability credit.

## A. Spectral pitch shift
- Reuse previous uniform phase vocoder then rational polyphase resampling (denominator <=256, Kaiser 8). Preserve exact source length (allow at most one sample of crop or edge padding). ±300 cents, mono normalized float32, 48k, 0.25–10s. Neutral identity, unresolved tiny ratio exact-copy abstention, conservative intermediate and final sample range guards. No true-peak guarantee or automatic level correction.
- 12/12 signed 2s sine-tone cases (110/220/440 Hz, ±100/300 cents) exact source length, maximum log spectral-peak measured error 0.12911 cents. A resampling-only comparator has different output durations: -15272 to +18163 frames, demonstrating the geometry requirement, not a matched quality comparison. No real singing, preservation of formants or perceptual quality demonstrated.
- Known impulse witness at 1s: -300 cents +253 frames (+5.27 ms), +300 cents -102 frames (-2.125 ms). Peak amplitudes changed; transient-sensitive material should use a qualified transient-aware route. No assumption that preserving global duration protects local timing.

## B. Narrowband phase modulation
- Hilbert analytic signal, explicit caller F0 (100–600 Hz), sinusoidal signed depth ≤60 cents, rate 3–8 Hz. ≥1s, 98% spectral concentration within ±20% of F0, IF/envelope guards, 20ms crossfades. Guards are heuristics, not certified voiced/monocomponent classifiers. Signed depth inverts the introduced LFO; it is not general vibrato removal. Endpoints preserved, but fade region not claimed free of interference or artifacts.
- 6/6 tone cases (110/220/440 Hz, 3/5/8 Hz, ±50 cents), maximum fitted signed depth error 0.004871 cents, maximum interior envelope relative RMS discrepancy 0.17262%; tests fit Hilbert instantaneous frequency on generated tones, not an independent natural annotation. Harmonic-rich proxy abstains byte-exact, noise and short support likewise abstain. This is a restricted expression-control primitive, not a general vocal editor. Do not promote to broad pitch-expression coverage from these narrow cases.

## Reproduction and decisions
Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0; CPU only, GPU 0. Run `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -v` and `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiment.py`. Evidence stores all 12+6 individual rows and five repeated 10s timings; RSS is whole experiment process, not isolated per route. 11/11 test methods PASS. P06/C03 historical #427/7624499457 requests stopping additional synthetic extensions absent new actual evidence; not repeated. No actual DEV, no production or natural quality, no execution authorization. No local agent task needed.
