# R13 — owner-directed simpler resource coordination and qualified CPU delta

## Prospective scope adjustment

Owner asked to drop complex cross-project lease and use checks before use,
then approved continued work and reported V100 idle. Adopt the simpler
resource-check + neutral flock approach for future implementation. Freeze
R10–R12 persistent lease/queue prototypes; retain their exact historical
evidence. No claim that the rejected R9 handoff was retrospectively safe.
Do not deploy old or candidate lease wrappers as a new shared dispatch
protocol. Separate project task ownership and existing admission rules.
Use the existing neutral flock inode, held for the entire bounded foreground
batch; both projects should use it. Until MT controller adoption, take
existing MT locks nonblocking as a transitional precaution for Audio-KG
CPU-only tests, and the Audio-KG project lock. No recursive acquisition.
After locks, check real GPU memory/usage and compute processes, conflicting
units, adequate RAM/disk; unknown/busy means stop, not retry blindly.
No shared persistent queue, lease JSON or cross-project state machine.
Prefer alternating complete batches when both have eligible work; no forced
interruption. Check task terminal and resource state before next handoff.
This is a prospective owner scope change for #217 successor review, not
independent closure of historical P1-01..03 or proof of bilateral adoption.
Old log remains unchanged. No new model or GPU experiment admitted.

## R13 actual CPU targeted validation

Read-only job_01M8RS1PBZ00ZP0XP24CCD4FZ8 EXIT0: V100 0MiB/0%,
no CUDA compute processes, ~59GiB available RAM, 718GiB free disk,
old lease state files absent, common lock free. Existing R9 fixtures and
qualified runtime pins unchanged in job_01M8RS38SB00H67R71R1EF9KBF.
Copied all nine exact R12 shared_pipeline source files to fresh private
operator/research-r13, compile passed job_01M8RS4K7K006BMK4GWR4WYKC8 EXIT0.
First dispatch attempt rejected by 4/4 Gateway job-slot limit, not started.
After slots freed, job_01M8RS8VXV00J0MR85EJD961E6 actually ran under
neutral + two preexisting MT + Audio-KG flocks, three consecutive idle
checks, pinned producer/FFmpeg/FFprobe, qualified CPU interpreter,
CUDA disabled, foreground user unit MemoryMax=2GiB, TasksMax=64,
RuntimeMaxSec=240. EXIT1 (test deliberately stopped at first mismatch).
Service terminal output exit-code, runtime4.239s, peak455.2M.
Report SHA256 6f8169c5ea5c49c51e75db6036f7d20ddbf96c7f81e7bf2cfeb828cf9830b6fe.
Exact R9 report SHA a74cd89fd75fe8d9d4d608a6f40c0e9dc1480cf6d123eddf1dd60377380750f0.
Exact historically incorrectly accepted truncated WAV SHA
1f9843cb86c07aa8222b72957644de908cb21188fec1207186ddb1dbc2921f26:
FAILED/TRUNCATED_WAV, zero stage rows, zero completion, expected refusal.
First normal 12s stereo WAV DONE with three stages/one completion in
fresh candidate-only DB; acoustic and production payload digests match
old baseline exactly, harmony_structure does NOT match historical digest
(old a861ebb0c1970a506348e5b777aaccf8511a30226493a2b49c6f948d7980f1ed,
new 32caf6cae73d54a816937d3b2642178b7c7bea6168ff10f89e357c5d2a211445).
Do not use this as successful equivalence or adopted completion.
Actual old candidate DB payload rehashed against baseline digest,
job_01M8RSB49Q00FECZK7VYJ8YQMJ EXIT0: only chord_windows and vector
differ. Same labels/bounds; last-bit numerical differences, e.g.
similarity .8431768648281217 vs .8431768887352465. Cause not proven.
Old R9 measured runs included per-process warmup; R13 first test did not.
Need compare current pinned baseline/candidate under comparable warmup,
PCM bytes, complete payloads and exact replay measurement, no loosened
tolerance. Prepared paired script, SHA
1d65467963e164174827c690749e947c8f0c172e2da4210cc6ae9232223e024d.
Second dispatch job_01M8RSCVJW002FP9JVXNP5KFHJ EXIT1 before launch.
Read-only job_01M8RSDTT000Q1QFA5T1BP14NG EXIT0 confirms no paired unit
or paired report, GPU 15915MiB/23%, one compute app, all four locks
busy. Do not identify holder beyond observed workload or interfere.
Original failed unit terminal MainPID=ControlPID=0 in readback
job_01M8RSA4BG00XK008061CDMQ55; no new CUDA run by Audio-KG.
Paired validation not executed. No full CPU adoption, production
change, new reference, KG claim or independent closure. Retain all
accepted R9 evidence; target only residuals, not full matrix rerun.
Scripts preserved under research/ for traceability; require existing
qualified private fixture layout, runtime and operator guard.
