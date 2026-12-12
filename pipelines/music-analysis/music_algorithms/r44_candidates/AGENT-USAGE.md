# LLM / Agent candidate usage contract

## Discover and choose

Read `CAPABILITIES.json` or invoke `python candidate_catalog.py list` from this directory; use `describe <id>` for a candidate. Treat the index as data, not executable authority. Match the **required unit**, input geometry, source availability and documented failure boundaries before proposing a route. Do not select a global winner from synthetic evidence. The exact historical L1 implementations and current official ACU registry remain the source of accepted capabilities.

- P01 pitch shift: propose spectral route for stationary pitch changes at fixed duration; prefer an admitted transient/formant-preserving route when those properties matter. Hilbert expression is only a monocomponent control primitive; never claim general singing correction.
- P02 envelope warp: propose broad timbre adjustment, not specific formant target accuracy; LPC remains a distinct candidate.
- P03 phase vocoder: propose stationary pitch-preserving time stretch; prefer admitted WSOLA for sensitive transients. Do not call it multi-anchor or transient-protecting.
- P04 FIR EQ: propose offline linear-phase magnitude shaping when boundary context and pre-ringing are acceptable; use IIR for latency-sensitive work.
- P04 peak compressor: propose transient-sensitive peak control, not true-peak limiting; RMS is a separate average-level route. Check recovery attenuation and gain matching.

- P04 spectral dynamic EQ: propose offline frequency-selective attenuation when intermittent band energy exceeds threshold. Do not choose it for strict causal/transient protection: centered frames can pre-attenuate. Historical complementary FIR route remains distinct.

## Invocation patterns (only synthetic local examples)

The original modules have local imports. Run examples from the named folder in isolated Python processes. Do not send real audio or infer any source rights from these examples. Explicit float32 48k input only; no implicit resampling or normalization.

```python
# p01/
import numpy as np
from pitch import pitch_shift, expression_modulate
x = (0.2 * np.sin(2*np.pi*220*np.arange(96000)/48000)).astype(np.float32)
r = pitch_shift(x, cents=100)
v = expression_modulate(x, f0_hz=220, depth_cents=30, rate_hz=5)
assert r.audio.shape == x.shape
print(r.status, r.reason, v.status, v.reason)
```

```python
# p02_p03/
import numpy as np
from algorithms import cepstral_formant, phase_vocoder
x = (0.2*np.sin(2*np.pi*120*np.arange(96000)/48000)).astype(np.float32)
a = cepstral_formant(x, ratio=1.05, f0_hz=120)
b = phase_vocoder(x, stretch=1.1)
print(a.status, b.status, len(b.audio))
```

```python
# p04_fir_eq/
import numpy as np
from r44_fir_eq import Band, render
x = (0.1*np.sin(2*np.pi*1000*np.arange(48000)/48000)).astype(np.float32)
y, receipt = render(x, [Band(hz=1000, q=1, gain_db=3)], rate=48000)
print(receipt)
```

```python
# p04_peak_compressor/
import numpy as np
from r44_peak_compressor import Settings, compress
x = (0.4*np.sin(2*np.pi*440*np.arange(48000)/48000)).astype(np.float32)
y, receipt = compress(x, sample_rate=48000, settings=Settings(threshold_db=-18, ratio=4))
print(receipt)
```

```python
# p04_spectral_dynamic_eq/
import numpy as np
from spectral_dynamic_eq import Settings, render
x = (0.3*np.sin(2*np.pi*3000*np.arange(48000)/48000)).astype(np.float32)
y, receipt = render(x, Settings(center_hz=3000, threshold_db=-24))
print(receipt)
```

```python
# p03_anchored_pv/ (source-free example, explicit anchor)
import numpy as np
from anchored_pv import render
x = np.zeros(144000, np.float32)
x[36000] = 0.7
result = render(x, 1.1, [36000])
assert result.status == 'RENDERED'
print(result.anchors, len(result.audio))
```

For explicit known transient centers, consider `p03.anchored_phase_vocoder` rather than unanchored PV. It preserves core samples, not necessarily adjacent phase continuity. Check local gap geometry and output status; ABSTAIN returns the original length. Do not infer a detector, a natural transient score or seam safety. The existing WSOLA route remains an alternative; use independent comparisons after lawful admission.

```python
# p04_multiband/ — 48k normalized float32, source-free example
import numpy as np
from multiband import Band, Settings, render
x = (0.4*np.sin(2*np.pi*150*np.arange(96000)/48000) + 0.08*np.sin(2*np.pi*1200*np.arange(96000)/48000)).astype(np.float32)
y, receipt = render(x, Settings((Band(-24,4), Band(), Band())))
print(receipt)
```

Consider `p04.multiband_rms` for explicitly selected low/mid/high dynamic attenuation. Ratio 1 leaves that band neutral. Fixed 400/4000 Hz crossover, centered noncausal FIR; onset ringing and crossover leakage measured. Use full-band compression for intentional broadband gain; do not assume sample-wise attenuation or true-peak safety. Check `state`, abstain on range refusal, preserve all negative outcomes. No new actual-use authority.

