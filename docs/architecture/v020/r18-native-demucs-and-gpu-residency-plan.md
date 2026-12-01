# R18 — native Demucs residency and exact prospective synthetic protocol

Base R17 66bb341ba2717b035bde6048a4b33548643d487e. #218 CPU opt-in decision and R17 successful CPU
resident comparison retained, no historical matrix rerun. This is
builder evidence, not admission or independent verdict.

## Actual installed API readback (read-only, no model load)

Jobs job_01M8RW079600MNGHPTJP2SYV3V,
job_01M8RW0XGM00NRJ2JE1MN5E6ND,
job_01M8RW1R4300AVX7GDX5XYSSYG,
job_01M8RW4KRC00298X7VV68VQPV2 and
job_01M8RW972900CTVPFARTZE3KXD all EXIT0.
Deployed workers.py Git blob ff7e88dc8c94a57d8d5bee5fb8faaee73d80b901,
SHA256 7537618b9e4d4901c02a7db289c76ae5a0189daec975b6796d3b7fb2f5eaae2e.
Producer SHA256SUMS unchanged 9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa.
Demucs 4.0.1 installed in qualified separate environment, Torch
2.7.1+cu118, torchaudio same, numpy1.26.4. Installed separate.py,
audio.py, pretrained.py, apply.py hashes in demucs_resident.py.
Native parser accepts multiple tracks; main loads/evals model once,
then original loop normalizes each track, apply_model, denormalizes
and saves. Do not copy or replace these equations: invoke native CLI
once with two tracks, same original -n955717e8, cuda, segment5,
shifts0, j0, no two-stems flag, original overlap/split/rescale/PCM16
defaults. Verify four stems per track and exact sample counts/hash.
This is process/model-object residency, not proof that native
apply_model keeps all weights on CUDA between tracks.
Candidate wrapper only; actual loaded module/output compatibility
still pending (including Python3.10 WAV parser behavior). No new
checkpoint. Loader invokes existing model verification; pinned
checkpoint SHA8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4.

Omni existing model receipt f636c98f8f83ce2ed7b3b2f6ce240ca3a2e35511ae04d98f5fd9308231d8fe40,
local card hash6145204b47a2f3dbcb9aaae827c9d461594d6db0fbeb93913301c33d1e177084,
checkpoint354f981756aa8f41591ea363e45b9c4eba1ec5144c2273af82e747efbb08919c,
tokenizer8aa11a1092142ef472537476ef6e76541123e2f0d789b79f3ebd119008240b1e.
Omni Torch2.8.0+cu126 fairseq2 0.5.2 fairseq2n0.5.2+cu126
omnilingual_asr0.2.0, soundfile0.13.1. Both Python executable hashes
same (different package environments); no claim environments same.
Actual readback verified receipts and code identities, not newly
rehashing multi-GB weights or loading GPU. Adapter hash routine
changed from hashlib.file_digest to streaming SHA for Python3.10.
Keep same original Omni local card, fp16, 20s chunks, short/silent gap,
target language and raw candidate fields. Baseline original worker
may rewrite existing identical local card bytes; explicitly verify
before/after, no new assets or remote download.

## Concrete offline implementation

demucs_resident.py validates exactly bounded 1–2 predecoded stereo
44.1k PCM16 synthetic inputs, private fresh output, original CLI args,
model and runtime source pins, all four stem WAV hashes/frames and
source pins after inference. Test invokes mock native callback, not
actual Demucs; 4/4 methods (job_01M8RW3Q8200DMYFAHBBPEZKN6 EXIT0).
gpu_residency_fixtures.py generates exact 4 synthetic WAVs from integer
arithmetic, no real music or network. Exact manifest SHA
335e10584c50181436426fd203020f6477823c35f6269c489a077b4d753c46fc,
two Omni 4s/21s (last1s silence), two Demucs 4s/7s (cross segment5).
Reproducibility, frame, format, hash and no-overwrite tests:
job_01M8RW5ZVZ00NYNGM401YQ83PD EXIT0 5/5 including prior Demucs tests.
Omni SHA routine py3.10 correction and syntax parse:
job_01M8RW7KZ400AM8E3PEKK3TVJX EXIT0 7/7.
gpu_residency_probe.py implements a prospective single-child arm
and separate report comparison. It does NOT schedule, authorize,
or launch additional GPU processes. Test fixture identity and report
mismatch refusal. Final job_01M8RWB0R500WC9CAWG389ZYFX EXIT0 9/9
(includes previous tests), Python3.10 syntax checked on relay
Python3.12; actual qualified Python3.10/model API unexecuted.

## Prospective exact plan, NOT admitted

gpu-residency-plan-r18.json is a prospective contract; not approval.
Fixture manifest and script/model/worker/interpreter pins are explicit.
Before actual run independent reviewer verifies exact Git blobs and
plan SHA, rechecks complete producer SHA256SUMS, qualified runtime
receipts, actual full asset hashes, source generator and private
fixture bytes, current code identity, plan status and script binding.
Verify plan/code/fixture/model/runtime pins before and after each arm,
no new asset, package, network download, real song or profile mutation.
Use actual corresponding existing qualified interpreter per model
and distinct private output roots. The plan and report alone do not
authenticate operator admission. Child program checks a caller-supplied
exact plan SHA; external independent authorization remains necessary.
Use one model at a time, one isolated input per independent process
(two processes) and one resident process over both inputs. Total six
bounded foreground processes across the two models, no retry or
second round unless separately needed; do not repeat Whisper.
Actual pre/post GPU allocated/reserved peaks, service wall, CPU and
cgroup memory peak per child, internal wall separately (includes
verification and model load), terminal readback. Proposed per-child
MemoryMax12GiB, MemorySwapMax0, TasksMax128, RuntimeMaxSec300,
one numerical-library thread, single CUDA device, no CPU fallback;
review may tighten or hold if not compatible, no unapproved expansion.
No claim of hardware-enforced VRAM cap; actual V100 capacity monitored,
no other GPU model concurrently. Same neutral flock and actual
resource checks with temporary legacy locks as in #218; complete
foreground child termination and post-run actual readback before
resource handoff. If another workload, unknown status, mismatch,
failed model load/output parse, limit or nonzero exit, stop, keep
exact evidence, no retry. No forced interruption of other project.
No release/merge or KG acceptance. No new GPU execution here.
Demucs pair compares all four WAV byte hashes/sample counts; Omni
pair complete canonical raw payload hash. Fail on any mismatch;
independent actual artifact rehash/readback required, not just
compare() return or self-declared receipt. No CER/real-song quality.
Full stage-major pipeline implementation remains pending until
resident model behavior established. Browser P2 pending. R15–R18
cumulative review should adopt CPU resident candidate within proven
scope and make separate prospective model experiment admission
decisions, not conflate prototype tests with actual GPU results.
