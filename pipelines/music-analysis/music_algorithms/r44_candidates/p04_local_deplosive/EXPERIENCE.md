# P04 explicit-span local low-frequency attenuation

## Method and use boundary
Caller-supplied event intervals; centered 1025-tap Kaiser low-pass correction with 240-frame cosine fades. Subtract only the requested low-frequency fraction inside each interval. No plosive detection, phonetic inference, normalization or production authority. Compare to full-buffer same-law correction and global low-frequency cut, not a matched historic C01 replay. A trusted event span is necessary; exact external support is not proof of natural sound quality. Invalid geometry raises; range failure rolls back all edits. Requires 512 frames of surrounding context; not causal/streaming or true-peak qualified.

## Evidence
6 fixed source-free paired signals (40/60/100Hz, two burst amplitudes, 600Hz carrier). In-span low-frequency attenuation 11.4208–11.9956 dB; protected 600Hz absolute change <=0.000057 dB; outside spans bit-exact 6/6. Global same-law correction also attenuates the outside bass by 11.42–12.00dB. A deliberately incorrect event interval attenuates legitimate 60Hz bass by 11.9952dB: retain as a regression and require independent event evidence. In-span bass and plosive components at the same frequency cannot be separated by this filter.

Local valid-mode FFT convolution on each context-padded span vs same-law full-buffer FFT: 10s synthetic mono, three 100ms events, 7 interleaved runs, median 47.8254ms -> 3.22756ms, max PCM delta 1.145e-16. Whole benchmark RSS 194288KiB, not a measured memory reduction. Sparse-event speed only; dense spans may reverse advantage. No measured natural performance or historical comparator superiority. 11 new tests including exact support, endpoint equality, synthetic target/protected carrier, optimization agreement, invalid inputs, injected atomic range failure and wrong-span negative. CPU only, pinned local runtime recorded in evidence.json.

## Experience
Use explicit local event coordinates and correction-only rendering to preserve unrelated samples. Compare same-law computation before claiming optimization; evaluate event validity separately from processing. Preserve false-positive bass suppression and centered support limitations; no autonomous plosive detection. No real source, actual DEV, active ACU registration, independent acceptance, or DAG activation.
