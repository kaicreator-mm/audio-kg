# R29 — A2 R03 from R23 to final integration: the delivery record

OUTPUT_LABEL=AUDIO_KG_V020_A2_R23_TO_FINAL_INTEGRATION_DELIVERY
REPO=kaicreator-mm/audio-kg. PARENT_ISSUE=#203. WORKSTREAM_ISSUES=#206, #207,
#208, #209. PREVIOUS_ACCEPTANCE_ISSUES=#218, #219, #220.
PR=NONE_RESEARCH_CANDIDATE_GATE. Written by the implementer and delivery
controller; it is the builder's record, not a verdict.

**What this is.** The performance line of A2 (R03, #208) — model residency,
the stage-major pipeline, whole-song duration profiles, admitted real
contents, the opt-in integration into the unchanged producer — delivered as
a research candidate: implemented, run for real on the V100 host, and
reviewed step by step by independent reviewers, with three results still
awaiting their review at the time of writing. **What it is not.** Not a
v0.2.0 release, not a change to the default production pipeline, not an
accuracy or quality result, not an adoption of knowledge (`acceptedClaims=0`
everywhere).

## The six levels, and where each deliverable stands

A statement in this record carries one of six levels: **designed** (a
document says how), **implemented** (code exists and passes its offline
tests), **simulated** (passed with stand-ins: CPU-only validation with GPU
outputs as fixtures, unit tests), **run** (executed for real on the qualified
host with the real models), **accepted** (an independent reviewer's verdict
covers it), **adopted** (in the default production path). Nothing in A2 R03
reaches the sixth level; that was not asked for.

| Deliverable | designed | implemented | simulated | run | accepted | adopted |
| --- | --- | --- | --- | --- | --- | --- |
| One executable entry for the stage-major pipeline (run, compare, CPU-side validation, admitted plans) | yes | yes | yes | yes — 4 complete paired runs, 2 arms each | yes — #221–#224 at the R23 head, #228 and #230 by delta at the R27 head, #232 for the integration head's bytes | no |
| Whole-song duration profiles (`standard-120`, `long-360`), no chunking, no truncation | yes | yes | yes — CPU payload equality at 4, 96, 152 and 360 s | yes — GPU phases whole-input at 4–360 s (synthetic) and 241.7–249.6 s (real songs) | yes up to 360 s on synthetic input (#230); real songs pending | no |
| Residency of the three model phases (Demucs, Omni, Whisper) and of the CPU side, in the pipeline | yes | yes | yes | yes | components: #218–#220; in the pipeline: #224 (≤120 s), #230 (152/360 s); real songs and the integration head pending | no |
| Admitted real contents as sources (private receipts, scoped fetch, masked records) | yes | yes | yes | yes — one sequence, three songs | the path: #226, #228, #230; the sequence's result pending | no |
| Opt-in stage-major engine inside the unchanged producer (ledger-compatible, fail-closed, provenance) | yes | yes | yes — row-level differential, with and without knowledge | yes — CPU; the GPU-mode differential on the two ≤120 s tracks | design and CPU differential within #225; GPU-mode row identity pending | no |
| Knowledge-consumption boundary (no second adoption path) | yes | yes | yes — knowledge-enabled differential | not applicable (no claim admitted) | within #225, by the differential | no |
| Engine GPU-mode differential harness | yes | yes | yes | yes — two runs | first run's defect and fix: #231; second run's result pending | no |

## The paired pipeline measurements, all of them

Each row is one paired batch: the stage-major candidate arm against the
original-isolated arm (one process per track per model, as the producer runs),
on the same host, sequential, cache-symmetric, every child inside its sealed
limits. Unit walls in seconds; the ratio is baseline over candidate.

| run | code head | inputs | candidate | baseline | ratio | outputs equal | verdict |
| --- | --- | --- | ---: | ---: | ---: | --- | --- |
| `e2e-r23-3` | R23 `3747a44` | synthetic 4 s, 96 s | 119.13 | 128.23 | 1.076 | 15 roles + 10 observations, both tracks | #224, ACCEPT_SCOPED, P2=3 |
| `long-e2e-r27-1` | R27 `3c0bae6` | synthetic 152 s, 360 s | 269.12 | 279.95 | 1.040 | same | #230, ACCEPT_SCOPED, P2=0 |
| `real-r27-2` | R27 `2a1c8f3` | three real songs, 241.7 / 243.8 / 249.6 s | 266.33 | 298.63 | 1.121 | same, and both arms equal to the historical original-path payloads (30 of 30 per arm) | **pending** |
| `e2e-120-r28-1` | integration `914110e` | synthetic 4 s, 96 s | 122.89 | 130.63 | 1.063 | same | **pending** |

What these figures are: one measurement each, under the compare record's
scope caveats. What they are not: a speedup claim, a trend across rows (the
code and the inputs differ row to row), a sum or product of the component
ratios.

Where the wall goes, read from the records:

- **What residency saves is the model load not repeated per track.** Three
  loads instead of three per track. On short tracks this dominates: Demucs
  21.0 s to 10.3 s, Omni 29.7 s to 16.5 s, Whisper 38.5 s to 19.2 s at
  component level (#218–#220, two inputs per load); 2.20× for the CPU side
  with four synthetic files of 12–120 s (#219).
- **On long inputs inference dominates and the ratio falls toward 1.** At
  152 s and 360 s the Whisper phase is two thirds of each arm and the whole
  arm gains 3.9 %; the baseline also loads each model only twice.
- **On real songs of about four minutes, 1.121×.** Three tracks, so the
  baseline loads each model three times: Whisper 154.6 s against 170.5 s,
  Omni 21.4 s against 30.9 s, Demucs 41.6 s against 47.0 s; the four CPU-side
  phases gain 2.15 s in all. The Whisper phase alone is 58 % of the
  candidate's arm.
- **The CPU phase pays a fixed cost per track** (pin verification, a single
  decode against the baseline's four): on a 4 s and a 96 s track the cpu
  phase is slower in the candidate, 5.46 s against 4.84 s; on the real songs
  it is faster, 12.83 s against 15.31 s.

Resource figures, the tightest in every run: whole-device GPU memory during
Whisper 10,159 MiB of 16,384 MiB in every run (Omni at most 3,097, Demucs
1,157); the highest unit memory peak in any run is the candidate's Omni on
the long batch, 8,292,663,296 bytes, 64 % of its 12 GiB cap (#230), and the
highest Whisper peak 6,795 MiB; the artifact tree at most 666 MiB; no time
limit approached (longest unit 188.5 s of 1800 s).

## Whole-song support: the validated range, stated

- **Validated: 4 s to 360 s.** Decoded whole, never chunked, never truncated:
  every prepare output's WAV header declares the complete frame count with a
  complete data chunk and no trailing bytes, in both arms, in every run; the
  360 s input sits exactly at the profile cap.
- **The cap is a profile in the plan's identity** (`standard-120` the
  default with the accepted numbers, `long-360` to 360 s / 192 MiB source),
  not a silent limit: a longer input is refused before any phase runs. A
  completion made under one profile is not replayable under another.
- **Real songs: three, 241.7–249.6 s.** The other eight admitted songs were
  not run on the research path; whether each fits within 360 s is in the
  private freeze and is not published here. A song above 360 s needs the
  profile extended and validated first.
- **Not validated:** anything above 360 s; anything below 4 s in the
  stage-major pipeline (the resident CPU batches covered files of 12–120 s); any
  claim that the models' own internal windows (Demucs segments, Omni 20 s
  chunks, Whisper windows) are adequate for long material — they are the
  original ones, unexamined here.

## The opt-in integration and the knowledge boundary

`shared_pipeline/stage_major_engine.py` serves the unchanged producer's
`unified.track` from the artifacts of one completed, measured stage-major arm
for the same source bytes: every artifact is rehashed, observations must
digest to the readback values, the completion row must bind, the config and
model weights must be those the plan's receipts declare; the original
`transcode` rebuilds `track.wav` and `vocal16.wav` and they must equal the
run's artifacts. A track without a completed result fails closed and writes
no stage row. Provenance goes to an additive `engine_provenance` table; no
stage or plan identity changes, so rows are interchangeable with the original
engine and each engine reuses the other's stages.

Shown for real: (1) the row-level differential with the real feature stack on
V100 — two fresh ledgers, identical `stage`, `stage_binding`, `stage_origin`,
`source` and `source_origin` rows, cross-reuse, engine suite 9/9 and Producer
140/140; (2) the same with knowledge enabled as the production profile has it
— exactly one `knowledge_context` stage and zero completion rows in both
ledgers, five ledger tables row-identical; (3) the GPU-mode differential
harness on the two sealed ≤120 s tracks, second run: every row of the two
engines identical.

**The boundary, as built.** The research orchestration ledger is never read
by the knowledge path. A research run's completion is not knowledge; it
never becomes a claim by being recorded. Knowledge consumption, applicability
and the candidate/verified distinction remain the existing
`knowledge_consumption` review, unmodified. There is no second adoption
mechanism. R04's own line (candidate-only evidence tasks, schemas, negative
tests) continues under #209 and is not delivered by this record.

## Real songs: what was done, and the real block

Under scoped admissions, on the authorized host only: three songs of the
#202 intake were fetched by the admitted-source tool (verify mode, then fetch
mode; per-object hash and provider checks; temporary downloads removed),
processed whole by both arms, read back, and **deleted** — 87 audio files,
2,807,817,318 bytes to 0, under a minute after the readback and five minutes
after the run's end. The record
that left the host was masked there first (every 64-digit hexadecimal value
replaced); no admission, selection or plan file, no per-track artifact, no
ledger and no audio was transferred. Published: counts, totals, per-phase
walls, peaks and equality verdicts — nothing per song.

**Blocked, and it is a real block:** accuracy, lyric quality, chord or beat
quality — any statement comparing a model's output with the truth — needs
independent human references. The 44 blind reference clips are frozen and
the annotation workbench works in a real browser, but **no unit is
annotated**: qualified Myanmar listeners and music annotators must be named
by the Owner (#229). Until then: no CER, no chord accuracy, no "the model is
right". A consistency observation (the research arms reproduce the original
path's payloads for the same bytes) is all the real-song run supports.

## The twelve final criteria

| # | Criterion | Status | Where |
| --- | --- | --- | --- |
| 1 | Pipeline executable end to end | **met** | one entry; four complete paired runs; section above |
| 2 | Output equivalence against the baseline evaluated | **met, scoped** | byte-identical across arms in every completed run at 4–360 s synthetic and on three real songs; engine row identity at ≤120 s; nothing above 360 s, nothing against independent truth |
| 3 | Real end-to-end performance measured | **met, scoped** | four paired measurements; one batch each, no variance estimate |
| 4 | Common whole-song lengths with an explicit validated range | **met: 4–360 s** | refused above, never truncated; real songs 241.7–249.6 s; below 4 s not exercised |
| 5 | Integration into the formal pipeline | **implemented, run, partially accepted; not adopted** | opt-in engine; default pipeline unchanged; GPU-mode row identity pending |
| 6 | Knowledge consumption and adoption boundary correct | **met** | no second mechanism; research ledger off the knowledge path; `acceptedClaims=0` throughout |
| 7 | Necessary real-song validation | **done, scoped; quality blocked** | three songs run; accuracy blocked on #229 |
| 8 | All P0 and P1 closed | **met** | every verdict P0=0, P1=0; #218's carried P1 closed in #218 |
| 9 | Non-blocking P2 with explicit dispositions | **met** | the ledger below |
| 10 | `music-corpus-analysis` Skill updated | **met** | E31–E37 and one routing row, in the same commit as this record |
| 11 | Issues, DAG, code, tests, evidence and verdicts consistent | **met by this delivery, to be checked by the cumulative review** | the integration branch now holds every line's records; issue table below |
| 12 | Final report with accurate remaining limits | **this document** | limits in the next section |

## Remaining limits, in full

1. Three results are not yet reviewed: `real-r27-2`, `e2e-120-r28-1` and the
   harness's second run. They stand at "run", not "accepted", until the
   cumulative review decides.
2. Two operator readbacks were made with a second form of their tool after
   the first form refused (one named a ledger the arms do not have; one
   demanded another batch's plan). Both are disclosed in their records with
   the patch kept; whether they stand is for that review.
3. No accuracy, quality, lyric, chord or beat result of any kind. No
   independent reference exists.
4. Nothing above 360 s. Eight of the eleven admitted songs not run.
5. One paired batch per configuration: no repeats, no variance, no
   confidence interval; the figures are not a speedup claim.
6. The merged integration head has exactly one GPU run (≤120 s). The long
   batch and the real-song sequence ran on the R27 head and the harness on
   the R25 head; that their results transfer rests on byte identity of the
   executed files, which #232 checked.
7. The opt-in engine's GPU-mode path is shown identical in rows on two
   short synthetic tracks only; its CPU-side per-track fixed cost is real.
8. The baseline's per-track worker keeps a 300 s subprocess bound against
   the producer's own 900 s (#228 P2-2); measured margins 122.9 s, 68.5 s
   and 55.5 s. Changing it means changing a pinned script and a new seal.
9. Nothing is adopted in production. The default pipeline is byte-unchanged.
10. R01 (#206), R02 (#207) and R04 (#209) are separate lines of A2; R01 and
    R02 wait on the same references (#229). This record does not deliver
    them and does not close #203.
11. A2 is one workstream of v0.2.0. #155 (preparation) stays open; #157 was
    closed on 2026-11-30 by its own line; #156 (training and pruning) is
    deferred and was never in scope. No release is claimed.

## The P2 ledger

No verdict in this line ever carried a P0 or a P1. Every P2, and what became
of it:

| verdict | finding | disposition |
| --- | --- | --- |
| #218 P2-01 | the browser fix needed an actual browser run | closed: Playwright smoke of the current HTML blob, 12/12 steps on Chrome and on Edge, zero network, zero page errors (R25, section C) |
| #218 P2-02 | the CPU test recipe out of sync with the decode recipe | closed: "CPU test P2 closed by the unchanged corrected R16 7/7 receipt" (#219) |
| #219 | none | one inherited P2 outside that gate: #218 P2-01 |
| #220 | none | the same inherited P2, outside that gate |
| #221 P2-1 | `readback()` left its read-only connection open | closed by `1e594a6` + `6dc870a`; verified #225 A.3 |
| #221 P2-2 | fixture manifest written in text mode | closed by `1e594a6` (LF bytes); verified #225 A.3 |
| #222 P2-1 | the settle proceeded on one idle reading | closed by `7136451` (three consecutive readings; memory or a compute app busy at once); verified #225 A.3, which labels it "#222 P2-3" |
| #223 P2-1 | two prose slips: a guard count, a MiB figure | corrected; lessons E30 (3) and (8) |
| #224 P2-1 | the overhead table's prose definition | corrected on the R23 branch (`41a3a4b`) |
| #224 P2-2 | a sign slip in a #203 comment | corrected in the next comment; the comment itself cannot be edited |
| #224 P2-3 | alive samples described as flat | corrected on the R23 branch (`41a3a4b`) |
| #225 P2-1 | the harness read a `run.report` that does not exist | fixed; verified #227 A.1 |
| #226 P2-1 | `--admission-sha` declared, never read | fixed (`9653dfa`); verified #228 A.2 |
| #227 P2-1 | "in plan order" where the order is by track id | closed; verified #231 B.5 |
| #228 P2-1 | the first seal's validation log missing from evidence | the host's log added; the verdict's premise (an empty file) corrected on #228 |
| #228 P2-2 | a 300 s child bound against the producer's 900 s | **open by decision**: a pinned script; measured, never in play (limit 8 above) |
| #231 P2-B1, B2, B3 | a guarantee boundary unstated; an offline count wrong; a probe file | closed in `fec94a1` |
| this record | two readbacks made with a second form of the tool | disclosed (limit 2); for the cumulative review |

## Issues and where they stand

| issue | what it decided | state proposed with this delivery |
| --- | --- | --- |
| #218, #219, #220 | R10–R19: the CPU candidate adopted opt-in, resident CPU adopted, Omni and Demucs synthetic residency accepted | decided; residuals closed; close |
| #221, #222, #223 | G1: the R20–R23 candidate, the guard correction, the supervisor correction; each admitted the next run | decided; carried P2 closed; close |
| #224 | the actual result of `e2e-r23-3` | decided; close |
| #225, #226 | R25 and R27 candidates; the first long-duration and real-song admissions | closed when their admissions were consumed |
| #227 | the harness fix; its first run admitted | decided; its run's result reviewed in #231; close |
| #228 | the R27 delta: five fixes; long-duration and real-song readmissions | decided; close |
| #229 | Owner assistance: reference authors for the 44 blind clips | **open; Owner decision required** |
| #230 | the R27 fix accepted; the long batch's result accepted; the real-song sequence readmitted | its sequence ran; result in the cumulative review; close after it |
| #231 | the harness's first run; the thread binding; the second run admitted | its run ended identical; result in the cumulative review; close after it |
| #232 | the integration candidate; the paired ≤120 s run admitted | its run complete; result in the cumulative review; close after it |
| #208 | R03 workstream | delivered as a research candidate; close after the cumulative verdict if it accepts |
| #203, #204, #206, #207, #209 | the DAG parent, the reference contracts, R01, R02, R04 | stay open: R01 and R02 wait on #229; R04's own line continues |

## The cumulative head

Branch `research/v0.2.0-a2-r28-integration-candidate`. Its executed bytes —
the fifteen pinned scripts and the whole Producer directory — are those of
CODE_HEAD `914110e` (tree `3f8fc78f…`), byte-identical to the R27 head
`2a1c8f3` on which the long batch and the real-song sequence ran. The branch
now also holds the records of every line it continues: the R23 line
(`41a3a4b`: the runs `e2e-r23-1` to `e2e-r23-3` and the G1 verdict records),
the R25 line (`fec94a1`: the harness's two runs), the R27 line (`43689a9`:
the real-song sequence) and its own (`ac32884`: the paired ≤120 s run).
Outside `docs/` the only files that differ from CODE_HEAD are twelve sealed
JSON copies of the lines' contracts; no executable differs.

## Order from here

1. The cumulative review of the three pending results, this record, the
   Skill entries and the P2 ledger: one issue, one verdict.
2. Whatever it requires; then the terminal comments and the closures above.
3. Owner: #229.

acceptedClaims=0
