# R4.4 集中经验化后继 EX（第一轮：168 candidates）

本目录是现有 `docs/architecture/v020/song-assets/experience.json`（EXP01–44）的 **任务局部后继及证据导航**，不是第二套全局账本、知识真值、生产 Registry 或执行授权。基线 PR480 exact `7fd0b3b04fda9da21a9bff12f16d624217f802cf` / tree `c714d765650334e3d2565ba184b8f31644ae3027`。继承历史原编号、原资格、实际结果、负结果、未完成及阻塞范围。9 个历史入口的 blob 固定（V01、SAP/Gemini、R4.1–R4.3）；未逐项复核所有历史 Issue、未重新运行历史阻塞任务。原 P06 证据保持不变。

## 本次实际成果

- 168/168 候选，41 能力单元（P01/02/03/04/05 = 23/20/29/53/43）；35 个源码文件、35 个原始实验 JSON 文件；每个候选保留 exact source、test、evidence selector、experience、原始收据、使用边界。
- 34 条人工归纳的条件化规则，198 条规则→算法关联，168/168 覆盖；继承相关 EXP 编号，不复制账本。规则是可质疑的工程指导，不是已验收音乐知识。
- 41 个 same-unit peer group（660 对同单元候选）；这只是可比较的起点，不是等价/可替换断言。函数 body AST 精确匹配扫描没有重复组；不能检测数学等价、不同实现或全局上下文，**语义去重未完成**。历史 batch28 发现瞬时对称 crossfeed 等价于 M/S 宽度控制，替换为延迟版本才计入候选；本次未删除任何候选。
- 10 条明确顺序的既有组合证据，9 条原始 JSON 指针、1 条实际测试方法；本次 10/10 测试重放通过。只在指定合成几何及参考条件成立时支持原结论。10 项性能优化见证从原始数据重算加速比，不重跑计时或累乘加速；包含低收益路线。无峰值 RSS 降低推断。
- `test_experience_index` 25/25；已有目录/关联/跨模块测试 15/15；组合见证 10/10。历史 546/546 是前一提交结果，未全量重复运行。本次只修改候选索引旁的经验后继、文档和聚合测试入口；没有新音频算法源码、训练、真实歌曲、GPU、正式 ACU 注册或 DAG 迁移。

## 直接使用（从 r44_candidates 目录执行）

```sh
python experience/experience_index.py stats
python experience/experience_index.py query audio.denoise --candidate p05.stereo_covariance_denoise --facts '{"reference_target_free":false,"reference_compatible":true}'
python experience/experience_index.py query vocal.timing.edit --candidate p03.fixed_ola_stretch
python experience/experience_index.py rule EXR01
python experience/experience_index.py pattern PAIR01
python experience/experience_index.py performance
python experience/experience_index.py diff
python experience/experience_index.py feedback-preview /path/to/review-events.json
```

按具体 unit 或 candidate 选择少量相关规则，继续读 exact evidence 与 `candidate_catalog.py related <id>` 调用契约。`facts` 仅是调用方陈述的显式 bool（未知省略），不是经验证的真值。`CONTEXT_MISSING`、`CONTEXT_CONTRADICTED` 是提醒核实当前指导所需条件，不是阻止所有观测/合法研究的全局门禁；例如诊断提议可以在没有语义标注时生成，但不能据此自动编辑。`CURATED_CONTEXT_NOT_QUALIFICATION` 不代表质量通过或授权；`NEGATIVE_BASELINE` 和 `COMPARISON_ONLY_TESTED_SETTINGS` 不作为默认推荐。所有结果不授予执行权、按 ID 排序，不做质量排名或自动执行；没有规则匹配时读原证据。选择真实任务还需既有准入、资源、权利、安全和必要正式质量条件。保留实际 use feedback，不能凭先验经验直接修改生产 PCM。

## 下一轮算法实施如何消费经验

1. 定义要解决的实际任务/使用场景、对比对象、输出/时间坐标，查 unit 及相关历史 EXP。优先封装成熟实现；有实质差异才计入新候选：参考假设、数学机制、因果/状态、坐标/保护范围、可验证质量或计算成本。函数签名、源码相同不证明功能等价，功能相同也不证明数学等价。新候选若数学等价，应作为同一能力的实现或优化记录，不重复计数。
2. 选择必要的正/负对照（no-change、错参考/错 mask、正常信号损伤、边界、短时事件）；比较相同输入、相同输出目标和同样处理过的干净对照。评价后移不等于跳过实现边界验证。分开记录原始输出、评价对齐、尾部、峰值、保护区、运行/资源及范围。
3. 按需组合，不能机械串联全部候选。最后重新测量时间映射、峰值、保护范围、原始输出质量；不可从中间局部保证推出最终保证。非局部/全局处理后必须重新检查保护区。
4. 批量交付代码及原始证据、经验增量。发现已有规则则补证据或修订，保留原失败；新增机制或新失效边界才建立新规则。独立审核在适用的正式节点处理，不重复历史有效测试。
5. `diff` 验证当前 catalog/associations 与本次冻结节点的证据/契约差异。新增候选通过原 catalog 即可独立继续实施，不要求本基线即时重建；查询列出该 unit 后续新增 ID，旧候选若改变或移除则显示 STALE，不能静默复用旧规则。累计再增约100项或明显实际反馈/有意义的替代路线时评估集中后继；不是新的全局门禁。

## 反馈机制（本轮为可运行的审阅前入口）

