# FOCUSED-01 use pass 2 — constrained alternatives and protected composition

Baseline `74b55b982aa467ec210c9b7822e14dabef04a745`. 248 existing candidates unchanged. 13 generated 48 kHz mono cases, 93 actual candidate calls (91 rendered, 2 abstained), 10 existing algorithms; 10 feasible selections and 3 explicit no-feasible cases. Ten local blends are composite edits, not new candidate IDs or separate DSP call counts. Exact receipt replay in pinned environment. No real-source execution authority, natural-quality finding or formal ACU promotion.

## What changed in actual use
- Repair: withhold two observed disjoint local intervals of the same length, score worst normalized RMSE; require exact exterior in validation and actual render. Rank only feasible routes by held-out error, render in order and stop at first feasible result. No hidden gap truth used in selection. Three known harmonic gaps 24/64/128 frames: selected AM/pencil/AM; actual local RMSE .1561/.1560/.1863 to 0/7.15e-9/3.29e-10. These differences between accurate models do not justify general superiority. Noise mismatch refuses both routes and keeps input. Counterfactual hidden high-frequency event leaves observed context unchanged but error remains .0632–.0637; no inference of lost detail. PCHIP only tested within 32-frame limit.
- Vocal: global dynamics could not meet exact PCM protection. Reuse full deess/comp and reversed renders, then convex blend only inside explicitly supplied 2,960-frame support with 480-frame raised-cosine transitions. Both support endpoints have zero edit gain and exterior exact. Final protected region checked after composition, not inferred from a stage. Four cases choose local deess→compress with 10.719–10.742 dB 6.5 kHz burst attenuation; non-burst RMS change .0231–.0268 dB vs 2.4177–2.4193 dB for full deess→compress. A 30 dB attenuation request with exact protection is infeasible and returns original. Full processing alternatives retained. The local edit can alter phase and slope inside support; this is not a phonetic or listening-quality claim.
- Mix: four paths with same sample budget .45 and final finite-grid ceiling .4, require >=.30 nonoverlap amplitude retention. Three select carve→priority mix→global headroom→TPDF; final independent16x grid peaks .39958–.39964 and retention .3918–.4258. Actual retained content still only ~39–43% of original; .95 retention demand returns no selected artifact. No perceptual or loudness-matched ranking, and finite-grid is not certified true peak.
- `choose` requires explicit conjunctive metric bounds and an objective; refuses missing/NaN/infinite/bool and incomplete branches, deterministic tie handling. No forced winner. `local_blend` validates geometry and explicit support. This is a fixed local research recipe, not arbitrary real audio dispatch.

## Optimization and feedback
`selection_benchmark.py` compares the same validation criteria and output choice with eager rendering of all eligible actual-gap routes versus lazy rendering. Four fixed cases including one refusal; seven interleaved paired trials, 23→19 actual candidate calls per trial; exact selected PCM fingerprints equal. Median ~67.67→52.80 ms (1.28x in this run), includes validation, receipts and render, excludes one-time catalog load. See raw `SELECTION-PERFORMANCE.json`; environment-dependent, no general throughput claim.

`SELECTION-INITIAL.json` is the first 12-case actual run (91 calls, global-only voice, eager gap rendering); retained without relabeling as final. It shows strict protection failure. Final adds local edits, explicit impossible vocal control and lazy repair. `SELECTION-EXPERIENCE.json` links three additional use rules to case IDs, call indices, exact current source/catalog and prior receipt; `selection_index.py query` checks digest and recomputes decisions. Actual query consumption in `SELECTION-QUERY.json`. No modification to prior EX or use-pass1 receipts. The original 168-candidate EX baseline remains frozen. Future work: use real admitted observations and actual reference/protection targets, not generated truth, and separately validate actual ACU integration. No new P06 run or active DAG mutation.

## Reproduce
From `r44_candidates/`, pinned Python/NumPy/SciPy and single-thread numeric environment:

```sh
python use_lab/selection.py verify
python use_lab/selection_index.py query vocal
python use_lab/selection_benchmark.py
python run_tests.py --batch 6
```
Do not overwrite old receipts with new measurements. A no-feasible result is not a failed implementation or permission to weaken constraints. Actual real-source execution requires existing supported admission, exact rights, resource/cancellation guards and independent scope.
