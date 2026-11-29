# Music Analysis Engine — multilingual preparation

Single reusable pipeline for private music corpora; successor candidate to `../myanmar-unified` (exact baseline f22b15c2433257c8b14353f4a1ad39d20a958c8c). Prior pilots, released v0.1.0 and existing Gateway schedule stay unchanged. No model training/pruning (#156 deferred). This is a preparation artifact, not a release or real-song acceptance.

## Configuration and isolation

`profiles/{my,zh,en,ja}.json` specify corpus Rclone remote, independent declared culture, language adapter, namespace, timezone, same-day hour window, selected ASR backends, and whether KG-guided review is enabled. `my` uses the actual previously confirmed corpus; CN/EN/JP paths are **examples only**, not verified folders: edit a private copy to your real source. Languages: my/my/mya_Mymr; zh/zh/cmn_Hans; en/en/eng_Latn; ja/ja/jpn_Jpan (profile/Whisper/Omni). CTC is **unconditioned**, `target_language` is evaluation metadata, never a claim that CTC was conditioned or detected language. Whisper uses explicit language. Additional adapters require a reviewed code mapping and tests; neither code-switch recognition nor syllable/phoneme support is guaranteed. Language does not determine music culture. A private runtime root is bound to one exact profile; do not reuse legacy DB or another language root. CPU feature cache is language-independent within that root; ASR, association, plan and KG context identities include relevant language/profile/knowledge inputs. No cross-profile results or aggregate mixing. Changing a profile requires a fresh runtime root (conservative isolation).

## Pipeline and existing knowledge

- One refreshed private inventory (`music-acoustic-v2` wire format), broad album sample, bounded per-track download and SHA256; metadata IDs are not immutable provider revisions. CPU features: BPM, key, rhythm, chords, structure/repetition, stereo and dynamics proxies. Four estimated HTDemucs stems, vocal YIN F0, note candidates, Whisper/Omni ASR, input-chunk/decoder segment association. Stage cache with code/runtime/model/dependency identities; failed stages do not mark completion. No true instrument ID, robust vocal technique, neural embedding, or forced syllable/phoneme alignment yet. All estimates require independent references. CTC chunks 20 s, not word times.
- `build-knowledge.mjs` uses the existing T07 `loadKG` validated reader to verify the frozen 19-domain candidate packs and build exact direct roots + required closure. `knowledge-policy.json` contains curated stage-to-claim mappings and conservative review guards; the compiler preserves statements, conditions, limits, source locators, and positive/negative forward/reverse synthetic cases. Runtime checks required scope **before** executing, and persists `knowledge_context` linked to measurement-stage identities, with applicable review requirements, unresolved predicates and explicit no-admission boundaries. Myanmar-only tone/history rules are selected only for my association. Other cultures require independently authored and verified adapters; generic harmony is not universal. Context is a read-only bounded advisory layer, not proof of application or a substitute for measurement. No LLM call. `acceptedClaims=0` unchanged, rights UNKNOWN_NO_IMPORT, no permission inferred from source access, no negative case treated as fact.
- `aggregate.py` and `evaluate.py`: explicit stage IDs and separate runtime root, handcrafted clustering/descriptive statistics, paired verified-reference CER (NFC codepoints, ignoring whitespace/punctuation), no inferred styles, no WER/syllable or timing accuracy without appropriate references. Keep original lyrics, stems, private observations/manifest/reference outside public GitHub. No public knowledge export.

## Preparation and execution (only after resource/rights review)

```sh
# In monorepo: deterministic actual candidate KG context build (Node 22+)
node pipelines/music-analysis/build-knowledge.mjs . /tmp/music-context.json
cmp /tmp/music-context.json pipelines/music-analysis/knowledge-context.json
cd pipelines/music-analysis
sha256sum -c SHA256SUMS
python -B -m unittest -v test_unified.py test_multilingual.py
# Dedicated CPU env; no GPU inference:
bash setup-cpu.sh "$HOME/audio-kg-music-my"
# example only: after explicit resource coordination, run CPU night pilot
bash run-night.sh "$HOME/audio-kg-music-my" YYYY-MM-DD cpu "$PWD/profiles/my.json" --limit 5
# after GPU setup and actual exclusive allocation, first synthetic smoke:
"$HOME/audio-kg-music-my/venv/bin/python" unified.py --root "$HOME/audio-kg-music-my" \
  --profile profiles/my.json --mode gpu --date YYYY-MM-DD --gpu-root "$HOME/audio-kg-mm-gpu-pilot-v1" \
  --omni-root "$HOME/audio-kg-mm-omni" --synthetic-smoke
# then same-plan real pilot:
bash run-night.sh "$HOME/audio-kg-music-my" YYYY-MM-DD gpu "$PWD/profiles/my.json" \
  --gpu-root "$HOME/audio-kg-mm-gpu-pilot-v1" --omni-root "$HOME/audio-kg-mm-omni" --limit 5
```

Existing `../myanmar-vocal-asr-pilot/setup-gpu.sh` prepares isolated Demucs/Whisper env; `setup-omni.sh` proposes a separate Python3.10 PyTorch2.7.1 cu126/fairseq2 0.5.2 runtime, pinned upstream `81f51e224ce9e74b02cc2a3eaf21b2d91d743455`; checkpoint/tokenizer full hashes require review. Actual CUDA sm70/FP16, package resolution, model download, asset-card API and real accuracy not verified. Official Demucs legacy pickle only, never arbitrary checkpoint. No CPU fallback. Existing lock paths retained to cooperate with prior runners; external projects must coordinate exclusive GPU ownership (idle probes aren't atomic). Storage guard 12 GiB, date/window guard between stages, bounded timeouts. Each GPU plan requires actual synthetic smoke before corpus use, not quality proof. No V100 execution, new schedules or installations in this refactor. Initial real GPU pilot five tracks, full corpus only after real independent evaluation. SHA256SUMS includes actual generated KG context after repository compilation. Use separate root per language; separate reference scoring by corpus and language.


## #157 consumption overlay candidate (not independently accepted)
The runtime now selects only allowlisted candidate methods from the exact 44-claim overlay, checks required observations against the current content/stage SQLite bindings, and persists the method route before deriving review context. No text, no pitch frames, or no overlapping time span defers association instead of pretending it was measured. Original knowledge context remains read-only compatibility material; the new overlay is rebuilt from pinned old selection and exact pack/manifest bytes. See the research contract in docs/architecture/v020/knowledge-consumption-pilot.md. The package has 44 candidate claims, 128 synthetic views, all 184 selected-view bindings, full source/evidence records and original required/support edges. Scope/classification and repeat flags are proposed overlays, not facts or repaired source content. References must be pinned by an independent review, bind the actual reference bytes, exact track, language, stage, measurement identity and claim refs. The approval registry is empty; enabling it requires a completion/replay contract, deliberately blocked today. Test-only reference fixtures do not confer admission. CPU/GPU guards remain unchanged. No dynamic command execution, verified culture inference, true syllable alignment, or public knowledge export. Rebuild from repo: `python -B -m knowledge_consumption.compile_overlay ../.. /tmp/overlay.json` and compare with knowledge-consumption-overlay.json.
