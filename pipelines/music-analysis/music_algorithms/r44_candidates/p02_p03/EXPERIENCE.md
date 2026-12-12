# R4.4 P02/P03 source-free candidates

Scope: independent offline prototypes, not registered ACUs, not active R4.4 task execution. Historical B02 LPC and B03 WSOLA remain unchanged (#423/7604211206, #424/7598486811). Exact repository-wide duplicate audit and ACU adapter integration remain pending. No real song, GPU, new material, or quality/adoption authority.

## P02: cepstral envelope warp
- Reuse scipy Welch/FFT; low-quefrency tapered real cepstrum estimates the broad spectral envelope; explicit ratio and F0; bounded magnitude correction, unchanged FFT phase before edge crossfade. No inferred F0, no independent natural phoneme/voice-identity assessment. Whole-span stationary voiced candidate, not individual formant control.
- 8/8 signed shifts of synthetic vowel-like harmonic spectra moved the 400–1100 Hz power centroid in the intended direction, 46.91–99.05 Hz absolute. This is a proxy, not an independently measured F1 displacement. Strongest harmonic may change with the envelope; do not mistake it for F0.
- Silence and low-periodicity noise abstain with exact source copy. Periodicity gate is not a voiced/nonvoiced classifier; dynamic, polyphonic and uncertain spans remain outside the tested scope. Gain limited to ±9 dB, high-frequency fade, 10 ms endpoint crossfade; sample-range guard, not a true-peak guarantee.
- Applicability: explicit broad timbre shift on stationary voiced material. LPC better suited to specific pole/individual formant targets; compare both on admitted material later, no superiority or duplication claim.

## P03: phase vocoder
- scipy FFT, Hann 2048-frame window, hop 256, phase accumulator, normalized overlap-add, stretch 0.8–1.25. 6/6 steady-tone cases achieved exact rounded output length; maximum measured spectral-peak error 0.09034 Hz. No real timing/phoneme quality claim.
- Negative impulse witnesses: factor .8: expected 19200, observed 19456 (+256 frames = 5.33 ms); factor 1.25: expected 30000, observed 29888 (-112 frames = -2.33 ms). Retain the existing WSOLA/transient-aware route for transient-sensitive material. Do not register as transient-preserving or multi-anchor algorithm; these are not scored as successful timing events.
- Replace complex exp/angle phase wrapping with modular arithmetic. 5 interleaved repeated 10-second synthetic renders in the same process: median 0.344936 -> 0.293143 s, approximately 15.0% lower wall time, max PCM difference 1.49e-8. Whole experiment peak RSS 233776 KiB, not isolated per route. Pre-optimization code supplied for reproducibility. Do not interpret as production throughput.

## Reproduce
Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0. Run `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m unittest -v` and `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiment.py`. 10/10 unit methods passed including an explicit known negative regression. Both APIs accept bounded mono normalized float32 at 48 kHz, 0.25–10 s. Output length on abstention equals source length; callers must honor status. Sample-rate conversion, multichannel, streaming, cancellation integration and natural material testing are not qualified. No automatic fallback or adoption.
