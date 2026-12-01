# R21 — concrete model-phase interfaces, readback and supervision evidence boundary

Base R20 6cfca4f7b4424a9b0dfeb1a5d81c7339a00bc57c. Reuse #220/7315014800 and all accepted component
results; no new model load, actual GPU dispatch or V100 access. This is
a prospective integrated candidate, NOT an end-to-end run admission.

## Implementation
stage_major_gpu.py reuses native Demucs batch adapter for two exact
separation_input artifacts, preserving original four-stem hashes and
track names; Omni loads once and passes each exact vocal16 artifact
through previously accepted infer(), retaining existing model/card
verification, parameters and per-track output paths. Whisper loads
once and uses original worker transcribe parameters (language, task
transcribe, fp16, temperature 0, condition_on_previous_text false,
verbose None, word_timestamps false), raw fields unchanged. Existing
worker and model verifier pins, receipt and assets verification before
and after are retained by qualified_whisper callbacks. All three
interfaces check ordered exact input artifact identities before model
load and source hashes before returning. These are phase-child
functions, not actual child CLI or supervisor/scheduler. R20 stage
directories explicitly 0700 to meet native private output contract.

stage_major_boundary.py creates exact request with input refs, plan,
runtime, code and expected limits; accepts child output only when
external observed evidence binds request/result hashes, invocation,
successful terminal and zero main/control PIDs, effective limits,
memory/swap peaks, exact output set and actual input/output hashes.
Stores external supervision receipt and passes its hash to R20
ledger. External observer is trusted operator evidence source, not
child or nominal JSON authority; this is a validation boundary, not
a systemd observer implementation, full process-tree proof or admission.
Actual live cgroup/terminal collection and child CLI must be connected
before real execution. No persistent resource manager, no automatic
retry. Actual resource handling must preserve #218 simplified shared
flock and real resource checks; no new cross-project state.

stage_major_compare.py reads actual orchestration SQLite phase rows
and artifact hashes, checks dependency binding and exact completion
measurements, verifies all 10 required candidate observation roles
and exports 8 intermediate artifact roles per input. Compare contract
requires same exact source selection, plan and complete matched
artifact/observation hashes, including both ASR backends and both
associations. Requires measured positive full arm wall; no tolerance
or omitted stage. Baseline report must be collected from actual
independent original-worker execution, not a copied candidate result.
Comparator alone does not authenticate baseline authority or semantic
validation, or re-run validators; actual baseline runner, external
receipt verification and qualified CPU/semantic adapter execution
remain required. Canonical ASR raw JSON bytes should be used in both
arms (preserve complete content, not serialization spacing). No
knowledge context or original production completion in this candidate.

## Validation
First relay job_01M8S2AK9P00GRBZ67XTRGJBXS EXIT1, Demucs private
output parent mode mismatch; fixed actual phase directory mode to
0700 and test fixture mode. Second job_01M8S2BJ2V001NGC5GPD51M12H
EXIT1 due to inherited test expecting finalize call marker; corrected
test callback instrumentation, no change to comparison criteria.
Final job_01M8S2D5VZ00EN9VW6RQE8CVHH EXIT0 16/16 methods, Python
3.10 syntax parse of stage_major modules. 4 model adapter mocked
tests (native call, exact two uses/parameters, early source drift),
8 orchestration/readback tests (includes prior six and actual FFmpeg
preparation byte-equality plus new complete artifact readback and
completion tamper refusal), 4 external boundary mocked receipt tests
(success, live PID refusal, limit drift, result hash drift). Actual
relay FFmpeg only; no real GPU inference, actual qualified CPU
phase, real final observation validation, effective systemd limit
readback or end-to-end performance measured here. Test report
comparison uses same fixture rows in both arms to exercise equality,
NOT actual baseline evidence. Exact hashes in job output.
No independent review of this partial successor yet. Next priority
actual supervised child CLI/observer + original baseline export,
qualified CPU-side/semantic validation, exact common synthetic
source plan and one cumulative integrated admission review.
Whole-song >120s, browser P2, production ledger/knowledge context
and real references remain separate pending work. No new claims.