## Result handling and feedback

- `Result(audio,status,reason)` (anchored PV additionally returns `anchors`) or `(samples,receipt)` are the original local interfaces. `ABSTAIN` returns source copy; neutral states are not quality passes. Invalid inputs raise instead of silently coercing. Peak-compressor attenuation-only invariant failure raises. Preserve every negative, unchanged result and refusal.
- For future *separately admitted* use: freeze same-input source, parameter recipe, route/runtime, support/clock, bypass and mature comparator. Compare bounded useful challengers, record signal changes, harm, costs, errors and abstentions. Store unknown truth as `NOT_ASSESSED`; retain denominators and use-specific applicability. Never infer natural quality from tone or spectral-centroid proxies. No automatic production adoption.
- Record source and output digests, exact code identity, test scope, parameter ranges, wall time/peak RSS and failures; verify original source immutable. Quality qualification requires original mandatory positive evidence and independent review. Do not bypass any existing restriction; no blocked operation may be retried, redirected or delegated.
- Use the single existing technical registry/ACU integration path once admitted, not this catalog as a second registry. Future algorithm PRs must include code, unit tests, usage contract, actual evidence, negative results, dependencies and experience together. Preserve earlier receipts and declare not-tested conditions. GitHub is the durable source of truth.

### P01 context note correction (explicit observations)

`p01.context_note_correction` takes caller-declared span F0/confidence and a sorted allowed MIDI-note set. Use context only when stabilizing nearby observations is desirable; a genuine passing note may be suppressed. Compare penalty 0 against the proposed penalty on identical input; preserve note sequence, confidence, skipped spans and output error. Do not invent F0, segmentation, key or note truth. Example in `p01/`, synthetic only:

```python
import numpy as np
from context_notes import Span, render
f0 = 440 * 2**((60.4-69)/12)
x = (0.2*np.sin(2*np.pi*f0*np.arange(48000)/48000)).astype(np.float32)
r = render(x, [Span(0,48000,f0,1.0)], [60,61])
print(r.status,r.reason,r.notes,r.cents)
```

Check the returned status and notes; low-confidence/unreachable spans are untouched, renderer failure rolls back all edits. IDENTITY/NO_EDIT includes cases with no confident correction, not a success score. No actual-use permission follows from this example.

## Batch 06: reference-conditioned timbre restoration

Use `p02.reference_harmonic_timbre` only for a stationary, explicitly reference-conditioned harmonic span. Reference is an independent authorized target of the same intended phonetic context, not automatically inferred. Do not use for sparse harmonics, mixed vowels, singer conversion or pitch correction. For source-free replay only, from `p02_reference_timbre/`:

```python
from reference_timbre import render
from test_reference_timbre import harmonic
x = harmonic(200, 6)
ref = harmonic(160, 0)
r = render(x, ref, f0_hz=200, reference_f0_hz=160)
print(r.status, r.reason, len(r.audio))
```

Inspect returned status and preserve input/output digests. Check relative spectral shape and absolute gain separately; no normalization, no claim of individual formant restoration or identity. Global correction can worsen one local span; do not assume a positive aggregate metric protects every phoneme. Before any real invocation use existing authorized ACU integration and source rights gates; this index is not execution authority.

## Batch 07: relative-energy de-essing

`p04.relative_energy_deess` is an explicit 4.5–10 kHz attenuation route gated on both absolute and relative energy, not a phoneme classifier. Choose only for the declared attenuation target; sustained high tones can falsely trigger. It is centered/offline and mono-only. Inspect the state and gate-frame count; neither implies valid sibilance detection.

```python
# p04_relative_deess/ — synthetic only
from relative_deess import Settings, render
import numpy as np
t = np.arange(96000)/48000
x = (0.1*np.sin(2*np.pi*500*t)+0.15*np.sin(2*np.pi*6500*t)).astype(np.float32)
y, receipt = render(x, Settings(absolute_db=-36, relative_db=-8))
print(receipt)
```

Compare same-input bypass and same-law absolute-only reference; retain natural-label uncertainty and false-positive witness. No new execution authority.

## P04 explicit-span low-frequency correction (source-free)

Choose `p04.explicit_span_deplosive` only if independently supported event coordinates exist; use a different admitted route if detection is needed. Integer spans are half-open input frame intervals; 512 frames of context, 20–500ms each, at most 32. A false event can cut legitimate bass inside the interval; outside interval PCM identity does not prove natural quality. Local FFT advantage measured for sparse events only.

```python
# p04_local_deplosive/
import numpy as np
from local_deplosive import render
t = np.arange(96000)/48000
x = (.2*np.sin(2*np.pi*60*t)+.1*np.sin(2*np.pi*600*t)).astype(np.float32)
r = render(x, [(24000,48000)], cut_db=12, cutoff_hz=180)
print(r.status, r.reason)
assert np.array_equal(x[:24000],r.audio[:24000])
```

