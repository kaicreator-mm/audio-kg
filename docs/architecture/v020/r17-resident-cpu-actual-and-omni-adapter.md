# R17 — actual resident CPU throughput and Omni adapter candidate

Base R16 64cc4326a6be928c5e98f8c83b39ee2e0064ce90, #218/7311843408 scoped CPU opt-in accepted.
No change to nine-file shared_pipeline package or producer. R16 P2-02
tests corrected, prior receipts retained. R17 uses only existing
synthetic fixture bytes; no real song, GPU inference, new asset,
production rollout or knowledge admission.

## Qualified CPU paired measurement

Read-only job_01M8RV9AC100D71VA8V2WKSYE3 EXIT0 at21:04:18+08:
GPU0MiB/0%, no compute app, all four locks free, no old lease state,
59GiB available RAM,717GiB disk. Existing exact R13 candidate code
77230ee5fe9f9e53bbd8400ce1891c5ffe3d8f27b3cb2f426fdb0fa90ce15b60,
runtime071db1970c17154b81a112f006ad8d36288ca61816b415b82f418e3f3efa229f,
qualified producer/FFmpeg/FFprobe and profile exact pins. Private plan
SHA3da6cf99d05344cd0f9d1e821363104d07e9851ae7f213c3a04676371964a067
binds 4 distinct prior R9 synthetic inputs: 12s WAV,12s MP3,15s FLAC,
120s WAV. Exact R15/R16 scripts SHA
2e798c5278c55167618d4bd3adff8da86f3a5d11bacbe5901c78ac1608d885ec,
5106cce62adbdf67ab8d86e8a725ae735865a0dd9e5dc8d6e02fbeb400c17c14.
Private reports operator/research-r17. Both batches held neutral
and existing MT pipeline/batch and AKG locks throughout foreground,
checked actual idle three times after locks, conflict units, RAM/disk;
CUDA disabled, per-arm systemd 2GiB/MemorySwapMax0/64 tasks/180s and
single numerical-library thread settings. Each arm invokes unchanged
resident runner, isolated=4 child interpreters/4 ledgers; resident=1
child interpreter/1 ledger. Both retain per-track Runtime + source +
stage validation and verify_replay. No old cache reuse or relaxed
equality. Timings are practical arm wall, not isolated feature kernel,
and include interpreter/receipt/ledger differences.

Round1 job_01M8RVAZYK00M84XRHFWCWR2Y4 EXIT0:
isolated invocation0d0e0f1162e14cf2841284e56a16d2fe, arm wall
15856161497ns, child-process wall15762158705ns, service15.954s,
CPU15.221s, peak392.3M. Arm SHA
721b28216bd5e01df9938dd3b32dda625285429cd82ab88351fed827db6d0a8d.
resident invocation e0bcda49f43a4368996f2b255c356bd1, arm wall
7199016202ns, child-process wall7175567335ns, service7.303s,
CPU6.970s, peak412.5M. Arm SHA
b1697d657eef23a671ccdf68e67c89606d7f63f0966f7c3aa2c44ff6b0d27a9a.
Comparison PAIRED_EXACT 4/4 ratio2.2025456051335053, SHA
ded63c446bbfb7fed6759ad105dea3c9899045f330f6f7e1d9bf708c26036159.

Round2 reversed order job_01M8RVCXKR00E9JCMS9J5M276D EXIT0:
resident invocation2dc8e8ecbe9a45c1bfb3f92da132f5eb, arm wall
7229601064ns, process7206228928ns, service7.327s, CPU6.991s,
peak406.8M. Arm SHA
8748774f734298d8ca6334c2ce4b6ea071b57e17fe55d8af0693d2a4b525aacc.
isolated invocation eee023b65148462d9867d1893fc24b71, arm wall
15839411770ns, process15747029170ns, service15.927s, CPU15.206s,
peak392.6M. Arm SHA
e31873c7c5717b4a9aa404f1dc11dbcc0a69569623f076d40e2f450b489e2669.
Comparison PAIRED_EXACT 4/4 ratio2.1909108994786437, SHA
9fb9d4907581631fbbfb9190436bfa590e7cccebb3acc713bb076ed1e2605f84.
Two-pair average wall ~15.85s ->7.21s (~2.20x;54.5% reduction).
Not general corpus/full GPU pipeline speedup.

Read-only job_01M8RVEZVG005TV1B6YE112SH4 EXIT0: 10 SQLite ledgers
integrity_check ok, 48 exact stage payload digests and identities,
16 completions and corresponding bindings, cross-round track identities,
payloads, work counters equal. All four units inactive/not-found with
MainPID=ControlPID=0; all four locks free, GPU0MiB/0% no app at
21:07:25+08. No ongoing workload or blanket bilateral guarantee.
The actual benchmark is sufficient evidence to proceed toward bounded
resident CPU integration subject to next cumulative review; no need
for more isolated tuning or repeats of this matrix. No independent
verdict or default switch here.

## Omni resident adapter (offline only)

Derived from exact repository workers.py blob
ff7e88dc8c94a57d8d5bee5fb8faaee73d80b901. New research/omni_resident.py
separates receipt/asset/package/local card validation, model load and
per-input inference; retains original CUDA float16 local model card and
chunking 20s/320000 frames, PCM16 temporary chunks, batch1 and silent/
short gap semantics. Requires qualified preexisting exact local card,
does not create or change it. Input expected SHA checked before/after,
bounded PCM16 mono16k <=120s, private scratch, per-track independent
segment list and frame total check. No GPU dispatch CLI. Existing worker
path and deployed bytes must be independently verified before any
actual test; need exact synthetic input plan, interpreter/asset/worker
hashes, resource limits and admitted GPU execution. Loader and actual
soundfile/fairseq2 inference untested. Relay job_01M8RVHK0600GTGBKSQE3NTSM3
EXIT0 compile and2/2 mocked inference tests: same model object across
two calls, short/silent gaps and chunk timestamps, pin refusal and
invalid model response. Script SHA
723b501f2a7b0f047e01f73cd30cf674a1164410f11bc749e5ca58e21d11afed,
test SHA fcf02f578a93930e054ada770441d03aa7850ac87902c71ac2d534284ef70dc9.
No new ASR accuracy or residency performance claim. Actual baseline
comparison and per-batch asset checks remain required. Demucs resident
adapter and full stage-major pipeline pending. Browser post-fix P2
still pending; actual references absent. No new review until meaningful
GPU adapter/admission batch, do not repeat accepted R14 or R17.
