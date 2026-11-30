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

## R9 status: REFERENCE_AUTHOR_REQUIRED

All 44 units remain UNANNOTATED in both private drafts (lyrics
85fd471a32ce82b52a5b24a56b51fb30ac39e92533b3926bb966fe3b77cfe7f7, music
f9fe5bd378bbab87975b545ab2fbc32fb2771f14a8de448667dee93106dba294). No
qualified, independent annotator with actual listening ability is available to
the implementing agent; an AI agent must not author, autocomplete or "correct"
references. Two independent qualified listeners per role (Myanmar lyrics;
music/chord) plus an adjudicator are required before any reference truth,
CER or chord accuracy can exist. Nothing was downloaded, re-cut or renamed.

## Offline workbench workflow (synthetic-verified only)

1. Open `blind-workbench.html` locally in a Chromium-based browser (no network;
   the page CSP forbids connections). Each author uses their own fresh draft;
   never hand the second author the first author's draft.
2. Enter the manifest SHA-256 from the accepted receipt, select the blind
   manifest, own draft and the opaque WAVs, then Load. The manifest hash, draft
   shape and unit/clip binding are checked; each WAV is hashed before playback
   or save. Loading is generation-guarded (#216 P2-02 closed): a newer file
   selection always wins, clip lists are snapshotted per click, stale errors
   never overwrite the status.
3. Declare author identifier, qualification and independence; tick "actually
   listened" only after listening; enter verbatim lyrics and state, or a
   complete 0–20000 ms chord partition (TRIAD label, NO_CHORD,
   OUTSIDE_VOCAB, AMBIGUOUS, NOT_APPLICABLE, UNANNOTATED). Save each unit.
4. Export the draft JSON before closing. Run `blind_authoring.py --validate`
   on the export: structural checks only, never reference admission.
5. Two authors independently; compare with `annotation_progress.py`; every
   unit stays NOT_ADMITTED even on agreement until independent adjudication.

Evidence: real-browser smoke (Chrome 158.0.8127.88, Edge 158.0.4370.45,
headless, synthetic clips, 12/12 steps, exports accepted by the Python
validator) on HTML SHA
ce0e3559ea8055e674021002f9cb00f0c41b17b583e9992c438bed085801b5de. This is
tool usability evidence; it is not listening, not annotation, not truth.
