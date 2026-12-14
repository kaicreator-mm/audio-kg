# E07 — source-local section contrast, increment 01

Claim R46-G1-E07-531-01 #531/7696368407, reservation 543c90608ac50f7d7604ecdc4c5ef830040e2c3d. Base b9e7de938317a913fdcd771dcb20c0a062d27561. Tested head fcc5315b026a10a646edc0b263153fe5750e3b59, tree 855f9fcb98f070b1e179df11fe0313b2550dc217, source 686a31b95c19d233b3a436ae0265c910a2369c0b, tests a4229a743415c97b6164305081d2b8e6f2d86a5e.

| Attempt | Result | Experience |
|---|---|---|
| Prior E06 recovery | Actual 23/23 retained, documentation failure and recovery recorded #530/7696305383 | Finish interrupted claim before new work; do not rerun existing tests. |
| job_01M9T38N2M00Z3C0PYTP1TFB39 | Exact E07 open, E00 closed, new task branch absent | Independent task may proceed while E10 dispatch review pending. |
| job_01M9T39429000VK6KTZTWWVMFS | Historical expression/dynamics/spatial inventory exit0 | Inspect r45_expression 6c5aff14e64f51ac523614281f8e63d4b270d393 and mixcraft a84f72de89c65aa8d19fe0576e7163a70551f6c5; note-local descriptor and blockwise side guard do not directly provide section-wide bounded linked-gain fades. Defer spatial route, avoid silently equating those contracts. |
| Mounted Drive MM01 read-only actual observation | Original SHA 32a285915898b1c188d177fb919292ccc846bb709aa471bc9123308f6e594c0c; decoded native PCM f62a5ba626ce7db8ba5b45adf710bd227ebf72f964cd7b073341409e48b1c2dd, 7969792 stereo frames at 44100 Hz; 18 complete 10s windows, 31792-frame tail separate, elapsed .709039s, source hash unchanged | Real mix has little headroom in energetic regions. Fixed windows are not musical boundaries, repeated structure not hook truth. No default climax gain. |
| Implement section contrast | Source-bound generated 48k stereo context, explicit baseline/target, 100ms linked raised-cosine fades, ±1.5dB, original and protected bytes exact, same geometry, separate callback and matched inverse gain control, sample and 4x peak proxy guards | Common positive gain changes relative dynamics without copying melody/lyric/timing; no subjective claim. No real-route authority. |
| job_01M9T3DYT200H92H913GMMHWV7 | Actual CPU exit0, 9/9 in 1.081s, three exact blobs; Python3.12 NumPy2.3.5 SciPy1.17.0, temporary 51.6MB wheels cleaned | First attempt passed. Do not count prior unrelated tests. |
| test_actual | Baseline/target core -20 dBFS, contrast 0→1.250000001481dB, error 1.48e-9dB, inverse gain residual 7.43e-9, peak4x .1847688955, exact outside | Bound level change, measure matched control. |
| test_cut | -1.5dB contrast target met | Preserve option to reduce energy rather than boost climax. |
| test_unknown / test_rate / test_binding | UNKNOWN_SECTION_ROLE / SAMPLE_RATE / SOURCE_CLOCK | Repetition not section truth; enforce exact clock and source. |
| test_protection | PROTECTED_TARGET | Do not modify protected support. |
| test_headroom | HEADROOM, exact input rollback | Refuse unsafe boost, no implicit limiter or clipping. |
| test_authority | Injected RuntimeError -> AUTHORITY, exact input | Callback failures refuse. |
| test_neutral | NO_CHANGE, original bytes exact | No unnecessary render. |
| Gateway reconciliation | Latest100 since recovery cutoff job_01M9T35GA300AH3QNX7FVKG25F: four attributable jobs, one prior recorded, three new above; no newly identified omissions in bounded audit | Expired or unattributable history not certified complete. |

Actual MM01 10-second window measurements (start s, RMS dBFS, sample peak dBFS, crest dB, side/mid energy dB, uncentered stereo correlation):
```
0,-14.8521,-.6885,14.1636,-4.5808,.483445
10,-18.4135,-.8015,17.6119,-8.1049,.732587
20,-17.8963,-3.9195,13.9768,-10.2375,.827528
30,-16.1373,-.5012,15.6361,-10.755,.845010
40,-13.5564,-.4050,13.1514,-9.0145,.777241
50,-13.0134,-.2851,12.7283,-7.7387,.711873
60,-14.9838,-.7006,14.2832,-9.2835,.789008
70,-15.6572,-1.1778,14.4794,-10.2371,.827053
80,-14.4144,-.0494,14.3650,-10.2667,.828278
90,-13.0572,-.1433,12.9138,-8.1045,.732027
100,-12.8358,-.3236,12.5121,-7.9587,.724237
110,-12.5484,-.4156,12.1328,-8.4502,.750565
120,-13.3085,.0566,13.3651,-6.5385,.638728
130,-13.3114,-.2487,13.0627,-5.9410,.594209
140,-14.4298,-.2432,14.1866,-8.4684,.751013
150,-12.0963,-.0351,12.0612,-7.4556,.695425
160,-14.2341,-.3910,13.8430,-8.1692,.735708
170,-24.9221,-7.9418,16.9803,-7.5242,.700071
```
Method: local in-memory exact U00 FFmpeg native decode; no resampling or output PCM file. RMS over both channels, sample peak max abs, crest peak/RMS, mid/side=(L±R)/2 energy ratio, uncentered correlation dot product normalized by energy. MM01 actual native 44.1k mix remains outside generated 48k route. Sample peak at 120s is not true peak; prior full-track EBU +0.1dBTP inherited. No new download, GPU, actual audio edit, or public distribution.

