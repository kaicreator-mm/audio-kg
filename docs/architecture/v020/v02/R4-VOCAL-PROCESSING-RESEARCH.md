# R4 research-to-capability consumption (candidate, not verified paper reproduction)
Use prior conversational research as a shortlist, not as proven bibliographic or implementation evidence. A01 confirms actual publication, source pin, code/weights/data licenses, module gaps, required execution environment and scope before dispatch; no paper claim without verification. Existing analysis artifacts remain under R3.1.
| R4 | Signal-changing outcome | Candidate algorithms/tools | Existing evidence to consume |
|---|---|---|---|
| B01 | rendered pitch/drift edits, preserve vibrato/portamento | TD-PSOLA, Signalsmith Stretch, Rubber Band, phase vocoder; reference-free singing pitch correction research | U04 pitch/note/modulation and U03 harmony; no new F0 research |
| B02 | formant-safe pitch shift/resynthesis | WORLD, LPC/cepstral envelope compensation; pitch-shift restoration research | U05 timbre/source-filter/resonance |
| B03 | rendered timing edits | WSOLA, SOLA, phase vocoder, stretch libraries | U03 rhythm, U06 alignment, U04 onset |
| C01 | vocal EQ/dynamics/de-ess/de-plosive | Pedalboard, FFmpeg filters, LSP, Faust, biquad/dynamic EQ, compressor, limiter | U05 timbre, U08 evidence, existing gain/dynamics if found |
| C02 | repaired waveform | Wiener/spectral suppression, declip/interpolation, spectral inpainting, DeepFilterNet (speech-only baseline, music qualification) | U01 clocks, U05 diagnostic evidence |
| C03 | restored vocal stem | MSR, Restore-Separate-Restore, BandSplit-RoFormer/HiFi++ candidates, dereverb/WPE; compare existing Demucs | U02 separation, U05 role attribution |
| C04 | vocal reference colour/space | reference EQ, FDN/convolution, harmonic saturation, Mid-Side | U05/U08, reuse EQ/DSP |
| D01 | selected local singing edit | ProSing, reference-free correction, SRF-SVB, MeloDISinger, pitch-shift restoration, SonicMaster, DDSP/dasp; verify sources before any use | U04/U06/U08/U09 |
R5 consumes R4 plus existing mixing/loudness; reference mixing/mastering research (MixAgent, MixJudge, TAPE, Diff2Mix, Matchering) is R5/R6 candidate evidence, not R4 generic implementation requirement. Relevant research venues: DAFx, ISMIR, ICASSP, Interspeech, AES. Validate upstream licensing including GPL/commercial options and code/weight/dataset differences. No claims of commercial license or faithful reproduction from a name. Explicit dispositions REUSE/ADAPT/NEW/REJECT/DEFER/NOT_AVAILABLE with evidence and independent scope; old research obligations may not be closed here.

## R3.1 actual implementation carry-forward
B01 starts with the existing DEV global pitch renderer, evaluator, tests and three real PJS WAV receipts at the exact PR #387 checkpoint. It is ADAPT/DEV_REUSE_PENDING_QUALIFICATION, not NEW from zero; local note-level correction, preservation and time-accurate editing remain gaps. Retain negative Rubber Band witness; do not repeat unchanged known detune experiments. B02/B03 and C01–D01 need A01 exact gap audit against the current R3.1 branch, not just stale R3 base. See [continuity checkpoint](R3.1-CONTINUITY-RECOVERY.md).
