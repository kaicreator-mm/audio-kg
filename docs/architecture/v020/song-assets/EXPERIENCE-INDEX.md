# Audio-KG 累计工程经验与实际应用索引

本次在现有 T05-EX 下归纳 v0.1.0 → v0.2.0 → SAP/Gemini 的主要历史实践，不另建经验数据库。唯一累计索引为 [experience.json](experience.json)。保留原 EXP01–13 的观察、规则、限制、证据及状态，新增 EXP14–44；对历史 [Skill E01–E37](../../../../skills/music-corpus-analysis/references/pilot-experience.md) 建立交叉索引（实际入口见下），不复制或改写其完整实验记录。历史来源 revision 和 blob 在 JSON 中记录；原资格、失败和局限保留。

## R8.1 当前后继索引

[R8.1 实际交付与经验恢复映射](../sap-v2/R81-CLOSEOUT-INDEX.md)：继承原44条及任务局部后继，按实际场景定位新实证，不重编号、不新建全局经验账本、不升级音乐真值。V01 独立限定验收已合并；V02 仍 planned/deferred。

## 使用方式
任务开始时先按 apply_when 选择少量相关经验，再读 execution_assets 和对应原始证据；不是把全部经验塞进LLM。application_state 是应用位置而非新的资格：IMPLEMENTED_SCOPED 为实际限定实现；IMPLEMENTED_SCOPED_HISTORICAL/RESEARCH 为历史或研究候选；PARTIAL_PENDING/PENDING_TARGET_INTEGRATION 仍有真实集成缺口；RESEARCH_REUSE 只在对应研究/验证需要时复用；ADOPTED_POLICY 是当前执行规则。现有代码引用是定位入口，不表示所有子分支当前已合并/默认采纳。历史独立裁决以原 exact subject 为准，当前分支的增量不继承不适用的资格。

| 工作流 | 优先使用经验 | 执行方式 |
| --- | --- | --- |
| 知识写作、发现及消费 | EXP14–20,25,40 | 用已有验证器、discover/conditions/request_plan/runtime；KG只取任务相关的根、必要依赖、适用条件和反例。 |
| 音乐感知与质量 | EXP02–08,21–24 | 统一源时钟和候选范围，按任务选输入；无独立参考不计算真值指标。 |
| 源入库、资源及失败恢复 | EXP26–35,43–44 | 真实内容、稳定快照、共享租约、数值环境、真实入口，复用有效结果。 |
| SAP与Gemini语义交付 | EXP09,11–13,36–39 | 精确源及证据，实际返回入包、查询与可播放，验证候选边界；下批提示修正。 |
| 项目推进与进化 | EXP19,40–42 | 真实交付、证据归因、必要有界整改、累计验收。 |

## 实际发现与优先工作
1. **知识增强**：T07有限真实实验A/B/C/D均25任务，.724/.744/.736/.776；正例增加并不保证提升。T05-KG 应复用已有B发现/适用性/方法与来源契约，按歌曲、任务、观测检索，加入反例和不适用条件，明确缺失。先做实际小批次，不重复历史100答复。EXP18标记为Gemini目标集成待完成。
2. **生产语义质量**：现有两首真实Gemini返回14+8、119引用通过，但峰值余量、宏动态审美等仍存在解释越界。下批任务应区分解码真峰值、crest proxy、相对动态与主观评价；保持当前历史提示版本/任务哈希、原始输出和封印不变，新版本在后继任务验证。EXP38仍待目标集成。
3. **生产管线**：R29性能与R04真值独立；不乘组件加速、不重复GPU；已验证B历史消费不是B-native运行，44参考仍未核定。历史阶段以首六首交付与后续20–50首为目标；R8.1 已完成六首限定交付，V02 条件暂缓，规模化需业务价值、资源可行与当前授权。经验化不成为额外review项目。
4. **经验反馈**：每次真实批次收尾只对新发现记录 observation、适用条件、rule、limitations、原始证据、执行位置及状态。先找相同规则并补充证据或修订，不重复新增；失败保持原记录。若问题确实在上下文、知识、工具、模型或流程，改动对应资产并验证受影响路径；没有新发现正常交付。通用工程类仅是Domain-Harness复用候选，不自动向其他仓库写入。音乐领域知识候选走独立资格，不进入本账本当真值。

旧账本： [music-corpus-analysis pilot-experience.md](../../../../skills/music-corpus-analysis/references/pilot-experience.md)。已覆盖E01–E37各主要规则；历史账本中更细的实验、失败、工具操作和完整限制仍由原文提供。累计归纳使用主要任务实际裁决、历史Skill、现有代码入口和SAP/Gemini实际成果，并非每个历史Issue的逐行独立复审。当前不执行新模型实验、不变更SAP冻结Schema/提示版本、不授权新增来源、不新增accepted knowledge。

## 后继批量执行方法

[批量生产方法论](BATCH-PROCESSING-METHOD.md) 将现有经验落实到入库、原生观测、证据及知识选择、Gemini批次交换、独立返回验证、后继封装及真实反馈。使用 `gemini_batch.py` 复用真实已验证任务，单首返回缺失或不合格不影响其他结果；原生GPU准入和语义批次相互独立。不得将局部成功或候选消费升级为知识真值。


## P05 实际处理经验后继（#237 / #250，候选待累计集成）

[P05 经验后继](../sap-v2/P05-EXPERIENCE-SUCCESSOR.json) 固化四项实际增量，分别补强 EXP40/44 分轨角色质量、EXP21/24/EXP49 多粒度有效性、EXP32/44 精确版本组合、EXP33/35/41/44 原环境恢复及真实消费；[实施方法论 H](../sap-v2/PIPELINE-ENGINEERING-METHOD.md) 和 [R04 实际消费收据](../sap-v2/P05-R04-CONSUMPTION-WITNESS-RESULT.json) 是执行入口。采用任务局部 ID，原44条及其它已存在后继不改号；正式累计索引由拥有者在R04/集成时核对合并。限定候选范围，无新增accepted knowledge，不把外部参考分数当私有歌曲质量，不把PARTIAL封存当生产可用。