Invalid input raises; `ABSTAIN` rolls back the entire edit, no implicit fallback. Store the interval provenance separately from the render receipt. No actual-use authority.

## P04 explicit breath level target

From `p04_breath_target/`, call `breath_target.render(x, [Event(12000, 24000, -35)], max_cut_db=18)` with caller-authorized event coordinates, where `Event` is imported from `breath_target`. Use for explicit breath-span attenuation when absolute pooled central RMS is useful; this is not automatic breath detection or separation. Inspect each receipt's `cut_db`, `capped` and `input_core_dbfs`. Never boost quiet spans; no actual-use authority. Incorrect spans can suppress desired vocal content. Compare same-input bypass and a fixed cut; preserve cap misses and harm.

### P04 block true-peak candidate (synthetic local only)

```python
# p04_block_truepeak/
import numpy as np
from block_truepeak import render
x = (0.99*np.sin(2*np.pi*12000*np.arange(48000)/48000+np.pi/4)).astype(np.float32)
r = render(x, ceiling_dbtp=-2)
print(r.status, r.reason, r.input_peak, r.candidate_peak)
```

Choose for offline base-rate gain with a finite 16x output diagnostic, not certified dBTP or streaming. On ABSTAIN the returned original may exceed the threshold: never treat it as limited or publish as successful. `candidate_peak` describes the rejected candidate on ABSTAIN, not the returned audio. Preserve low-level identity, measure neighbor attenuation, verify final representation independently after admitted use. No automatic normalization or fallback.

## Batch 11: additional routes (synthetic-only)

- `p01.observed_key_correction`: stationary span only, caller supplies allowed MIDI notes (40–84); estimates F0 from three YIN-style windows. `from observed_notes import render; result, hz, note = render(x, [57])` in `p01/`. Missing fundamental and unobserved changes can mislead; do not use as a whole-song tracker. `ABSTAIN` is unchanged, not correction.
- `p02.reference_lpc_transfer`: independent reference waveform needed, same 48 kHz mono format; all-pole spectral ratio with centered gain and cap. `from lpc_transfer import render; result = render(x, reference, order=12, cap_db=9.)` from `p02_lpc_transfer/`. The stochastic-resonator experiments do not qualify natural timbre; mixed phonemes can be harmed.
- `p03.anchored_wsola`: `from anchored_wsola import render; result = render(x, 1.1, [48000])` from `p03_anchored_wsola/`, e.g. a three-second synthetic mono waveform. Anchors are explicit frame centers; waveform correlation search, exact core, rounded output length; reject incompatible gap geometry. Compare against anchored PV, not a global winner. No seam or natural quality guarantee.

Every route retains prior authority restrictions. Check status/reason, exact source/runtime and output geometry; do not promote the index into an active registry.

## P05 bounded repair candidates (batch 12)

Use `p05_repair/` only for synthetic replay until actual-use admission. Inspect explicit source geometry and reference provenance; no automatic repair from plateau evidence.

```python
import numpy as np
from repair import detect_plateaus, denoise_reference_wiener, declip_project, declick_ar, spectral_inpaint
x = (0.4*np.sin(2*np.pi*750*np.arange(48000)/48000)).astype(np.float32)
rng = np.random.default_rng(1205)
noise = rng.normal(0,.05,len(x)).astype(np.float32)
print(detect_plateaus(x, .7)) # diagnostic geometry, not authority
print(denoise_reference_wiener(x+noise, noise).status) # synthetic example only
y = np.clip(x*1.925,-.7,.7)
print(declip_project(y,.7,2000).status)
print(declick_ar(x,[(15000,15024)]).status) # synthetic explicit mask
print(spectral_inpaint(x,14,19,60,66).status) # synthetic explicit rectangle
```

Never treat a tone/noise reference as automatically noise-only in real use; never pass an unverified event to repair. The explicit examples deliberately illustrate interfaces, not natural repair recommendations. Use no output from an abstention as a successful repair. Read `p05_repair/EXPERIENCE.md` for false-positive, contaminated-reference, heavy-clipping, unpredictable-context and wrong-mask risks. Record actual source/output digests and local support, preserve negative outcomes. C02 independent acceptance remains separate and unresolved.

## Batch 13: P05 independent alternatives

Use `describe p05.click_innovations` for read-only candidate indices; never treat them as confirmed defects or automatically repair them. For short caller-identified smooth gaps, compare Hermite and AR; for known shallow clipping compare local quadratic and projected routes. Noise-profile gate needs an explicit same-source noise-only span. Complex AR spectral repair needs a bounded caller-supplied rectangle and coherent adjacent context. Always inspect status and reason; no silent fallback or implied quality.

```python
# p05_alternatives/ — synthetic-only local example
import numpy as np
from alternatives import click_innovations, hermite_declick
x = (0.3*np.sin(2*np.pi*440*np.arange(48000)/48000)).astype(np.float32)
x[12001] += .5
indices = click_innovations(x) # evidence only
# Explicit generator-known gap, not automatic conversion of evidence to repair.
r = hermite_declick(x, [(12001,12002)])
print(indices, r.status, r.reason)
```

