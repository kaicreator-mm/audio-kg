# Relative-energy split-band de-essing — batch 07

## Method and measured use

The 4.5–10 kHz centered 513-tap Kaiser FIR isolates a high-frequency component. Independent causal exponential power estimates of that component and its complementary residual drive a dual absolute/relative dB gate, followed by bounded attack/release gain reduction. Neutral or inactive controls return an exact copy. Invalid geometry or parameters raise; output-range refusal rolls back. No makeup, automatic normalization, true-peak assertion or natural speech classification.

Six fixed 48k mono synthetic two-tone pairs compare the same split, smoothing and gain law with the relative gate omitted. Three low-relative-band fixtures stayed sample-identical, while the absolute-only comparator reduced 6500 Hz by 2.908–4.545 dB. Three high-relative-band fixtures reduced 6500 Hz by 8.690–9.377 dB; 500 Hz changed at most 0.000036 dB. Absolute-only comparator cut all three by 12 dB; treatments are not attenuation- or loudness-matched. This does not establish superiority over the historical C01 event/dynamic routes. The independent projection score measures known synthetic carriers, not natural sibilance.

## Negative evidence / selection

A sustained 6500 Hz tone without a lower carrier triggers approximately 12 dB reduction despite no phonetic event. This is a known false positive for a phoneme-oriented interpretation, kept as a regression. Centered filter context is 256 samples each side; the single burst fixture happened to show zero pre-onset difference but this does not establish causality. Recovery residual RMS difference was .001804 over 2400 samples. Relative energy can protect bright mixed content with a dominant lower band, but cannot distinguish cymbals, breath, sibilance or musical intent. Choose only when relative-band attenuation is explicitly desired; require separate admitted event/reference evidence for real singing. No natural quality, streaming, stereo or hard cancellation claim.

Five 10-second synthetic burst renders: median .11621 s on the local pinned runtime, whole benchmark RSS 195580 KiB. No measured speedup claim; the cached bounded FIR and chunked scalar recurrence avoid unnecessary coefficient redesign and unbounded Python lists. 11 unit methods include analytic ballistics and injected range rollback. Retain comparator, exact evidence and all negatives. CPU only; no dispatch/registry/adoption authority.
