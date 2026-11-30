# W7-W10 offline source preparation

Parent issue #157; pending independent W4-W6 review #183. This is an isolated preparation branch based on the previously accepted W23 candidate commit cc0eceba6e17a468e256a1997c7a4949007632ef. It does not import or modify the pending W4-W6 candidate, original source packs, migration compiler or audio runtime. Source identity is the frozen baseline; no actual knowledge/rights/dispatch authorization.

- inventory.json: exact-source partition of remaining 372 claims, 362 new mapping candidates and 10 potential exact pilot reuses; 1488 original synthetic views, source/evidence/context and view hashes, case and binding IDs, original direct/transitive requires, 9 priority external required claims and 15 inbound edges from previous waves.
- w8-priority-draft.tsv and associated authority, concept and note files: nine unadopted priority mapping drafts, 34 explicit target variants (excludes implicit source target), 121 explicit conditions (excludes implicit common conditions), two use-specific draft contracts and 18 notes. No compiler import. Three concept definitions must be reconciled with the later accepted registry; do not overwrite or duplicate accepted concepts.
- validate_prep.py: standalone offline structural and selected-obligation validator. Not proof of production migration compiler compatibility, independent professional acceptance, real audio, tool execution, permission or evidence. test_prep.py includes seven negative fixtures and one full positive verification.

Reproduce in this directory:
    python3 -B inventory.py | cmp - inventory.json
    python3 -B validate_prep.py | cmp - draft-summary.json
    python3 -B -m unittest -v test_prep
    sha256sum -c SHA256SUMS

Following the actual #183 disposition, reconcile against accepted successor HEAD, review any changed assumptions and reuse these drafts only within the admitted scope. Prioritize W8's nine missing external mappings, then complete the other 353 new mappings; do not mark the nine missing dependencies satisfied merely because these drafts exist. No modification of pending exact review scope, no new formal migration, no release.
