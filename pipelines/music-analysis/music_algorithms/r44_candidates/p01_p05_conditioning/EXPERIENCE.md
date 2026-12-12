# Batch 18: observations and conditioning

Five separate callable functions, of which two are read-only diagnostics. All synthetic, CPU, 48 kHz mono float32, no active ACU or real source processing. Do not confuse support units with required-unit closure. P06 historical stop remains.

- Harmonic sieve scores supplied hypotheses against spectral peaks, requiring at least two coprime detected partials. Three explicit F0 cases with missing first partial recover 110/220/330 Hz. This is candidate selection, not continuous pitch estimation or pitch rendering. Pure tones abstain; even-only nominal 220 Hz can appear as 440 Hz (retained negative).
- GCC-PHAT uses relative phase and a peak/runner-up guard (plus absolute peak threshold); four known integer shifts ±17/±120 frames produce exact common interior, not recoverable edges. Periodic and unrelated reference cases abstain in tests; guard is heuristic, not a general match proof.
- Gated RMS: active 20ms blocks determine uniform level; half-silent tone examples reach -20 dBFS with caps. Ungated RMS would add ~3.01 dB more. Sample peak ceiling is not a truepeak guarantee; partial tail ignored in estimate. No LUFS qualification.
- DC blocker: causal first-order difference with initial-state correction. Three offsets ±.15/.05 residual below 1e-9 in settled half, 500Hz carrier change ~+.00241 dB. A 2Hz wanted component loses ~14.14 dB at 10Hz cutoff; startup and initial state matter.
- Zero-run diagnosis: two internal spans exact; leading/trailing silence omitted by design, intentional internal silence cannot be distinguished. Boolean transition kernel avoids padded int8 difference allocation. 32 randomized and two constant-array equivalence checks, timing is kernel-only not end-to-end. Full evidence in `evidence.json`.
- Composition: DC blocker then gated RMS on deterministic noise plus DC gives mean .000153 from .10031 and RMS -24 dBFS, unchanged frame count. Not a claim about real song quality.

Run `python -m unittest -v test_conditioning` and `python benchmark.py` in this folder with pinned dependencies. Preserve original evidence; replay into a new destination. No automatic adoption; actual source qualification, historical duplicate audit and independent integration still required.
