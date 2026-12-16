# 已讨论决策与研究结论索引

## V02-R4.9 实际精修与 Gemini 双向评价（Owner 方向确认，设计 DRAFT）

2026-12-16 Owner 确认将实际音乐处理优先、Gemini DEV 反馈与正式真人质量评价解耦。[规划 #588](https://github.com/kaicreator-mm/audio-kg/issues/588) · [实际优先设计、七节点规划 DAG 及交付恢复证据](../architecture/v020/v02/r4.9/ACTUAL-REFINEMENT-LOOP.md) · [草案 PR #587](https://github.com/kaicreator-mm/audio-kg/pull/587)。R4.8 研究12/12、正式0/3及全部历史权利、负结果、消耗授权保持不变。直接文件夹回读确认 G06–G15 文件元数据10/20，新增 G11/G12 实际观测，累计5/20；纠正 search 接口未列出音频/JSON导致的误判。未设计冻结/原生激活，无新渲染授权或正式质量声明。

## V02-R4.5 产品方向（DRAFT，尚未 Product Freeze）

Owner 指定 AI Music Expressiveness & Humanization；[规划 #482](https://github.com/kaicreator-mm/audio-kg/issues/482)，[L1](../architecture/v020/v02/r4.5/L1-PRODUCT-EVIDENCE.md)、[PRD 候选](../architecture/v020/v02/r4.5/PRD.md)、[评价提案](../architecture/v020/v02/r4.5/EVALUATION-PROPOSAL.md)、[继承边界](../architecture/v020/v02/r4.5/INHERITANCE.md)、[非执行路线](../architecture/v020/v02/r4.5/ROADMAP.md)。已接受 R4.4 研究 handoff 保持原范围，不授予正式激活或真实素材处理；待独立产品审核、Owner exact freeze 后进入 L2 和正式 DAG。

状态 DRAFT planning authority index，2026-11-26，Issue #1/#3。为跨对话 Agent/LLM 恢复工作提供入口，不是第二事实源；具体约束以链接文档为准，历史方案以 Git history 为准。本索引按用户确认与研究建议分别记录，未完成 L1/L2 freeze。

## V02-R2 双向协同进化（冻结候选，未激活）

Owner要求固化R2；[DAG](../architecture/v020/v02/r2/TASK_DAG.md)、[Product/L2](../architecture/v020/v02/r2/PRODUCT-L2-DELTA.md)、[双向合同](../architecture/v020/v02/r2/BIDIRECTIONAL-CONTRACT.md)、[迁移证据](../architecture/v020/v02/r2/MIGRATION-AND-EVIDENCE.md)。设计#319，单曲实证#244/7533858247。R1仍为执行权威，待独立exact审核及控制器激活。

## 当前恢复入口：SAP v2 R8.1 / R8.2 候选
[R8.1 限定交付与累计经验索引](../architecture/v020/sap-v2/R81-CLOSEOUT-INDEX.md)；31/32 DONE，V02 条件暂缓，保留 #236。实际独立裁决、合并、原生 DAG 和后继边界以 #237/#242/#244 为准。不是新 Owner scope 或生产资格。

Owner #237/7482747969 确认 R8.2 方向：[V02 100首反馈优化合同](../architecture/v020/sap-v2/R82-V02-CORPUS-FEEDBACK-METHOD.md)，保留31已验收节点及67边。待独立增量裁决、合同同步和实际准入；无新运行许可。

| ID | 来源性质 | 讨论结论 | 权威位置 |
|---|---|---|---|
| D01 | 用户方向 | 先分析与计划，再逐步建设音乐及声乐知识图谱；不提前开发应用或训练模型 | [领域范围](knowledge-scope.md)、[计划](../implementation/knowledge-graph-plan.md) |
| D02 | 研究分析 | 模型、工具、Agent/Harness、DAW 区分；知识资产不绑定具体 SDK、模型或数据库；历史模型线索需核验 | [生态分析](../research/music-vocal-ai-landscape.md) |
| D03 | 用户要求 | 每个子域细化，并建立专业主题与原子知识层；不能只计节点 | [多级清单](fine-grained-inventory.md) |
| D04 | 用户要求 | 知/流/工/态/评/编/循作为横切覆盖需求 | [能力契约](capability-coverage.md) |
| D05 | 用户要求 | 案例与具体领域、知识关联，支持 LLM 正反向使用 | [案例契约](case-reasoning-contract.md)、[案例库](case-library-plan.md) |
| D06 | 研究建议 | 正反向与正反例是独立维度；多解、边界、UNKNOWN；反向检索不自动产生逆命题 | [案例契约](case-reasoning-contract.md) |
| D07 | 研究建议 | 来源→主张→条件/规则→案例；可追溯证据；区分专业知识与工具版本事实、合成与实测 | [来源发现](../research/source-discovery.md)、[首批来源](../research/source-qualification-wave1.md) |
| D08 | 研究建议 | MTO 是部分西方基础乐理的参考，借鉴 CQ 与确定性规则；未证明本体许可/兼容性，不全域直接导入 | [MTO分析](../research/music-theory-ontology-analysis.md) |
| D09 | 研究建议 | 无 KG、知识、知识+正例、知识+正反双向案例对照，测试答案与检索材料隔离 | [案例契约](case-reasoning-contract.md)、[计划](../implementation/knowledge-graph-plan.md) |
| D10 | 研究建议 | 以基础 K01/K07 优先校准 D3/D4 后扩到声乐及数字音频；不冻结 15 子域或现有 ID 语义 | [基础领域清单](foundation/fine-grained-foundation.md) |

| D11 | 研究建议 | 声乐生理、声学测量与教学操作分离；特定研究不外推所有唱法；原始演唱与处理副本隔离；自动工具不作医疗诊断 | [第二波清单](vocal-digital/fine-grained-vocal-digital.md)、[案例](vocal-digital/vocal-digital-case-map.md) |

| D12 | 研究建议 | 创作与演奏保留多解；硬约束与审美偏好分离；书写音与实音、记谱与播放实现分离；配器与混音、表演与修音证据分离 | [第三波清单](creative-performance/fine-grained-creative-performance.md)、[案例](creative-performance/creative-performance-case-map.md) |

| D13 | 研究建议 | 制作工程、共享快照、原素材、渲染、评价证据独立识别；编辑与版本变化触发依赖复核；MIR准确率、技术音质、演唱水平和审美不可互相替代 | [第四波清单](production-evaluation/fine-grained-production-evaluation.md)、[状态闭环](production-evaluation/production-evaluation-capability-slice.md) |

| D14 | 研究建议 | 模型原理与精确版本的工具能力分离；规划与声学渲染、参考与训练、生成与可编辑产物、作者报告与实测、调用与业务验收分别表达；权限及缺证据fail-closed | [第五波清单](ai-orchestration/fine-grained-ai-orchestration.md)、[模型工具证据](../research/model-tool-evidence.md) |

| D15 | 研究建议 | 保留音乐文化/语言原生语义与条件；口语证据不替代歌唱；学习即时表现不等于迁移；权利按对象/辖区/用途/版本核验，不以标识或生成成功推授权 | [第六波清单](culture-education-rights/fine-grained-culture-education-rights.md)、[缅甸专项](../research/myanmar-music-language-localization.md) |
| D16 | 研究建议 | 首轮全域库存后必须按专业证据校准深度/边界/证据/CQ/七能力及本体复用，再独立审核；3×2非固定规则 | [跨域校准计划](l1-cross-domain-calibration-plan.md) |

| D17 | 研究建议 | 依据专业分工将音乐学、音乐认知、电子音乐与声音设计、现场音频作为独立D1候选；先论证再迁移，现有ID不改，临床治疗不纳入 | [CAL02](calibration/cal02-domain-depth-analysis.md) |

| D18 | 研究建议 | 新域使用候选分类与显式迁移，旧ID保留；深度以独立语义、来源及条件/案例定义，允许不同原子数，形式计算与语境解释分开 | [分类提案](calibration/domain-taxonomy-proposal.md)、[K01示范](calibration/theory-depth-inventory.md) |

| D19 | 研究建议 | 频率比、律制与音名分别表示；节拍分组、名义时值、表演时间和视觉记谱/声音实现分开；引用独立教材需明确交叉证据覆盖，软件文档非理论证明 | [基础深化](calibration/theory-fundamentals-inventory.md)、[来源](../research/source-qualification-theory-fundamentals.md) |

| D20 | 研究执行决定（响应用户阶段审核问题） | 完整领域分类、专业模块、跨域校准、L1/L2、正式内容与最终集成均设置独立阶段审核；小增量自检不替代；Exact HEAD、P0/P1修复复审、结果回写 | [阶段审核门禁](calibration/stage-review-gates.md) |
| D21 | 研究建议 | 来源本身可能冲突，保留疑点与独立可复算见证；作者课堂约束与通用音乐事实分离 | [进阶来源](../research/source-qualification-theory-advanced.md) |

| D22 | 研究建议 | G01跨域唯一主责按原子谓词判断，条件性前置H/O、旧原子迁移账本与案例影响可追溯；批次和最终集成分别独立审核 | [边界契约](calibration/domain-boundary-contract.md)、[迁移账本](calibration/domain-atom-migration-ledger.md)、[阶段门禁](calibration/stage-review-gates.md) |

| D23 | 研究建议 | G02收口逐旧原子区分上位入口、部分重叠及独立剩余；精确案例主目标与泛关联、来源定位与内容接受分离；K01任务七能力按职责及适用性 | [语义路由](calibration/theory-legacy-consolidation.md)、[原子索引](calibration/theory-atom-discovery-index.md)、[能力](calibration/theory-capability-calibration.md) |

| D24 | 用户明确决定 | 采纳G01独立审核的19域方案；K16–K19正式编号，K13语言与文化适配，保留乐器学/指挥重审条件；旧ID可追溯，实际迁移须审核，混合语义OPEN | [编号登记](calibration/domain-scope-adoption.md)、[实施账本](calibration/domain-migration-implementation.md) |

| D25 | 用户明确决定 | 独立审核必要时或批量执行；日常研究/P2修复合并，完整模块批次及既有required门禁保留，禁止自审冒充独立PASS | [阶段门禁](calibration/stage-review-gates.md) |

| D26 | 研究建议 | 对位等课堂规范保留明确教材规则集及差异；原待证需求按限定子集补证，保留广义缺口；复节奏知觉实证与理想网格、真实表演分离 | [证据处置](calibration/theory-pending-evidence-disposition.md)、[来源](../research/source-qualification-theory-evidence-batch.md) |

| D27 | 研究建议 | 旧宽泛槽作限定发现路由不等于删除或同义；逐原子保留剩余语义、条件与跨域职责，具体规则和案例不证明整个上位范围已覆盖 | [54槽校准](calibration/theory-legacy-calibration-ledger.md) |

## 后续固化要求
每轮讨论中出现的可复用结论（新来源、知识范围/粒度、例证、约束、决策、方法、风险/缺口），写入对应权威文档；必要时补索引。不得只保留在 chat，也不得把未经核验的讨论当成专业事实。记录 source/locator、D3/D4/CQ/案例 ID、证据状态、冲突与未解决事项。重大决定注明用户明确要求、推导建议或待审核提案，不能静默提升为冻结要求。研究 checkpoint 在 Issue/PR 写回 exact SHA、验证状态和限制。

| D28 | 用户明确决定（阶段门禁文档D26） | 按完整D1模块连续建设、自检、一次独立专业审核、必要修订、合并，不在中间小增量派审；保留G02/G03/G04–07 required及exact-SHA。此处D28是决策登记编号，stage-review-gates中D26是局部门禁节奏编号，不覆盖本表既有D26语义。 | [完整模块节奏](calibration/stage-review-gates.md)、[校准计划](l1-cross-domain-calibration-plan.md) |


### G04 R9 构建者方法记录（待独立裁定）
CQ25完整追溯必须匹配所解释的实际结果、独立观察/估计/报告、上下文、必要权限和保护支持；七个主责角色不能替代支持证据。固定合成见证见[R9](calibration/g04-r9-cq25-full-evidence-trace.md)。不扩大为生产认证、真实权利或冻结决策。


### CAL07/G05 Builder候选（非新Owner决定）
G04 R9限定独立PASS已合入；实际44/44，不是摘要43。以[验收候选](calibration/g05-r5-l1-freeze-candidate.md)为当前完整范围/剩余风险/后续门禁入口；旧15域与旧CQ25为历史。19域D24范围不改变，L1待T03独立验收，L2/正式主张仍阻塞。


## 当前 L1 正式冻结
[G05/T03 冻结记录](calibration/l1-freeze-record.md) 为当前阶段权威；历史DRAFT/未冻结/阻塞记录仅表示原检查点。PR81 exact独立PASS并零差异合入。仅冻结已验收的19域范围、26 CQ、职责与接受条件；15 OPEN/28 SPLIT_OPEN继续约束正式准入。L2 T04/T05候选可推进，G06前不得正式填充。


## G06 / T04–T06 L2 语义契约与实际试点候选
#83；L1已正式冻结。当前[语义契约](../architecture/l2-semantic-contract-candidate.md)、[可执行试点](../research/l2-pilot/README.md)、[完整独立验收合同](../architecture/g06-review-candidate.md)。实际Linux Node24.21.0：127/127新试点断言，原70/70与44/44 nested replay，5独立于公开案例的评测输入，21记录42关系的有限合成证据图；真实LLM、音频、DB、实际授权及生产数据未验。候选Git typed JSON主权威，派生投影待具体资格；L2仍未冻结，G07阻塞。历史15 OPEN/28 SPLIT_OPEN保留，native DAG未物化。


## G06 R2 当前复审候选（替代原 G06 试点检查点）
原 G06 exact c394dbe34ef970a30293476418075ba158a689bd 独立 FAIL，2P1/1P2；保留 L1 冻结及 T04 表达方案候选。修复后 [R2 完整合同](../architecture/g06-r2-remediation-review.md)、[现行试点](../research/l2-pilot/README.md)、[实际回执](../research/l2-pilot/validation-result-rv.json)，185/185，原127项全部保留 +58；合成图21记录42关系；30案例绑定，11实际输入blob匹配 tested HEAD 58135efa5a617c0e4a813bc06d9083a15372844b。精确资格身份、必要跨域依赖、完整公共合成图重放已完成 Builder 验证；独立复审待定。未冻结L2，G07仍阻塞，不做真实LLM/音频/授权/生产DB，不关闭15 OPEN/28 SPLIT_OPEN。


## 当前正式建设阶段 G07
[L2 冻结](../architecture/l2-freeze-record.md)；G06 exact独立PASS合并后冻结有限架构；[规划DAG](../implementation/v0.1.0/TASK_DAG.md)、[Task Packs](../implementation/v0.1.0/TASK_PACKS.json) rev1；#85负责native materialization，#86 F00修复RV04并建立最小知识验证入口，#87–105十九域，#106综合真实LLM验证，#107最终验收。规划文件不表示当前live状态；以各Issue native依赖/metadata/claim/证据为准。历史“L2未冻结”仅对应旧检查点，G07不等于内容已接受。无生产DB/应用，15 OPEN/28 SPLIT_OPEN继续逐项约束准入。


## SAP v2 / Pipeline v2 successor (#237)
[Independent design freeze](https://github.com/kaicreator-mm/audio-kg/issues/237#issuecomment-7438387301), exact ba20ca7; [implementation DAG R1](../architecture/v020/sap-v2/TASK_DAG.md). Separate #236 execution; native Issues/dependencies govern live implementation. Design-only acceptance, no runtime/rights/training/promotion claim.


### #237 scope correction — Task DAG R2
Current phase is music processing, assetization, knowledge and data production only. [R2](../architecture/v020/sap-v2/TASK_DAG.md), [Pipeline implementation](../architecture/v020/sap-v2/PIPELINE-V2-IMPLEMENTATION.md), [SAP delivery and knowledge](../architecture/v020/sap-v2/SAP-V2-DELIVERY.md). R1 remains history; specialist model training/evaluation/adoption deferred. #236 unchanged.


## #237 R7 Owner-approved output-driven implementation plan (historical)
R6 architecture/output/runtime accepted #237/7440467347; R7 implementation plan independently accepted #7440984197 at 87b11220981b71afa97136d8b26be4d6759f6923 / 9f636fe366ac74ff8d3710da566e106fe7d245c4, Owner approved #7441424476. [R7 frozen DAG](../architecture/v020/sap-v2/TASK_DAG.md), [methodology](../architecture/v020/sap-v2/PIPELINE-ENGINEERING-METHOD.md), [SAP v2](../architecture/v020/sap-v2/SAP-V2.md). Actual native 23/43 verified job job_01M93H54MZ008D9YBX2JFV30N7; R00–R04 #258–262; roots #238/#248. Prior R1–R6 planning checkpoints historical; R6 architecture and runtime unchanged. SAP-first, actual tool fitness, evidence reuse, bounded formal-tools and rolling specialization, separate qualification vs production intent; no student-model training/adoption, no empirical EXP claimed by freeze. #236 unchanged.


### R7 S02 implementation method checkpoint (Builder candidate)
[Executable output contract and implementation lessons](../architecture/v020/sap-v2/S02-OUTPUT-CONTRACT.md), #248. Actual 9/9 scoped SQLite/identity/coverage tests; separate role fitness, integrity and authority, persist checked descriptor and derive human summary, independent preseal/final identities. Full positive profile and legacy sealed composition remain unqualified. No new musical EXP or Owner decision; R7 topology unchanged.


### #237 P05 actual implementation feedback (candidate)
[Methodology H](../architecture/v020/sap-v2/PIPELINE-ENGINEERING-METHOD.md), [P05 experience successor](../architecture/v020/sap-v2/P05-EXPERIENCE-SUCCESSOR.json), [R04 consumption witness](../architecture/v020/sap-v2/P05-R04-CONSUMPTION-WITNESS-RESULT.json). Original two private local seals, actual one true-reference separation evaluation, scoped validity and exact version evidence; candidate handoff only, no new Owner design decision, no DAG/registry/production promotion.


## V02-R4.5 multi-reference product amendment
Owner #482/7661400442 directed expansion; original exact freeze #482/7661260585 retained for unchanged scope. [PRD](../architecture/v020/v02/r4.5/PRD.md), [L1](../architecture/v020/v02/r4.5/L1-PRODUCT-EVIDENCE.md), [evaluation](../architecture/v020/v02/r4.5/EVALUATION-PROPOSAL.md), [roadmap](../architecture/v020/v02/r4.5/ROADMAP.md). R01/R02/R03 added; reference target, expressive guide and independent score roles distinct; original AI voice preserved by default. Experience rule: a good reference is an edit-target hypothesis, not truth or permission; evaluate local and whole-song effects, keep fixed pilot denominator. New exact product review/freeze pending; previous L2 PR484/U1 #485 retained, no execution.


## R4.5 multi-reference L2 successor
Current Product Freeze #482/7666809173 exact 5d6d4150fb964ed6df23eb29e029559b38f4ef6d; prior PR484 L2 evidence retained exact 19294c82cf4119236df453dbd496f5a8a53c6633. [L2](../architecture/v020/v02/r4.5/L2-ARCHITECTURE-EVIDENCE.md), [reuse](../architecture/v020/v02/r4.5/REUSE-MAP.json), [contract arithmetic](../architecture/v020/v02/r4.5/REFERENCE-CONTRACT-WITNESSES.json), [U1/U5 demo](../architecture/v020/v02/r4.5/DEMO-PLAN.md), [task candidate](../architecture/v020/v02/r4.5/TASK-DEFINITION-CANDIDATE.json). Experience: integrate score tempo map before rounding, transfer pitch residual relative to note instead of absolute reference voice, distinguish score/guide/independent truth, require actual source clock before renderer. Local arithmetic evidence only, not worker/quality or rights proof. No execution or final DAG.


## R4.5 executable architecture disposition — review candidate
#485 independent ACCEPT_SCOPED #485/7667653169, PR488 exact 10863fca1f519b93c7c68d2bfcbf84427d3a51f7 / 78b57050b36cce163ae9ae7a1af214bb21f53cee. [Research evidence](https://github.com/kaicreator-mm/audio-kg/blob/10863fca1f519b93c7c68d2bfcbf84427d3a51f7/docs/architecture/v020/v02/r4.5/research/485/RESULT.json) and [experience](https://github.com/kaicreator-mm/audio-kg/blob/10863fca1f519b93c7c68d2bfcbf84427d3a51f7/docs/architecture/v020/v02/r4.5/research/485/EXPERIENCE.md). U1/U5 resolved within fixed generated geometry and observed runtime; U4 excludes other runtime paths until validated. P2-01 I01 mandatory existing-ref replay cancellation/terminal tests before generalized execution. Experience: preserve immutable committed bundle on readback failure, distinguish commit from reply and replay terminalization, typed guide is not proof of expression transfer, network NOT_RUN vs DSP refusal, exact evidence published before cleanup. Current [L2](../architecture/v020/v02/r4.5/L2-ARCHITECTURE-EVIDENCE.md) and [task candidate](../architecture/v020/v02/r4.5/TASK-DEFINITION-CANDIDATE.json) supersede historical planning-only checkpoint; no L2 freeze/native activation or production adoption.
