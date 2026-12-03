# A2 execution decomposition and first shared offline contracts

Parent #203, overall #155. #204/7280657996 ACCEPT_SCOPED, no P0/P1/P2:
eleven actual distinct technically completed tracks, fresh three accepted,
44 duration-only reference units accepted, bounded conditional reference
materialization and eligible blind authoring admitted. Offline/synthetic
research only for new tool/algorithm implementations. Real GPU/new external
assets still require exact conditional admission.

## Ownership / dependency DAG

- R00 stays in #203: common source/rights/version bindings, sample recipe,
  exact 44 clip hashes, independent blind lyrics/music references and
  predeclared partitions/metrics. Do not materialize separately by each team.
- #206 R01 lyrics: exact paired units and clip bytes, reference state and
  normalization, existing #189 CER primitive, route/fallback/segmentation.
- #207 R02 music structure: duration-weighted chord events, estimated beat
  and accompaniment controls, pitch and structure; shared R00 annotations.
- #208 R03 performance: phase telemetry, equivalence, worker lifecycle and
  bounded CPU/GPU overlap. One GPU resource lane, no conflicting launches.
- #209 R04 evidence/knowledge: extend existing knowledge_consumption
  contracts, not a replacement admission mechanism. Candidate review tasks,
  verified observations, applicability/counterexamples, separate fact
  admission, shared Skill ledger.
- R05 tool qualification is assigned to the consuming issue; consolidated
  tool catalog and R06 cumulative adoption/review remain #203.

Develop independently where possible in the monorepo. Combine ready exact
deltas and reviews instead of four independent review cycles per small
change. Share frozen baseline/inputs and record per-issue terminal receipts.

## First offline contract prototypes

New research-only paired_contracts.py, test_paired_contracts.py,
clip_recipe_probe.py. Job job_01M8PDHMP400MNQ3EC29DG4R12 EXIT0:
5/5 unit tests on relay and V100 (same test methods, not 10 unique tests).

R01: exact set of frozen opaque unit IDs and input clip SHA256, matching
reference and each expected backend prediction, explicit excluded
UNINTELLIGIBLE/UNANNOTATED/MIXED_LANGUAGE. NO_SINGING requires empty text.
Pass eligible pairs to reviewed #189 metric implementation (not bundled
or called by this helper). Empty pair set remains unscored. No assumption
that a non-whitespace TEXT is normalized nonempty; require normalized
text state, independent author, author qualification, reference byte
receipts and prospective plan/margins before real scoring. This is
contract-shape development, not a completed evaluator or reference author.

R02: exact duration intersection primitive on integer ms partition,
full reference/prediction coverage; crossing boundaries accounted for
rather than excluded, wrong/abstention/negative/excluded times separate.
Test 400 ms correct triad, 100 ms false negative-interval label, 200 ms
negative abstention, 300 ms excluded ambiguous; incomplete coverage
rejected. No real chord reference or accuracy.

R03: comparison contract requires same input and output SHA, same explicit
phase set and nonnegative bounded monotonic duration values; different
output rejected. Synthetic fixture ratio is not actual speedup. This
does not implement timing instrumentation, GPU scheduling or residency;
actual cold/warm model tests and peak memory remain later.

R04: candidate task contract binds content/plan/context/stage/payload/
profile digests, existing claim references, reference requirement and
route; rejects already-reference-verified or execution-authorized or
claim-admitted input; no proposed proposition, reference receipt or
admission granted. No actual new KG facts or batch extraction yet.

## R00 source metadata and clip recipe preparation

Actual read-only V100 metadata preflight
job_01M8PDCXNH005977CB9GE3NMTS EXIT0: six historical manifest/map pins
matched, 11 exact distinct contents; 11 provider object IDs, size, mtime,
MD5 matched existing selection size/mtime, no new audio. Private
operator/reference-preflight-204/stat.private.json SHA
40b73406d8466e81c0b8ae2b8b6d37692df3112ae7e5726b70bebe49f85cbb30.
Current Drive revisions.list current revision for all eleven obtained,
size matched; latest three matched their earlier exact revision and MD5.
job_01M8PDKJ5900KXVFCN3XQ07E3P EXIT0 current revision receipt SHA
961c6bc207aeaac96afe9548c112a07b963576865e6d02839fb2c6cc8c65e3c8.
Older eight historical revision IDs were not established; current version
is prospective evidence, not proof of historical revision. Need bind
prior owner authority, exact content SHA from accepted maps and current
version before materialization; do not infer missing historical evidence.
No real clips or raw audio acquired in this batch.

Synthetic recipe report SHA
41e75035dab902dea0bd0177ba464e124d74fb36ba4669e92f08ce8ccbfa0173.
FFmpeg 8.0.1-3ubuntu2 executable SHA
bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6.
First audio stream, resample 16k, mono PCM s16le, atrim exact sample
start=16*start_ms/end=start+320000, strip metadata/chapters, bitexact
WAV, strict RIFF fmt/data only. Three synthetic 20s clips at start,
non-integer-second offset and exact end, exact byte match to original
synthetic PCM; too-short and negative offset rejected. Test uses 16k
mono source; resampling/downmix equivalence on other formats not yet
qualified. This is an ASR-oriented recipe probe, not a frozen sole
music annotation recipe. Prefer a high-fidelity reference representation
for qualified music listeners; derive ASR input from same frozen
interval with explicitly pinned transforms and independent byte hashes.
Decide common reference representation and qualify resampling, stereo
and compressed input boundaries before real materialization. Stay within
#204 exact 44 units and no unauthorized external transfer.

Next: complete actual R00 authority and recipe prerequisites, then
conditional materialization under #204 (no new review of unchanged
accepted reference-unit freeze). If no qualified actual listeners,
keep references UNANNOTATED; do not fabricate reference truth. Parallel
R01–R04 offline/synthetic development allowed; one batch exact review
when needed. No model or production changes, CER, real-song quality,
speedup or knowledge admission in this delta.

## R2 — executed research prototypes and reference preparation

### R01/R02 paired metrics

Imported the exact accepted offline metric primitive from #189
02f174e6f0152a2fbe75ee4e02049653a13d0c28, unchanged bytes SHA256
f52989258f67ba3570e07319ec8c34bf899abecfa363deba9728b7a8573ccde6.
The research-only paired_evaluate wrapper consumes exact unit/clip/backend
pairing, rejects normalized-empty TEXT (including punctuation-only),
reports pooled micro CER and unweighted macro CER per scored track,
and retains empty-reference false output counts. Unannotated/uncertain/mixed
units are excluded explicitly. The chord wrapper aggregates exact
partition-intersection milliseconds across all declared units, with
coverage and negative false labels; zero denominator remains null.
Both are offline primitives, not actual authenticated reference consumers:
author, adjudication, clip/reference bytes, plan, prospective margins,
vocabulary/applicability and track partition must still be verified.
R02 caller must externally bind actual clip and prediction identities.
Job job_01M8PEJXZ1002PA8VG00GK871Q EXIT0: 8/8 combined tests on relay and
V100, including distinct track-weighted vs pooled CER, normalized empty
TEXT rejection, empty-reference false output, and time-weighted chord
abstention. No real CER or chord accuracy.