See `p05_alternatives/EXPERIENCE.md` for limitations and negative controls. No historical C02 independent replay, no actual-use permission.

## Batch 14 route selection (synthetic example only)

From `p01_p04_diverse/`:
```python
import numpy as np
from diverse import harmonic_expression, lpc_formant_warp, locked_phase_vocoder, minimum_phase_eq, causal_dynamic_eq
x = (0.2*np.sin(2*np.pi*200*np.arange(96000)/48000)).astype(np.float32)
r = harmonic_expression(x,200,20,5,1)
s = lpc_formant_warp(x,200,1.05)
t = locked_phase_vocoder(x,1.1)
u = minimum_phase_eq(x,1000,1,3)
v = causal_dynamic_eq(x,1000,1,-24,4)
print([a.status for a in (r,s,t,u,v)])
```
Explicit harmonic F0 only, LPC global envelope only, locked PV not transient-safe, minimum phase not phase-linear, causal dynamic EQ may boost adjacent frequencies. Always check result status and geometry. Independent qualification and actual-use authority are unchanged; do not run these on real source audio without admission.

### Batch 15: periodic pitch and acoustic event proposals

From `p01_p04_events/`, import `events`. `periodic_granular_pitch(x, f0_hz=220, cents=100)` requires stationary periodic mono support. `noise_deess(x, cut_db=9)`, `transient_low_cut(x, cut_db=12)`, `noise_breath_control(x, cut_db=9)` return `Result.audio/status/reason/spans`; spans are expanded estimated acoustic support, not phonetic labels. Prefer explicit-span routes with trusted event metadata. Do not automatically apply these proxy detectors to unknown music. `feedback_compress(x, threshold_db=-24, ratio=4)` is output-sensed RMS compression, not peak limiting. Check all refusals/identity and retain negative evidence; no actual-use admission implied.

## Batch 16 complementary routes (synthetic only)

Use `p01_p05_composition/composition.py` in its own interpreter: `harmonic_pitch(x,220,200)` requires a stationary harmonic span; `aligned_timbre(x,reference)` requires a corresponding time-aligned reference; `redistribute_silence(x,[(18000,30000,6000)])` requires an exact-zero interval and changes the output clock; `uniform_peak_cap(x,-3)` preserves relative amplitude via global gain, not local limiting; `decision_wiener(x,noise)` requires a separate stationary noise-only reference. Check every status, do not treat abstained peak-cap output as compliant. The synthetic composed `harmonic_pitch` then `uniform_peak_cap` regression checks duration, frequency and finite-grid peak, not natural quality. Perform clock remapping before subsequent sample-index operations after silence edits. Wrong-reference harms are tested; no new use authority.

## Batch 17: alignment and complementary conditioning

From `p01_p05_alignment/`, `alignment.py` exposes five bounded functions; inspect candidate index before invocation. `contour_correct(x, target_hz, max_cents=150)` requires a same-length continuous floating-point target frequency track and monocomponent input; abstention is not a successful correction. `reference_tilt(x, reference, max_db=6., strength=1.)` adjusts only broad spectral slope, not loudness or individual formants. `fractional_delay(x, delay_frames)` preserves length via zero extension and cropping; do not use when edge content must survive without padding. `sidechain_compress(x, threshold_db=-18, ratio=4, highpass_hz=150, attack_ms=10, release_ms=100)` excludes some bass from detector, but gain acts on the full signal. `harmonic_hum(x, base_hz=50, harmononics=6, max_cut_db=24)` requires externally known stationary hum frequency, and cannot distinguish same-frequency musical content. All require finite normalized mono float32 48 kHz, .25–10 s; invalid parameters raise; output range refusal returns exact source. No new execution authority. Synthetic replay example:

```python
import numpy as np
from alignment import harmonic_hum, fractional_delay
n=96000; t=np.arange(n)/48000
x=(.2*np.sin(2*np.pi*50*t)+.15*np.sin(2*np.pi*733*t)).astype(np.float32)
a=harmonic_hum(x, base_hz=50)
if a.status == 'RENDERED':
    b=fractional_delay(a.audio, 1.5)
    print(a.status,b.status,b.audio.shape)
```

Do not interpret the composition as natural-audio quality or authorize other tasks. Preserve source/target identities, exact output clock, intermediate status, and negative examples; in particular, an incorrect reference, incorrectly identified hum, broadband gain triggered by other bands, or a shift beyond the available edge context can cause harm.

### Batch 18 conditioning and observations

