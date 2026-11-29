# v0.2.0 B — 知识消费优化试点合同（#157）
状态：DRAFT / BUILDER_SPIKE，非冻结、非准入。基础 c18ffcd7f77b2bcfe6ece77d86689ab98e82be98，T07 frozen packs 7d4068980b750af2beaa97665219e2d950b3cc9e / cda3bac9c7b3ee9070dc7cfa610e7ce8f6b58338。G01–G02 研究和 G03 有界实验可并行准备，G04 正式集成及 G05 全域迁移待独立裁决。原19域、Claim、Context、Source、Evidence、CaseView 原文不修改。

## 可证伪假设
在同一批 44 个候选知识/128 个已选合成案例下，按任务、显式语言/文化/证据状态发现候选；完整保留原依赖图与出处；非缅语任务不会把 Myanmar-specific 节点当可应用依据；缺乏独立证据只能产生待测量建议，不能产生事实或执行授权。反例：跨语言依赖、缺失/错误证据、循环、悬挂边、源漂移、未知文化、未知任务。若任一反例越界，方案失败。

## 模型与边界
- 保留原始 claim/context/evidence/source/案例完整记录，证据等级、URI、原始定位、版本、限制和权利均可回查；overlay 用稳定 ref 和冻结版本绑定。不复制公开音乐/歌词。
- Scope overlay 仅对44点明确审阅范围；通用表示可作为审查指导不等普遍适用。历史/实验/法律例子仅比较证据，不能直接导出目标域结论。作用域不明一律不足证据。
- 依赖边保留原始 requires。对于 LA13→LA03、LA03→LA02 的跨范围链，不静默修改为可选；限定 LA13 为缅语比较参考（其英汉内容不在本试点泛化），非缅语发现时拒绝根；若误选，依赖节点非适用或缺证据则阻断根。MU22 也限定缅甸传统比较参考，不做普适调律映射。关系扩展候选：conditional requires / illustrates / exception 等需专业独立审核后才重写边。
- 三值作用域：NOT_APPLICABLE（语言/明确传统不匹配），INSUFFICIENT_EVIDENCE（条件未知或缺少必要独立证据），APPLICABLE（仅作为审查/方法候选的范围相容，绝非 accepted）。比较证据始终不能授权执行。本试点不接受调用方自报 verified 字符串作为独立证据。
- 方法/工具/工作流：任务枚举与确定性白名单，输出缺证据与补测候选；现有分析器能力有限，不能执行未实现的 forced alignment/真实乐器识别。无动态代码/模型下载/外部请求/自动运行。方法选择与后续编排正式集成属 G04。
- F05/F07 原文重复/复合粒度只登记，保持不可变，待专家对照语义；不自动清洗。F04 合成、实际观察、统计推断、经验分别建模；当前无真实观察或权利，不构建新事实。F06 当前发现采用任务索引、范围过滤与依赖闭包，不宣称全域语义检索。
- F08 通过 T07 固定 pack+manifest git blob 与实际 record 绑定恢复原始 provenance。未知来源、未知权利 fail closed；不推断授权。

## 门禁
G01/G02 合同候选：本文件 + #157。G03 初始试点：原始 44/128 可追溯、精确边、三态判断、缺证据和方法候选、反例测试；非生产接口。G04：完整实际管线测量→选择→验证→反馈链（四语言、真实独立参考及资源门禁），与现有并行工作核对后集成。G05–G07 未启动。需要独立累计审核，不能自审或以本次单测替代专业正确性。v0.1.0 主线只读；无 GPU/ASR/训练。旧本地 worktree 有未归属修改，不覆盖、不吸收。

## Builder evidence and limitations
- Source: old 44 selected claims, 32 unique direct roots, 128 synthetic cases, 19 exact source packs; current context selects 13 owners, not 19 direct consumers. All 44 original candidate records, contexts, evidence and full sources restored. Exact original requires edges retained; no content correction or migration of authoritative claims.
- Tests: deterministic compilation, two byte-identical exports (SHA256 a82125e52f2e7600d54b3e11d239ade58db660e1d965439dbbac261df1d211a7), four-language x nine-task matrix, MY closure exclusion, culture mismatch, unknown refs/loops, source tamper rejection, no caller evidence escalation, method suggestion routing. Actual tested Python stdlib; no real audio/LLM/GPU. Task indexing is fixed and method suggestions not dynamic execution. Only NOT_APPLICABLE/INSUFFICIENT_EVIDENCE reachable; APPLICABLE requires a trusted evidence verifier not implemented, and no claim can be admitted. This is NOT G03 complete or G04 validated.
- F01/F02/F08 partially addressed in executable overlay; F03/F06 initial discovery/decision suggestions; F04/F05/F07 retain original data and explicit gap, no semantic cleanup or empirical evidence. O08 initial regression only. Independent professional verification of all scope mappings remains open; no official new schema, no runtime integration yet.
- Materiality: new architecture document changes proposed consumption contract (material); compiler changes derived provenance/scope contract (material); discovery changes proposed selection and decision semantics (material); tests define candidate behavioral evidence (material). Independent review required before authoritative use/merge. No existing public API/schema/claim changes. No GPU; old worktree preserved.
