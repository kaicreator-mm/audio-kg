# G05 W1 candidate knowledge mapping
Run from the repository root:
```sh
python -B pipelines/knowledge-migration/catalog.py summary
python -B pipelines/knowledge-migration/catalog.py export > /tmp/audio-kg-w1-catalog.json
python -B pipelines/knowledge-migration/catalog.py describe K13-CL-LA05@1
python -B pipelines/knowledge-migration/catalog.py query --language my --context MYANMAR_HISTORICAL --context MYANMAR_SPEECH lexical_tone
python -B -m unittest discover -s pipelines/knowledge-migration -v
```
W1 row schema in TSV: exact claim ref, role, review-scope kind, controlled concepts, verification target, required candidate inputs, scope conditions, independent reference conditions, task-intent/restricted-use conditions, candidate proxy (NONE for all new rows), proposed split facet names. None of the new fields are verified observations; no actual production capability is implied. Existing R10 pilot mappings are reused by identity and kept separate from 55 proposed rows. No actual runtime stage dispatch, model loading, fact or rights admission. A query matches controlled concepts only. Multi-context arguments request source-review topics; they do not establish actual cultural or linguistic properties. Insufficient evidence remains insufficient; a required unmigrated claim blocks review candidate closure. Raw records and original relations are retained unchanged, including external dependency evidence. Refer to docs/architecture/v020/migration/g05-batch-plan.md and #166. No generated full export committed (rebuild on demand).

## W1-R2: selected target requirements
```sh
python -B pipelines/knowledge-migration/catalog.py describe K13-CL-LA15@1 --variant rhyme_jaccard
python -B pipelines/knowledge-migration/catalog.py describe K16-CL-MU25@1 --variant record
python -B pipelines/knowledge-migration/catalog.py query --language my singing_synthesis
```
The /2 catalog exposes a registered concept vocabulary and explicitly authored per-claim target variants. Source review, normative/numeric/representation premises, independent reference, declared scope, task-change intent and specific-use authority are distinct. `REQUIRED_UNKNOWN` means an obligation is selected but not verified; `NOT_REQUIRED_FOR_SELECTED_TARGET` does not mean approved, false or satisfied. The API takes no receipt, candidate facts or self-attested approval. Seven pilot mappings use their original exact R10 contract; variant selector only applies to 55 new proposed mappings. Candidate inputs are a claim-level inventory, not a complete per-variant execution contract. No producer, symbolic calculator or external evidence validation is implemented by this catalog. See #168.

## W1-R4: explicit recognition and use contracts
LA08 `listener_comparison` and `unassisted_recognition` select independent audio word recognition, valid task/group/response denominator and assistance requirements. Text-assisted comprehension, informed performer self-rating and preference are not substitutes. No real evidence is evaluated; UNKNOWN remains UNKNOWN. `authority-uses.tsv` independently declares each existing claim/use's exact required permissions and shared constraints, which the compiler checks against selected variants. Adding a new use in a later wave requires a separately reviewable registry entry; changing both declarations is not a cryptographically protected approval mechanism. All outputs remain review-only with no dispatch or rights authorization.

## W2/W3 candidate catalog
Use `catalog.py --wave w2 summary` or `catalog.py --wave w23 summary` for cumulative scopes. Default remains W1. Example: `python -B pipelines/knowledge-migration/catalog.py --wave w23 describe K11-CL-AM43@1 --variant actual_song_controls`.
The new rows in w23-mappings.tsv declare target variants and typed conditions; additive concept registry, separate use registry and scope notes are checked by batch_mappings.py. All selected obligations remain unknown. No new actual analysis or permission validation. Run `python -B -m unittest discover -s pipelines/knowledge-migration -v`. See #172 for candidate qualification.

## W23-R2 selected boundary remediation
The named targets select shared measurement premises, current applicability or use-specific evidence rather than treating them as optional sibling goals. SMPTE format 0/1/2 are distinct candidate review targets; historical legal source review does not imply current legal applicability. All selected requirements remain unknown. Cumulative umbrella verification targets must be unique across the selected mappings and the exact 44-point pilot; local variant names are claim-qualified. See #174. Run the complete cumulative unittest suite; no actual measurement, legal qualification or authorization.

## W4 K01 candidate checkpoint
Use `python -B pipelines/knowledge-migration/catalog.py --wave w4 summary` and `--wave w4 describe K01-CL-09-07-02@1 --variant prime`. The cumulative W4 catalog adds 127 explicit K01 mappings and 5 exact pilot mappings. K01's original 15 two-group claims keep all their case views; original source and previous wave exports are unchanged. Additive controlled concepts include reused pilot tags. Every new obligation remains unknown; no mathematical worker, host execution, cultural inference or authorization. See #176.

## W5 K02/K03 candidate checkpoint
Use `python -B pipelines/knowledge-migration/catalog.py --wave w5 summary` or `--wave w5 describe K03-CL-AR55@1 --variant writeback`. All 116 source claims mapped (112 new and 4 exact pilot). Explicit typed variants and use contracts preserve source-specific boundaries; all obligations unknown. Prior wave exports are unchanged. See #177 for W5/W6 grouped implementation.

## W6 K04/K05 candidate checkpoint
Use `python -B pipelines/knowledge-migration/catalog.py --wave w6 summary` or `--wave w6 describe K05-CL-VS66@1 --variant new_test`. All126 source claims mapped (121 new,5 exact pilot); prior wave exports unchanged. Voice measurement premises, independent observation, physiological and language boundaries, risk reports and use-specific permissions remain review-only and UNKNOWN. Risk-route notes do not implement a clinical or executable safety router. See #177; grouped W4-W6 independent review required.

## W8 K08/K09 candidate checkpoint
W8 precedes W7 by dependency priority under #157/#188/#192. Use `python -B pipelines/knowledge-migration/catalog.py --wave w8 summary`. All 102 owner claims (95 new explicit candidates and seven exact pilot reuses) are mapped. Nine previously unmapped required claims now have candidate mappings, not satisfied evidence. All typed obligations UNKNOWN, no actual measurement, rights, dispatch or source revision. Previous W1-W6 catalogs remain canonical; W7/W9/W10 follow. Grouped independent professional review required.

## W7 K06/K07 candidate checkpoint after W8
Use `python -B pipelines/knowledge-migration/catalog.py --wave w7 summary`. W7 adds 106 typed source-bound candidate mappings and two exact pilot reuses. All 108 source claims remain review-only; actual risk, hearing, pedagogy, authority, clinical or measurement assessment is not implemented. Risk-route notes preserve stop and emergency priority without dispatch. W8 and earlier canonical outputs remain unchanged. See #192; grouped independent professional review is still required.

## W9/W10 cumulative candidate checkpoint
Use `python -B pipelines/knowledge-migration/catalog.py --wave w10 summary`. W9/W10 add 161 new typed mappings (77+84) and one exact pilot reuse. Together the catalog covers all 1,024 frozen source claims, including all 44 exact pilot reuses. Candidate scope only: all selected obligations remain UNKNOWN; actual rights, clinical or human research, site safety, audio measurements and dispatch are not admitted. W1–W8 canonical summaries remain unchanged. Grouped independent professional review of W7–W10 and final G06/G07 gates remain required.