### R00 music reference recipe and exporter

Selected candidate common reference representation: 48 kHz PCM16
preserving mono/stereo channels. Higher fidelity than ASR-specific
16k mono, not bit-identical original for resampled/quantized sources.
First audio stream, complete decode then trim by decoded sample index
start_ms*48; no source title/metadata in clips. ffmpeg binary pin
bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6.
Same job above executed six positives (48k mono WAV, 44.1k stereo WAV,
44.1k stereo MP3, start at 0 or 777ms), each 960000 frames with PCM
identical to matching full-decoded slice; three too-short negatives
rejected. Strict RIFF fmt/data only, no source metadata. Synthetic report
SHA 40bc2c637ebcaf235cf4cdb7b3da6ce8ef9179cf8921629fed8c03c7e81696b0.
reference_clip_export decodes once per source, checks exact input SHA,
four disjoint 20-second units, opaque unique IDs and bounds, preserves
channels, writes and validates private clips, atomic fresh output. One
synthetic end-to-end test job_01M8PEVG2600PWTR8402ABNEE7 EXIT0: four
exact clips, rejects existing output, wrong source SHA and late
out-of-bounds clip without publication. No actual source acquisition or
clip materialization yet. Exporter is a local byte-production primitive,
not a standalone authority verifier: orchestration must require all
11 sources and 44 frozen units, bind #204 canonical acceptance/owner
scope, profile/date/window/lock, exact current revisions pre/post,
historical content SHA, manifest, recipe incl ffprobe pin, and ensure
input temporary originals removed. Prior eight historical revision IDs
remain unknown; prospectively bind observed revisions and compare
retrieved bytes to accepted historical content hash without claiming
historical revision equality. HOLD if exact authority/version/content
prerequisites cannot be established. Actual qualified listeners still
needed; no blind audio/reference provided externally.

### R03 measured decode-reuse substep

decode_reuse_probe ran CPU-only synthetic 30s MP3; 5 alternating trials
per variant, 4 consumers, same mono 22050Hz f32 PCM hashes. Median wall
196605593 ns for four independent decodes plus hashes vs 52804563 ns
for one decode reused and four hashes (~3.72x substep, ~73% less).
Job job_01M8PEN6XN009C8FW0FSPSX6BP EXIT0, report SHA
ec04c67a4b6e54e6bd9d18ba825ef9b01c6955a162f1492b2bda9a6acd98fc82.
This is not production end-to-end acceleration. Shared PCM must be
keyed by source SHA, executable/recipe/sample format, read-only and
bounded, invalidate on drift, qualify all consumers' format and
semantics; no reuse across different stem/sample format/stream.
Persistent actual CUDA models and measured full-pipeline throughput
remain unimplemented/unqualified.

### R04 actual reference task queue

Same job job_01M8PEN6XN009C8FW0FSPSX6BP EXIT0 constructed private
knowledge-tasks.private.json SHA
728249b08ab9782dbaf1495ed744ee5c34eb10ba7d3978f93e0cdbed57c6bde4
from three externally pinned sealed DB snapshots and expected maps.
11 exact distinct contents, 110 unique content/stage tasks, 108
RUN_BOUNDED_CANDIDATE, 2 DEFERRED_MISSING_CANDIDATE_INPUT; each binds
content, plan, context and stage identity, exact stored UTF8 payload SHA,
profile and snapshot SHA, existing claim refs and reference requirement,
missing observations. Source DB pins unchanged. No proposition, reference
receipt or admission, acceptedClaims=0. Reference types: 22 text, 22
syllable/time, 11 each acoustic, instrument/voicing, chord/tuning,
calibrated production, clean stems/listening, and voicing/pitch.
This is a private reference worklist from previously accepted contexts,
not a new fact store or independent semantic replay. No raw observations
or private per-track evidence published to GitHub.

## R3 — bounded materialization and prospective experiment contracts

The earlier verify-only remote job timed out without confirmed termination.
Read-only reconciliation jobs job_01M8PG99E400MNT5D5PVRK8XVA and
job_01M8PG9Y2S0074GFZ398SZB8VG EXIT0 established the prior R2 HEAD,
no materializer deployment or pending/final clip directory, and an
available common lock. Do not count the timeout as success.

The #204 conditional source scope binds private owner/reviewer evidence,
existing maps, freeze, source observations, and tools. Scope SHA
e8daf456cd054657f1d631b9e3e7967f1ea3a34493a2425f3be3cdd8eb036734.
Current revisions re-queried against all 11 frozen objects; fresh
revision observation SHA
11394f1829d3cd939adf5b8f203717dd7c4ae2bd88a8b45e7a108f50567cf95d.
Earlier eight historical revision identities remain unknown. Verify
historical SHA256 on retrieved bytes, not infer old revision ID.
FFmpeg and ffprobe executable pins, date/window and private paths,
12GiB free-space guard, common lock, source <=64MiB and transfer timeout,
stat before/after, MD5 + admitted source SHA256, exact 4 clips/source,
temporary originals and fresh output. No GPU or new source. The
materializer produces a **pending** clip bundle, never reference truth.
External post-transfer revision query and private adoption receipt
required before authorized annotation. Offline scope verification
job_01M8PGD27200Z2BWP9XWTXZWFS EXIT0: 11/44, 56,625,500 input bytes.
Actual materialization and adoption receipts tracked separately in #203.

### R01 prospective deterministic comparison

Clip-specific Omni-only, Whisper-only, dual ranking and conditional
fallback comparison. Use same exact derived PCM/clip per backend (stem
and mix are separate experiments). The draft ranking compares presence
of normalized text, Myanmar letter/mark fraction, nonempty span fraction,
then lack of repetitions lexicographically; Omni wins ties. A triggered
conditional fallback uses the same rank as the dual comparator; no model
output selected using reference truth. Existing exploratory .8/.65/.25
thresholds unchanged. Empty ASR routes to voice review and comparison,
never automatic NO_SINGING. These are hypotheses, not confidence or
known-good selection. Diagnostics must be independently derived from
actual model output and exact clip duration, not caller assertions.
Freeze method variants, preprocessing, exact model/receipt/config
identity, diagnostic derivation, independent noninferiority margin,
empty-reference and coverage rules before reveal. The 12 evaluation
units are from 3 songs with known prior aggregate exposure. No label
or true CER yet.

### R02 stress results

