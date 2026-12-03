# Experience ledger — first six-song technical cohort

Status: **owner-directed exploratory technical completion**, independently
scoped acceptance pending at #197 at authoring time. Not a musical reference
corpus, release or inference about Myanmar music as a whole.

Authoritative receipts:
- [#196 implementation](https://github.com/kaicreator-mm/audio-kg/issues/196#issuecomment-7274777671)
- [#196 actual execution / performance](https://github.com/kaicreator-mm/audio-kg/issues/196#issuecomment-7275742995)
- [#197 scoped review](https://github.com/kaicreator-mm/audio-kg/issues/197)
- [#191 previous independent review](https://github.com/kaicreator-mm/audio-kg/issues/191#issuecomment-7272940755)

Runtime 3a55a613dcac7309977df7fedbf25a7610a621d7, plan
50af7f08a23682281e85517174072fc680611bd864edff433250225b69f5fc55,
evidence SHA256 09b1a2f4e87d7777ea69ee9a95c12d9ea98f717483640da83d73f938bd8948e5.
6 distinct exact contents, 66/66 stages, all replayed, 0 prestart busy retries,
5 historical DBs unchanged. Only aggregate data in this ledger.

## E01: Model-output validation and failure recovery

First attempt had 6 partial stages and zero completed tracks. Whisper returned
a final segment 241.92–271.9 s for a source duration of 242.928005 s. Existing
validator correctly rejected it. Reproduced with same model/content in
diagnostic-only execution. Candidate #196 preserves the existing duration+1s
bound; rejects otherwise well-formed out-of-bound segments with index,
timestamps, reason and raw segment digest rather than clipping text. Other
malformed output still fails closed; rejected text not retained. On same six
tracks the new plan completed, three decoder segment abstentions on three
tracks. Digest is not independently recoverable raw text proof. Do not reuse
old partial DB under changed plan.

## E02: ASR routing hypotheses, not model accuracy

Whisper 135 retained segments, 148/2500 (5.92%) target-script letter/mark
codepoints; target script on 1/6. Omni 64 input chunks, 2131/2585 (82.44%),
target script on 5/6; no nonempty text on one. CTC is unconditioned;
target language is metadata. Nonempty time union is about 53.84% (Whisper)
vs 79.95% (Omni), not verified singing coverage. Several Whisper outputs
were highly repetitive. No paired truth, CER null, no calibrated confidence.

Candidate: try Omni-first only after independently paired evaluation; retain
dual ASR as baseline and targeted fallback. A target-script ratio alone cannot
pick a winner, translate lyrics or establish transcription truth.

## E03: Vocal-presence ambiguity

All six acoustic stages report ANALYZED. Read-only inspection found one track
with zero candidate F0 frames and zero notes, also no nonempty Omni text.
Whisper had a nonempty decoder segment with zero letter/mark codepoints on
that content. This does not prove instrumental music or absent singing.
Prioritize independent time-local vocal/nonvocal reference and stem
inspection; distinguish genuine nonvocal units, separation errors, voicing
errors, short/silent chunks, ASR failure and unknown. If no reference, abstain
from categorical labels. Do not derive voice type or vocal health.

## E04: Harmony uncertainty

595 fixed windows: 144 candidate triads, 451 UNKNOWN (75.80%). Of unknown:
263 both low similarity and narrow margin, 63 low only, 125 narrow only
(derive these from the actual report, do not hardcode as thresholds).
One track 52/52 unknown. Cluster counts 1/5 for handcrafted descriptors,
not genres. Prior synthetic harmonic/CQT spike improved simple known triads;
not adequate for real chord accuracy. Do not lower thresholds to force labels.
Benchmark CQT, harmonic separation, bass, beat windows, inversions/non-triads
and culturally non-applicable intervals with independent reference.

## E05: Throughput

6 songs total 1183.122632 s. Controller wall 686 s, ~1.72x audio realtime
(excludes earlier smoke and intake; includes guards and downloads in controller).
Differences between stage completion timestamps: Whisper 277.57 s, Demucs
120.43 s, Omni 98.40 s, other measured stages 19.66 s; remaining 169.94 s
includes first acoustic stage, downloads, gaps and overhead. Not exact kernel
or load timings. Removing all Whisper intervals is a hypothetical upper-bound
savings for this simple decomposition, not an achieved acceleration.
Collect monotonic telemetry and real memory/utilization before persistent
workers, bounded CPU/GPU pipelining or caching. Preserve resource guard and
per-content validation.

## Next controlled experiments (not yet run)

1. References first: freeze original two duration-only eight 20s clip units
   (#189) or independently select equivalent fixed units for the six-track
   cohort. Freeze rights, identities, time boundaries, exclusion rules and
   canonical triad labels before candidate exposure. Annotator is blind to
   predictions. Lyrics: report NFC CER with explicit denominator, deletion/
   insertion/substitution, empty-reference hallucination and unscored units.
   Harmony: correct/wrong/abstain, coverage/precision, negative false labels,
   ambiguous/non-applicable exclusions. Vocal presence: independently labeled
   intervals including no voice, uncertain and separation disagreements.
2. Paired ASR baseline vs Omni-first routing, same recording/clip boundaries,
   separate plan, same external references. Add real voice presence evidence
   before skipping mandatory work. Record per-language/script diagnostics as
   secondary metrics. Never score model-derived references as ground truth.
3. Chord variants with fixed baseline thresholds then held-out validation;
   improve coverage only when precision, negatives and applicability warrant.
4. Compare performance using monotonic stage/load/I/O/wait measurements,
   same input hashes and equivalent required outputs; profile persistent
   isolated model workers and bounded prefetch only after safe admission.

## Experience record template

For each observation record: issue/exact revision/plan/cohort hashes; source
authority scope; symptom and observed measurement; hypothesis (separate);
controlled intervention and unchanged factors; positive/negative checks;
actual terminal results and artifacts; non-inferences/limits; proposed skill
rule and affected tool/contract; reviewer and adoption status. An unsuccessful
experiment is valuable evidence and must not be discarded. Keep private
per-track data outside GitHub. Update the Skill only after evidence, and use
a separate exact revision for each changed runtime.

## E06: Operational triage derived from the frozen six-song evidence (#198)

Actual read-only diagnostic job job_01M8P0SR5F005NGES437WS0M96 EXIT0;
six synthetic tests PASS. Private triage receipt SHA256
e0e70118247753434504c0b5d2a3687f38eb3edd9d44e7bcdbc482353fda6923;
original DB and ASR/aggregation hashes match #196. Queue counts overlap:
harmony-high-unknown 6, Omni-first paired comparison 5, independent vocal
presence 1, Whisper abstention 3, Whisper repetition 2. No CER and no claims.
This qualifies candidate queue generation on this frozen cohort, not routing
accuracy, automatic dispatch, or musical truth. No new audio inference or
reference acquisition. The actual absence of candidate pitch and text
on one content is a valuable negative case for the Skill, not a confirmed
instrumental classification.


## E07: Skill reusability verification and R2 remediation

Builder validation found the original six-only CLI was not reusable on new
cohorts, and depended on a pinned external report rather than regenerating
all metrics. R2 adds the general verified helper with exact per-content
stage sets, full replay, DB/profile/map/runtime pins, fresh private atomic
report bundles, and explicit no-unresolved-failure condition. Unit tests:
1/2/3/6/50 accepted sizes, 51 rejected; wrong cohort/plan, duplicate content,
missing/extra stages and unresolved failure rejected. Job
job_01M8P1FAEM002D0JR7RYNWWTJR EXIT0: 11/11 tests; actual six-song and earlier
independent two-song A0 technical outputs replayed, regenerated ASR and
aggregate files byte-identical to both original report pairs. Six-song
triage records/summary equal original; A0 two-song queues both harmony and
Omni paired comparison. Report receipts 6684318ecfc55329c06f3cdd9be2fd12a25ec7811dcafc7baef7f7536d9e378a
and 3b193d546c5b90308fb621aceca5d8aaabf6ebad8639bc0edc21018480efb601.
Eight previously processed distinct real songs, no new inference or intake.
This is builder verification, not independent consumer acceptance. #197
technical review and the Skill delta require separate independent decision
before expansion. Scope remains Myanmar dual-ASR; not reference truth.


## E08: Independent consumer found live SQLite snapshot binding gap

#197 accepted the actual six-song technical completion. #199 independent
review rejected general Skill R2 (1 P1): an uncheckpointed committed WAL
with semantically equivalent JSON escaped the main-file SHA binding.
Historical eight-song replay remains accepted. R3 copies only a quiescent,
externally SHA-pinned main file into private scratch and replays the immutable
copy, rejects nonempty WAL/journal and snapshot drift, checks runtime and
input pins before publication. 25/25 unit tests include 6 snapshot tests
and 8 exact-three intake contract tests. Actual V100 job
job_01M8P38D2D00YAD9W8YC54BE29 EXIT0: both historical cohorts regenerate
ASR/aggregate/triage reports byte-identically; original DB hashes unchanged.
Actual private six-song DB copies with equivalent JSON and valid attempt
metadata changes in committed WAL both reject without publishing a bundle.
New snapshot-bound receipts: six
057951fe5d0881a8f48e22f60e324565bb9700b2b5c3954fc6885bab568908d0,
two 270a7f95f9876cbde2aad21ced7d77158b1038de4e220398b4613e3cd4008671.
No real new intake or inference. R3 and exact-three intake candidate require
scoped independent re-review; no assumed closure or new claim.


## E09: Intake R4 closed-window and provider-version preparation

#200 independently closed the WAL P1 and accepted Skill R3. Its new P1
was confined to empty date bypassing the intake window. R4 enforces
canonical valid current profile-local date and actual window before
any output or transfer and at every stat/copy/guard boundary. The
scope/2 authority includes provider revision ID and MD5. Both stat
checks and the retrieved bytes must agree with the MD5. Actual current
revision must be independently rechecked pre/post externally; no
immutable revision-specific download or provider SHA256 claimed.
Metadata-only job job_01M8P4Z3G100GGP77YFZQ97CK6 EXIT0 selected 3
distinct source records from frozen prior inventory, excluding eight
historical source IDs/paths; 24029042 bytes, provider MD5 3/3. Actual
Drive revisions.list currentRevisionId for 3/3, size match, privately
bound receipt 54dce72fcd89f54846099cf67321c8d689d4d02fb66c0ef21d737ddd5f5f1e9f.
Private proposal pin 1f88974aa16ee4e797967fdc621cbd1956b988fadff01690d3a6cda5748ccda8,
history pin 1671be7127bc9077b147d864635ca3b974f308bcfbd039b4280b0f8297b58061,
stat pin 8dca28a403268b44895a19f3317121e78073022d4f8bf92387a0811999eede15.
No real transfer or inference. Final regression
job_01M8P535VY00A4NCS1EEZKQKY4 EXIT0 28/28 cumulative unit tests,
12/12 intake and CLI tests, including seven invalid-date/closed-window
cases with zero rclone calls, valid-window exact three, revision missing,
stat checksum drift and retrieved byte MD5 mismatch. R4 intake remains
candidate until residual independent verdict; do not repeat accepted
Skill/producer reviews. Earlier execution timeout not counted as PASS.

## E10: Fresh independent selection of three new tracks, actual Skill use

#201 independently accepted the R4 intake adapter and conditionally admitted
three exact source objects. Actual hash intake and external pre/post
revision/stat checks succeeded; the three content SHA256s were distinct
from all eight earlier contents. #202 independently accepted that intake
and conditionally admitted same-plan fresh-root smoke followed by serial
execution without an intermediate review. Actual technical result:
[#202 execution receipt](https://github.com/kaicreator-mm/audio-kg/issues/202#issuecomment-7278914649).
The original R3 verified-triage executable was used without modification.

GPU job job_01M8P7D9X800CQFWVQAER63897 EXIT0: smoke, 3 child successes,
3/3 exact completions, zero busy retries; combined wall 454 s includes
preflight/smoke/controller (not directly comparable to E05). Post-check
job_01M8P7K5XG001SCZEHNTTMSHDC EXIT0: verify-only 3/3 zero invocations,
33/33 stages, sealed new database, zero FAILED, all six historical DB
pins unchanged. Evidence SHA a0af6e0899b7684dd242ccab6aaa70f1a30c8ece62835ffc8f30bfd76e043371.
Eleven distinct real tracks have now completed across three separate
batches; fresh three-track execution is builder evidence, not yet an
independent post-execution verdict.

New cohort duration 734.947555 s. Whisper 222/2011 Myanmar letter/mark
codepoints, 86 segments, 26 repeated normalized segments, zero abstention;
Omni 1684/1801, 39 chunks, zero repeats, zero abstention. Both have target
script evidence on all three tracks. Nonempty span 583 s vs 603.77575 s;
not true singing coverage. Harmony 293/371 unknown. All three routed to
harmony benchmark and Omni-first paired-reference comparison; no other
queues triggered. Aggregate earlier six plus new three (descriptive,
not a representative sample): Whisper 370/4511 target-script codepoints,
Omni 3815/4386; unknown chord windows 744/966. Do not merge database
plans, infer language accuracy, or select a model winner from these ratios.
The same diagnostic pattern recurred in a distinct held-out operational
cohort, supporting prioritization of paired independent reference and
harmony experiments, not model adoption. No verified lyrics/chords, CER,
population or cultural inference, acceptedClaims=0. No change to
operational thresholds or producer. Next: finish independent technical
evidence acceptance; freeze independent reference units before comparing
ASR/harmony candidates. Avoid collecting further songs merely to repeat
an already functioning technical path.

## E11: Quality/performance research first evidence (#203)

See [research DAG and exact experimental contract](../../../docs/architecture/v020/quality-research-203.md).
Duration-only blind unit selection froze 44 x 20s from the existing eleven
tracks; no audio exports or true labels. Shadow routing 7 Omni-only
experiment candidates, 3 fallback candidates, 1 vocal review; no skip
authority. Expanded synthetic harmonic factorial CQT+estimated beat
393/402 correct positive time samples, 0/250 false negative-interval
labels; HPSS gave identical labels with longer time in this fixture.
Ideal accompaniment/beat upper bound is not a real method. Fixed STFT
failed this deliberately difficult fixture, not real-song accuracy.
Historical observed intervals 1005.914s, Whisper 565.658s; two-inflight
resource-lane scenario 970.815s, not measured acceleration. Priority
reduce avoidable inference, then actual profiling/isolated model reuse.
All 110 method routes remain candidate/deferred; no verified reference.
Existing pYIN and FFmpeg relative-level synthetic probes passed as
development evidence. New tool catalog is research, not installation
or adoption. No production/operational thresholds changed, no CER or
accepted claims. Independent reference authoring and real paired
experiments still required.

## E12: Shared reference and optimization primitives (#203/#206–209)

Research-only; see [workstreams and R2 receipts](../../../docs/architecture/v020/a2-workstreams-206-209.md).
Preserve stereo/mono and musical bandwidth for annotation; 48k PCM16
candidate decoded-sample recipe passed six synthetic WAV/MP3/resampling
cases and three short-clip negatives. One local atomic four-clip
synthetic export passed and rejected wrong bytes/late intervals/existing
output. Use exact 44-unit frozen mapping and independent qualified
listeners only after source/rights/version/recipe/clip receipts; no
real clips yet. Paired CER primitives distinguish pooled micro and
track-macro, empty text/NO_SINGING/uncertainty; chord time intersections
account for the entire interval. CPU synthetic decode reuse four
consumers 196.6ms vs 52.8ms median with exact PCM match, not full
pipeline speedup; cache only identical decoded format and source pins.
Actual 110 private evidence-bound reference tasks from 11 sealed
contents, 108 candidate / 2 deferred, no new propositions/claims.
No production, model or operational Skill change. Real references,
actual GPU residency, and knowledge admission still require evidence.

## E13: Actual reference clips and additional research (#203)

Actual private 44/44 clips adopted after source original SHA256,
pre/post revision and byte/sample checks, 880s stereo 48k PCM16.
No original copies retained, no reference labels; preserve blind
manifest and separate private source mapping. Two independent authoring
templates generated, all unannotated. Structural validator does not
prove listening or qualification. Never fill reference labels from
ASR or harmonic predictions.
Explicit tuning on six stress cases improved 46692 vs46208 correct
ms relative to explicit fixed tuning (original default 44239); 26
additional wrong ms vs fixed; all five negative controls abstained.
Low-octave weighting gave no extra gain. Synthetic evidence only.
Derived route uses strict segment time boundaries, union coverage and
actual text counts; no clipping or caller-supplied confidence.
Whisper bounded residency benchmark prepared offline, two synthetic
inputs and alternating isolated/resident arms, exact raw output
comparison, separate GPU admission. No measured residency acceleration.
See [R4 research report](../../../docs/architecture/v020/a2-workstreams-206-209.md).

## E14: Research candidates after R5 independent closure

#215 closed the punctuation-inflated route P1; eligible positive-duration
NFC letters/marks drive coverage and repeat denominator, not punctuation
or zero-duration spans. Still not singing confidence. Offline blind
workbench reads authorized local manifest/draft/WAV, checks hashes and
requires explicit human listening; static JS and pure contracts only,
browser integration and actual annotation pending. Compare independent
drafts with time-weighted chord disagreements, keep every unit
unadmitted even on agreement. New synthetic register ablation full
24715/54000 correct ms, low 27572, equal blend36004; all 25000 negative
ms abstained, overlapping lead/companion register remains hard. Candidate
only. Bounded in-memory PCM byte cache prototype tested; full recipe
identity, resource limits and actual integration still required. No
resident GPU execution, verified reference labels or new claims.
See [R6 workstream report](../../../docs/architecture/v020/a2-workstreams-206-209.md).

## E15: Existing feature function CPU integration (#203/#208)

Pinned actual CPU feature functions on synthetic stereo WAV and MP3:
four mono decodes to one, complete canonical acoustic/harmony/production
outputs equal, three alternating measured repeats after warmup, wall
523.9→356.8ms and435.1→301.8ms. Stereo analysis independent; only a
synchronous research adapter, not whole-pipeline speedup or producer
adoption. Prefer explicit decoded-input interface in later candidate.
FFmpeg relative synthetic loudness adapter measured expected 6dB
difference and represented unavailable silent integrated level as null,
not zero; not calibrated standards validation. Local exact-source
browser smoke blocked by administrator file-navigation policy; no
browser PASS or actual reference authoring. No actual CUDA residency,
new claims or real quality scores. See R7 report.

## E16: Explicit shared feature context (#208)

Six synthetic WAV/MP3/mono/stereo/silence/noise cases, 1–60s, exact
complete feature output hashes matched after preserving NumPy C/F
layout in immutable arrays. First attempt failed equality; keep that
evidence, never relax comparison silently. One mono decode and one
explicit STFT/chroma/onset/centroid per non-silent source; stereo
unchanged. Median CPU subset wall fell ~40–57% for these fixtures.
96MiB retained-array budget, 120s research duration limit, not a
process memory guarantee or production adoption. Beat matching and
loudness evidence-envelope contracts are candidate only, not
reference truth or actual execution attestation. See R8 report.

## E17: Cross-project GPU lease and first actual residency run (#208)

One V100 host served two projects whose own lock files did not know each
other; a shared neutral lease (shared flock + both projects' existing lock
files + persistent holder record + append-only ledger) is the single
mutual-exclusion point. Judge idleness from several signals (GPU memory and
compute apps, active units, processes, load, disk), never from GPU
utilization alone: a loading model reads 0% while holding memory, and a CPU
quantize build holds no GPU at all. Rotation unit is one complete bounded
batch; a batch that cannot get the lease waits (with a settle re-check) and
never overlaps a running wave. First actual synthetic Whisper residency run:
identical raw output hashes in all six children; per child model load
~9.3s and asset verify ~2.1s dominate, inference 0.4-1.5s per 4s input; two
inputs per resident load halved batch wall (38.5s to 19.2s), peak CUDA
memory identical (8.76GiB). Two rounds, synthetic tones, no OS cache reset:
telemetry, not p95 or production throughput. An execution-tool decline in
one environment is an environment restriction, not a policy HOLD; a later
agent must still rebuild the whole gate chain (actual comment receipt,
live pins, fresh state, window, lock) before dispatch. See R9.

## E18: Real-browser verification of the blind workbench (#206)

A workbench race found statically (older async load overwriting a newer file
selection) was fixed with a load generation: snapshot all inputs at click
time, check the generation after every await, swallow errors of superseded
loads. Verify in a real browser, not a simulated DOM: real File reads,
WebCrypto, <audio> playback, downloads, with a harness-side read-delay hook
to order overlapping loads deterministically. Twelve interaction steps passed
on Chrome and Edge without downloading a browser (system installs via
executable path); the page CSP blocks string eval, so poll state through
CDP evaluate instead of wait_for_function. Usability evidence on synthetic
clips only: it does not author references or establish listening. See R9.

## E19: Bounded CPU integration candidate and honest timing (#208)

The production-integration candidate keeps the pinned producer untouched and
adds an explicit package: immutable source snapshot, one bounded decode
(-t 120 on the decoder itself plus a capped reader that kills the decoder on
overflow), one lazy shared STFT/chroma/onset/centroid in immutable C/F-
preserving arrays, analyses copied equation-for-equation, production
validators, and a ledger whose stage identity binds runtime, recipe, plan,
context, code and inputs. On the qualified V100 CPU runtime, decodes fell
from 4 mono + 1 stereo to 1 + 1 and complete canonical outputs matched by
SHA256 on 19 synthetic fixtures (WAV/MP3/FLAC/OGG/M4A, mono/stereo, silence,
anti-phase, 0.6–120 s, FLAC at the exact cap); sources above 120 s, lossy
files at the exact cap and files above 64 MiB are refused rather than
truncated. Warm stage compute fell to a median 0.42 of the baseline (range
0.29–0.65), yet whole-process wall did not drop (≈4.2 s → ≈4.7 s for 12 s
clips): process start dominates and identity binding/verification adds ≈0.5 s
per track, so the saving only pays inside a resident multi-track process.
External limits were proven for real: RuntimeMaxSec → timeout with no
completion row and the tree terminated, MemoryMax → oom-kill for both arms,
TasksMax 4 → clean refusal; replay refused tampered payloads and write
receipts, recovered after SIGKILL, and withheld completion on runtime or
source drift. Lessons: (1) each arm in its own process pays numba JIT and cold
caches — warm up on a separate input before any timing (the same baseline
code varied 3.75 s vs 6.58 s without it); (2) a successful transient systemd
unit is garbage-collected before MemoryPeak can be read — use
RemainAfterExit and poll instead of --wait; (3) `git archive` applies
core.autocrlf on Windows and silently produced CRLF files that failed the
producer pin check — export with `-c core.autocrlf=false`; (4) systemd-run
does not inherit the shell environment — pass variables through `env`;
(5) the ledger verifies a canonical digest, so a whitespace-only payload edit
is invisible by design — tamper a value when testing integrity. Synthetic
fixtures only: no real song, no quality claim, not production adoption. See R9.

## E20: Shared GPU host needs a lease, not a project lock (#208, mt-pruning#27)

Two projects on one V100 with separate lock files will collide: each sees
its own lock free. A neutral shared lease that also takes the other
project's existing lock files, records the holder persistently and waits
behind running waves (with a settle re-check, because a controller chains
waves with gaps shorter than a poll) is a proposed mutual exclusion mechanism; R9 independent review #217 found incomplete handoff and serialization evidence. Do not claim prevention until both controllers adopt a validated successor.
Expect the other project's chain to run for long stretches; queue bounded
batches behind it instead of competing, and keep CPU-heavy differential
runs out of its high-CPU phases. Measure idleness from GPU memory, compute
apps, active units, processes and load together — a CPU-only quantize build
holds no GPU memory at all. See R9.

## E21: Chord candidates fail "outside the vocabulary" (#207)

A synthetic probe with maj7/min7/dom7/sus/dim/aug chords showed the CQT
chord candidates labelling non-triad harmony as a triad 43–53 % of the time
(the .65/.035 gates do not model "not a triad"); legato short chords defeat
fixed 2 s windows (0.33) but not beat-adaptive windows (0.62; true beats
1.00); estimated beats degrade under strong melody; STFT collapses under
±25/±40 cent detuning where tuning-compensated CQT holds. Treat triad labels
on complex or non-Western material as UNVERIFIED until an abstention class
for out-of-vocabulary harmony is validated against independent chord
references. Synthetic fixture, no real-song accuracy, no threshold change.

## E22: R9 independent scope and R11 candidate correction

#217/7297290130 accepted the existing Whisper terminal measurements and CPU synthetic differential evidence, but rejected shared handoff and CPU readiness. Preserve the original malformed history, distinguish actual results from verified exclusivity. A truncated WAV was previously accepted by both arms; equality is not an integrity criterion. R11 strict WAV and decoder bounds are candidate-only until targeted full runtime tests. Research counterexample/unknown members must remain visible; no caller-supplied digest authorizes knowledge admission. No new real reference, performance, or production claim.

## E23: Complete bounded decoding and cooperative lease state

R12 actual off-device WAV/FLAC/MP3 short nonzero tone mono/stereo decoder outputs match the old recipe; truncated WAV and declared lossless frame mismatch rejected. Decode to EOF under byte cap rather than silently clipping. Relay FFmpeg version differs from qualified runtime; not full candidate/production acceptance. Durable shared lease state/queue and journal tested in isolated fixtures (8/8); real invocation binding, bilateral adoption, historical reconciliation and live adapter remain required. No actual exclusive handoff claim.

## E24: Qualified paired successor and targeted lifecycle verification

R13 exact truncated WAV rejected with zero stage/completion; normal WAV cold/historical comparison failed exact harmony digest. R14 current qualified warmed paired baseline/candidate 4/4 exact mono PCM and all three payload hashes plus replay identities, 120s boundary included. Three historical hashes differ; cause unknown, no loosened comparison. 5/5 targeted reuse/failure/recovery/source drift/pin mismatch tests; no new process-death or limit breach experiment. Existing common flock + post-lock actual resource checks, not complex durable queue; bilateral compatibility not certified. No new GPU inference, production adoption or knowledge truth.

## E25: Resident CPU practical throughput

R17 qualified two reversed-order paired batches, four prior synthetic files (12s WAV/MP3,15s FLAC,120s WAV), same per-track verification and runtime; all identities/payloads/replay/work counters match, cross-round exact. Mean arm wall ~15.85s isolated ->7.21s resident (~2.20x); memory peak392–413M, 2GiB/no swap/64 tasks bounds. Resident single ledger vs isolated four ledgers; not kernel-only or full GPU pipeline speedup. Readback 48 stage digests/16 completions. Prefer actual bounded multi-track residency over more isolated prototypes. Omni split adapter mocked 2/2 only; no model load or new GPU admission.

## E26: Native Demucs and resident Omni actual synthetic evidence

R19 exact #219 plan, six successful supervised child runs, no new assets or real songs. Native Demucs 2 inputs/8 matched stem hashes, service21.025->10.281s (2.04x); Omni 2 complete matched raw candidate payloads,29.712->16.533s (1.80x), includes silent tail. Actual artifacts rehashed, terminal and four locks free. Component service timings exclude outer pre/post asset checks; not whole pipeline or real-song quality. Torch allocator peaks not whole-device peak. Prefer native multi-track CLI instead of copied DSP; preserve sequential one-model phases. Next actual integrated bounded contract, no unnecessary standalone repeats or silent Whisper skip. Real whole-song durations and references remain unqualified.

## E27: One executable entry, real bytes for every pin, limits read while alive

R23 connected request -> foreground systemd supervision -> accepted boundary -> coordinator into one entry. Lessons: (1) Hash what will actually run, from the Git blob, not from a name: a Windows CRLF checkout made an unchanged producer look drifted; hashing after CR removal equalled the documented R22 hash, and the generator now refuses any script or producer file whose bytes differ from the exact commit's blob. (2) systemd 255 reported `MemoryPeak` unset after exit but systemd 259 reports it; the cgroup `memory.peak` read by the wrapper before the unit is released stays the authority, and effective limits are read while the unit is alive (inside before the child, supervisor during it), because requested limits are not evidence. (3) `RuntimeMaxSec` is not a cgroup `runtime.max` file here; the manager property is the evidence. (4) A real transient-unit probe with a harmless child is cheap on any cgroup v2 host and caught more than mocks did. (5) `wsl.exe -- bash -c '...$?'` expands `$?` early and printed a false EXIT=0 over a failed run: put gate commands in a script file and keep the real exit code. (6) Never generate or patch code through inline Python/heredoc: escapes were dismantled twice; use the editor. (7) Identical artifact bytes across different tracks are real (same PCM in another container, silence); resolve by content plus the track in progress, and prefer the source-keyed roles first. (8) The first real V100 run found what local runs could not: a `timing` key added to the return of the phase helpers broke the R20 adapter contract, but only tests that need FFmpeg walk that path, and they were skipped on the FFmpeg-less local host. A test skipped for an environment reason is an unverified claim, not a pass: say so in the receipt, get those tests onto a host that has the dependency before anything is sealed, and give a returned-value contract its own test that needs no external tool. (9) A transient unit does not inherit the runner's environment: pass `PYTHONDONTWRITEBYTECODE` into the unit or the test run leaves `__pycache__` in the tree. (10) A generator that refuses to overwrite is right; when a rerun says `FileExistsError`, verify the existing output instead of regenerating. The V100 run itself: after the host was released, 147 research and 131 producer tests passed, the sealed config reproduced the accepted R17 runtime and candidate identities from real bytes, and eight supervised CPU children left all fifteen artifact roles equal between the candidate and the original algorithms. GPU phases of the entry still had not run.

## E28: Integrate through the unchanged producer; make duration an explicit profile

R25 (written offline first; its CPU-only parts later ran on V100, see the R25 document). (1) The producer's stage and plan identities embed the digest of its own `SHA256SUMS`: editing any pinned file to add an option would change every identity and orphan the existing ledger. The opt-in stage-major engine therefore lives outside the pinned files and runs the unchanged `unified.track` control flow, ledger, integrity and knowledge review; only the computation seam (`features` functions and `unified.worker`) is served from a read-back stage-major run. The original `transcode` rebuilds `track.wav` and `vocal16.wav` and they must equal the run's artifacts before any GPU-derived artifact is used. Prove it with a row-level differential: two fresh ledgers, original engine then the opt-in engine, identical `stage`/`stage_binding`/`stage_origin`/`source_origin` rows, each engine then finding the other's stages REUSED, and `verify_completion` + `replay.snapshot` accepting. The research orchestration ledger is never on the knowledge path; there is no second adoption mechanism. (2) The accepted 120 s figure was an input cap, not a property of the features: all CPU features are whole-track. Make the cap an explicit duration profile inside the plan identity (`standard-120` default with the accepted numbers, `long-360`), scale only input caps in the candidate and the research adapters, never chunk or truncate, and qualify the longer profile by complete payload equality against the original functions plus measured memory and time. Any change to the candidate code changes its identity, so re-show <=120 s equality under the new code. (3) The inherited browser item was closed by actually running the smoke on the current HTML blob in both local Chromium browsers (12/12 each, zero network, zero page errors); an item left as "pending" across six rounds costs more than the half hour it takes to run. (4) The repository contains no Owner authorization text for the corpus: rights receipts are private and only 11 songs were ever conditionally admitted. Do not treat the Drive folder as usable corpus; new songs need new private rights receipts and their own scoped admission.

## E29: A single-sample GPU-idle guard stops on NVML's stale utilization

The first admitted paired run (2026-12-02) stopped after the first real GPU phase of the entry. Demucs had succeeded and been accepted; the host guard right after it read 0 MiB, 16 % utilization and no compute apps, and the batch went `HOLD_FAILED` with no completion and no second arm. Nothing foreign was on the GPU: NVML's utilization is a time average that can still read above zero just after a process exits, while memory is already zero and no process remains. The original producer had always known this (`unified.gpu_stage_guard` waits for consecutive idle samples); the new guard took one instantaneous sample. Lessons: (1) A GPU-idle rule needs two classes of fact. Memory in use or a compute process is hard: busy at once, never waited for. A lone utilization reading is soft: re-sample it a bounded number of times, keep every reading in the evidence, and call it busy if it never settles. Observation only; no work is retried. (2) CPU-only validation cannot find GPU-phase problems; the first run with a real GPU phase is itself a test, so expect a stop and do not promise a result from it. (3) An admission is bound to an exact code commit and sealed plan. A HOLD under it is not retried and the code is not patched in place: fix on a successor commit, re-seal into a separate directory, and ask for a new independent delta admission. Keep the first contract untouched on the host so the earlier review stays verifiable. (4) Do not wrap a lock around a tool that takes the same locks; the entry correctly refused to nest them and the operator script was the thing to fix. (5) Never chain commit and push after a test command: one commit with a failing test reached the remote before the exit code was read. Gate the commit on the exit code explicitly. (6) The fail-closed design did its job: evidence complete, no completion row, the second arm never started. The stopped run still proved that the Demucs phase, supervisor and boundary work on the GPU, with allocator peaks equal to the accepted component figures.

## E30: A transient unit's cgroup can vanish under a poll; recompute your own account

The second admitted paired run (2026-12-02) completed all seven candidate phases for the first time and stopped in the baseline arm: the supervisor read the unit's cgroup a moment after the manager had still reported it running, systemd had already removed the cgroup, and the read raised ENODEV before the terminal was observed. Lessons: (1) A transient unit's cgroup goes away when its process exits, so any two-step "ask the manager, then read the cgroup" can lose that race. Twenty children had not hit it; the next one did. Treat ENODEV or ENOENT from a poll read as "the child ended; observe the terminal on the next manager query" and record it, tolerate a gone cgroup in post-exit checks, and on any supervisor-side error retire your own unit only when the manager shows it has already exited, never a running one, keeping every observation. Prove it with a forced-error test on a real unit; a race that did not show in twenty runs is not tested by run count. (2) When the supervisor cannot retire its own exited unit, the operator's manual stop is a last resort: name the unit, check MainPID and ControlPID 0 and Result first, record the time, and make the next code change remove the need. (3) A number in a receipt is a claim until it is recomputed from the raw files in the step that writes it: "eighteen guards" (nineteen records) reached three issues and the document; an independent reviewer caught it. Print every table of an account from the evidence with a script instead of summarizing from memory. (4) Post the builder's account of a run before any receipt that refers to it, and cite comment ids rather than "the previous comment". (5) Keep the code identity of an experiment apart from the evidence commit that records it: the seal binds the code head, the evidence commit on top changes no executable file, and both identities are stated. (6) A fix to a pinned generator is not free. The fixture manifest carries the generator's own hash, so even "write the manifest as LF bytes" changes the manifest identity; a change to any of the thirteen executed scripts needs a new seal. Schedule such fixes together with the next re-seal, never between an admission and the run it admitted. (7) A snapshot helper that printed empty identities and "LOCK HELD" for files that do not exist was a local run of a host script: read where a script executes before trusting its output. (8) Reviewers make slips too. Verify each finding against the evidence before acting on it: one half of a P2 was right (the guard count), the other half was a unit conversion error (6624.1 MiB reported as 6625.6), and the correction record should say which is which.

## E31: A numeric environment is part of an engine's identity

The engine GPU-mode differential harness's first run (2026-12-02) compared the original engine's rows with the stage-major run's served rows and found one vector of `harmony_structure` differing in two elements by at most 2.4e-7; the identities of nine stages differed because they embed the payload hashes of their priors. Nothing was wrong with the serving: the Producer imports numpy lazily, inside `unified.track`, and the harness's own process ran under the host's default of sixteen BLAS threads while the sealed entry launches every phase child with one thread per pool. Nine CPU-only runs of one 4 s fixture (three environments, three repeats each) showed it: a plain process and a user unit with the sealed CPU limits but no thread variable both gave the harness's "original" vector; one thread per variable gave the served vector. Lessons: (1) The thread count of a BLAS pool is part of a numeric identity: a last-bit difference in one vector changes a content-addressed identity and every identity that embeds it. An equality check across two processes must put both under the same thread variables or say which environment each ran under. (2) Bind before the libraries load, and load them yourself: adopting the variables after numpy is imported changes nothing, and a pool check against a lazily imported library sees no pool. A CPU-only rehearsal on the real host, at the exact head and through the real entry, found it before dispatch. (3) Give such a binding a mode that does everything before the first unit of work and touches nothing (`--check-only`: no output directory, no engine), and rehearse that mode on the host. (4) A user unit's resource limits do not change thread counts; passing the thread variables is a separate act, and the launch record of each phase is where to read them back from — and say in the document what such a binding cannot see (a missing or duplicated launch record). (5) When a readback reports False, classify each one before touching the script: for a MISMATCH three false checks (status, nine tables, all REUSED) are the right output, while two earlier attempts had failed for the script's own reasons. The second run, bound to the run's launch records, ended with every row of the two engines identical on the two ≤120 s tracks.

## E32: An admitted path is broken until the real entry has run it

The first real-song sequence (2026-12-02) stopped at once at its warm-up with `NameError: name 'stage_major_admitted' is not defined` in `sealed()`. A commit that moved an import into a new function left the name unbound where `sealed()` used it, and nothing had reached that line: synthetic plans take the other branch, every test stopped short of `sealed()` with an admitted plan, the earlier dry run had exercised the entry before that commit, and the binding probe a review had asked for right before the warm-up had been implemented as plan construction — it passed while the entry itself was broken. The GPU was never used, the record of the stop carries no content hash, and the three acquired audio files were deleted within two minutes. Lessons: (1) Any change to the code of an admitted path needs the real entry called again, on the exact head that will run, with an admitted-shaped plan; a plan-construction probe is not an entry probe. (2) Tests must reach the function the run calls first, not stop one call short: the fix adds two tests that call `sealed()` with an admitted plan, one with stand-in Producer modules that runs wherever file modes are POSIX and fails with the same error on the unfixed entry, one with the real Producer on the qualified host. (3) Run pyflakes over the scripts that will run before a seal: the unfixed entry had exactly one undefined name. (4) Deleting acquired audio right after a stop costs nothing and keeps the privacy rule; evidence of a stop needs no content hash. (5) A dry run on synthetic sources in the admitted format, through the real entry, is worth doing — and repeating at every new head.

## E33: Component ratios do not multiply; the durations decide what the wall is

Four paired runs of the whole pipeline, candidate against the original, each with every artifact role and every observation role byte-equal across the arms: synthetic 4 s and 96 s, 1.076x at the R23 head and 1.063x at the integration head; synthetic 152 s and 360 s, 1.040x; three real songs of 241.7–249.6 s, 1.121x. The component ratios measured at <=120 s (Demucs 2.04x, Omni 1.80x, Whisper about 2.00x) and the CPU-side 2.20x describe short tracks with two inputs per load. What residency saves is the model load it does not repeat per track, so the ratio follows two things: how many tracks share a load, and how much of the wall is inference. With two long tracks the baseline also loads each model only twice, and inference dominates (the Whisper phase is two thirds of each arm); with three songs the baseline loads three times and the candidate once (Whisper 154.6 s against 170.5 s). The CPU phase pays a fixed cost per track and is slower in the candidate on a 4 s and a 96 s track (5.46 s against 4.84 s), faster on the real songs (12.83 s against 15.31 s). Lessons: (1) State a ratio with its durations, its track count, what dominates the wall, and the head it ran on; one paired batch is a measurement, not a speedup claim. (2) The unit wall of a resident child includes its own start-up and output work: record load, apply or infer, and unit wall, and say what is not split further. (3) Whole-device GPU memory, not a process's allocator peak, is the figure to watch (10,159 of 16,384 MiB during Whisper in every run); the highest unit memory peak was the candidate's Omni on the 360 s input, 64 % of its 12 GiB cap. (4) Keep anonymous and file memory apart: a resident process keeps a multi-gigabyte model file mapped as page cache where per-track processes release it. (5) A WAV header record proves complete decoding: every prepare output declared the expected frames with a complete data chunk and no trailing bytes, in both arms, including the 360 s input at its cap. The cumulative review #233 accepted all
four paired whole-input runs as `ACCEPT_SCOPED`; the observed ratios remain
single-batch measurements, not statistically established speedups. The R25
GPU-mode harness's second run is accepted scoped for row identity and reuse
on two synthetic tracks only: original-engine workers performed the GPU
work while the opt-in engine served sealed candidate outputs, so no
independent opt-in GPU inference is claimed.

## E34: Merge by byte identity, then seal again; never type a hash

The integration candidate (2026-12-02) merged two lines that had been reviewed on their own heads; one file conflicted. The fifteen pinned scripts and the Producer directory are byte-identical to the head where the long batch ran (`git diff --name-only` from that head to the merge head, over those paths, is empty), which is the argument that its GPU results transfer — an argument for a reviewer to check, not a fact for the builder to assert. Lessons: (1) State a byte identity with both heads and the exact paths, and list what does differ (here: the merged harness, its test and two specs). (2) A merge still needs its own seal: the config pins the candidate's clone directory and the generator, so a new clone needs new contracts, regenerated fixtures and fresh CPU-side validations; the fixture manifest carries the generator's own hash. (3) Never type a hash: a derivation mistyped one hex digit of a WAV's sha256 and the first rehearsal on the host stopped at the pin. Read hashes from the record that holds them. (4) Repository copies of sealed files are committed after the code head, so a clone at the code head cannot pin them: say so in the driver and pin the files on the host. (5) A rehearsal that stops on a pin is the system working; keep its log as evidence. (6) Two lines that carry the same fix as different commits will conflict when merged a second time: a dry run (`git merge-tree --write-tree`) lists the conflicts first; resolve every executed file to the sealed side and prove it with one command (`git diff --name-only <code head> <merge head> -- <executed paths>` lists no `.py`).

## E35: An operator tool carries the preconditions of the batch it was made for

Two readbacks in one evening were made with a second form of their tool. The first real-song readback passed every per-arm check, then stopped on `no such table: stage`: it read Producer stage rows out of an orchestration ledger, and that comparison had never executed because the earlier sequence had stopped before it. An hour later the readback that an admission had pinned as "the byte-identical tool the long batch's readback used" refused the <=120 s plan at its first check (`long plan`): it demanded the long profile and the long fixture hashes. Neither the builder nor the reviewer had walked the tool's preconditions against the batch about to run. Lessons: (1) A tool that ran on another batch is not thereby a tool that runs on this one: before every dispatch, list each precondition of each operator tool that names a batch-specific constant (profile, hashes, table names, paths) and check it against the sealed inputs; send that walk to the reviewer with the dispatch. (2) When a tool must change, change it by a recorded patch with asserted anchors, keep the refused form and its log, name the derivation in the tool's own output, and leave the decision whether it stands to the review. (3) Never repeat a measured run to repair an operator tool: the run is evidence; the readback is a read of it. (4) A readback that has never run is an unverified claim, however byte-identical it is to one that did. R29's cumulative review #233 accepted both disclosed plan-specific readback substitutions as `ACCEPT_SCOPED`, but recorded a non-blocking process P2: preflight each operator readback against the exact profile, plan and track set before dispatch, and pin the selected form in the admission.

## E36: Real songs on a research path — mask on the host, publish counts, delete the audio

The first complete real-song paired run (2026-12-02, three admitted songs, scoped admission) showed what a research path must do with private material. The sources were fetched by the admitted-source tool (verify mode, then fetch mode, per-object hash and provider checks) into a private root; both arms processed them whole; the operator readback recomputed every equality from bytes; the audio was deleted under a minute after the readback (87 files, 2.8 GB to 0) and the non-audio evidence stayed. The record that left the host was masked there first — every 64-digit hexadecimal value replaced, the admission, selection and plan files, the source root, the per-track artifacts, the ledgers and the audio never read — and only counts, totals, per-phase walls, peaks and equality verdicts were published. Lessons: (1) A partial hash is still a hash: mask by length on the host, before transfer, and scan what arrived for what remains; an 8-hex directory name turned out to be a model name, but that was checked, not assumed. (2) What such a run can show: the research arms reproduce the original path's payloads for the same bytes (30 of 30 per arm against the historical ledger) and a ratio (1.121x on three songs of about four minutes). What it cannot show: anything about accuracy, lyrics or quality — a consistency observation between two runs of the same models is not a comparison with truth. (3) "The corpus" is not usable material: the repository holds no Owner authorization text, rights receipts are private, and each cohort needs its own scoped admission; a larger batch needs new private rights receipts. (4) Quality needs independent people: 44 blind clips are frozen and unannotated until the Owner names qualified reference authors (#229); no agent can listen, and no reference may be fabricated from model output.

## E37: Independent review when the reviewer has no quota — and what the controller still owes

Every gate of the A2 rounds was reviewed by a fresh-context session other than the builder's; for the later rounds that was an agent launched by the controller through its own tool, on a named model and provider, with no builder context. The standalone reviewer CLI of the day resolved to a model whose quota was exhausted; root sessions stopped at their first command approval. Lessons: (1) Independence is a property of context and of who checks, not of which account posts: the receipt states how the reviewer was launched and on which model, and the controller never substitutes its own conclusion for a verdict. (2) Around every review the controller takes a read-only snapshot of the host area before and after and diffs it, checks the reviewer's worktree is clean at the review head, and checks that the posted body equals the receipt byte for byte. (3) State the reviewer's model from the receipt, not from memory: one controller note named the wrong model and needed a correction. (4) Batch reviews at one exact head: one cumulative review of several finished results costs less than one review per result, and it is the only way to bind a verdict to one head and tree. (5) Reviewers make slips (E30) and miss preconditions (E35): a verdict is strong evidence, not a substitute for the controller's own walk of what will run. The R29 cumulative review #233 was performed in a separate ChatGPT conversation by GPT-6.2/OpenAI, not by the controller's Agent tool; its exact launch context and limits were recorded in the receipt.
