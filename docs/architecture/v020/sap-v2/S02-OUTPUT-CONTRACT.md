# S02 — executable SAP v2 output contract, Builder candidate

Authority: #248, Owner-approved R7 DAG #237/7441424476. This is a scoped implementation candidate, not a new design freeze or accepted production contract.

## Code and data path
- `pipelines/music-analysis/song_assets/sap_v2_contract.py`: 24 named roles map to the existing 16 components and L0–L4; one role may share an existing file with another role through separate component membership. Analysis and generation-assets are separately versioned profiles; embeddings and derived dataset receipt are optional. K01 constructs actual song knowledge; D01 derived receipt remains nonblocking and external by default.
- `profile` freezes required roles and explicitly qualified applicability exclusions. Missing data, failed or unselected processing is not proof of nonapplicability.
- `output_descriptor` provides the versioned profile pin and role states for existing package.summary_json["sap_v2_output"]. No new table/database. `readback` checks the indexed descriptor, file hashes, actual component membership, bounds, rights and epistemic authority, and resolves per-role consumer witnesses. AVAILABLE requires actual nonempty indexed bytes and fitness; PARTIAL reports missing required roles. Its COMPLETE is staged predicate coverage, not a publication or truth verdict.
- `snapshot`, `request`, `evidence_map` define distinct canonical preseal/request identity, bounded audio/request scope, supplied versus later evidence. Actual provider dispatch, byte acquisition and evidence resolver implementations belong to P02/P06/P08.
- `technical_alignment` binds source/clock and required technical phase receipt set, independent of optional ASR. Authentic authority resolver remains required. `compatibility` rejects unbound external extension; changed core wire requires successor.
- `render_role_summary` derives a deterministic human section from checked indexed output. S04 will compose it with the existing manifest renderer and final seal; this does not change or regenerate legacy seals.

## Actual evidence and limits
Pre-PR tested code HEAD 32c09bba800b3bfcc519c815719b7dd6e9e84dcc, tree 50e1f452124e72ef1ea2d50cade3e558c83825cf. Gateway job job_01M93K1V8S00S58867GH0QKQPX EXIT0; three exact Git blobs checked including unchanged v1 DDL. Python 3.12.3, SQLite 3.45.1, syntax and 9/9 scoped unittest tests in 0.322 s; first slice 8/8 job job_01M93JZ33200SDB4K70ACW61PT. Actual temporary SQLite and metadata file, read-only unchanged index, invalid role/hash/authority/bounds and descriptor drift, reproducible Markdown section, canonical preseal/request and no-ASR alignment shape. Synthetic witnesses are explicitly scoped fixtures, not real authorization, music quality, actual technical alignment or production publication. Full positive profile and real legacy sealed-package composition/readback remain to be qualified; do not infer completion from fixture coverage. No GPU, provider, new audio, or training. No new empirical music EXP; historical 44 entries unchanged.

## Reusable engineering methodology
1. Output roles are chosen by consumer purpose first; map them onto the existing storage contract rather than making layer labels into separate stores.
2. Keep availability, payload fitness, rights, source integrity and epistemic correctness separate. Require typed evidence via a resolver for each claim, and explicitly retain unknown/partial states.
3. Persist the same descriptor used by consumer validation in the canonical index; generating Markdown from the readback prevents a second independently edited fact source.
4. Preseal input/request identity and final output/seal identity have different lifecycles. Separate later evidence; never retroactively claim it was provided to an external model.
5. Validate the smallest real dependency surface before expensive processing. For this scoped contract, actual SQLite plus stdlib sufficed; no need to install DSP/GPU packages on the jump host. Record exact blob/HEAD/commands and limits. Full consumer integration and actual music qualification remain downstream or scoped follow-up.
6. Engineering observations and proposed implementation choices are separate from empirical music findings. No duplicate experimental EXP entry.

See #248 for live acceptance state; #237 for overall R7 execution. #236 unchanged.


## R7 S02 R2 actual consumer and legacy compatibility checkpoint

Tested HEAD 4ff4654bebee86d492f6112f516dfda95d786fa1 / tree 9269b8ca426291fc4e471d782e43c9d7227d1373, Gateway job job_01M93KBVGC00WH7PN6GFAEJSM2 EXIT0. Exact 10 Git blobs verified, including unchanged v1 producer, fixture and five contract files. Python syntax PASS. Python 3.12.3 stdlib/SQLite: 10/10 role-contract tests, 0.403s. Existing CPU runtime Python 3.13.18, numpy 2.3.5, soundfile 0.13.1, SQLite 3.54.1: 1/1 actual v1 sealed package + v2 staged consumer test, 0.133s. No GPU/provider call, no new dependency installation, no new music EXP.

New code entry points read_indexed_output, render_indexed_manifest, legacy_identity recover persisted contract from SQLite, reuse v1 renderer and verify actual anchored v1 seal. Readback transaction and root symlink rejection added; claimed COMPLETE requires required component AVAILABLE. Actual generated synthetic source/stems published through original sap.publish, all legacy file hashes preserved, 4410 PCM frames actually read, wrong seal and extension binding rejected. Separate staged copy drops old seal and manifest before composing v2 view. Both profile role coverage positive fixtures and missing song knowledge -> PARTIAL tested; false COMPLETE rejected. Positive profile fixtures use synthetic role payload bytes and explicit fixture resolver, NOT production NPZ/FLAC/MIR correctness. Actual per-role fitness, provider permission/attestation, final v2 seal and publication remain respective downstream scope. No real-song completeness or truth claim.

Reusable method additions:
- Test an old format through its actual publisher, verifier and playback path instead of using a mocked seal; verify all original bytes remain unchanged before and after extension/successor experiments.
- Recover the persisted descriptor at the consumer entry, not from caller memory; render human view from the checked index and retain a read-only transaction. Do not treat staged output as a newly published sealed build.
- Exercise both positive completion and explicit degradation on the same role matrix; report contract-level qualification separately from real domain-payload qualification.
- Isolate the cheap stdlib tests from the actual media regression so the latter can reuse existing CPU dependencies without installing models or occupying CUDA.
 
This R2 receipt supersedes the earlier open fixture/legacy-composition items only to the scoped degree described. Required independent review and applicable integration/CI still pending.