Six new synthetic positive progressions, exact integer-ms partitions
and all times counted. job_01M8PGGBF800FGRDCNP1895K0A EXIT0, stress SHA
540a83eb7efc4eee126e3150c1e6bc2874937894d5f913b980744a3581f2181c.
CQT fixed / estimated-beat correct milliseconds:
normal 4021/8881 of 9000;
+25 cents 4515/7909 of 9000;
-25 cents 4021/6912 of 9000;
fast 1920/5669 of 5760;
slow 11223/13390 of 13500;
strong melody 1009/1478 of 9000.
HPSS estimated-beat same correct time in these cases, with different
abstention/wrong split at +25 cents. Strong distractor defeats all
variants; cannot extrapolate the earlier 97.76% synthetic fixture to
other material. No real accuracy or threshold change; tests motivate
tuning estimation, robust beat handling and actual estimated stems,
not oracle accompaniment. No negative fixtures in this extra stress
suite; earlier negative tests remain separate.

### R03 bounded resident-batch contract

Existing workers.py loads/verifies models per invocation, uses distinct
Omni versus Demucs/Whisper environments. New batch_contract.py tests
ordered immutable request IDs and input/model/config hashes, maximum two
requests, result bytes/hash, single in-process callback and failure
state without retry or completion receipt on partial failure. It is a
synthetic protocol primitive, not a resident CUDA worker, subprocess
supervisor or measured acceleration. Subsequent actual benchmark must
split asset verify, model initialization, and inference of one backend;
test two fixed inputs with isolated loads versus resident single load,
same exact model and parameters, semantic validation and output equality
or prospectively accepted tolerance. CUDA synchronization, actual
memory peaks and wall, cold/warm order; single GPU owner, separate pinned
environments, no new assets or model mutation. Exact conditional GPU
admission still required. No model invocation by these tests.

### R04 private reference task projection

Same stress job EXIT0: experiment-plan.private.json SHA
5e7832ed5cf09418dd60536290748b49a0d7a919822201b45b1f659f4c4590ac.
110 private candidate tasks associated with four opaque frozen units
per source: 8 + 24 development / 12 prospective-evaluation units.
Associations are review-planning only, not proof the full song
observation was verified. Not every reference type is satisfiable
with short clips (e.g. full-track structure, calibrated measurement,
clean stem truth); require distinct applicability/reference scope.
Private map and tasks must not be exposed to blind annotators.
No new claim. 11/11 combined synthetic contract tests on relay
job_01M8PGKJ8H00D3A2454K1MRVQ5 EXIT0.

## R4 — blind authoring, tuning, derived routing and resident benchmark preparation

R00 real clip adoption completed in #203/7282919493: 44/44 stereo 48kHz
PCM16 WAV, 880s, actual adoption
074298e92e060b3ea9697ddd685b3ba5bd0724ec1d37ec8f90ea5362b6911b6a.
No reference truth. R4 blind_authoring.py generated separate lyrics/music
drafts using only the actual blind manifest
2b2a80e5d60713331a73ed8261e0f65a0e7321eb25e7e655e89895099e4b662d.
Private V100 operator/research-r4/authoring-drafts:
lyrics SHA 85fd471a32ce82b52a5b24a56b51fb30ac39e92533b3926bb966fe3b77cfe7f7;
music SHA f9fe5bd378bbab87975b545ab2fbc32fb2771f14a8de448667dee93106dba294.
All 44 units unannotated, zero claimed listening, music 880000ms
UNANNOTATED. Actual job_01M8PH0SZN009GN2ZE3EPM3C2V EXIT0.
Validate exact unit/clip hash, state, full chord time partition,
claimed listening and author declaration, uncertainty/second-listener
queue. This validator cannot establish author qualification, actual
listening, independence, reference-byte freeze or adjudication; no
structural PASS is reference admission. Do not set listened or populate
author declarations on behalf of a listener. The original blind audio
and drafts stay private; no external transfer by this task. Independent
qualified Myanmar listener/music annotator still needed.

R01 lyric_diagnostics.py derives exploratory routing inputs directly
from bounded segment records instead of accepting caller-supplied counts.
NFC Myanmar letter/mark counts, union of nonempty time spans (overlap
counted once), casefold whitespace-normalized repetitions, deterministic
route and dual choice. Reject out-of-bound, unordered/nonfinite times
rather than clip them; caller must supply validated accepted segments.
Punctuation-only text routes to vocal review. This does not implement
production decoder validation, segmentation or accuracy testing. Exact
clip/prediction plan/asset and reference admission remain prerequisite.

R02 tuning_probe.py: 6 earlier synthetic stress progressions plus 5
negative controls, exact 55260 positive ms and 25000 negative ms.
job_01M8PGZAPE00TPCTYZGSYCNAFE EXIT0, report
b1209763322a1413c319835a1ad4925dbbd99c556ec2e0b9de5218dfdcf36f83.
Correct / wrong / abstain ms:
original CQT+beat 44239 /3530 /7491;
explicit fixed tuning 46208 /3558 /5494;
estimated tuning 46692 /3584 /4984;
estimated tuning + simple low-octave weighting 46692 /3584 /4984.
All 25000 negative ms abstained. Estimated offsets in six cases
+1,+25,-24,+1,+1,+1 cents. The original librosa default path differs
from explicit tuning settings; do not attribute all improvement solely
to compensation. Against explicit fixed tuning, estimated tuning adds
484 correct ms, with 26 additional wrong ms. Low-frequency weighting
does not improve this fixture. Development fixture not held-out oracle,
no real-song quality or production threshold adoption. More robust
tuning and actual estimated stems should be compared after reference
admission, not claim a universal improvement.

R03 first bounded real-model benchmark candidate (synthetic audio only):
residency_probe.py SHA
e59f6104a0b7e576295675274563131dbf24079d6676d761d964dc3cda79555b.
Prepared and verified offline job_01M8PH5AYS00WH8AW4GCPFXGE4 EXIT0,
V100 operator/research-r4/residency-plan/plan.private.json SHA
e7f67d8a324de169bf0f38ceb70c07d7e05b86061347c0b7e512826855ff0fd8.
Two 4s synthetic modulated tones, mono 16k PCM16, exact input pins.
Use only current qualified Whisper large-v3 (no new downloads/models)
and existing runtime/profile/worker/verifier/model receipt pins.
One GPU owner under common lock, six child invocations in two
alternating rounds (isolated two process loads versus resident one
load for two requests), 8 total inference calls; each child 300s
timeout. Use the exact current decoding parameters, no sampling change.
Compare canonical raw language/segments hashes across all arms;
stop on any difference; raw hash equality is narrower than production
semantic equivalence, no actual musical accuracy. Measure asset verify,
synchronized model load/inference, allocated/reserved model-phase peak,
and wall per arm including guard/spawn/verification. Cold/warm order
balanced but OS caches not reset; two rounds only, not stable p95 or
production speedup. Child route is an operator-controlled benchmark,
not a security boundary; only run the parent under actual externally
verified independent authority, never invoke child manually. Separate
conditional admission required under #204 before GPU run. Parent uses
the qualified CPU analysis interpreter; child uses existing pinned
Whisper GPU interpreter. No GPU run in R4. Wrong plan pin rejected
without result in job_01M8PH8QRE004J8PGBJBKH5EZT EXIT0.
Read-only actual environment probe job_01M8PH2NT900GM31Y8YW69WB07 EXIT0:
V100 16GB, idle at probe, Python3.10.20, torch2.7.1+cu118,
openai-whisper20250625. Live guards required again.

