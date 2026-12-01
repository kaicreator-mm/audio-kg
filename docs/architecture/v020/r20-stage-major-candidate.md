# R20 — stage-major integrated candidate, CPU adapters and orchestration

Base R19 c014b2a62e722f1ce7c010f1f11f63d16d821e24; #220/7315014800 ACCEPT_SCOPED, P0=0 P1=0
new P2=0; inherited browser P2 outside gate. Accept R19 actual Omni and
Demucs results, no standalone repeat. Full pipeline direction accepted
prospectively only, no integrated execution admission. CPU opt-in
<=4 tracks, <=120s/64MiB per trusted source and separate ledger remains.
No V100 access or workload this turn.

## Concrete candidate

Research stage_major.py orchestrates two distinct pinned synthetic
PCM16 stereo 44.1k sources (initial <=120s) in seven serial phases:
CPU three observations, original PCM separation preparation, native
Demucs four stems, stem activity/pitch/vocal16, Omni, Whisper, semantic
finalization. No skip of Whisper. Phase callbacks consume exact prior
artifact references, emit exact role sets and runtime/terminal receipt
identities. Private fresh root, capped source copy, verify source
snapshot and artifact SHA/size/PCM/frame metadata, duration match,
recheck prior artifacts at each phase boundary, path containment,
distinct output paths, pinned plan digest and per-phase identity.
One SQLite orchestration writer, one transaction per complete phase,
complete two-track artifact set atomically only after semantic final
callback and final hash recheck. Failure stops all later phases and
leaves no completion, retains valid earlier phase evidence. No
automatic resume/retry, no model scheduling or persistent shared
lease. Orchestration completion is NOT the original producer's
observation/knowledge completion; no knowledge_context, reference or
acceptedClaims. Callback terminal digest is a contract assertion,
not authenticated real process termination; actual supervised
adapter must bind external terminal receipt and effective resources.
Plan source_manifest/profile pins and runtime values require external
verification; initial naming alone is not proof of synthetic source
authority. Plan must be frozen and independently admitted before
actual end-to-end execution.

stage_major_cpu.py provides concrete preparation using existing
unified.transcode FFmpeg argv and exact binary pin before/after.
No truncation within <=120s input profile despite legacy -t600 argument.
Concrete CPU batch adapter calls unchanged accepted run_track in one
interpreter and one separate CPU ledger, verifies runtime/code/source
and exact replay measurement and each stage identity/payload digest,
then exports canonical three observations and private per-track
receipts. Stem CPU helper uses original features.arrangement/pitch and
vocal preparation to mono16k PCM. Finalization calls original
unified.transcript/whisper_candidate, kr.association_inputs and
features.link_text_pitch, existing observation and cross validators,
explicit DEFERRED_MISSING_CANDIDATE_INPUT when original association
availability logic gives a reason; candidate-only output recomputed
before completion. Actual qualified imports, CPU batch, stem analysis
and semantic finalizer integration not yet run in R20; they are
concrete code interfaces, not validated full pipeline. GPU concrete
phase child adapters and supervisor binding still required, preserve
adopted exact model/worker/receipt settings; R18 probe's fixed isolated
fixture pins must NOT be changed/reused as broad admission. Actual
Demucs output from common PCM then same vocal16 bytes into both ASR
models. Neither R19 separate model fixture set nor previous results
are a substitute for that actual dependency chain. Need production
ledger/knowledge integration and equivalent original baseline before
full rollout.

## Tests and bounded next steps

Relay job_01M8S1X7QG00T3WB3HC30KXE8K EXIT0 6/6; successor
job_01M8S1ZJZH00SYBKXS5XBG332A EXIT0 6/6, compiled three files.
Actual local FFmpeg two synthetic PCM inputs, preparation byte SHA
equal to original command. Other phase callbacks/semantic validator
in test are mocks: phase order, full role coverage, stop on failed
Omni, runtime mismatch, artifact drift, final semantic refusal,
no partial completion. Not actual model or full semantic execution.
Exact final SHA256:
stage_major.py be94f6df5253205cd9e8eefbee2739452c1ea651faf1253043722d6a9a1950ea
stage_major_cpu.py f5c684d214f34dea14db61597a349a397c428a0f80d5d1df05cb05a7a23e4d4f
test_stage_major.py eeab2893ff279f4ea677e90e431a0cc5003d01089f6892481f06aa88b7a68980
No new independent review needed for this incomplete successor.
Next implement GPU phase adapters against exact actual pinned worker,
original required stages and external foreground terminal receipts;
verify actual qualified CPU-side integration, then freeze exact
two-track integrated candidate/baseline and one bounded admission.
No real audio or actual reference use yet.

## Whole-song qualification (separate from current candidate)

Original unified producer permits durations to 600s; current shared
CPU candidate <=120s/64MiB is intentionally narrower. Do not simply
raise MAX_SECONDS or chunk full-track feature computations: beat
tracking, harmony embeddings/repetition, onset and temporal context
may change, and stereo PCM alone grows linearly. Prioritize common
whole-song range 120–360s as a proposed target (not a new accepted
limit), preserve complete EOF and source/stream/PCM identity, measure
actual transient feature arrays, decoder and process-tree memory;
choose RAM cap based on measurements. Original ASR chunking retained;
Demucs existing segmenting, no new cross-segment semantics. First
qualify a representative >120s synthetic full source under exact
bounded plan after the short integrated pipeline is correct. Use
actual corpus aggregate duration/size distribution only when
authorized; no need to expand rare long tracks now. No silent
truncation, no claim of real corpus readiness or 2x whole-pipeline
speed. Browser P2 and independent reference authoring remain separate.