Use `p01.harmonic_sieve` only with explicit bounded candidate frequencies and stationary partials; OBSERVED does not authorize a pitch edit. Even-only harmonics can be ambiguous in nominal pitch. `p03.gcc_phat_align` requires equal-length related reference and a bounded integer delay; preserve lag/time mapping and report lost edge samples. `p04.gated_rms` is a sample-peak-bounded uniform level operation, not LUFS or dynamics compression; check achieved level and caps. `p05.dc_block` is DC-only filtering; protect intended low frequency content. `p05.dropout_runs` reports exact-zero internal spans, which may be intentional silence. Never repair solely from this observation. Local synthetic example:

```python
# p01_p05_conditioning/
import numpy as np
from conditioning import dc_block, gated_rms, dropout_runs
x = (0.12 + 0.2*np.sin(2*np.pi*500*np.arange(48000)/48000)).astype(np.float32)
r = dc_block(x)
if r.status == 'RENDERED':
    q = gated_rms(r.audio, -20)
    print(q.status, q.detail)
print(dropout_runs(x).detail)
```

Use measured results, preserve refusals and do not infer actual-use permission or natural quality from this source-free composition.

## Batch 19: per-candidate association contract

For every candidate, run `python candidate_catalog.py related <id>` before constructing a recipe. Read the exact signature, bounds, test cwd and method, evidence sections, experiment/experience references and composition boundary; the returned manifest is **data**, not authorization. Same-unit alternatives are not a ranking and may solve different subproblems. Explicit source/reference/coordinate provenance and final verification remain required. Use the five tested source-free compositions in `RELATED-CONTENT.md` as executable examples; do not assume arbitrary compositions are tested. For a timing change use the returned output mapping; for detection require independent supported coordinates/permission before repair; after any amplitude edit recheck final peak. A later scalar gain can invalidate earlier bit-exact protected samples. A refused or diagnostic-only output is not a successful render.

### Batch 20: periodicity, onset proposals and utility processing

From `p01_p05_utilities/`, use `pitch_track(x)` and `onset_flux(x)` only as read-only acoustic evidence (unchanged PCM), not note truth or edit authorization. Offset proposals and octave ambiguities remain. `downward_expand(x, threshold_db=-30, ratio=2)` attenuates quiet wanted signals too; `stereo_width(stereo, width=1.5)` requires (frames,2) and refuses range overflow; width 0 can remove wanted side content. `multisine_gap(x,(12000,12300),[440,730])` requires independently supported explicit gap and frequencies; wrong context refuses, hidden changes cannot be reconstructed. All require normalized 48k float32 and .25–10s. Check `status`, `reason`, `detail`, source and output support; use `candidate_catalog.py related <id>` for exact signature, test, evidence and composition constraints. See `p01_p05_utilities/test_utilities.py` for executable synthetic examples and composition test. No actual-use authority or natural quality qualification.

## Batch 21: workflow complements (synthetic only)

Use `p01_p05_workflow/workflow.py` from its folder. `note_runs(x,hz,confidence,hop=480,min_frames=5,tolerance_cents=40)` accepts caller-owned aligned pitch observations, returns read-only equal-tempered spans (not score truth). `reference_band_match(x,reference,max_db=6,strength=1)` matches relative octave-band shape, not individual formants or phase. `varispeed_map(x,[(0,0),(24000,28799),(47999,47999)])` for 48000 frames uses explicit output-to-input coordinates; **changes pitch** and filters the whole span, not anchor PCM preservation. `transient_shape(x,amount_db=-6,fast_ms=2,slow_ms=40)` alters wanted attacks too and can change settled level; no limiter. `spectral_subtract(x,noise,oversubtraction=1.5,floor_db=-24)` needs a supported stationary noise-only reference. A contaminated reference suppresses wanted audio. Check status, reason, detail and support before chaining; no authority from observations. Example (source-free):

```python
import numpy as np
from workflow import spectral_subtract, transient_shape
x = (.2*np.sin(2*np.pi*440*np.arange(48000)/48000)).astype(np.float32)
n = np.random.default_rng(3).normal(0,.05,len(x)).astype(np.float32)
a = spectral_subtract(x+n,n)
if a.status == 'RENDERED':
    b = transient_shape(a.audio,-3)
    print(a.status,b.status,len(b.audio))
```

Refer to `candidate_catalog.py related <id>` and `p01_p05_workflow/EXPERIENCE.md`. The same-folder composition is verified on synthetic truth, not real music. Measure final output independently after gain or clock edits; no new admission.

## Batch 22 editing and conditioning (synthetic only)

From `p01_p05_editing/`, `editing.octave_path(x, hypotheses, confidences, hop=480, jump_penalty=.5)` returns a source copy and candidate path (0 unassigned), not edit authority. `editing.crossfade_remove(x, [(12000,16824)], fade_frames=480)` takes trusted explicit spans; output shortens by 5304 frames in this example; use returned `edits` to update downstream coordinates. `editing.stereo_balance(stereo, max_cut_db=6., tolerance_db=.25)` expects frames x 2 and attenuates only louder channel; check stereo intent. `editing.soft_saturate(x, drive_db=12., oversample=4)` intentionally changes timbre and level; finite oversampling is not complete alias elimination. `editing.narrowband_notch(x, [500], q=30.)` needs independently known interference, not just spectral peaks. All require normalized float32 and 48kHz; inspect returned status and `detail`. Test notch -> deletion with explicit fixture truth, not automatic defect-to-edit. Keep original and intermediate output geometry, verify final residual and peak. No historical independent replay or use admission.

