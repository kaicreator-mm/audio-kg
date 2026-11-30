# Operator workflow — portable agent handoff

Use actual task-scoped approved values, not examples as credentials or
authorization. Tool runner needs Linux/Python and the pinned runtime, actual
source, profile and model roots. No server-specific access details in Skill.
Private path placeholders are explicitly local to the selected runner.

## Inputs/outputs

Input contract: issue and exact revision; source authority and selected
source type; raw SHA256 of runtime manifest/profile/selected manifest/expected
map and receipts; exact plan; resource/time budget; private root; declared
mandatory targets; scope and negative checks. Preserve reference inputs
separate from candidate predictions. Outputs: private SQLite, completion
bindings, diagnostic and aggregate reports, receipt with hashes, actual job
terminal state, sanitized counts. No private recording or lyrics in public
handoff. Keep scratch and source separate and delete only task-owned scratch.

## Current command adapters

These are templates after live scope/admission verification. `PY` is the
qualified Python executable, `S` exact producer, `T` matched operator tools,
`RUN` fresh private run root, `PROFILE` pinned private profile,
`MANIFEST` selected manifest, `EXPECTED` exact content SHA map, `PLAN`
externally computed pinned plan, `GPU` and `OMNI` qualified local model
roots, `DAY` date in profile timezone. Do not assume older runners accept
new manifests. Rehash before and after. Existing #196 candidate and #193
candidate have separate branches; do not combine without reconciliation.

```sh
(cd "$S"; sha256sum -c SHA256SUMS)
"$PY" -B "$T/prepare_runtime.py" --root "$GPU" --kind whisper
"$PY" -B "$T/prepare_runtime.py" --root "$OMNI" --kind omni
```

No fresh environment/asset install in verify-only. With exact approved GPU
allocation and common project lock, synthetic smoke for the same plan:
```sh
"$PY" -B "$S/unified.py" --root "$RUN" --profile "$PROFILE" --mode gpu \
  --date "$DAY" --gpu-root "$GPU" --omni-root "$OMNI" \
  --asr whisper omni --synthetic-smoke
```
Real dual-backend execution, only after scope and exact external input pins
verified, guard checks and smoke pass:
```sh
"$PY" -B "$T/resume_completed.py" --runtime "$S" --root "$RUN" \
  --profile "$PROFILE" --manifest "$MANIFEST" --expected "$EXPECTED" \
  --plan "$PLAN" --gpu-root "$GPU" --omni-root "$OMNI" \
  --asr whisper omni --date "$DAY" --retries 3
```
Read-only replay: append `--verify-only` to the same command. Use original
runtime for old results; never write them using new producer. For CPU mode,
use explicit producer pins and fresh root as in pipeline README, not this
GPU controller.

```sh
"$PY" -B "$T/asr_quality.py" --runtime "$S" \
  --db "$RUN/observations.private.sqlite" --profile "$PROFILE" \
  --expected "$EXPECTED" --plan "$PLAN" --out "$ASR_REPORT"
"$PY" -B "$T/aggregate_completed.py" --runtime "$S" \
  --db "$RUN/observations.private.sqlite" --profile "$PROFILE" \
  --plan "$PLAN" --sources "$PRIVATE_SOURCE_ID_ARRAY" \
  --out "$AGG_REPORT" --clusters 2
```
Use only fresh output paths, exact same selection, and check final replay,
DB integrity and foreign_key_check, no historical drift. Completion is not
accuracy or authorization.

## Verified evidence interpretation helper (#198 R3)

Use `verified_triage.py` for any explicitly selected 1–50 distinct contents
in a completed Myanmar knowledge-enabled dual-ASR plan. Supply externally
pinned runtime manifest, profile, expected source/content map, DB and exact
plan. The helper runs both established semantic replay/report operators in
one immutable private snapshot transaction, verifies the exact per-content 11-stage set and
no unresolved FAILED attempts, and regenerates the actual ASR and aggregate
reports rather than trusting report JSON. It publishes three private reports
and a SHA-bound receipt atomically to a fresh directory under a private
parent. No network, decoder or GPU inference. This is a verified-candidate
receipt, not independent review, quality scoring or execution admission.

```sh
"$PY" -B "$SKILL_REPO/tools/music-analysis/verified_triage.py" \
  --runtime "$S" --runtime-manifest-sha256 "$RUNTIME_MANIFEST_SHA" \
  --profile "$PROFILE" --profile-sha256 "$PROFILE_SHA" \
  --expected "$EXPECTED" --expected-sha256 "$EXPECTED_SHA" \
  --db "$RUN/observations.private.sqlite" --db-sha256 "$DB_SHA" \
  --plan "$PLAN" --out "$FRESH_PRIVATE_TRIAGE_DIR"
```

Producer must have stopped all writers and sealed a checkpointed main
database. Coordinate the common project lock and prevent external writers
during the entire consumer operation. Do not checkpoint or modify the
original database in the verifier. Nonempty WAL or rollback journal, or
nonregular WAL/journal sidecar, rejects before capture and before publication.
Copy the original regular main file into task-owned private scratch, bind
the copy to the externally supplied main-file SHA256, check original file
identity/size/mtime/ctime and SHA, then read only the private copy using
SQLite immutable read-only mode. Recheck the original and runtime/input
pins before atomic publication. Empty WAL sidecars are allowed; SHM is
never consulted by the isolated snapshot. The receipt uses
`verified-music-triage/2` and explicitly names the snapshot policy.
This contract assumes a trusted quiescent host/operator; it is not a
security boundary against malicious concurrent writers or coordinated
replacement of executable code and inputs. Never interpret a main-file
hash alone as covering live WAL transactions.

