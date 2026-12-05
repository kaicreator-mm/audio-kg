---
name: music-corpus-analysis
description: Evidence-first orchestration and interpretation of private music audio analysis, including bounded local/Drive acquisition, CPU and GPU analysis, ASR and harmony quality triage, experiment design, reproducible tool handoff, and guarded knowledge admission. Use when analyzing songs, comparing music-analysis tools, diagnosing failures, optimizing an existing corpus pipeline, or extracting candidate knowledge from verified observations.
---

# Music corpus analysis

## Role and authority

Act as the research/interpretation lead, not a generic command dispatcher.
First read repository AGENTS.md, the actual task issue and latest exact-revision
review/admission. Distinguish **executed technical evidence**, **candidate
musical interpretation**, **independently referenced quality**, and **admitted
knowledge**. Do not promote one to another. The present skill is a candidate
derived from the six-song Myanmar pilot (#196), not a release or a grant of
authority. Read [evidence and experience](references/pilot-experience.md) and
[operator contract](references/operator-workflow.md) before dispatching tools.
Read the [cumulative experience index](../../docs/architecture/v020/song-assets/EXPERIENCE-INDEX.md) and select the relevant rules from `experience.json` before planning. Historical E01–E37 remain evidence; use the crosswalk rather than duplicating the ledger. Current SAP/Gemini route and #236 supersede historical operational suggestions only in their explicitly qualified scopes.

## Workflow

1. **Set the question.** Specify which outcomes are wanted (tempo, tonality,
   chords, arrangement, vocal pitch, lyric candidates, style research, etc.),
   language and independently declared culture, data rights, source and
   resource budgets, and accuracy requirements. Use existing KG concepts and
   their applicability/reference conditions to select methods; do not invent
   cultural labels or treat language as culture. Reject unimplemented required
   targets; never replace true alignment or instrument identification with a
   proxy and call it completed.
2. **Freeze a bounded cohort.** Prefer the user's local read-only storage;
   use Drive only for explicitly authorized scope. Record exact approved
   source/manifest/profile/history pins, select distinct content hashes
   (1–50 bounded selection; start with a few), keep actual rights receipts
   private. A candidate path/size/metadata ID is not content identity.
   Use only the adopted runtime for the selected source type. The local
   adapter (#193) and hash-intake/reference tools (#189/#190) have separate
   acceptance states; consult live issues. No silent sample replacement or
   automatic corpus expansion.
3. **Run the technical pipeline.** Check exact runtime and model receipt
   hashes, disk/time/GPU guards and project locks. Use same-plan synthetic
   smoke before real GPU runs, a fresh private root per plan/cohort, and
   the controller's bounded one-track calls. CPU computes signal, rhythm,
   harmony and production proxies; GPU estimates stems and vocal candidates.
   Use backend-specific ASR and explicitly timed chunk/decoder candidate
   associations. Full replay must verify completion and every selected
   content, not merely stdout or an exited process. On a host shared with
   another project, acquire the cross-project lease (shared lock plus every
   project's own lock, persistent holder record) before any GPU or heavy CPU
   batch; judge idleness from GPU memory, compute apps, active units,
   processes and load together, never from utilization alone.
4. **Personally interpret the evidence.** Compare actual outputs, note
   abstentions, check pitch/voice/text disagreement and confounders. Use
   actual source-bound observations and references where available, not
   guessed titles or invented listening. The assistant may coordinate and
   examine numeric/music/text evidence via tools; it must not claim it
   heard audio unless actual audio review capability was used. If not
   equipped to judge by listening, arrange independently annotated clips.
   Keep track-level evidence private. The verified triage helper, documented
   below, produces inspection queues, not decisions that run models. Its R3 adapter
   supports 1–50 distinct completed Myanmar dual-ASR tracks with external
   pins, a quiescent externally pinned immutable database snapshot and actual
   full semantic replay; other modes/languages remain scoped. Reject nonempty
   WAL/journal; never checkpoint the historical database in the consumer.
5. **Optimize experimentally.** Freeze paired units, baselines, hypotheses,
   metrics, negative controls and exclusion rules before candidate exposure.
   Change one factor at a time where practical. Measure end-to-end wall time,
   stage monotonic durations, loading, I/O, guard waiting, GPU use and peak
   memory, with identical cohorts and explicitly different plan identities.
   Compare quality and performance separately. Do not tune and score on the
   same held-out truth or generalize from six exploratory songs.
6. **Convert verified experience into reusable instructions.** Capture
   source/evidence identity, observed failure, diagnosis, intervention,
   regression, limits and next decision in an experience record; update this
   skill and its examples only from supported evidence. Keep empirical
   music claims out of the skill's operational rules; create KG candidate
   propositions separately with applicability, reference and review status.
   At each actual batch close, check for a genuinely new finding; reuse or revise
   the matching EXP record and execution asset, retaining evidence and limits.
   No new discovery means no new record. A structural pass is not domain truth.
   A model output, script ratio, a cluster, or technical success is not
   verified cultural knowledge.
7. **Handoff to other tools.** Return one bounded task with explicit inputs,
   exact hashes, method, command template, allowed writes, success and
   negative checks, stop reasons and receipt. Ask a separate consumer to
   execute it without implicit conversation knowledge. Use independent
   review for material changes and required stage gates; never self-certify.

## Candidate routing, based on observed experience

| Observation | Next investigation | Do not infer |
|---|---|---|
| Omni has more target-script evidence than Whisper | Paired independent CER/coverage benchmark; explore Omni-first with optional Whisper | Script fraction is accuracy or a model winner |
| Both pitch frames and Omni text are empty | Inspect estimated vocal stem, acoustic energy and independently annotated vocal-presence clips | Song is instrumental, silent, or model failed |
| One of pitch/text is empty | Inspect separation, voicing, input segmentation and language conditions | Missing proxy proves absence |
| Repeated Whisper segments, high compression, or out-of-bounds decoder timestamps | Inspect silence/repetition and raw decoder boundaries; #196 preserves explicit bounded abstention | Clip text to fit time, lower validator, or infer correctness |
| Many unknown triad windows | Compare STFT baseline, harmonic/CQT, bass/accompaniment and beat-aware candidates on annotated chord/no-chord/non-triad units | Lower threshold to increase coverage; assume Western triads apply universally |
| CPU/GPU waiting or repeated model load | Profile complete pipeline; explore prefetched inputs and one isolated persistent worker per model, with locks, memory limit and recovery tests. Measured once on the pinned V100 (synthetic, two inputs per load): one Whisper large-v3 verify + load ≈ 11.5 s versus 0.4–1.5 s inference per 4 s input; see E17. R03 is an `ACCEPT_SCOPED` research candidate (#233): four paired whole-pipeline batches, baseline/candidate ratios 1.076× (synthetic 4/96 s), 1.040× (synthetic 152/360 s), 1.121× (three real songs), 1.063× (synthetic 4/96 s at integration head); each is one batch, not a statistically established speedup. The GPU-mode harness's second run checked row identity/reuse on two synthetic tracks; original-engine workers did the GPU work while the opt-in engine served sealed outputs, not independent opt-in GPU inference; see E25–E37 | Promise speedup from unmeasured estimates; generalize a two-input ratio to real batches; add or multiply component ratios; read a ratio without its durations and track count; infer independent opt-in GPU inference from the harness |

## Completion and stop rules

- **Technical complete:** exact cohort, required per-track stages, all
  completion bindings replayed, DB integrity/FK checks, artifact pins and
  terminal successful jobs; preserve old evidence. Stage may explicitly
  abstain; report abstentions and requested-target failures. Do not count a
  failed, missing or skipped required target as success.
- **Quality evaluated:** independent, source/version/clip-bound reference
  coverage and exact paired predictions; explicit metrics and uncertainty.
  No reference means CER unknown, no scored chord accuracy.
- **Knowledge admitted:** separate rights/source/provenance, claim and
  applicability validation, independent adjudication. Default acceptedClaims=0.
- Stop real execution on source/asset/plan drift, semantic/validator failure,
  missing authority, resource/lock/window limits or unsupported mandatory
  targets. Bounded retries only for admitted prestart busy condition, never
  hide semantic failure. Keep old root and create an exact new plan on a
  correction. Do not bypass a tool restriction.
- Do not publish audio, stems, lyrics, private identifiers or per-track
  evidence. Return sanitized aggregate diagnostics and issue/receipt links.
- Keep downloading/processing within the actual authorized cohort; leave
  large processing to qualified tools and actual durable job status, not a
  promise of background completion.

## Deliverables

Return the actual state (PASS_SCOPED / HOLD / FAILED / RUNNING with evidence),
counts, artifact identity, limitations, next actionable tasks, and the
experience update. Use [operator workflow](references/operator-workflow.md)
for concrete commands, [pilot experience](references/pilot-experience.md)
for observed examples and the experiment backlog.