## Batch 23 — explicit render support

In `p01_p05_render_support/`, `inverse_tremolo(x,5,.3)` requires known modulation rate/depth/phase, not a detected voice event. `smoothed_reference_eq(x,reference)` uses an independently supported reference; not individual formant truth. `correlation_crossfade(x,right,480)` changes output clock and on refusal returns **left only**, not a valid joined result. `linked_lookahead_limit(x,-6)` is sample peak only (mono or linked stereo), not true peak; check final interpolation and earlier transient constraints. `calibrated_baseline(x,[(0,480),(47520,48000)])` requires generator-owned or separately supported baseline-only spans, not automatic silence evidence. Use representative tests for synthetic examples; verify each status, immutable source, output geometry, reference/annotation identity and final invariant. Never infer actual-use authority.

## Batch 24

Batch 24 (`p01_p05_adaptive/`): `vibrato_observe(x,f0_hz,confidence,hop_frames=480)` uses a caller track only; no edit authority. `clock_drift_resample(x,ppm)` changes clock and pitch, remap downstream coordinates, reject unresolved ratios. `bass_stereo_width(x,width=0,crossover_hz=180)` requires stereo and may remove wanted bass side. `hysteresis_gate(x,open_db=-24,close_db=-36,hold_ms=50,cut_db=18)` has block lookahead and can suppress quiet wanted content. `wavelet_shrink(x,noise,strength=1,levels=4)` requires independently supported noise reference. All use normalized finite float32 48k, .25–10s, check status and final geometry. Synthetic-only; see exact representative tests via `related`.

## Batch 25: reference alignment and dynamics (synthetic only)

From `p02_p05_mix/`, use `mix.cepstral_reference_match(x, reference, lifter=24, cap_db=6)` only for an appropriate broadband reference; `mix.phase_slope_align(x, reference, max_delay=64)` needs a related equal-length broadband source, with edge loss. `mix.parallel_compress(x, threshold_db=-24, ratio=4, mix=.5)` is dry/wet RMS compression; `mix.upward_compress(x, threshold_db=-24, ratio=2, floor_db=-60, cap_db=9)` raises quiet signal AND noise. Recheck peak after upward processing. `mix.local_hum(x, base_hz=50, harmonics=2, cut_db=24)` needs independently known hum frequency; it cannot distinguish wanted tones. The local hum→parallel compression test measures final waveform relative to a clean compressed comparator; never infer permission or natural quality. Verify each intermediate status and final geometry. Query `python candidate_catalog.py related <id>` for exact signatures, test and evidence paths. No active registration.

## Batch 26

Batch 26: `p01_p05_context/context.py` — `pitch_drift(x,frames,f0,confidence)` and `envelope_dtw(x,source_features,reference_features)` are read-only, feature/track provenance must be independently supported. `gain_automation(x,[0,48000,95999],[-6,0,-3])` uses input sample coordinates; verify final peaks. `donor_gap(x,24000,24320,48000)` requires known repeated donor and matching flanks, cannot infer missing hidden content. `quantile_denoise(x)` assumes independently supported intermittency; sustained tones may be heavily attenuated. `ABSTAIN` is unchanged, not success; no real-use admission. See tests and experience for synthetic examples.

## Batch 27 spatial and harmonic primitives (synthetic-only)

From `p01_p05_spatial/`, use `cepstral_f0(x)` and `envelope_lag(x,reference)` as read-only evidence. `harmonic_gain(x,220,[-6,3,0])` requires stationary explicit harmonics. `allpass_delay(x,.5)` is causal and not a frequency-independent delay. `equal_power_pan(x,0)` changes mono to stereo; `invert_polarity(stereo,1)` requires independently established sign intent; check downmix. `complementary_shelf(x,500,-6,"low")` is an asymptotic shelf. `mid_side_compress(stereo,mid_threshold_db=-24)` may change stereo image. `stereo_covariance_denoise(stereo,noise)` requires an independent noise-only stereo reference, not a stem separator. `explicit_median_click(x,[(24000,24001)])` consumes an explicit supported mask, not a detected event. Use `related <id>` for tested exact signatures and representative fixtures. A contaminated reference can erase the source; verify stage status and geometry. No real audio or production authorization.

## Batch 28

From `p01_p05_practical/`, use `practical` and `related <id>` for exact signatures and representative tests. AM observation requires an explicit rate and narrow carrier; tempo requires externally supplied novelty, not a waveform-derived beat grid. Block energy onset is evidence only. Harmonic residual balancing can remove desired residuals. Sidechain ducking requires a separate same-clock reference. Delayed stereo crossfeed can cancel mono frequencies; local RMS riding can boost wanted quiet passages/noise and does not guarantee peak compliance. Cycle-spun Haar uses a noise-only reference; damped ring removal requires independently supported span and model; temporal median attenuation can remove normal attacks. Use only source-free replay until actual-use admission. Composition ring→duck validates both stages with generator-known truth; no automatic mask or source authority.