Combined 19/19 offline contract unit methods passed on relay
job_01M8PH7GZ500H68YTWSF6Y6N55 and V100
job_01M8PH8QRE004J8PGBJBKH5EZT EXIT0. No production change,
no new package or asset install, no accepted knowledge or real CER.
Batch review of R2-R4 research deltas and actual reference bundle
receipt, plus conditional synthetic model benchmark admission; reuse
all #204 accepted evidence. Do not require new reference truth for
synthetic performance experiments; real lyrics/music comparison
requires qualified blind authoring and independent reference acceptance.

## R5 — #214 scoped P1 correction and execution boundary

Independent #214/7283518536 and recovery #214/7284631119 accepted
actual 44-clip readback, exact V100 synthetic reproduction and 110-task
replay. Only R01 P1-01 remains for code closure; do not repeat those
accepted reviews. Reference truth still unestablished.

The prospective routing diagnostic now uses a single eligible segment
population: positive duration and at least one NFC Unicode letter/mark.
Pure punctuation, symbols, numbers, whitespace and zero-duration
segments supply no route text, character count, span or repeat
denominator. Repeat keys are casefolded NFC letters/marks only, so
punctuation changes cannot evade repetition detection. The raw text
budget still covers all segments. Mixed meaningful/noise text in one
positive-duration segment contributes its whole segment interval; this
is a segment-level proxy, not syllable or vocal coverage. All existing
timestamp rejection and exploratory .8/.65/.25 thresholds retained;
no automatic NO_SINGING, no production change, no CER.

Reviewer counterexample 0.1s Myanmar text +19.9s punctuation now yields
0.1s coverage, 1 eligible segment, COMPARE_FALLBACK. Six additional
test methods cover exact counterexample, symbol/digit/zero-duration
exclusion, repetition denominator, mixed/65% boundary, dual ranking
and raw budget. Existing duplicate/overlap and timestamp negatives
retained. Relay job_01M8PMKSES00CM8D0Y65FN24D2 EXIT0 and V100
job_01M8PMN2RY00QKDZTT8B54NKEB EXIT0 25/25 combined tests each.
Private regression receipt SHA
4e42daeb9a82bdade37d3a58010273e625046fe46838419a701566a836e4a7d3.
Pending independent scoped P1 closure. Historical shadow routing counts
use earlier diagnostics, not a post-fix replay or proven skip policy.

R03 #214 conditional synthetic-only residency admission remains valid
for the exact prior plan/script. Live read-only probes
job_01M8PMFGGW009V65R9XQVCX4QT and job_01M8PMGAHS00802R61A7MWZA96
EXIT0: connection restored, ~1022 GiB available, original plan/script
hashes match, initial transient 19 MiB/20% followed by 0 MiB/0% and no
compute apps. These are snapshots, not dispatch authority. The subsequent
actual execution request was declined by the execution tool; no attempt
to bypass it. Read-only reconciliation in job_01M8PMN2RY00QKDZTT8B54NKEB
confirmed no admission, dispatch marker, terminal receipt or result in
the exact plan directory. No actual CUDA experiment or measured
residency speedup. HOLD execution; any future dispatch needs the full
#214 conditions and an allowed execution path, sufficient remaining
window and no prior attempt. No new model, corpus, actual reference,
knowledge admission or production rollout.

## R6 — usable blind authoring, register ablation, cache and comparison

#215/7284917267 ACCEPT_SCOPED, 0/0/0, R01 P1 closed; all R1–R5
offline scope accepted, inherit exact #214 private readback and replay.
Do not repeat those reviews. The unchanged #214 synthetic residency
plan remains conditionally admitted but actual dispatch was declined
by the execution tool; no retry or bypass in R6.

### R00/R01 — offline annotation workbench

Open research/blind-workbench.html locally in a browser supporting Web
Crypto. Select only the authorized blind manifest (pin from the
accepted receipt), one's own lyrics or music draft, and the opaque
WAVs. Manifest/draft exact shape and unit/clip hash binding checked;
verify each actual WAV SHA before playback and saving current unit.
Playback controls, explicit listened/uncertainty declarations, raw
lyrics and state, or complete 0..20000ms chord partition entry, notes,
progress, and explicit JSON download. No network, external libraries,
predictions, source identity or private mapping; CSP blocks network
connections. Do not provide the second author with the first author's
draft. Save per unit, then export before closing; unsaved field edits
are not exported. Keep author identity/qualification unchanged after
declared listening. The user must verify that the selected blind-only
files are actually authorized; manifest pin is not access control.
The authoritative existing Python blind_authoring validator and
independent qualification/listening/adjudication remain required.
No automatic listening declaration or model generated labels.

Node static syntax and 10 pure contract assertions job
job_01M8PNZBF200RJM19Y61EH0N90 EXIT0, persisted test_blind_workbench.cjs.
Tests interval partition and state/label, manifest/unit/clip identity,
unexpected prediction/source fields. Not a browser UI/audio playback
or download integration test; actual browser smoke remains required.
Same job V100 30/30 Python tests and exact existing two draft hashes,
44/44 UNANNOTATED lyrics and 880000ms UNANNOTATED music, zero declared
listening; Node not on V100 PATH. No real audio transferred or played.

### R02 — register-restricted chroma and blend

register_probe.py synthetic CPU development benchmark, job
job_01M8PNRJ6R00VT2H2NFE1DQQAZ EXIT0, report SHA
831f5eda265133a608b2b0b6bde25ad0c0ddb4aebab771f80e8197f256028f9a.
6 positive progressions x9000ms, different lead registers, amplitude
and harmonic content, inversions; 5 existing synthetic negative
controls x5000ms. All variants use identical estimated beat boundaries,
explicit tuning, similarity/margin gates. Compare full chroma, C2
three-octave chroma, equal normalized blend. Correct/wrong/abstain ms
of 54000:
- full 24715 /12269 /17016;
- low 27572 /6466 /19962;
- blend 36004 /6497 /11499.
All 25000 negative ms abstained. Blend benefits high-register
distractors but not low-register overlap: same-register strong case
0 correct for all; overlapping harmonic case blend480ms vs full1478ms.
Do not call this source separation or generalized chord accuracy.
Further independent real references and estimated-stem experiment
necessary. No threshold or producer change.

### R03 — bounded PCM cache candidate

