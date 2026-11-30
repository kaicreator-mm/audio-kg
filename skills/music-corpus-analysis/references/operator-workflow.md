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

## Pilot evidence interpretation helper (#198)

Only the six-track dual-ASR Myanmar evidence receipt format is qualified by
the CLI in this candidate. It checks external evidence SHA, DB and report
pins, cohort/context/harmony identities, duration, stage counts, strict JSON
and basic count consistency. It depends on the prior full replay receipt;
it is not a replacement for runtime replay or independent review. For other
cohorts, extend the adapter and tests instead of changing the expected count.
The helper writes private per-content queues and prints aggregate counts only:

```sh
"$PY" -B "$SKILL_REPO/tools/music-analysis/pilot_triage.py" \
  --evidence "$EVIDENCE" --evidence-sha256 "$EVIDENCE_SHA" \
  --db "$RUN/observations.private.sqlite" --asr "$ASR_REPORT" \
  --aggregate "$AGG_REPORT" --plan "$PLAN" --out "$FRESH_PRIVATE_TRIAGE"
```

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