Remaining E07: explicit repetition advisory and spatial/other candidate comparison within bounded scope; no hook/verse/chorus ground truth, no actual song derivative, no production claim. E10 dispatch delta remains pending. Formal 5/21 unchanged.

## Increment 02 — local stereo width and recurrence advisory
Claim #531/7696600935 R46-G1-E07-531-02; reservation 82a5a7056b8e72dd2801c8c04df938aed685a819. Tested head 7c070edc39d4e42ff4e78b187fc7e7b8d077571f, tree 91ec1f7a90471f456a3d24486e8ffd002df8a144; new source e6ac702dd0c0f137cc96bd1a419d16f7c0285ec2 and test b681e004b9542448ba98c49adce56ff229eaef4c. Reuse existing section validation and historical mid/side power-ratio concept, reject rather than introduce block gain jumps. Explicit source-bound 48k generated stereo, separate spatial route, bounded +/-1.5dB side amplitude relative to unchanged mid, 100ms fades, 100ms block normalized cross-power proxy >=.4 (not general Pearson correlation), exact protected/outside and endpoint bytes, peak4x proxy and inverse-side check. No inferred vocal stem, reverb or melody changes. Read-only recurrence descriptor: ten 1s Hann spectral frames per complete 10s window, seven octave bands 80..10240Hz, channel-mean FFT power, per-second mean-centered band dB, RMS feature difference, compare nonadjacent windows within one source. Threshold 2.5dB is exploratory, not calibrated hook truth; skip silent windows in implemented function. No edit authority.
| Attempt | Actual outcome / experience |
|---|---|
| Review/claim readback job_01M9T3Q5410000MS95BGEFC1BQ | Exact E07 task and E00 closed; E06/E10 reviews still pending. Reuse accepted source observations, continue independent work. |
| Local mounted MM01 probe and read-only exploratory script | Raw SHA 32a285915898b1c188d177fb919292ccc846bb709aa471bc9123308f6e594c0c, PCM f62a5ba626ce7db8ba5b45adf710bd227ebf72f964cd7b073341409e48b1c2dd, native 7969792 stereo frames at44100, decoder and probe match U00. Script SHA256 c5d146fba7eefdc477fb17c0494a943602bc0e81f3989f6eb6e874632cc90c83, elapsed .911593495s, 18 complete windows, 136 nonadjacent pairs, zero <=2.5dB. Best distances (dB,start seconds): 2.532308/40/130; 2.604523/100/150; 2.682483/40/90; 2.689839/50/100; 2.693414/100/130. Script uses same basic feature/distance as new advisory but does not use its clock or silence checks; separate exploratory measurement, not a full actual invocation of committed module. Original SHA unchanged. No new download or resampling. Negative result: do not tune threshold on the song or infer repeated chorus from feature resemblance. |
| New stereo and advisory implementation | Explicit dynamic/space route separation, source-clock and context reuse; retain mono sum, smooth side envelope and independent final controls, no automatic spatial boosting. |
| Actual job_01M9T3W4Z000KBQCC8EQT6KDGG | Exit0, 19/19 in 2.727s, five exact blobs; 9 section regression +10 new tests. CPU isolated Python3.12 NumPy2.3.5 SciPy1.17.0 temporary target cleaned; no GPU. First attempt passed. |
| test_actual (space) | +1.25dB requested, actual 1.250000031375139dB, mid error 3.725290298461914e-9, inverse side error 7.397621200506965e-9, min cross-power proxy .7856872937807609, peak4x .1757770677527777; exact outside. Bounded widening need not change mono sum; no listening-quality claim. |
| test_narrow | -1.5dB passes; narrower is also a valid creative candidate. |
| test_correlation / test_mono | CORRELATION_GUARD / UNOBSERVABLE_SPACE, no invented stereo or risky widening. |
| test_protection / test_clock | PROTECTED_TARGET / SOURCE_CLOCK, exact source and edit boundaries. |
| test_authority | Injected ordinary callback failure -> AUTHORITY, original exact. |
| test_repeat_not_section / test_separate_route | UNKNOWN_SECTION_ROLE / SEPARATE_DYNAMIC_ROUTE. No forced chorus or hidden linked gain. |
| test_recurrence | Generated 44.1k A-B-A, one nonadjacent pair 0/20s, distance zero, hook/alignment UNKNOWN, wrong clock refused; PCM unchanged. Generated fixture evidence only. |
| Prior nine affected tests | All pass, contrast and matched inverse gain metrics unchanged. |
| Bounded Gateway audit | Latest100 since previous test cutoff: three attributable jobs, one prior recorded and two current recorded; no newly identified omission. Local probe and actual observation included separately, expired/unattributable history not certified complete. |

Finite E07 engineering dispositions: local explicit dynamic contrast candidate, separate local spatial-width candidate, same-source recurrence advisory. Real section/Hook truth, melody/lyric or singer quality, general spectral/timbre enhancement, joint recipe selection and true-peak certification remain outside this bounded implementation. No real render, actual song derivative, formal adoption or GPU. Request cumulative scoped engineering disposition of these two increments, not broad musical-quality promotion. E10 dispatch review still pending. 
