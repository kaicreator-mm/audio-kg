# SAP semantic prompting and audio-model qualification (implementation candidate)

Date: 2026-12-04. Execution control: #236. Frozen SAP v1 wire contract remains unchanged.

## Architecture decision

Use the existing SAP/native producer, not another song pipeline. Deterministic measurements and typed candidates are authoritative for measured coordinates, not musical truth. A separately qualified optional audio-understanding pass supplies timestamped perceptual hypotheses. A bounded general text LLM combines evidence, relevant existing KG knowledge and audio hypotheses to produce one review/adaptation pair. It must not override measurements with unsupported listening claims. Unknown or conflicting claims stay explicit. Semantic output failure must not invalidate already sealed native assets. Do not introduce a new storage system, mandatory large model, or model-specific training format.

Immediate implementation: `sap-text-pair/2` includes both exact frozen response schemas, explicit candidate/measurement distinctions, full-artifact summaries before samples, evidence binding and cross-language abstention. The existing one-call byte budgets, authorized external provider requirements, trusted receipt verification, and schema/evidence validation remain. Scope is TEXT_LLM_EVIDENCE, no audio listening. The provider adapter should place trusted task instructions in the trusted role and treat evidence, lyrics, external text and model captions as untrusted data. No unverified model-generated text is an admitted KG claim.

## Audio model research shortlist (official documentation, accessed 2026-12-04)

