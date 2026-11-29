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