pcm_cache_contract.py demonstrates immutable bytes and LRU eviction
with bounded retained payload bytes (max256MiB), source/decoder digest
and stream/rate/channel/format recipe key, frame-aligned bytes, cache
miss/hit and invalid payload rejection. Five new Python methods across
this and annotation comparison; total 30/30 on relay
job_01M8PNSXQD0073E3BW678XFQ34 and V100
job_01M8PNZBF200RJM19Y61EH0N90 EXIT0. Not a full process memory bound:
caller may retain returned buffers, producer allocation is outside
budget, no synchronization, no persistent cache or cross-process
ownership. Source/decoder pins are caller-provided; actual production
integration must verify source/decoder bytes and full exact transform
(including resampler/filter/channel mix/start/end/runtime identity),
bind outputs and limit prefetch/producer allocation. Do not reuse
across different stem or transform. No actual GPU residency run or
new acceleration claim.

### R04 — independent-draft comparison

annotation_progress.py compares two separately supplied, structurally
validated and hash-pinned blind drafts with distinct declared author
identifiers. Tracks incomplete listening, uncertainty, state/normalized
text mismatch, applicability and full duration-weighted chord interval
disagreement; distinct interval partition representations of identical
events compare equally. Every unit remains NOT_ADMITTED; even agreement
requires independent adjudication. No automatic selection of truth,
no proof that author identities are different qualified people. Only
synthetic comparison tests; actual drafts remain unannotated.
Do not treat the private comparison queue as a verified reference
or expose a prior draft to a blind second author.

### Next decision

Use the offline workbench to reduce human annotation friction.
No additional historical review, no forced actual experiment before
qualified references and prospectively accepted plan/metrics/margins.
Keep the #214 synthetic residency execution blocked until an allowed
execution path and live gates are available. Candidate R6 tools may
be batched into the next necessary independent readiness review.
No reference truth, CER, real-song accuracy, KG claims or release.

## R7 — existing feature function integration and tool adapters

R1–R5 independent acceptance remains inherited. R6–R7 are research
candidates, not producer adoption. No real audio acquisition, new model
installation, GPU run, or reference truth.

### R03 measured CPU feature integration

Actual V100 CPU job job_01M8PPR19R00VB8169P9B4TCEM EXIT0, private
operator/research-r7/pcm-feature-integration.json SHA
ee1a92d59274e8984115a1b86b7c9f20343a7c00e2461c9f39e45678f2265c36.
The current exact producer uses four identical mono decodes across
acoustic/basic (two), harmony and production (one each); stereo
production also has a separate stereo decode, intentionally unchanged.
Research-only synchronous per-source adapter calls the unmodified
pinned acoustic/features functions, checks runtime manifest and FFmpeg
executable, uses the existing exact mono decode as producer, and
retains immutable PCM bytes. Returns independent writable arrays as
before; never shares mutable arrays or caches across source files.
For two synthetic 12s stereo fixtures (WAV and MP3), compare canonical
complete acoustic/basic + harmonic_structure + production result
hashes, four original mono decodes vs one actual decode with three
cache hits. Each variant warmed, then three alternating measured rounds
per format, all output hashes exactly equal. The temporary function
substitution is restored in finally; no producer file or observation
database changes. Actual median wall and mono decode times in ns:
- WAV wall 523899922 vs356835874, decode217967709 vs53533668.
  Output f8dc98060ebc7fcc0460f4cf6c843c272cb365f99729845c26b00a0c1600475f.
- MP3 wall435099198 vs301803028, decode172430748 vs41856378.
  Output 15a0127be5425eff39d18b3dc97bc93460f867636200c027af69d014e42b52c6.
Approx 31.9% and 30.6% lower wall for this CPU subset only. Not a
production speedup, no real-song validation, GPU or cross-process
integration. No concurrent monkeypatch or worker safety claim; private
synthetic source stable during benchmark. Next production candidate
should use explicit decoded-input interfaces instead of monkeypatch,
bind full decode recipe/runtime identity, preserve validation/immutability,
measure memory and test complete stage replay under separate adoption
gate. #214 exact synthetic-only residency remains admitted but blocked
by earlier execution-tool decline; no attempt to bypass or redispatch.

### R02/R04 FFmpeg measurement adapter

Same job executed three new parse tests and actual relative-level
synthetic measurements, existing FFmpeg pinned, no new package/model.
Private loudness-synthetic.json SHA
99eaf4314e287426d06835d11b3fc90094a1290001bbb62fdfc11c65592b0036.
5s 1kHz tones amplitude .1 and .05: -23.05/-29.05 LUFS, -20.00/-26.02
dBTP; silence integrated and peak unavailable (null), not zero.
Reject duplicate report, NaN, positive infinity, negative finite range.
Read-only analysis to null sink; exact source and executable SHA
before/after. Candidate outputs include source/tool identity and no
accepted claim. The adapter selects first audio stream and limits
analysis to 600s; do not interpret as whole-track loudness for longer
input. Relative synthetic check is not calibrated EBU R128 or ITU
BS.1770 conformance. Need duration/stream/recipe binding, independent
standard fixtures, qualified reference and separate adoption before
real production metrics or knowledge facts. Existing production proxy
fields unchanged.

### R00/R01/R04 browser smoke preparation

Exact R6 HTML retrieved from Git object as gzip/base64 through authorized
repository access; locally recovered SHA
e4a09373f4f22fbb86dee1e0cca897abdc8528f239493b7cbb9741a8047b5f22.
Chromium and Playwright available in ChatGPT execution environment.
Actual synthetic browser smoke attempt stopped on first file navigation:
net::ERR_BLOCKED_BY_ADMINISTRATOR at local file URI. No interaction,
playback, save/export, or network-behavior result established; do not
bypass the administrator restriction. Relay lacks browser dependency.
Persist portable optional browser_smoke.py, syntax checked only; requires
an allowed local Chromium and Playwright installation. This script is
not itself a browser pass. The actual 44 blind clips and original drafts
were not transferred to the browser environment or modified. Qualified
independent listeners and prospective plan/margins still required.

33/33 cumulative Python test methods passed on relay and 3/3 new
loudness parse tests passed in the V100 experiment job; R6 V100 suite
30/30 inherited, not a new R7 full V100 run. No additional review of
accepted R1–R5. R6/R7 candidate deltas to be batched at next necessary
readiness gate. No accepted claims, CER, real-song harmony accuracy or
actual CUDA residency result.

## R8 — explicit shared input and feature equivalence

Research-only candidate, not a production patch. Explicit variants of
the original acoustic/basic, harmonic_structure and production
functions consume one per-source Context. Preserve existing formulas,
thresholds and output structure. No monkeypatch, no database writes.
Context verifies pinned source and decoder, uses the qualified runtime
manifest in the benchmark, retains immutable PCM/STFT magnitude/chroma/
onset/centroid arrays and uses separate stereo decode only when applicable.
Candidate limited to <=120s, 96MiB retained-array budget; not a process
RSS limit (temporary arrays and decoder allocations are outside it).
Trusted stable private source and sequential use only. No cross-source
cache, no independent producer/runtime admission. Exact FFmpeg PATH,
packages, full recipe, source snapshot and stage identities need
verification in a production integration.