## Batch 29

From `p01_p05_extended/`, use `related <id>` for exact signatures, supported bounds and replay. Examples: `extended.harmonic_product_f0(x)` returns observation only; `extended.sparse_dct_gap(x,24000,24064)` requires generator-known or independently supported gap; `extended.local_polynomial_smooth(x,11,3)` assumes intended low-band content. Inspect every status and geometry. Fixed OLA is a negative comparison baseline; no automatic use. Frequency median can remove musical tones and allpass can impair mono downmix. Do not derive masks or target marks from observations without support. No active authority.

Batch 30: `python candidate_catalog.py related p01.ffmpeg_pitch` and `python candidate_catalog.py related p05.calibrated_fir_cancel` expose signatures, constraints and reproduction pointers. Use only source-free authorized fixtures; external FFmpeg pin is in `p01_p05_mature/FFMPEG-REPLAY.txt`. Calibration must be target-free; observations never authorize edits. Use `python run_tests.py --batch 5` for the newest group.

## Batch 31

Batch 31: use `python candidate_catalog.py related p01.rubberband_pitch` or `related p05.pchip_gap` for exact signature, source, evidence and replay. FFmpeg routes have UNVERIFIED alignment even at exact output length. Never use oracle alignment as an automatic correction. Positive `ffmpeg_tilt` parameter emphasizes lower frequencies relative to upper on tested pair. Use only supported explicit gap masks. Observations and negative comparison candidates confer no editing permission. Run `python run_tests.py --batch 5` for newest group.

## EX focused experience successor (baseline 168)
Use `python experience/experience_index.py query <unit> --candidate <id>` before selecting a renderer; add only relevant caller-asserted facts, then read exact `related` contract and evidence. `rule EXR01`, `pattern PAIR01`, `performance`, `diff` and `feedback-preview` are read-only aids. See [experience/README.md](experience/README.md). 168 is a frozen experience baseline, not a limit on later candidate implementation. Facts, rule matches and prior synthetic results do not authorize execution or imply a quality ranking. A later changed candidate is marked stale, and new IDs are listed for independent review. Preserve all existing authority and scope guards.

### EX02/EX09 successor (recommended experience query)
Use `python experience/experience_successor.py query <unit> --candidate <id> --facts '<JSON>'` to consume the frozen EX rules plus six new scoped use-feedback supplements and narrower use-family classification. `relations` gives 660 triaged same-unit pairs (not equivalence proofs); `verify` actually replays the fixed synthetic workflow. Stale peers withhold shared feedback. Read exact `related` contracts; do not select on a single synthetic score, copy real-use claims from local fixtures, or auto-ingest caller receipts. See `experience/README.md` for all boundaries. New candidate work remains independent.


## R4.4 focused implementation plan (Owner-approved work guidance)

Follow [FOCUSED-01](../../../../docs/architecture/v020/v02/r4.4/ALGORITHM-IMPLEMENTATION-PLAN.md) and its JSON companion for subsequent batches: reconcile P06 historical scope, prioritize high-value professional routes, then demand-driven options. Use EX successor before implementation. The 200–220 scale is guidance only, not a quota; reuse and genuine distinctness take priority. Existing admission, evidence and DAG boundaries remain unchanged.


FOCUSED-01 round 1: `p01_p05_focused/` contains 20 additional bounded candidates (14 renders, 6 observation/target helpers), exact controls, matched composition, EX-QUERY.json, and P06-INHERITANCE.json (read-only historical locators, not new P06 credit). `EXPERIENCE.md` records constraints and failures. New total 188; original EX 168 baseline remains immutable and reports additions. Use case-specific bounds; no production or real-song authority.


## FOCUSED-01 round 2 — adaptive controls and compound repair

208 offline candidates. See `p04_p05_focused/EXPERIENCE.md`, `evidence.json`, `test_adaptive_repair.py` and `EX-QUERY.json`. 20 new routes (15 processing/5 observation or parameter estimates), no new P06 or formal adoption. Check current catalog plus immutable EX baseline; new reference-EQ unit absent from baseline query, do not mistake that for absence. Known model and reference provenance required; peak and protected-level objectives may be infeasible or create boundary discontinuities. Compound inverse-softclip→harmonic-AM gap uses matching explicit models only. No actual real-song authority.


## FOCUSED-01 round 3 — professional production routes

228 offline candidates. See `p04_production/EXPERIENCE.md`, `evidence.json`, `test_production.py`, and preserved EX query failures/recovery. 20 new creative/production processing candidates; optional effects not required-unit closure; dynamic ducked echo replaces redundant sparse static echo. Do not claim natural restoration, certified loudness/truepeak, or new P06 credit. Final signed-grid dither is last; verify peak after it. Finalize associated documents before rebuilding index. Batches dynamically cover all 36 folders. Stage size exceeds guidance (user requested twenty); prioritize actual use and optimization and unresolved real capability gaps next, not counts.