- [MOSS-Music-8B-Instruct](https://huggingface.co/OpenMOSS-Team/MOSS-Music-8B-Instruct) and [Thinking](https://huggingface.co/OpenMOSS-Team/MOSS-Music-8B-Thinking): music-specific, ~9.1B total, Apache-2.0. Candidate for product evaluation, not yet qualified. Start with Instruct; Thinking only if materially useful. Release report covers captioning, lyric ASR, structure, chord and music QA; English/Chinese evidence does not establish Myanmar music accuracy. [Project](https://github.com/OpenMOSS/MOSS-Music).
- [Music Flamingo 2601](https://huggingface.co/nvidia/music-flamingo-2601-hf): 8B, music-specific, up to 20 minutes per sample as documented; noncommercial research only. Research comparator, not default commercial dependency.
- [Audio Flamingo Next Captioner](https://huggingface.co/nvidia/audio-flamingo-next-captioner-hf): 8B, long-form temporal captioning, up to 30 minutes; NVIDIA OneWay Noncommercial. Research comparator if incremental benefit, not required.
- [Qwen2.5-Omni-3B](https://huggingface.co/Qwen/Qwen2.5-Omni-3B): smaller general-purpose audio baseline, not music-specialized. Verify text-only output mode and license for exact version.
- [Qwen3-Omni Captioner](https://huggingface.co/Qwen/Qwen3-Omni-30B-A3B-Captioner): general mixed-audio captioning; 30B-A3B total/active not interchangeable. Defer local 16GB deployment.
- [Gemini audio](https://ai.google.dev/gemini-api/docs/audio): external comparator only if explicit source/use permission, version support and actual provider receipt are present.

Research reports [BASS](https://arxiv.org/abs/2602.04085), [MUSE](https://arxiv.org/abs/2510.19055), [PianoBench](https://arxiv.org/abs/2611.03839), and [music hallucination study](https://arxiv.org/abs/2609.20195) motivate real perceptual controls and abstention; published scores are not local evidence.

## Audio pass prompt (candidate; not yet live-model qualified)

Use the actual full mix first, then a small number of source-coordinate-aligned excerpts only for targeted unresolved questions. A model can be asked to answer from the audio input, not from a supplied title/artist or preconceived tags.

```text
Listen only to the supplied audio and state the actual observed interval.
Describe recurring musical material, audible instrumentation and texture,
vocal performance, perceived pulse, structural repetition and contrast,
dynamics, and production/mix characteristics. For each claim, provide
an approximate start/end time within the supplied audio, the audible cue,
a competing interpretation where relevant, and confidence (tentative /
supported / unknown). Use UNKNOWN if the audio does not resolve a question.
Do not identify a singer, fabricate lyrics or cultural origin, infer a
specific instrument when only a family is supported, or equate an audio
description with verified BPM, key, chord sequence or section labels.
Distinguish perception from interpretation and aesthetic hypothesis.
Do not generate a cover or lyrics. Return concise candidate observations
and explicit limitations, not a final judgment of the song.
```

Convert local excerpt time to exact source-frame interval using the existing verified common coordinate mapping; approximate timestamps remain candidates. Keep original model response and exact audio interval/model/runtime/config/request/result provenance. Validate bounds and evidence access. Conflicts with deterministic candidates trigger explicit unresolved status or targeted CPU/model check, not forced agreement. Full audio model pass is optional; no inferred listening from model capability alone. Do not feed private audio or lyrics to external services without explicit scope.

Final text review task is the implemented `TEXT_PAIR_TASK` in semantic.py. The two schema files remain authoritative. Default 2–3 suitable creative plans; maximum 4. Treat translation and singability as separate checks; no invented source text, syllable counts, pronunciation, melody slots or target range. Do not mistake a data-quality problem for a song defect.

## Practical qualification on V100 16GB

1. Inspect pinned model license, weight/runtime/version, source code and CUDA support; isolated environment, offline after acquisition, no change to existing producer env. Volta FP16; try SDPA/eager (not assume FlashAttention2/BF16). Prefer text output only. 4-bit weight estimates are lower bounds; audio encoder/KV cache/activation and CPU RAM/disk measured. Quantize only supported modules and compare output against appropriate reference. No parallel large-model residency.
2. Start with original synthetic/public test clips with known note/pulse/instruments, repeated contrasting sections, silence/instrumental negative and no-audio control. Verify actual audio dependence, output parses, timestamp plausibility, and abstention; record wall, peak GPU/host memory, model load counts and errors. Short audio first, then full-length public/synthetic song. No downloading/dispatch of private real songs inferred from this plan.
3. Compare MOSS Instruct against one lighter baseline; Music Flamingo may be research-only comparator if license/scope fit. Do not evaluate every model or duplicate old Demucs/ASR runs. On admitted development songs, compare text-only (same SAP input) vs audio-only vs hybrid, with same evaluation dimensions; include verified source segments and independent listening reference, particularly Myanmar pronunciation and traditional/pop instrumentation. Human musical quality, not just JSON validity or model self-rating.
4. Compare prompt v1 vs v2 on a fixed actual provider with identical evidence and response budget, measuring schema/locator validity, unsupported claim rate, evidence coverage, useful song-specific actionable proposals, correct abstention, and run cost. V2 request/schema/guard checks passed; comparative inference quality still unmeasured.
5. Adopt only if new audio observations improve actual review/adaptation value; if expensive or unqualified, continue deterministic + text-only partial delivery. Keep inference/measurement acceptance distinct from knowledge truth and derivative execution rights.

## Empirical prompt-v2 boundary

Actual private CPU job job_01M90P9VN000KNHD092G12JGNH EXIT0: six semantic/packaging regression tests pass. Two manual ChatGPT evidence-only drafts based on previously disclosed candidate aggregates, bound locally to the real private full-artifact evidence cards and validated against exact schemas (5 findings + 3 plans each). Request 49,672 / 51,110 bytes incl schemas; response 9,826 / 9,716 bytes. Six rejection controls pass (invented locator, verified-language claim, LLM-authored measurement per song). Private receipt SHA adc092345a7d8350c2d30b3923df71d0b7f6dc3151da5a506ebd22816ae690ab. Tested source SHA 3b3b042575ee6b7c36f6eb315042237cb759509f5daf78e652c462d677880444. The callback replayed the manually authored draft for structural validation; this is NOT a live provider inference, actual listening, proof of semantic truth, or a sealed successor SAP. No additional GPU model execution, no external private-data transfer, no scope/rights promotion. acceptedClaims=0.