First trial job_01M8PQ9QCW00XX5VA4KDSWBDJT EXIT1: output mismatch on
stereo WAV. Preserve C/F contiguous array layout when freezing bytes
rather than converting everything to C layout. Do not claim a proven
sole cause beyond the corrective change and reproducible result.
No tolerance relaxation. Successor job_01M8PQARAS005MRDPGHJ8BGJB9 EXIT0,
private operator/research-r8/explicit-feature-probe-r2.json SHA
c96a928781f81911ffa5953b152ab60830d4c34e75a8d125084b30628d1b2131.
Six synthetic fixture cases (warmup and three alternating measured
rounds per arm), exact canonical complete feature output hashes equal
in all measured repeats. Median wall baseline/shared ns:
12s stereo WAV 501236674/262250455; 12s MP3 416932174/222202314;
8s mono WAV 353518243/160879570; 2s silence 253415603/108382816;
1s stereo noise 341861381/168849317; 60s stereo WAV
1042611065/624849451. Longest retained arrays 16041440 bytes.
One mono decode rather than four; one explicit STFT/chroma/onset/
centroid rather than two for non-silence; silence bypasses features.
Do not count internal MFCC/onset transforms as eliminated. Stereo
decode unchanged. CPU subset only, synthetic inputs only, no real
song or GPU/full pipeline speedup. No claim beyond tested durations.

R02: beat_reference.py prospective one-to-one maximum-cardinality
ordered event matching, strict integer-ms time bounds/order, explicit
tolerance (default70ms candidate, not a universal standard), null
undefined metrics, no metrical-level correction or downbeat inference.
No real beat truth or accuracy. R04: tool_evidence.py structural
research envelope for R7 loudnorm payloads, binding content/plan/
context/stage/profile/runtime/tool SHA and whole bounded first-stream
recipe and canonical payload digest, no proposition/reference/admission.
Inputs are caller-supplied: does not verify actual database stage,
duration, execution receipt, calibrated measurement or applicability.
Require those and independent reference admission before any use as
knowledge. No new factual assertions.

R01 actual listening/annotation and browser smoke remain blocked;
no fabricated label or real CER. R03 exact #214 synthetic residency
admission unchanged, earlier execution-tool decline remains HOLD;
no bypass, dispatch or GPU result.

37/37 pure contract tests relay, four new tests V100 in
job_01M8PQC76W00KHNDVJV44A5X0Y EXIT0. Full 40/40 cumulative Python
suite on pinned V100 CPU interpreter job_01M8PQDRG500R5QY4GKHJ46P5F
EXIT0; includes immutable C/F layout, noncontiguous/finite/budget
rejection. Candidate R6–R8 cumulative independent review now
appropriate; reuse #215 accepted scope. Production adoption, actual
references and GPU execution remain separate gates.

## R9 — local implementation agent takeover: CPU integration candidate, P2 closure, actual residency run

Independent #216/7286332930 ACCEPT_SCOPED_WITH_NONBLOCKING_P2 (P0=0 P1=0
P2=2) inherited; R1–R8 accepted scope not repeated. No R9 commit existed at
takeover (R8 HEAD 4e5d3a42 remained the remote tip), so the unconfirmed R9
remediation of the previous session was redone from R8. Design in
`cpu-integration-candidate.md`; tool notes in `tool-catalog-r9.md`; lyric
pre-registration draft in `lyric-paired-preregistration.md`.

### Cross-project V100 lease (mt-pruning-platform#27)

The single V100 (CC-LAN200) serves both projects; their per-project locks do
not know each other. `tools/music-analysis/v100_lease.sh` is now the single
mutual-exclusion point: neutral shared flock held together with the
pre-existing mt-pruning `pipeline.lock`/`batch.lock`, persistent
`lease.json`, append-only `history.ndjson`, quiescence from several signals
(GPU memory and compute apps, active `rNN-*` units, mt processes, load, disk —
never GPU utilization alone), command in a transient unit with
`KillMode=control-group`, tree verified terminated before release.
`wait_then_run.sh` queues one batch behind a running wave with a settle
re-check. Observed today: MT waves `r27-direct-k64-dev78` (ended 06:02:40),
`r28-q4-fullgpu-panel78` (06:17:27), then `r28-build-round1`,
`r28-flex-build-b/d/e`, `r28-t02-round1` chained back to back; the audio-kg
CPU batches queue behind them and never overlap a wave.

### R03 — #214 synthetic Whisper residency executed (GPU_EXECUTION=YES)

Dispatch basis and terminal receipt on #208 (comments 7293741017,
7293851046). Chain: Owner takeover directive + independent admission
#214/7283518536 (validity #214/7284631119); the prior HOLD was the previous
builder's execution-tool decline, not a policy HOLD; nothing bypassed.
Canonical receipt bound from the actual comment (review SHA
4d143051cd56fe2c2d939fb8f4536effd46c05d9340c35178170dead83876882); 17/17 live
gates PASS at 06:21/06:23 +08:00 (pins, producer `sha256sum -c`, fresh, offline
plan and model verify, window 1146 min, disk, V100 idle, lock, supervision).
One bounded parent run under the lease 06:23:29–06:25:35 +08:00, unit
`akg-whisper-residency-214` Result=success, 6 children / 8 inference calls,
result SHA 92dcf39adf334b7ae6cdfce451cce16073658a560c41939b113bc7e66c90df9c:
`SYNTHETIC_ONLY_EXACT_RAW_OUTPUT_MATCH`. Raw decoder output hashes identical
in every child for both inputs. Wall per two-input batch (guard, spawn,
verify, load, infer included): isolated 37.31 s / 39.60 s, resident
19.47 s / 18.99 s; per child model verify 2.09–2.29 s, model load
9.25–9.64 s, inference 0.43–1.50 s per 4 s input; CUDA peak allocated
8.76 GiB / reserved 9.51 GiB identical in all arms; host tree peak 7.2 G.
Limits: synthetic tones, two rounds, not p95, not production throughput, no
OS cache reset; ratio reflects two inputs per resident load. No real corpus,
labels, training, download, resident production service or generalized
speedup claim; separate independent result review required.

### P2-01 PCM_CACHE_CHANNEL_TYPE — closed in code

`pcm_cache_contract.key` now requires `type(channels) is int` (bool is an int
subclass and `1.0 == 1`, so membership alone accepted `True/1.0/2.0`; the
pre-fix module was shown accepting all three). Mono and stereo recipes have
distinct identities; key insertion order does not change identity; stream and
rate also strict. Five test methods (3 new) pass locally; in the V100 suite.

### P2-02 WORKBENCH_LOAD_GENERATION — closed in code, real browser verified

