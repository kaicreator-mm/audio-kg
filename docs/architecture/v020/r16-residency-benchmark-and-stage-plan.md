# R16 — #218 adoption, CPU contract sync and paired residency benchmark

Base R15 42f67536a6557ebd3f6661fc9580352e98cfd962. Formal #218/7311843408 accepted exact R14 with
nonblocking P2=2, P0=P1=0. Adopt qualified CPU opt-in only: trusted exact
input/runtime pins, <=120s/64MiB, current code/plan/recipe identities,
separate ledger, externally supervised foreground CPU batch, actual 2GiB,
64 tasks, no swap, one thread and bounded runtime. No production default
switch. Complex lease/queue retired. Use simple neutral flock and
post-lock resource checks with transitional MT project locks; no new GPU
admission. Preserve prior accepted evidence. No modification of R14
reviewed source/package; candidate-code identity unchanged.

## Residual P2-02

test_shared_pipeline.py now tests actual bounded_input.decode_pcm v3
argv, EOF/no -t, -xerror, exact mono/stereo output caps and time bound
via a mock of only the decoder subprocess; valid tiny RIFF/WAV fixture
and separate snapshot directory for valid path; preserve size/pin/drift
and actual subprocess cap/timeout/exit regressions. Add actual stderr
with exit0 refusal. Remove needless librosa gate for stdlib tests.
Relay job_01M8RTYR1X00GKC09MS8DJRAXG EXIT0 7/7 tests, no skips;
test SHA b6ef8b565b734054257d22a23ef5db4af6c855cc40511e8368d381a78bd635a5.
This fixes the identified stale tests; not a fresh full qualified suite.
Post-R11 real browser P2-01 remains pending; no bypass or actual labels.

## CPU process-inclusive benchmark harness

resident_benchmark.py uses the same R15 resident_cpu_batch runner in both
arms, one call per track vs one call for the complete batch. Same exact
ordered source set, profile, runtime/code/source pins, per-track
run_track and replay; isolated arm independent ledger per track vs
resident arm one ledger. Distinct content prevents intentional cache
reuse. Fresh private directories. Both include interpreter/startup and
per-track verification; arm wall includes harness/receipt overhead.
Compare full stage identity/payload digests, measurement, context,
runtime, code, ordered input and recorded work counters. Fail on drift
rather than relaxing identity. Separate external bounded units with
actual cgroup peaks/CPU/time telemetry; this harness does not enforce
systemd limits itself. Run one small paired round then reverse order
only if useful; no need for a full historical benchmark matrix. Do not
claim identical per-track DB overhead; comparison represents the practical
isolated-ledger versus serial shared-ledger operational alternatives.
No new model/feature algorithm. No V100 execution in R16.
Relay job_01M8RV0GZG00PZWBYXYBHKAKBP EXIT0 12/12 mocked tests (7 R15 +5
comparison tests). Script SHA
5106cce62adbdf67ab8d86e8a725ae735865a0dd9e5dc8d6e02fbeb400c17c14;
test SHA 2177cad79b9eff68fb15b7d09d18d57a80fce78621ae0f98e8e518f524497f37.
Actual performance unmeasured, no qualified integration claim yet.

## Model residency and practical pipeline implementation order

Use the qualified original pipelines/music-analysis/workers.py
implementation, verify deployed bytes before deriving adapters. No new
assets. Preserve all original worker parameters and validators; don't
assume upstream API versions. Existing Whisper residency result accepted
and not rerun. Omni: split asset/package/local-card verification and
ASRInferencePipeline construction from transcribe loop. Existing
omniASR_CTC_1B_v2 CUDA fp16, exact checkpoint/tokenizer, 16k mono PCM,
320000-sample windows, batch_size=1, same temporary PCM16 chunk encoding,
same short/silent skip and input-chunk timestamps. Compare isolated
original versus one resident instance across two fixed synthetic inputs
(two orders, exact raw segment payload digests), measure verification,
load, inference, total wall and allocated/reserved CUDA peaks, guard
asset/input/output identity and failures, no shared mutable transcript
or feature state between tracks. Re-verify assets before/after phase and
stop on drift. Actual adapter split and exact private plan/admission are
still required. Demucs: original unified worker calls demucs.separate
with local 955717e8 repo, cuda, segment5, shifts0, j0, four stems (do not
substitute two-stem pilot). Inspect pinned installed Demucs API and
factor load/apply/output path without changing resampling, normalization,
gain, stem ordering, encoding or inference parameters. Compare all
stem WAV hashes and sample counts for identical fixed synthetic inputs,
retain possible numerical nondeterminism as failure/evidence. Do not
declare equality based only on label or duration. No assumed API or
implementation in R16.

Pipeline direction: first demonstrate resident CPU real batch; then
one GPU model at a time per bounded stage-major batch (Demucs -> Omni
-> conditional Whisper), actual model released before next stage.
Do not keep three GPU models resident together on 16GiB. Reuse qualified
per-stage artifacts, exact content/recipe/runtime/model identity and
hashes; keep private scratch until downstream validation, single
ledger writer and bounded queue. CPU preparation can overlap only
within measured RAM/CPU/I/O budget; do not spawn uncontrolled background
workers. Preserve fallback policy as candidate; no auto skip until
independent reference evidence, no new accepted claims. GPU execution
requires separate exact authorized plan and compatible actual idle/lock
checks. This is implementation order and prospective contract only,
not working GPU adapters, full pipeline implementation or new admission.
