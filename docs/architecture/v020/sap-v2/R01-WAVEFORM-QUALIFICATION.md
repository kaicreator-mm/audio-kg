# R01 — waveform qualification checkpoint (Builder)

Base 8af549c5366a9b2be823dad609d838570434b95d, #259, R00 cards R01-01/02. No new audio acquisition or inference.

| Role | Decision | Existing evidence and limit | Actual adaptation |
|---|---|---|---|
| Source metadata / stage links | REUSE_EXACT for historical native decode receipt; ADAPT for v2 intent | EXP26/27/34/44; native source clock and R29 complete 4–360 s synthetic / 3 real 241.7–249.6 s, not >360 s | P02 uses NativeClock, pins exact bytes, first stream, native frame count/rate/channels and decoder binaries; bounded decode, shared PCM only where identical recipe |
| Four stems | REUSE_EXACT historical retained assets; ADAPT for selected-stage alignment | EXP30/31/36/37; existing Demucs checkpoint 8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4; real 8/8 stems and 46/46 playable intervals; not true stems or separation accuracy | P03 retain actual four waveform byte receipts and verified mapping, no duplicate waveforms; qualify only actual selected technical stage evidence |
| Alternative separator | DEFER | No admitted true-stem reference or demonstrated output gap justifying model change | Existing recipe first, no GPU deployment or rerun |

Actual source inspection: source_clock.py blob e51526935dab4d1bf1ebb9c4d56b3040ad2b70b5; live_alignment.py blob 385a67097018e6ec2bdac4b45de640272e7ed229. NativeClock verifies source bytes and decoder binaries before native decode. LiveAlignmentScope currently requires whole report DONE; LiveAlignment.check iterates prepare, demucs, stem_cpu, omni, whisper; raw ASR artifacts and vocal16 transcode explicitly checked. This is a concrete v1 compatibility constraint, not a defect in its old scope. **Do not reuse unchanged as v2 no-ASR authority.** P03/P09 must separate authenticated technical phase chain and optional ASR receipt, preserve original verifier and fail closed on missing required phase, mapping/recipe/bytes drift. No arbitrary partial report admission.

Prior performance evidence: R29 Demucs 41.6 vs 47.0 s for three real tracks within whole matched pipeline, short synthetic 21.0 vs 10.3 s resident component; 1157 MiB historical observed Demucs device memory. Different inputs/scope; no universal speedup or actual current host proof. Existing real SAP waveform/playback and S01 evidence cover geometry only. New selected-stage no-ASR actual qualification remains P03/P09; no claimed ALIGNED_FULL for new v2 route.

Method: distinguish waveform existence, coordinate authority, separation quality and resource profile. Reuse exact retained bytes and evidence rather than infer from signal similarity. Preserve old compatibility while implementing a versioned narrower phase scope. No new EXP. This is checkpoint, not final R01 acceptance; exact retained receipt and bounded adaptation test still to reconcile.