`feedback-preview` 接收至多 100 条 JSON 数组。每条严格包含 `candidate`, `source_sha256`, `evidence_locator`, `run_id`, `observation`, `negative_result`, `scope`。`scope` 可为 SYNTHETIC/RESEARCH_USE/REAL_USE_UNREVIEWED；必须绑定冻结源码哈希，run_id 受限。同候选同 run 完全一致时去重，内容不同则拒绝。输出 PENDING_REVIEW_NOT_INGESTED；引用仅为提案，未拉取或认证，零持久写入，不能伪造真实收据。后续真实合法使用由调用方保留真实收据、核验当前输入和版本，再将相关增量提交本仓库并核对原规则；无自动晋级、无未经证实的音乐知识入图。真实反馈闭环尚未运行，下一批有实际使用后再验证。

`BASELINE.json` 为固定可复现的证据后继。`build` 只用于精确168基线重建；新增候选时用 `diff`；不覆盖历史 baseline。将来在独立后继中更新规则/基线，保留原有历史。EX01–EX09 进展见 `TASKS.json`。默认实施投入约80%算法、20%经验（指导比例而非硬配额），EX 不新增 P01–P06 全局依赖，不改变原有安全/正式质量门槛或 native DAG 状态。

## EX02/EX09 successor — scoped implementation closure (second pass)

First-pass statements above describe the frozen first delivery, not the latest status. `TASKS.json` now records 9/9 scoped implementation objectives; no change to the native DAG or original acceptance scope. This successor preserves `BASELINE.json`, original 34 rules, historical EXP01–44 and all prior evidence, does not run previously blocked tasks, and does not add algorithms to the count.

- **EX02:** 168 candidates assigned to 97 narrower use families within 41 units. All 660 same-unit pairs have a curated disposition: 115 overlapping-use alternatives for comparison, 545 different use families. Ten explicitly described cross-unit review leads. Four fresh paired comparisons demonstrate distinct output on matched fixtures; integer shift exact agreement does not establish fractional equivalence. Group labels are advisory use-family classification, not a pairwise mathematical proof; 656 pairs have no fresh direct comparison and all unproven relations remain unproven. No algorithm removed or automatically interchangeable. This is operational triage of the frozen pool, not exhaustive global semantic equivalence closure.
- **EX09:** actual source-free local DSP workflow on a generated four-note harmonic phrase and bounded comparison controls, 12 candidate calls across nine candidates (plus two clean/control gain evaluations). `USE-RECEIPT.json` binds the code, baseline, recipe/runtime, source fingerprints, call parameters, input/output PCM SHA256, geometry, measured error and original advice/facts. The contaminated reference was deliberately rendered as a negative diagnostic control, not selected for ordinary use. Facts unknown before a call remain unknown; post-run measurements are separately recorded. Exact replay on the recorded runtime reconstructs output bytes and the entire receipt; a mismatch is not accepted or silently re-bound. This is actual algorithm usage on synthetic material, **not a real song, actual external Agent, natural quality or production use**.
- Six scoped supplements `EXS01–06` extend existing EXR rules by reference to exact receipt selectors, with no changes to old rules. `experience_successor.py query` now returns both prior guidance and new evidence-bound supplements, suppressing feedback if any referenced peer changed or disappeared. `QUERY-USE.json` records actual consumption of EXS02 and EXS06 for a contradicted noise-reference condition. No automatic rule replacement, authorization, quality ranking, or external data ingestion. Other future feedback still begins at the original `feedback-preview` and needs actual evidence and review in a new successor; the frozen receipt verifier is recipe-specific, not a general authenticated real-use receipt importer.

### Practical findings (same-input, scoped)

- PCHIP vs Hermite, 16-frame explicit gap in a generated note: local RMSE 0.00168882 vs 0.000302332, both exact outside the gap. Not a universal interpolation ranking.
- Reference Haar vs cycle-spun Haar, same mixture/reference: whole-phrase RMSE 0.0203601 vs 0.0178911, contaminated reference yields 0.0323430 for cycle-spun. Threshold law also differs, so improvement cannot be assigned solely to cycle spinning.
- Windowed sinc vs cubic Lagrange: integer 3-frame output byte-equal; 0.5-frame delay with 700/14000 Hz mixture gives interior RMSE 7.657e-7 vs 0.0127061. Restrict replacement to separately demonstrated domain; one match does not prove general equivalence.
- Whole-band vs bass-only width 0.5: 2800 Hz side amplitude 0.0300000 vs 0.0599989, preserve intended band rather than ranking widths.
- PCHIP → non-neutral gain automation, against identically gained clean target: 0.000851334 → 0.0000138493 RMSE. Intermediate outside-gap PCM is exact; final outside-gap PCM equals the transformed target but not original PCM. Always evaluate after the last operation.

From `r44_candidates/`:

```sh
python experience/experience_successor.py stats
python experience/experience_successor.py relations
python experience/experience_successor.py query audio.denoise --candidate p05.cycle_spun_haar --facts '{"reference_target_free":false,"reference_compatible":false}'
python experience/experience_successor.py feedback
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experience/experience_successor.py verify
```

Use the new `query` for the baseline and current scoped feedback; keep `experience_index.py` for original rule/pattern/performance/history/diff and future feedback preview. Ordinary query validates the checked-in receipt and curation pins against the reproducible successor; exact trusted Git revision is the integrity anchor, not self-authentication of caller-provided data. `verify` actually regenerates the fixed synthetic evidence on the pinned runtime. Future authorized use must record actual artifacts and review before creating another successor. Source or evidence changes cause stale guidance withholding. This is a complete scoped engineering loop, not completion of real-song feedback or exhaustive mathematical deduplication. Independent adoption remains pending.