FOCUSED-01 round 4: use `p04_p01_mixcraft/` only with explicit aligned input/reference. Select key carve then sample-peak priority under identical budget; check loss of nonoverlap, final interpolation peak separately. Stereo side-only guard refuses rather than mute. Principal mono and ITD can destroy other content/downmix; creative effects require explicit intent. Chroma/tuning/triad/swing are advisory, not labels or authority. Query latest catalog alongside frozen EX.

## FOCUSED-01 use-driven integration — pass 1

Use [use_lab/README.md](use_lab/README.md) and `python use_lab/workflow_index.py query repair|vocal|mix` (select one recipe name) for three measured cross-folder composition recipes. Nine generated music fixtures, 92 actual calls, 13 reused candidates; no new algorithms counted. Compare actual paired results and failure boundaries before proposing a route. `python use_lab/workflows.py verify` replays pinned synthetic evidence only. This is not a real-song or ACU execution route.

For FOCUSED-01 use-driven work, consult `python use_lab/selection_index.py query repair` (or `vocal`, `mix`) for measured conditions and negative witnesses. Do not choose an incomplete or infeasible route; missing metrics are unknown. Support protection must hold at final output, not only at an earlier stage. These are generated fixtures; do not dispatch on real audio based on this index. See `use_lab/SELECTION-EXPERIENCE.md`.

Use `python use_lab/quality_index.py query budget` (or `near-gap`, `fade`) to inspect new measured trade-offs before choosing a recipe. Do not infer strict foreground preservation from an unconstrained output; use an explicit gain floor and check final peak after dither. Near holdouts are conservative and cannot recover hidden truth. Local fade length is selected under explicit support/attenuation/edge constraints, not automatically by a global rule. No real-source execution authority.

Use pass 4: `use_lab/temporal_budget.py` adds slope-bounded temporal band gain allocation as a composite research route. Compare under the same foreground and finite-grid peak constraints, explicitly check gain modulation and post-dither peak. Query `use_lab/temporal_index.py` before choosing; preserve constant gain when modulation or cost outweighs benefit. See `use_lab/TEMPORAL-EXPERIENCE.md`. Candidate count unchanged (248).

For a supplied stationary voiced span and explicit excitation/filter hypothesis, consult `use_lab/vocal_timbre_index.py query pitch-envelope` and `support`. Model mismatch/cap may preserve pitch-only; pitch refusal preserves input; do not infer singer identity or natural formant accuracy from the synthetic target. `shared-profile` covers same-basis independent RHS reuse, not general performance. See `use_lab/VOCAL-TIMBRE-EXPERIENCE.md`.

Use pass 6: query `python timing_index.py query nonuniform-anchors` from `use_lab/` for explicit paired anchor timing, `unmarked-event` for the conservative refusal boundary, or `shared-center-profile` for measured scoring reuse. These are generated-fixture recipes, not public dispatch or automatic onset inference. Consume actual target coordinates; do not infer unmarked transient safety from central spectral scores.

Use pass 7: consult `use_lab/cross_stage_index.py query output-clock|atomic-protection|shared-timing-prefix`. Bind downstream note coordinates to the exact timing output; translate only copied equal-length gaps, require explicit new observations otherwise. Never treat a timing-only rollback as a feasible final artifact. Wrong observations can still satisfy geometry, so retain semantic uncertainty and protection checks. See `use_lab/CROSS-STAGE-EXPERIENCE.md`; fixed generated fixtures only, no actual source admission.

## Use pass 8 — causal block-state composition

See `use_lab/BLOCK-EXPERIENCE.md` (inside `use_lab`, `BLOCK-EXPERIENCE.md`). From `use_lab`, `python block_chain.py verify`, `python -m unittest -v test_block_chain test_block_index` and `python block_index.py query continuous-state` replay the bounded generated-fixture work. Carry SOS, compressor envelope and causal IR history across blocks; preserve stage dtype, refuse the whole result on late range failure. This is mono in-memory research composition, not a production streaming/file API or real-source dispatch. No new catalog candidates.

For the use-lab causal block chain, query `use_lab/linked_index.py query linked-stereo|optional-jit|stereo-rollback`. The linked detector preserves relative stereo gain at the compressor stage but may attenuate a weak channel. Choose scalar or explicitly available warmed JIT by actual workload; do not infer production admission or real-source authorization from synthetic parity.

For generated-fixture file handling, query `use_lab/file_index.py query file-state|staged-publication|file-memory` before considering bounded file-backed processing. A file fingerprint is not source permission; the lab CLI uses its own fixtures, not arbitrary real songs. Same-block PCM parity, alternate partitions, failure cleanup and fresh-process RSS are distinct metrics. No general ACU dispatch authority.