`load()` captures its generation, snapshots manifest, draft and the clip list
before the first await, and checks the generation after every await; every
async error of a superseded load is swallowed (`Stale`) instead of
overwriting the status; `selectUnit()` requires a loaded draft. Real browser
smoke (`browser_smoke.py`, local Chrome 158.0.8127.88 and Edge 158.0.4370.45,
headless, real File reads, WebCrypto, `<audio>`, downloads; no browser
downloaded): 12/12 steps PASS on HTML SHA
ce0e3559ea8055e674021002f9cb00f0c41b17b583e9992c438bed085801b5de — load +
verify + playback advance (readyState 4, 20.0 s, currentTime 0.243 s), lyrics
save/export, attribution lock, unit switch, chord interval partition and
export, tampered WAV rejected, wrong manifest pin rejected, concurrent loads
(delayed A, fast B → B wins, no HOLD overwrite), stale error does not
override, clip selection changed after the click is not mixed in, mismatched
draft rejected, zero network requests and zero page errors (schemes blob/file
only; the page CSP also blocks string eval). Node static test adds seven
load-generation assertions; the pre-fix HTML fails them. This is tool
usability evidence on synthetic clips, not reference authoring: the 44 real
units remain UNANNOTATED (REFERENCE_AUTHOR_REQUIRED).

### R04 — evidence chain contract, R01 — segmentation

`evidence_chain.py` extends the existing candidate task binding with explicit
levels (ALGORITHM_OUTPUT → CANDIDATE_OBSERVATION → VERIFIED_EVENT →
SONG_INTERPRETATION → CROSS_SONG_REGULARITY) and states (SUPPORTED,
CONFLICTING, COUNTEREXAMPLE, UNKNOWN, NOT_APPLICABLE); a reference derived
from model output can never verify, a single song can never generalize, a
counterexample blocks admission, every record stays NOT_ADMITTED until the
independent gate. Eight test methods. `lyric_segments.py`: exact window plan,
IoU duplicate stitching, deterministic concatenation, coverage union, empty
result never becomes NO_SINGING; nine test methods.

### R03 preparation — Omni/Demucs residency and bounded CPU/GPU pipeline (design only, no execution)

The Whisper result fixes the shape of the problem: one model verify + load
(~11.5 s on the pinned V100) costs several times one short inference, so
residency pays only when one load serves many inputs. Omni and Demucs were not
measured; each would need its own exact bounded admission (same design as
#214: two fixed synthetic inputs, isolated versus resident, identical decode
parameters, raw output hash equality, single GPU owner, per-phase timing, CUDA
peak, bounded children, tree-verified termination, no download). No such plan
is dispatched here.

Candidate pipeline shape for a later admission (nothing implemented beyond the
contracts already in `batch_contract.py`):
- CPU lane: snapshot + probe + the shared decode/feature candidate (this R9)
  and ASR-input transcoding run ahead of time, one track at a time, under the
  same external limits; results land in the ledger as stages, never in memory
  shared with the GPU lane.
- GPU lane: one resident worker per model environment (Demucs and Whisper share
  the pinned cu118 venv, Omni its own), consuming a bounded queue (max 2 in
  flight as contracted in R3); each request carries input/model/config hashes;
  the worker returns bytes + hash; no completion receipt on partial failure.
- Single writer: only the controller writes the database; workers are
  process-isolated and own no ledger connection.
- Backpressure: queue full → CPU lane blocks (no unbounded prefetch); memory
  floor and GPU idle checks before each request; the shared V100 lease wraps
  the whole bounded batch so the other project is excluded for its duration.
- Failure recovery: a failed or timed-out request is terminated as a tree,
  its stage stays FAILED with no completion, and the next batch resumes from
  the ledger (REUSED stages are never recomputed); a model-output hash
  mismatch stops the batch (no silent fallback).
- Replay: the existing completion/binding replay plus the raw output hashes
  bound per stage.

Blocked on: exact GPU admission for Omni/Demucs residency; accepted reference
truth before any quality comparison; the MT-Pruning rotation window.

### R03 — bounded CPU integration candidate: V100 evidence (synthetic only)

Deployment: exact trees exported with `git archive -c core.autocrlf=false`
(plain `git archive` on Windows produced CRLF files that failed the producer
pin check). Producer `SHA256SUMS` 9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa
verified on the host; pinned FFmpeg bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6
and FFprobe a6dac1e9e8631e04075d06854cc4069308aec279bb04683b4a0bca5e4f54b2fe;
interpreter Python 3.13.18 with numpy 2.3.5 / scipy 1.17.0 / librosa 0.11.0.
Every batch ran under the shared V100 lease after MT waves ended; every arm
ran in its own transient unit (MemoryMax 2 GiB, MemorySwapMax 0, TasksMax 64,
RuntimeMaxSec 600, one thread). Evidence directory on V100:
operator/research-r9/evidence/<head>/.

Differential (`shared_differential.py`, tree e18e5aabebeac01ddc246e073187b6adedb1370d;
candidate package, differential harness and unit runner are byte-identical in the
final HEAD d87af75189240c82d2c2ab02b150a036fff60a22): full-report.json SHA
a74cd89fd75fe8d9…, status PASS. 27 fixtures, one warm-up plus three measured
alternating rounds per arm, each arm warmed in-process on a separate 9 s input
first (without that, the same baseline code on the same input varied
3.75 s vs 6.58 s from numba JIT and cold caches).
- 19 EQUIVALENT: complete canonical outputs of all three stages identical by
  SHA256 in every measured repeat — WAV 16/24-bit, MP3, FLAC, OGG, M4A; mono
  and stereo; 8/22.05/44.1/48/96 kHz; silence, noise, tone, clipped,
  anti-phase, music-like; 0.6 s to 120 s; FLAC at the exact 120 s cap; a
  truncated WAV (both arms decode the same truncated bytes).
- Decodes: baseline 4 mono + 1 stereo per stereo source, candidate 1 + 1;
  STFT/chroma/onset/centroid computed twice by the baseline, once by the
  candidate (none for silence).
