# R14 — qualified CPU paired and residual lifecycle verification

Successor to R13, exact base 640b5722ad66a129932203c6824f35ed75c6d189. No producer or candidate package
source change; reuses R12 nine-file package deployed in R13. Preserve
the failed historical-baseline comparison, report SHA
6f8169c5ea5c49c51e75db6036f7d20ddbf96c7f81e7bf2cfeb828cf9830b6fe.
Its exact truncated WAV refusal, zero stage and completion rows, remains
valid evidence. Do not relabel the failed first comparison as PASS.

## Actual paired validation

Owner reported available V100. Read-only job_01M8RT1BGD00GPNAVMKB78HBGR
EXIT0: 0MiB/0% GPU, no compute apps, all four existing locks free,
no old persistent reservation, 59GiB available RAM and 717GiB free disk.
Exact prepared paired script SHA
1d65467963e164174827c690749e947c8f0c172e2da4210cc6ae9232223e024d.
Actual job_01M8RT28PK00YV2STD4YGJKVJ7 EXIT0, unit invocation
6567aa43313547449038f22b8cbcecd1. Existing neutral + both MT legacy +
Audio-KG project flocks held during foreground batch; three post-lock
GPU-idle checks, no conflicting observed MT units, CUDA disabled.
Qualified pinned producer, FFmpeg/FFprobe, CPU interpreter; 2GiB
MemoryMax, TasksMax64, RuntimeMaxSec240. Both arms warmed with exact
previous warm fixture, same current process, same runtime environment.
Actual report SHA dfc2ceda6f00e984d01ad2a7f5111bec1175ed4ebb0056c90c8a1d99c5b2bb26.
Four existing exact synthetic fixture inputs:
12s WAV, 12s MP3, 15s FLAC, 120s WAV. Mono decoded bytes equal,
all three complete payload hashes equal to freshly computed pinned
baseline per input, all four ledger replay measurement identities
equal to corresponding candidate result. 4/4; no tolerance change.
Historical report digests equal for MP3 only, differ on other three.
Current exact paired equality supports no observed optimization-induced
difference under these conditions; historical numerical drift cause
not established (not proof warmup caused it). No historical replay
identity claim. No new performance benchmark: paired diagnostic includes
both arms and warmups, service runtime12.963s, CPU12.539s, MemoryPeak
738.7M per systemd. Not single-track resource or throughput measurement.

## Actual targeted lifecycle validation

job_01M8RT50P100CAMRJG3WHRN31S EXIT0, invocation
979daafeca8742f8a93b71a238a577c7. Same cooperative locks/checks and
qualified CPU runtime, MemoryMax2GiB, TasksMax64, RuntimeMaxSec180.
Report SHA cfda2052ef10bbd5ec451ff3005394916a3fcc2543ef6b18cafb977c8fa52e14.
Script SHA 0a1999cddcfd28831cb654a23b846a0b93ddac8eaad03dccb1fec628f4da826d.
5/5:
- reuse exact paired ledger: all stages REUSED, zero recorded decode/
  feature computations, unchanged completion/measurement and row counts.
- injected ordinary failure after acoustic: one stage, no completion/
  binding; recover reuses acoustic, publishes remaining stages and valid
  completion/replay.
- private synthetic source copy changed after acoustic: ORIGINAL_STAT_DRIFT,
  zero completion and completion_binding (partial stage rows are not
  adopted completion).
- FFmpeg pin mismatch: RUNTIME_PIN_MISMATCH before database creation.
Historical fixture source bytes unchanged. Service runtime5.066s,
CPU4.719s, peak190M. Ordinary injected exception, NOT a new process
death, OOM, timeout or full historical hardlimits/lifecycle matrix.
Prior accepted R9 evidence remains separately scoped. No real audio.

Readback job_01M8RT640D0041K3VEJZ486BQH EXIT0: both units not-found/
inactive, MainPID=ControlPID=0, all four locks free, GPU0MiB/0% and no
compute apps at 2026-12-01T20:45:04+08:00. Actual report hashes match.
No claim of persistent availability or certified bilateral exclusion.
No new lease state, deployment, GPU inference, new model, production
adoption or reference truth. Retired complex cross-project lease
architecture remains historical evidence; request successor review
of simpler owner-directed coordination, including remaining MT-side
compatibility, not retroactive closure of original handoff findings.

## Review boundary

Batch R10–R14 successor evidence for #217/7297290130. Review exact
R11 evidence-chain and annotation/concat corrections, R12/R14 input/
runtime/replay changes, R11 receipt correction index and R13 owner
scope change. R14 does not repeat accepted Whisper and R9 full matrix;
do not require low-probability cases beyond integration contract.
Actual browser regression after R11 remains unverified, historical
Chrome/Edge receipts inherited only. No independent verdict here.
Actual independent reference labels remain absent. Seek scoped CPU
candidate adoption/next integration decision, not production rollout
or automatic admission of new GPU experiments.
