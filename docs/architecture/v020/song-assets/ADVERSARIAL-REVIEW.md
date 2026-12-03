# #236 implementer adversarial review R1
Role IMPLEMENTER_SELF_ADVERSARIAL_REVIEW, not independent. Reviewed prior exact HEAD 36e56b99462aafa3d55c74150a513b3a2cb4cea5, TREE 3819b3e16262422360baad1bb863632afe73045c. Verdict REWORK_DESIGN, then candidate successor for independent review. P0=0, P1=6, P2=2 design findings, not runtime defects.
- P1-01 plan/build collision: SQL conflated inputs and results; separate logical result identity/plan bytes, stable stage cache and partial/successful results.
- P1-02 portable seal: external-only receipt prevents standalone consistency check; add seal.json, distinguish consistency from authority, no circular hashes.
- P1-03 completeness: slot/file presence insufficient; analysis vs generation-assets profiles, explicit content/coverage predicates and budgets. Per-use receipt shape matches SQL, derivative/external_processing use decisions; no authority inferred. Fix contradictory lyric/chord shapes.
- P1-04 clock: rational frame conversion/trim/length policy; define shared exact boundary mapping, reject collapsed/out-of-range, common stem mapping.
- P1-05 critique: text-only mode could claim audio, no SUPPORT evidence, empty COMPLETE; tighten shape; deterministic metrics, check supplied evidence IDs/values and reject unsupported findings. Structural validation does not prove taste or truth.
- P1-06 multilingual adaptation: unreliable text/unknown alignment could give exact counts and PROPOSED; tighten shape and empty COMPLETE, later actual semantic checks.
- P2-01 core cross-song discovery: selected compact part pointers, avoid scans/full replica.
- P2-02 cost: explicit profile/retention/LLM budgets, pilot measurement and bounded combined LLM review/adaptation, no model proliferation.
All changes design-level; independent reviewer assess exact successor consistency, practical core implementation order and material residual flaws. No actual audio/GPU/LLM or extensive historical audit needed. If ACCEPT_SCOPED_DESIGN_FREEZE, controller freezes exact design and begins T01. No self-admission. T01 through T05 must implement and verify actual contracts; schemas alone do not establish semantics.