- Out of scope by design: 121 s (DURATION_OUT_OF_SCOPE); MP3 at the exact
  120 s cap (DURATION_BOUNDARY_AMBIGUOUS: the lossy container exposes no exact
  frame count, so a possibly truncated decode is refused); a 115 MB file
  (SOURCE_SIZE_OUT_OF_PROFILE — the bare producer functions have no size
  bound, the producer's `analyze()` wrapper enforces the same 64 MiB).
  Both arms reject: float with inf, 0.3 s, empty, non-audio, random bytes.
- Warm stage compute (sum of three stage functions, median of 3, candidate /
  baseline ratio median 0.42, range 0.29–0.65): 12 s stereo WAV 735 → 284 ms,
  MP3 12 s 658 → 290, mono 8 s 489 → 143, anti-phase 729 → 278, silence
  378 → 138, 119 s 1941 → 1107, 120 s 1914 → 1115.
- Whole-process wall was NOT reduced: ≈4.2 s → ≈4.7 s for 12 s fixtures and
  ≈ equal for 119–120 s. Interpreter start and imports dominate, and the
  candidate adds about 0.5 s per track of identity binding and verification
  (two runtime manifests, snapshot copy and re-hash, original re-hash, ledger
  writes). No end-to-end speedup is claimed for a one-track process; the
  saving only materializes when one process serves many tracks, which is the
  residency/pipeline direction, not this candidate.
- Memory: unit peak 180 → 188 MB (12 s), 377 → 410 MB (120 s); the retained
  immutable arrays are at most 50.8 MB of the 96 MiB budget.

Lifecycle (`shared_lifecycle.py`, final HEAD, lifecycle-report.json SHA
edc720fca68ba290…, 19/19 PASS on a 12 s stereo fixture): fresh run DONE with
completion; replay REUSED x3 with zero decodes and unchanged completion;
ledger-only replay identical; SIGKILL after the first stage leaves exactly one
stage row and no completion, and the next run reuses it and completes with the
same measurement; an exception after the second stage recovers the same way;
runtime drift at the end-of-run check withholds completion and clears on the
next run; a wrong runtime pin creates no ledger; the original file modified
after the snapshot (stat or content) is rejected; a wrong expected content pin
creates no rows; a tampered payload ("stage integrity drift") or write receipt
is refused on replay; the same source id with other content is source drift;
the same content under a new id is content-addressed reuse with zero decodes;
the same content under another plan is recomputed with new identities and
identical payload digests; arrays are immutable and the |STFT| keeps the
baseline's F-contiguous layout (1025 x 517, strides [4, 4100]).

Hard limits (`shared_hardlimits.py`, final HEAD, 6/6 PASS, 119 s fixture):
RuntimeMaxSec far below the real duration → Result=timeout (status 15), no
completion row, tree terminated; MemoryMax 104.8 MB → Result=oom-kill
(status 9) for candidate and baseline alike, peak equal to the cap; TasksMax 4
→ clean exit 2 with no completion; reference peaks 419 MB candidate / 395 MB
baseline under the 2 GiB cap.

Tests on the qualified interpreter (final HEAD): research suite 66/66
(including the librosa-dependent ones), candidate suite 7/7.

Limits: synthetic fixtures only, no real song, no quality claim, no
full-pipeline or end-to-end speedup claim, not production adoption. The
separate adoption gate must decide whether the exactness, bounds and replay
semantics are worth the per-track verification overhead, or whether the
candidate should only run inside a resident multi-track process.

### R02 — defect-focused synthetic chord stress (harmony_defects_probe.py)

V100 CPU, final HEAD, harmony-defects.json SHA 17fae62ae190c113…. 31 fixtures
in nine families, nine in-repo methods over the same chroma pipeline (STFT;
CQT fixed tuning; CQT estimated tuning; + estimated beats; + oracle beats;
HPSS; low-octave blend; bass weighting; HPSS + bass weighting). Cell = triad
accuracy (correct / positive ms) / negative false-label rate:

| family | STFT fixed | CQT fixed | CQT + beats | CQT + oracle beats | HPSS + beats | HPSS + bass |
|---|---|---|---|---|---|---|
| boundary 0.25–4 s | 0.24 | 0.85 | 0.87 | 0.95 | 0.87 | 0.83 |
| boundary legato (150 ms) | 0.08 | 0.33 | 0.62 | 1.00 | 0.64 | 0.56 |
| complex (maj7/min7/dom7/sus/dim/aug) | 0.57 / 0.10 | 1.00 / 0.43 | 0.91 / 0.50 | 0.93 / 0.53 | 0.92 / 0.40 | 0.75 / 0.30 |
| detune ±25/±40 cents | 0.28 | 1.00 | 0.91 | 0.93 | 0.88 | 0.71 |
| inversion / strong bass | 0.19 / 0.07 | 1.00 / 1.00 | 0.95 / 0.99 | 0.99 / 1.00 | 0.94 / 0.99 | 0.93 / 0.99 |
| melody register 60–84 | 0.04 | 1.00 | 0.86 | 0.90 | 0.84 | 0.75 |
| melody strength .2–.5 | 0.05 | 1.00 | 0.78 | 0.77 | 0.76 | 0.59 |

Findings (synthetic development fixture, not real-song accuracy, no threshold
adoption): (1) non-triad chords are labelled as triads 43–53 % of the time by
the CQT variants (STFT 10 %, but only 0.57 triad accuracy): the 24-triad
vocabulary with the .65/.035 gates does not recognise "outside the
vocabulary" — the concrete form of "do not force non-Western or complex
harmony into Western triads"; (2) legato short chords defeat fixed 2 s windows
(0.33) while beat-adaptive windows recover most (0.62) and true beats all of
it (1.00); (3) estimated beats degrade under strong melody (0.78 vs 1.00 for
fixed windows aligned with the chords); (4) STFT collapses under ±25/±40 cent
detuning (0.28) where tuning-compensated CQT stays at 1.00; bass weighting
hurts under detuning; (5) a stepwise moving melody at these levels does not
defeat CQT, unlike the sustained same-register tone of R3/R6 — fixture
difficulty differs, so neither result generalises. Real accompaniment stems,
beat references and chord references remain absent.

## R29 — where the four workstreams stand (2026-12-03)

The performance line's delivery record is `r29-final-delivery.md`. For the
four workstreams of #206–#209:

| workstream | what exists | level reached | what it waits on |
|---|---|---|---|
| R03 (#208) — residency, scheduling, performance | the stage-major pipeline as one executable entry; residency of Demucs, Omni, Whisper and the CPU side; whole-song profiles to 360 s; admitted real contents; the opt-in engine inside the unchanged producer | `ACCEPT_SCOPED` by #233 (G2 + G3): four paired whole-input runs, three real songs, and the integration candidate; nothing adopted in production | no remaining R03 technical blocker for this scoped research-candidate delivery; production adoption is a separate decision not requested here |
| R01 (#206) — lyric routing and segmentation | paired clip and normalization contracts, CER/empty-reference/unscored metrics, preregistered comparison, segmentation and deduplication contracts, the blind annotation workbench verified in a real browser | designed, implemented, tested offline and in the browser; no real evaluation | independent lyric references: #229 |
| R02 (#207) — chords, beat, melody, structure | the synthetic factorial and defect-focused stress evidence, beat reference contracts, the tool catalog | designed, implemented, simulated; no real evaluation | independent chord and beat references: #229 |
| R04 (#209) — observation to knowledge | the evidence-chain contract, the candidate-only knowledge pilot, and the boundary as built: a research run's completion is never knowledge; no second adoption path | R11 P1-05 and R15 P1-06/P2-04 accepted scoped (#218/#234): exact frozen unit/clip/manifest/mapping/interval structural binding plus persisted configurable generalization threshold | callers must resolve the tuple from the exact pinned private receipts before actual reference verification; qualified references still require #229; no fact admitted |

No accuracy, CER or chord-quality figure exists in any of them, and none is
claimed. R01 and R02 cannot move past "simulated" until the Owner names
reference authors (#229). R03 is delivered only as an accepted scoped
research candidate; production adoption requires a separate decision.
The R29 delivery record and Skill corrections remain a documentation-only
successor awaiting the same-reviewer confirmation required by #233. R04's R15
structural remediation is recorded separately here and does not extend or
replace the R03 performance verdict.
