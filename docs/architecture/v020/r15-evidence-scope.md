# R15 — R04 frozen reference-unit scope correction

OUTPUT_LABEL=AUDIO_KG_V020_A2_R15_R04_REFERENCE_SCOPE_REMEDIATION
REPO=kaicreator-mm/audio-kg
WORKSTREAM_ISSUE=#209
REVIEW_TRACKING_ISSUE=#234
PREVIOUS_REVIEW_ISSUE=#217
REVIEW_HEAD=0ffd37ed024f064c1b5bd4547f83583c2909279c
REVIEW_TREE=aedb054e825f523ed65fa7f76e3607b800f8ef26
REVIEW_VERDICT_COMMENT=7371081201
BASE=812745f652c3f39179f98d76ae008c42c99b26d2
SCOPE=R04 evidence-chain P1-06 and P2-04 only
STATUS=ACCEPT_SCOPED_RESEARCH_ONLY
acceptedClaims=0

## P1-06 — bind the exact frozen reference unit

The prior R11 observation carried only the song/content binding. A same-song
reference for an unrelated interval could therefore be marked SUPPORTED.

The R15 candidate makes the reference scope mandatory at observation creation.
The scope is a frozen 20-second blind-reference unit and carries:

- opaque unit identity;
- source content identity;
- exact clip-byte SHA-256;
- pinned blind-manifest SHA-256;
- pinned private source-to-unit mapping SHA-256;
- exact source-track interval in integer milliseconds.

`observe(task, scope)` validates the scope shape, digest fields, content
binding and 20-second interval. `verify(observation, reference)` requires
the reference to match the observation's unit, clip bytes, manifest, mapping
and exact interval; same-song identity alone is insufficient. Missing scope,
wrong content, wrong unit, wrong clip hash, wrong manifest, wrong mapping,
wrong interval and non-20-second scope fail closed.

This helper performs structural binding only. The caller must resolve the
scope from the exact pinned private mapping, blind manifest and clip-byte
receipt. It does not authenticate private receipts, prove actual listening,
or establish reference truth. The existing knowledge-consumption admission
gate remains authoritative; the research helper's `admit()` stays disabled.
No private mapping, manifest or clip bytes were read or transferred during
this implementation/test pass.

## P2-04 — persist the effective generalization threshold

The cross-song result now records `required_songs`,
`supporting_song_count` and `underpowered`. The threshold remains
configurable; the record preserves the exact value used so a two-song
experimental threshold cannot be mistaken for the default three-song rule.

## Verification

Executed on the relay in an isolated temporary directory; no V100 connection,
GPU work, private audio or real reference data:

- `py_compile` for the changed modules/tests: EXIT 0.
- `test_evidence_chain.py`: 12/12 PASS.
- `test_paired_contracts.py`: 5/5 PASS.
- Combined focused suite: 17/17 PASS, EXIT 0.
- Negative probes cover missing scope, wrong content, wrong interval, wrong
  unit, wrong clip hash, wrong manifest, wrong mapping and observation-scope
  tampering.
- Threshold probes confirm that the effective threshold and underpowered
  state are present in the returned cross-song record.
- Research-only `admit()` still rejects a caller-supplied nominal receipt.

## Remaining boundaries

## Independent review #234 — ACCEPT_SCOPED

P1-06 exact reference-unit binding and P2-04 effective-threshold persistence
are accepted for this structural research-candidate scope. The exact source
and test blobs were independently inspected; py_compile passed and the
focused evidence-chain/paired-contract suite passed 17/17 on the relay
(review job job_01M8XCKF2Y00GZDG7TWNTQK56Q). A scan of all 78 Python files under
tools/music-analysis found no observe() consumer outside this module's tests.

The scope helper does not authenticate private receipts or establish
reference truth. Future callers must resolve the exact tuple from the pinned
private source-to-unit mapping, blind manifest and clip-byte receipt before
reference verification. The existing knowledge_consumption gate remains the
only admission authority. No private mapping, manifest, clip, audio or human
reference bytes were read; all 44 blind units remain UNANNOTATED pending
#229. R04 has admitted no fact (acceptedClaims=0). The separate R03 delivery
remains ACCEPT_SCOPED under #233; this R15 review does not change it.

R12–R14 CPU/lease findings on #217 are not changed or reclassified by this
R15 delta. In particular, this commit does not authorize a shared V100
dispatch, production adoption, reference authoring, CER or quality claims.