The runtime must be supported by both existing replay operators; use its own
exact producer bytes. Externally pin inputs using the authorized completion
receipt before execution, not a fresh hash of an untrusted replacement.
The old `pilot_triage.py` six-song evidence adapter remains for historical
reproduction only; new cohorts use the general verified helper. Its
`summarize` and `route` functions are reused by the new helper.
Current triage scope is Myanmar dual-ASR; other profiles/modes must obtain
their own validated adapters instead of bypassing these scope checks.

Review queue thresholds are explicit development heuristics: unknown ratio
>=1/2 triggers harmony benchmark, repeated normalized Whisper segments >=1/2
of nonempty trigger repetition inspection; more Myanmar characters AND
fraction for Omni triggers comparative reference evaluation, zero pitch and
zero nonempty Omni segments trigger vocal-presence review. They do not grant
permission or determine a musical fact. Validate against actual data,
reference and task goals; no blind automatic dispatch.

## Agent task packet (fill with actual values)

```text
REPO=
TASK_ISSUE=
PR=
EXACT_HEAD=
EXACT_TREE=
OUTPUT_LABEL=
ROLE=
SOURCE_AUTHORITY_RECEIPT=
SCOPE=explicit bounded selected cohort only
RUNTIME_MANIFEST_SHA256=
PROFILE_SHA256=
SELECTED_MANIFEST_SHA256=
EXPECTED_CONTENT_SHA256=
PLAN=
REQUIRED_TARGETS=
INPUT/OUTPUT_PRIVATE_LOCATIONS=
ALLOWED_TOOLS=
RESOURCE_BUDGET=
SUCCESS_CHECKS=exact terminal receipts, full replay, actual stage coverage
NEGATIVE_CHECKS=content drift, missing stage, malformed output, missing reference
STOP=semantic failure, missing authority, lock/window/disk, unsupported target
EVIDENCE=counts, SHA256, limitations, no private corpus data in public output
```

Example consumer requests:
- A technical executor processes the exact cohort, no knowledge admission.
- A reference author independently annotates frozen clips, blind to model
  predictions; scoring consumer sees paired references only after freeze.
- A harmony experiment consumer compares baseline and candidate on common
  annotated intervals, includes ambiguous/non-triad/negative controls.
- A performance consumer runs admitted equivalent output plans and profiles
  time/memory/resource use without altering musical quality thresholds.
- A reviewer checks exact revision, actual evidence and acceptance scope,
  reuses prior accepted results and writes a scoped decision.


## Next-cohort intake candidate (#199 P1 remediation, #198 R3)

The separate `intake_three.py` is an exact-three Drive-only hash-intake
candidate derived from #190, not an inference runner. Do not invoke it on
actual music until the independent P1 closure and exact source-scope
admission. Freeze selected metadata proposal with exactly three objects,
private history mapping containing all eight prior distinct content hashes,
and the external per-source authority record. Each authority entry contains
decision AUTHORIZED_PRIVATE_HASH_INTAKE, evidence_sha256, provider_id,
observed_version (exact selected ModTime string), provider_revision_id and
provider_md5 (lowercase 32 hex). Use private-source-rights-scope/2. The top-level record binds
profile/proposal/history/review receipt SHA256. Pre/post download rclone
stat must match provider object ID, size, observed modification time and
provider MD5; downloaded bytes must match the pinned provider MD5.
Those stat observations are NOT immutable provider revision IDs. In R4 the
actual current revision ID was obtained separately from Drive revisions.list.
The rclone 1.60.1 backend exposes MD5, not SHA256 or revision metadata. An
authorized operator must query Drive currentRevisionId again for precisely
the three pinned objects before running intake, and again after the
transfer, before adopting the bundle; compare with the private scope/2
record and freeze the externally verified pre/post evidence. If any ID,
revision, size, mtime or checksum differs, HOLD the bundle and stop. MD5 is
a provider checksum, not cryptographic provenance against deliberate
collisions; exact SHA256 is frozen from independently checked retrieved
bytes, not supplied by Drive. Every later producer download must match it.
The intake program verifies stat MD5 and locally computed MD5 but cannot
itself query Drive revisions.list; the external revision check is mandatory,
and the receipt expressly requires that external check before adoption.
Do not substitute a fabricated version or treat this as immutable
revision-specific retrieval.
The operator requires the exact current execution manifest, private existing
root, shared lock, resource guards, 64 MiB/file, bounded timeouts, and all
three unique new contents; no retained audio, no publication on failure.
Require nonempty canonical YYYY-MM-DD, valid calendar date, current date
in the pinned profile timezone and open window; recheck before and after
stat/download and before publication. No empty-date bypass.

```sh
"$PY" -B "$SKILL_REPO/tools/music-analysis/intake_three.py" \
  --runtime "$S" --profile "$PROFILE" --proposal "$PROPOSAL" \
  --history "$EIGHT_CONTENT_HISTORY" --rights "$RIGHTS" \
  --profile-sha256 "$PROFILE_SHA" --proposal-sha256 "$PROPOSAL_SHA" \
  --history-sha256 "$HISTORY_SHA" --rights-sha256 "$RIGHTS_SHA" \
  --review-receipt-sha256 "$REVIEW_SHA" --root "$PRIVATE_PROJECT_ROOT" \
  --out "$FRESH_PRIVATE_INTAKE_DIR" --date "$DAY"
```

R4 metadata-only preflight froze exactly three actual Drive object IDs,
stat sizes/mtime/MD5 and current revision IDs; no new audio was acquired.
CLI date-window and checksum regression uses synthetic stub rclone only. Separate exact execution plan,
resource admission and same-plan smoke remain required after successful
intake. The local storage adapter has its own review gate.
