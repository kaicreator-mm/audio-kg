# Blind reference authoring (after actual private clip adoption)

Use only the authorized blind clip directory and its opaque unit/byte
manifest. Do not expose source paths, identifiers, previous transcripts,
algorithms, predictions, hypotheses, partition, or private mapping.
No automatic external transfer. The author must actually listen to
each clip and be qualified for the relevant annotation task. If access
or qualification is absent, leave UNANNOTATED. Do not infer or fabricate
heard content from model outputs.

Lyrics reference: unit, clip SHA256, state (TEXT, NO_SINGING,
UNINTELLIGIBLE, MIXED_LANGUAGE, UNANNOTATED), verbatim Unicode text or
explicit null/empty per state, language notes and uncertainty. Distinguish
true absence of singing from undecipherable lyrics; no translation,
autocomplete or prediction correction. Preserve original transcription;
NFC/whitespace/punctuation scoring normalization is a separate transform.

Music reference: exact integer-ms interval partition across 0..20000,
root/quality label for TRIAD, explicit NO_CHORD, OUTSIDE_VOCAB,
AMBIGUOUS, NOT_APPLICABLE, UNANNOTATED; beat/downbeat and voicing
separate where actually qualified. Do not force 12-TET or Western meter.
A 20s clip is not whole-song structure or cultural evidence.

Record role/qualification, actual listening and scope, second listener
checks for uncertainty and independent adjudication. Preserve raw
annotations and changes, freeze reference bytes and clip hashes before
predictions are revealed; predeclare evaluation plan and margins
independently. Exclude unscored units explicitly, never imply reference
truth from a completed clip export or completed form. Reference
admission and actual model quality are separate decisions.
