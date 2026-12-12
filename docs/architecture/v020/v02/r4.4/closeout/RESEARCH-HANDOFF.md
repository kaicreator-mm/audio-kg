# V02-R4.4 FOCUSED-01 research asset closeout

**Disposition: implementer handoff ready for independent review. Not formal R4.4 completion, activation, quality admission or execution authority.**

The owner directed rapid closeout rather than further broad algorithm expansion. Freeze the research input at `2edaee820caabe0cf5257f16d7880291242b602b` (tree `24e6bfe5be5ab6a40bb3919d44618cacd53961dc`), PR #480 atop the separately reviewed but unmerged design PR #479 (`5e1851d3a5d43b3c81dbd7e8a905f131fcb5db69`). No changes to historical algorithm implementations, indices, test evidence, or native graph in this handoff. The closure evidence is additive only.

## Exact research inventory and verification

- 248 distinct candidate IDs, 248 matching association IDs, 80 added after the 168-candidate baseline. All candidate/association source, test, evidence, experience, dependency and runtime pins checked by the original read-only loaders.
- **Fresh replay of all 248 unique representative test commands in 37 folders**, six batches, each exit 0. Individual folder/command PASS lines are matched to the association index; not merely summed from test counts. See `SMOKE-1.txt` through `SMOKE-6.txt` and their exit receipts.
- Ten use-driven integration passes, 75 primary generated scenarios; most recent exact inherited regression evidence is 151 use-lab + 15 catalog + 44 EX tests, total 210/210 at the frozen source head (not rerun in this closeout). Prior negatives preserved; no claim of newly replaying every historical test.
- `RESEARCH-HANDOFF.json` records 599 tracked candidate-directory file fingerprints, ten use-pass manifest pins and all 22 required units, including a 31-route reviewer shortlist across 19 units. Interpreter caches and two exact local-only auxiliary files are excluded. Initial remote comparison identified these two paths, no remote-only paths, and zero shared-path hash mismatches; see `SOURCE-COMPARE-INITIAL.json`. Neither is counted as frozen evidence; the original local files are not modified. Older delivery manifests pin their own historical versions, not mutable current indices. Reconciliation does not change original registry or candidate status.

## Required-unit dispositions

| Group | Raw candidate coverage | Raw dual-target coverage | Disposition |
|---|---:|---:|---|
| P01 pitch/expression | 3/3 | 3/3 | Local fixture pass; natural phrase and reference validation remain |
| P02 timbre/formants | 2/2 | 2/2 | Reference/model dependent; identity and natural voice not qualified |
| P03 timing/transients | 2/2 | 1/1 | Explicit geometry only; natural onset/phoneme inference and listening not qualified |
| P04 professional processing | 7/7 | 4/4 | Includes finite-grid limiter, not certified true peak; event labels/quality gates remain |
| P05 diagnosis/repair | 5/5 | 2/2 | Explicit masks/references or read-only evidence; real restoration and semantics not qualified |
| P06 source/dry restoration | 0/3 | 0/3 | Historical locators only; all six slots unreconciled; HOLD |

**Total: 19/22 raw required-unit coverage, 12/15 raw dual-target coverage.** The 12 pairs are mechanism-based shortlists at their original bounded fixture scopes. They are not established independent alternatives under a shared natural-use contract. No engineering gate or formal adoption gate is deemed passed by raw count.

## Remaining work and independent review

1. Independent non-implementer verifies exact frozen source and additive closeout, representative commands, candidate associations, use-pass receipts, 22-unit/15-dual accounting and preserved limitations. Issue `ACCEPT_SCOPED_HANDOFF` or `HOLD` (P0/P1/P2). No new full replay required absent discrepancy.
2. P06 remains HOLD: existing sparse-reflection inverse, calibrated leakage cancellation and F10-M01 residual-conditioned historical locators are retained; no new replay or synthetic extension, no inferred natural or alternate-route credit.
3. Original ACTIVE_R44, source-rights, task-specific JIT/serialized claim, ACU adapter/resources/cancellation and scoped independent acceptance contracts remain unchanged. The supported serialized transition has not been completed; PRs #479 and #480 remain unmerged. Formal Z01/native closure is HOLD. No native task state, claim, gate or active registry mutation.
4. Stop count-driven FOCUSED-01 implementation here. Subsequent application design can use these assets as an exact research reference, not an authorization to execute on real songs. R4.5 is explicitly not defined or activated in this closeout.

## Replay

From the pinned repository candidate directory, run `python run_related_smoke.py --batch N` for N=1..6 in the recorded environment (CPU, one BLAS/OpenMP thread); capture logs separately and verify each exit. From the closeout directory run `python build_closeout.py REPO_ROOT EVIDENCE_DIR` against the exact original source and captured logs. No real audio or GPU is required. The machine-readable result and individual command mapping are derived from the candidate and association files. This script is an evidence builder, not an admission controller.
