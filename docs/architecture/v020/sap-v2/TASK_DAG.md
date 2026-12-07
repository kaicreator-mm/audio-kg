# SAP v2 / Pipeline v2 — Task DAG R8.2 (Owner-directed V02 delta candidate)

**R8.1 inherited authority (historical freeze, unchanged except V02 after R8.2 acceptance).** Exact independently accepted candidate 8ae14dfa6e6b0895090264d34fbfbada2f583e9f/16275e8a2eacb76f93f52789b5d32fd6e77ab794, independent #237/7444928416 ACCEPT_SCOPED_IMPLEMENTATION_PLAN (0 P0, 0 P1, 2 nonblocking P2), Owner continuation #237/7445109799. Native reconciliation job job_01M93ZCZ0900G2YN26JG1KV0QV EXIT0 (32 nodes, 67 edges, each predecessor list read back). Native reconciliation EXIT0; applicable JIT claim and exact scoped verification gates apply. 32 nodes, 67 edges, 7 DONE, 5 IMPLEMENTING, 20 PLANNED at mapping. All original edges retained; #236 unchanged, #243 excluded. Candidate planning text below is preserved as reviewed scope; future-tense creation/review statements in historical rationale do not override this header. [Machine-readable current DAG](TASK_DAG.json).

**R8.2 current candidate:** Owner #237/7482747969 confirmed direction; independent exact delta and merge/contract synchronization pending. Live readback 31 DONE, V02 planned, 32 nodes/67 edges unchanged. [R8.2 scope and method](R82-V02-CORPUS-FEEDBACK-METHOD.md). Historical status and rationale below remain snapshots, not live dispatch authority. No new runtime admission.

## Accepted implementation clarifications (binding)
- P2-01 (R00A, R01I, R02AI, R02BI, P06, P09A, R04): Task-owned independently versioned fragments, deterministic index/readback and conflict rejection. Pin exact capability→implementation version→adaptation→combination refs; preserve negative history. R00 original 12 cards and 44 EXP referenced. Adapt consumer qualification binding to I and P exact records without reopening P01.
- P2-02 (P09A, R04, P09): One admitted bounded experiment arm/source aggregate lineage with child single-stage qualification intents, current atomic budget across static/adaptive/failure/restart. No authorization amplification or reset by new child ID/segment/recipe. Distinguish reservations, measured per-arm costs, reused output and total experiment budget. Actual SQLite two-stage static+supplement, concurrent reservation and interrupted resume.

## 1. Product and design direction
以 SAP 的实际输出质量和消费需求为目标，建立具有明确适用条件、质量特征、失败特征、资源成本及组合关系的音乐处理能力库；根据歌曲及局部音频的实际特征、处理中间证据和资源约束，选择、特化并组合经过评价的处理方案；优先复用已有计算和证据，采用有界渐进处理与独立质量评价，最终生成统一、可追溯、可复用的音乐资产及音乐知识，并通过实际业务结果持续优化处理策略。

One source-to-SAP product with existing 16 components, 24 roles, Profile, native time, Markdown+SQLite catalog, source-bound knowledge/actual playback/query, versioned partial and successors. Deterministic fixed decode/identity and reliable DSP first; capability not algorithm name; selected strategy finite, appropriate to consumer, source, track/interval and real evidence; never global champion or all algorithms every song. Baseline first when sufficient, one material scoped supplement by default, genuine complementary evidence, shared compatible compute, no invented quality. All attempts share one source/intent budget including static stages, no reset by scope/retry/restart; stop if sufficient/uncertain/no qualified alternative/insufficient resource. Actual choice and output identity immutable; out-of-envelope successor; no automatic second Gemini request. Whole song/track primary, bounded native interval only when meaningful, no per-frame general scheduler. Model training/promotion, new general service/database/scheduler out of phase. Professional music knowledge, creative advice and rights remain explicit, independent of raw status. R8 replaces R7 implementation task descriptions, not the accepted SAP contracts, historical evidence or prior approvals. Supporting existing engineering method is not a competing task plan.

**Technical asset direction:** 软件、算法、论文、可执行实现、能力及组合关系是不同的技术资产。论文成果不能凭描述直接登记为可运行能力。明确实际消费价值、复用或实现核心方法、实际评价、登记可证明能力与失败边界、Pipeline特化、组合资格、实际交付。只有真实合格实现才可进入相应范围的运行策略；具有理论/评价价值的论文转化为知识与评价规则，不强行实现全论文。

## 2. Why the topology changes
Original 28/55 R8 split P09A from P09, to enable actual bounded execution and ledger before R04. Preserve all its dependencies and responsibilities. Owner now directs explicit tool/algorithm/paper inventory and implementation tasks. Add four independent deliverable nodes: R00A (registry and actual seed inventory), R01I (separation implementation), R02AI (rhythm/harmony/structure implementation), R02BI (pitch/expression/timbre implementation).
- R00A after closed R00; no reopening of completed research. Common thin registry and actual seeded references early, not a new database. It does not block ongoing Q research. R01Q/R02A/R02B define actual consumer gaps and relevant papers/tools, evaluate existing runnable methods, predeclare new implementation cards and hand them to their corresponding I task. I tasks implement/reuse only valuable mechanisms and qualify actual implementation scope. If no useful new method or lawful executable weight, close only scoped implementation/reuse delivery with actual baseline evidence and explicit rejected/deferred/blocked alternatives; never claim an unimplemented paper as a capability.
- Each I task depends on its own Q and R00A, then feeds only relevant P implementation. P03 uses R01I; P04 and P05 use R02AI; P05 additionally uses R02BI. R03Q and P06 already own concrete semantic implementation and adaptation; no separate R03I without actual gap. P06 consumes R00A common registry and R03Q actual evidence; R03Q may study and test existing routes before registry completion and publish its record at handoff. P02 and P09A remain independent.
- R04 consolidates actual capability/combination qualification, not initial catalog construction. P09A has no dependency on R00A or future P stages; use finite P01 contract and narrow fixture to implement execution; R04 binds actual registered implementation IDs and adapted recipes. P09 uses the same runtime. No duplicate executor, planner, knowledge store or per-frame scheduler.
- Added 12 edges over prior R8 candidate: R00→R00A; R00A→R01I/R02AI/R02BI/P06; R01Q→R01I; R02A→R02AI; R02B→R02BI; R01I→P03; R02AI→P04/P05; R02BI→P05. Original R8 three extra edges P01→P09A, P09A→R04/P09 unchanged. Total 15 additional edges vs live R7, none removed. No new hard dependency on research not relevant to a module. R04 still before P08/P09. No mandatory optional ASR/provider success barrier. Existing Q tasks already implementing; no reset or forced re-run.
- Gate by actual meaningful evidence: Q does not wait for its new I to finish (would be cycle). An actual I experiment failing stays a reusable negative observation; deliver scoped baseline and mark unavailable alternative, never force new algorithm or false success. Direct P dependencies on I do not require every candidate or every paper to pass.

## 3. Full task map
| ID | Priority | Status at base | Native issue | Prerequisites |
|---|---|---|---|---|
| S01 | P0 | DONE | #238 | none |
| S02 | P0 | DONE | #248 | none |
| R00 | P0 | DONE | #258 | S02 |
| R00A | P0 | PLANNED | #273 | R00 |
| R01 | P0 | DONE | #259 | R00 |
| R02 | P0 | DONE | #260 | R00 |
| R03 | P0 | DONE | #261 | R00 |
| P01 | P0 | DONE | #247 | S02, R00 |
| R01Q | P0 | IMPLEMENTING | #268 | R01 |
| R02A | P0 | IMPLEMENTING | #269 | R02 |
| R02B | P0 | IMPLEMENTING | #270 | R02 |
| R03Q | P0 | IMPLEMENTING | #271 | R03 |
| R01I | P0 | PLANNED | #274 | R00A, R01Q |
| R02AI | P0 | PLANNED | #275 | R00A, R02A |
| R02BI | P0 | PLANNED | #276 | R00A, R02B |
| P02 | P0 | IMPLEMENTING | #246 | P01, R01 |
| P09A | P0 | PLANNED | #277 | P01 |
| P03 | P0 | PLANNED | #249 | P02, R01, R01Q, R01I |
| P04 | P0 | PLANNED | #251 | P02, R02, R02A, R02AI |
| P05 | P0 | PLANNED | #250 | P03, R02, R02A, R02B, R02AI, R02BI |
| P06 | P0 | PLANNED | #239 | P02, S02, R03, R03Q, R00A |
| P07 | P1 | PLANNED | #240 | P03, S02, R03 |
| R04 | P0 | PLANNED | #262 | P03, P04, P05, P06, P09A |
| P08 | P0 | PLANNED | #252 | R04 |
| S03 | P0 | PLANNED | #253 | S01, S02, P08 |
| K01 | P0 | PLANNED | #256 | S03, P08 |
| S04 | P0 | PLANNED | #254 | S01, S02, S03, P08, K01 |
| P09 | P0 | PLANNED | #255 | P01, P08, S04, P09A |
| K02 | P0 | PLANNED | #257 | S04 |
| D01 | P0 companion | PLANNED | #241 | S04 |
| V01 | P0 | PLANNED | #242 | P09, K02 |
| V02 | P1 | PLANNED | #244 | V01 |

## 4. Complete execution contracts
### S01 — 统一源身份、原生时间坐标及关系基础
**交付物：** 已合并的源身份/区间/关系契约、实际两首歌曲观察和播放证据；PR245，33/33回归。

**评价与验收：** 继承既有独立验收，不重跑；S03消费时按真实源钟及可播放区间校验。

**范围与继承：** 保留历史成果，不声称完整SAP。

### S02 — 统一SAP输出与消费合同
**交付物：** 16组件、24角色、两Profile、Markdown/SQLite入口、preseal/输出索引/兼容约束；PR263。

**评价与验收：** 继承10/10契约+1/1旧版真实发布接口回归；后续按具体角色实际消费。

**范围与继承：** 不修改SAP输出标准，不把fixture视为实际音乐质量。

### R00 — 从SAP角色建立历史能力和评价证据基线
**交付物：** 12评价卡、24角色、44条经验及R00登记表；PR264；R00A继承原登记并建立技术资产索引与实际种子。

**评价与验收：** 继承5/5登记验证及准确历史证据；R8能力/策略后继由各专项输出，R04整合。

**范围与继承：** 关闭任务不重开，不把基线登记当生产资格；不重开R00。

### R00A — 建立可执行技术资产目录、统一登记合同和首批历史种子
**交付物：** 在现有monorepo及R00登记基础上构建统一版本化机器可读工具/算法/论文/实现/能力/组合索引（逻辑分类，非新数据库）；交付稳定ID与引用、JSON Schema或现有等价验证器、实际可查询/校验CLI或函数、基于已存在代码/评价卡/论文引用/证据的首批清单。覆盖24个SAP角色，逐角色列出已有实现、候选、缺口或明确不适用；原44 EXP和12评价卡保持原样；区分外部工具、专业模型、内部算法与纯参考文献。将已知FFmpeg、SoundFile、Librosa、Demucs、STFT/CQT/pYIN/YIN、周期性/声学QA、Gemini及可选ASR、formal-tools，和已经调查的Beat This!/All-In-One/BS-RoFormer等按实际状态登记；论文仅登记确有来源的条目。

**评价与验收：** 实际从Git读取并验证已存在种子实现的路径/版本/证据引用；全部24角色有可追溯映射或显式缺口；实际查询能力→实现→算法/工具→论文/证据，反向查询论文→可执行实现或未实现原因；验证无悬空ID、重复、错误状态提升、缺少版本/证据、许可证不明被误标可运行等常见负例；候选条目不强制已有实现，qualified必须实际执行、证据和适配资格；具体数据/查询测试不是空schema或文献清单。复用R00历史证据，不重新跑原实验。

**范围与继承：** 只建设薄登记/读写验证层与首批实际内容，不另建知识服务/框架；不得为了列表数量穷举论文。R01Q/R02A/R02B/R03Q原有调查和实验继续并行，不等待目录完成才研究；新实现节点使用稳定目录合同，R04消费已核定后继。实现内容及论文技术价值核定由各专项负责；不将待实现论文登记为可调用能力。

### R01 — 解码、分轨、波形与对齐基础资格
**交付物：** R01选择文件与实际历史四分轨、波形、可播放区间、原生解码证据；PR265。

**评价与验收：** 复用精确输入/版本/角色/权限相容的证据；实际分离质量由R01Q。

**范围与继承：** 历史选型是基线，不是全局最优。

### R02 — 音乐特征与事件基础技术证据
**交付物：** R02选择文件与节拍、和声、F0、结构、音色历史实验；PR266。

**评价与验收：** 继承已有证据，R02A/B处理反例和选型纠偏。

**范围与继承：** 不重复CQT/pYIN已有对照。

### R03 — 语义处理与独立本地数据基线
**交付物：** R03选择文件、实际历史文本返回、32×2本地候选；PR267。

**评价与验收：** 继承原有证据；文本接口不证明音频听取，R03Q补齐。

**范围与继承：** 独立数据不等于教师真值，P07可选。

### P01 — 输入、规划、固定及有限策略契约
**交付物：** PR272合并 bf17dff88a6d14121007e0d04d8c7ec3451d6b24；原清单、SQLite seam、生产/实验意图区分、有限候选与选择链。

**评价与验收：** 继承14/14及13变更文件精确合并、3/3实际选择读取；不重开，P09A承接实际运行缺口。

**范围与继承：** 契约不是动态运行时；当前最多3候选/每阶段一主一补，保留兼容。

### R01Q — 分离能力适用性、质量诊断及组合策略
**交付物：** 四分轨基线/可选人声增强的能力记录、模型权重与许可/角色/版本、触发与停止规则、比较结果和P03适配卡；输出初步工具/算法/论文发现、现有实现资格证据、确需R01I实现的具体gap及评价卡；区分已有实现和待实现论文方法。

**评价与验收：** 复用历史几何/性能；仅对实质人声或伴奏质量缺口做有界同输入比较，SI-SDR仅有真分轨参考时，泄漏/音色损伤/资源/可播放性；未核定BS-RoFormer权重则明确限用或延后；研究可执行已有候选先评价；新实现最终资格由R01I实际评价，不凭论文授予能力。

**范围与继承：** 同一首歌不能默认跑双分离；双分轨权重不得替代必需四分轨。现有1f7c8a019b4965d0ac9442e7262f082f5b3e1e7f继承；R01I不要求R01Q先完成未来新增实现，R01Q只交付需求/候选/现有证据和有界评价计划。

### R02A — 节奏—和声—结构协同策略
**交付物：** 条件化能力卡、节拍同步CQT及固定窗口候选、节拍歧义诊断、Beat This!/All-In-One具体适用性和共享计算设计，P04/P05适配卡；输出节拍/和声/结构相关工具、算法、论文、已有实现和实际证据的候选登记，明确R02AI要实现的有限机制。

**评价与验收：** 复用393/402等历史合成证据；比较匹配真实输入或有独立标注的控制样本，评价节拍误差、和声正确/错误/弃权、边界/标签覆盖、成本与触发错误；新增候选只填核心缺口；既有可运行方案实际评价先完成，未实现方法记录证据缺口及新实现卡。

**范围与继承：** STFT历史兼容；HPSS不默认；无真实标注不得声称真实准确率，当前CPU缺依赖；8ed429f58f16cdeb4df466399e9fc5850dc3653e继承；不在R02A重复R02AI新增实现；能力资格仅限已实际验证实现。

### R02B — 音高、音符、演唱与歌手音色局部策略
**交付物：** pYIN/YIN/独立周期性或专业候选能力卡、八度冲突/混响/泄漏诊断、适用片段和音色特征、P05适配卡；保留EXP45/46；输出已有正负证据及R02BI明确待实现/改进机制、来源和新评价卡；原EXP45/46可作为诊断输入而非最终资格。

**评价与验收：** 继承24 oracle和18 non-oracle实验；清洁与混响门槛失败不得放宽；只处理实际发现的八度/音色污染缺口，预声明对照及停止；真实歌手用途须源绑定、权利和实际证据，合成结果仅限定原型；将独立增量实验的评价标准预声明，未实现方法不授予能力。

**范围与继承：** 不因高voicing判定F0正确；无独立身份参考不推断歌手身份，不开展训练/克隆；b51d36b80c86d4c479310fdcd9397dd9bbd57688继承；不得用原18个失败控制拟合阈值后宣称独立通过。

### R03Q — 综合语义策略及证据需求
**交付物：** 单次授权Gemini音频任务的版本化输入/输出、角色适用/缺失规则、11维专业评价/2–4项有依据创意建议、时间与证据边界、P06适配卡；将已有工具、模型、相关论文或语义评价方法、具体可调用实现/版本/接口、实际文本或音频证据及作用范围按R00A合同登记；需要的可复用语义输入/证据/响应小实现由本节点使用既有代码完成，无独立实现节点。

**评价与验收：** 复用两个文本返回及接口；只在真实授权、精确音频与预算具备时验证一次音频请求，实际覆盖/事实支持/成本，歌词准确率仅独立参考；无权利时明确BLOCKED音频及可用有限接口；真实可调用现有接口或受限已运行证据验证，未授权音频路线保持BLOCKED；仅有方法论的论文作为评价/诊断知识而非运行能力。

**范围与继承：** 不默认第二次请求；局部补充必须额外权限和收益；12b1327c87e1efaed68b728f20677a6f963ef11f继承；无合格候选论文不强制新增算法、LLM部署或训练；R03Q现有实验继续，不等待R00A才研究。

### R01I — 音源分离论文方法及可复用分离实现资产
**交付物：** 根据R01Q已经预声明的四分轨、人声/伴奏质量缺口，交付可独立执行的已存在Demucs实现/包装复用记录，及需要且具备资格时的BS-RoFormer或其他已登记有价值论文方法的复用/窄特化实现；绑定论文核心机制、具体checkpoint角色及代码/权重许可证、预处理/重叠推理/输出语义和实际运行环境，实际代码、最小调用示例、参考测试、适用范围和实现级能力记录；使用统一目录ID，含未实现/延期原因。若无合适权重或净收益，明确保留Demucs，不从论文架构或双分轨推导四分轨资格。

**评价与验收：** 真实调用至少已有可复用基线实现或验证可消费的精确保留执行产物及原始实际运行收据；新增实现必须实际在许可/共享GPU租约/预算下运行匹配输入，按R01Q评价卡核验需要的stem角色、几何/时钟/可播放性、适用参考下分离质量及成本；缺许可证/权重/参考则新增路线BLOCKED或LIMITED，不算候选比较成功；明确工具原有能力、实现新增能力和未取得资格的角色，登记真实代码与输出证据。

**范围与继承：** 只实现确有材料价值的方法；成熟实现优先，不能为实现论文而训练或重写深度模型。R01Q负责既有实现的证据和缺口筛选，R01I负责可复用实现和新增实现级评价，P03负责SAP/生产适配与实际分轨资产，不复制实验；允许以实际证据证明复用/不新增代码，不能空交付研究摘要。不得公开私有音频或权重。

### R02AI — 节拍、和声及结构论文/算法的可复用实现
**交付物：** 基于R02A证据选择，交付可独立执行的节拍候选与歧义诊断、CQT节拍同步/固定窗口备选、结构边界/重复性等确有价值的组合算法实现或现有代码复用适配，统一输入/输出单位、时间、参数、共享频谱及代码版本；记录YIN无关方法不在此节点，Beat This!/All-In-One只在有明确能力缺口且权重/环境允许时复用或提取可用部分。论文方法需明确原文机制与实现差异、测试及调用样例；登记实现级能力、互补组合、证据与失败条件。

**评价与验收：** 实际运行匹配合成控制或已授权开发输入，独立节拍/和弦/边界参考存在时比较误差、覆盖、弃权、假阳性和成本；复用已有393/402等历史实验，不为复用重复跑；新增节拍可靠性触发、窗口选择/回退、组合或共享计算确有变化时做限定增量，缺真实标注则限定控制证据；验证固定/节拍同步选择输入输出兼容、保留歧义、时间及无合格候选时拒绝；新增可执行方法才可取得对应实现级能力，不从论文报告移植准确率。

**范围与继承：** 不是P04/P05的SAP适配器，也不负责全管线策略对照。只提取论文中对核心SAP有增量价值的机制；已有成熟代码直接复用并记录来源，专业模型不是必须运行。R02A已有实际证据不重复，失败/延期实现有明确原因及实际可用基线，P04/P05消费同一实现，不重复实现。

### R02BI — 音高、演唱与音色论文/算法的可复用实现
**交付物：** 基于R02B已证实的八度误判与混响限制，交付可独立执行的F0候选/独立周期性或谐波诊断、八度歧义保留、质量限定局部音色包络与片段筛选的最小可用实现或已有代码复用；保留YIN/pYIN及现有频谱基线，参考pYIN/F0适配频谱包络等已调查论文；对确有实际价值的专用模型或新算法按同一合同实现/复用，记录方法原理、差异、精确代码、调用样例、适用范围、测试与能力记录。EXP45/46正负证据共同继承。

**评价与验收：** 实际评价新增机制能否检测或减少八度冲突/音色受污染的核心缺口；预声明独立或不同条件的测试（避免针对历史18组调参），同输入基础/增强比较、F0 cents/voicing/覆盖、错误触发/弃权、已知包络区分和干扰敏感性、资源；原失败门槛不放宽，真实歌手质量/身份没有独立参考不得声称；若改进失败仍登记可执行候选及限制，不提升资格，交付实际可用的有限基线和证据。

**范围与继承：** 以实际失败为中心，不为每篇论文实现全算法；无需训练/声音克隆/无权利语料；不把有声率当准确率。R02B负责诊断与现有候选评价，R02BI负责有价值的可复用实现和新增实现级证据，P05负责源绑定SAP特化；失败实现保留为研究资产，不自动进入生产。

### P02 — 共享音频准备与选择诊断
**交付物：** 现有FFmpeg/NativeClock/QA、持久可验证PCM、明确重采样/区间映射、源钟与便宜诊断、最小preseal及实际可传输音频映射。

**评价与验收：** 继承15/15及32,000帧合成独立回读；完成持久化、重采样映射、授权保留真实材料、源漂移/恢复测试；不重跑全曲分析。

**范围与继承：** P02不依赖四专项或P09A；不制造节拍/音色标签，外部传输权限另核；2344408949d3d97b13964a0fe1a5bed91b400ba4继承。

### P09A — 提前完成有界策略执行与真实账本/预算底座（由旧P09拆出）
**交付物：** 基于现有unified/SQLite的实际选择、预留/尝试/终止收据、完整链头原子更新、跨阶段累计资源、现有缓存身份和恢复适配；限定实验与生产模式明确分离；一个共享调用适配器；为已登记实现提供薄可调用适配 seam，选择绑定具体实现/recipe及实际证据，不新建插件框架。

**评价与验收：** 用实际SQLite和有界本地处理验证主方案/补充、同输入复用、候选变更不误命中、不同片段不冲突、失败/重启/并发预留不超预算、缺权/不合格拒绝；包含固定阶段和GPU/外部调用预算预留接口但不真实调用；不依赖P02或P03–06完成，复用原NativeClock或合成fixture。R04前可执行限定实验，不冒充最终生产资格。

**范围与继承：** 不建第二调度器或账本；现有P01选择纯函数不是实际事务。P09A负责单阶段执行与持久预算，P09负责整条管线；新增实质权限/账本合同须限定独立审核。

### P03 — 分离能力特化与可播放技术资产
**交付物：** 复用Demucs驻留和已有分轨，合格四分轨/可选人声增强的有限实现，实际质量诊断、精确recipe/decision和波形收据，独立ASR的选定技术对齐；实际消费R01I版本化可复用实现/能力ID与实现级证据，再完成现有SAP特化及适配资格。

**评价与验收：** 真实保留/授权样本，校验headers/hash/native frames/playable和局部补充适用性，适配卡实际回归；质量不充分保留部分或限制。

**范围与继承：** 不得无条件双模型，不能用二分轨冒充四分轨，P03不等待P09A才能独立适配；R04共同验证；不重复研发已经可用的底层算法，也不把论文候选直接作为生产方案。

### P04 — 混音节拍、和声、结构、声学能力的特化
**交付物：** 共享PCM/兼容频谱；确定性QA/节拍候选、CQT策略及备选、边界与重复性；局部质量诊断和证据收据；实际消费R02AI版本化可复用实现/能力ID与实现级证据，再完成现有SAP特化及适配资格。

**评价与验收：** 同输入参考与既有合成控制的受影响增量；实际角色、数值、时钟及节拍歧义/错误标签/弃权，适配卡与成本。

**范围与继承：** 不强制拍号、和弦或主副歌标签；P04与P03/P06并行，不依赖未来R04；不重复研发已经可用的底层算法，也不把论文候选直接作为生产方案。

### P05 — 分轨音乐特征、局部音高与音色能力特化
**交付物：** 复用vocal_runs/stem_activity/harmony_evidence；有条件F0/voicing/音符、音色/演唱、低音/鼓/伴奏及编曲观测，保留真实源区间和互补证据；实际消费R02AI/R02BI版本化可复用实现/能力ID与实现级证据，再完成现有SAP特化及适配资格。

**评价与验收：** 适配后的真实/控制输出、时间和有效覆盖；八度歧义、混响、缺失和局部弃权，读回可用NPZ/事件；不能凭相关一致性确认为真。

**范围与继承：** 可消费已存在兼容P04证据但不加P04硬依赖；区分音色候选与可用歌手资产，权限单独核验；不重复研发已经可用的底层算法，也不把论文候选直接作为生产方案。

### P06 — 有界综合语义请求与组件导入特化
**交付物：** 实际P02最小preseal、精确请求/音频映射/权限、单次请求及独立组件校验、原始返回/可用结果/未评估状态、专业评价及改编；消费R03Q实际可执行接口/能力条目及具体证据，完成SAP特化；R00A负责统一索引规范。

**评价与验收：** 实际授权或明确有限接口的可重复验证；兄弟组件失败隔离、迟到证据、缺失、篡改及返回范围，真实音频访问不得从文本推断；检查真实实现身份、适用条件与接口证据，不把未实现论文视为可运行能力。

**范围与继承：** 默认并行P03/P04，不等P05或最终seal，不默认第二次调用；required scoped review。

### P07 — 可选独立本地数据观测
**交付物：** 已有Omni/Whisper候选及必要独立推理、精确模型/音频/上下文/粒度、来源和候选状态。

**评价与验收：** 有必要且权限具备才新增推理；验证真实候选及拒绝、独立输入、无答案泄漏。

**范围与继承：** 不作主线歌词真值或强制补充模型；不阻塞R04/P08/S04/V01。

### R04 — 实际策略组合资格、能力索引及有限约束验证
**交付物：** 收集各专项能力后继和实际适配收据，形成统一可读能力/策略索引、适用规则、有限可执行配置、同输入固定基线/固定增强/自适应对照报告及formal-tools见证；读取R00A登记合同及各专项/实现节点后继，汇总实际可调用能力、适用组合和适配资格、生产策略索引（保留未实现/延期/失败条目但不可调度）。

**评价与验收：** 使用P09A实际有界实验调用，不借P09完整流水线；至少一个代表性匹配开发输入的基线与有资格增强/自适应（若没有增强则明确NOT_ASSESSED/有限基线，不虚构）；真实费用/耗时/存储/资源、有效覆盖/参考质量、触发误报漏报/停止、共享计算/时间一致性；可信formal-tools一次有界SMT或明确blocked+透明枚举；验证实际实现→能力→组合→SAP角色链、版本、受限和拒绝，真实组合评价基于可运行且适配证据有效的实现。

**范围与继承：** 不依赖P08/P09/S04，不重复构建规范化引擎；用实际适配输出与薄比较器，P08后续统一归一化，不能以代理或模型一致当真值。实际生产配置由此资格登记，未通过的路由不得调度；不要把登记、实现级评价和生产准入混为一谈，R00A只管目录，R04只管实际组合资格。

### P08 — 统一证据融合、规范化及输出质量
**交付物：** 保留每个实际算法/片段/收据/候选及冲突，统一事件和质量状态，原preseal证据映射与后续证据区分，技术对齐验证；已有P07可选输入。

**评价与验收：** 实际选定或限用策略的输出、缺失/失败/相关冲突和替代边界；统一源钟、角色覆盖、实际读回，不把局部诊断或R04对照代理当最终质量。

**范围与继承：** 唯一规范化质量入口；不做第二调度器，不强制P07/Gemini成功。

### S03 — 可复用音乐片段和关系资产
**交付物：** 实际波形/事件/特征的片段、乐句、人声/伴奏参考、节奏/结构关系，虚拟区间和索引，沿源钟及技术对齐收据。

**评价与验收：** 实际渲染/播放、边界、源/轨/片段与证据定位；保留缺失/候选、不以等长代替对齐。

**范围与继承：** 技术部分独立于外部语义与ASR。

### K01 — 源绑定歌曲知识及专业消费
**交付物：** 从实际规范化观测/可播放片段产生测量事实、解释/评价/改编候选、KG概念/规则链接、支持和反例，S04所需语义/证据资产。

**评价与验收：** 实际可消费知识、原始证据链接、缺失语义与时间范围；权利/知识准入独立；封存前ID不依赖最终seal。

**范围与继承：** 不建立第三权威知识库；新实质KG准入需required review。

### S04 — 单一可发现SAP发布及不可变后继
**交付物：** 实际Markdown+SQLite索引、版本/封存/目录、原资产与实际选择收据绑定，部分包及语义后继。

**评价与验收：** 真实技术包读回、查询、播放、原封存兼容、原子发布/恢复、迟到语义不重跑原生阶段；required review。

**范围与继承：** 未核定语义不可COMPLETE；不创建孤立sidecar或重复知识源。

### P09 — 源到SAP实际阶段编排及端到端恢复
**交付物：** 复用P09A调用/账本/预算执行；现有stage-major引擎串并行、CPU/GPU/provider lane、共享租约/驻留、P08/S03/K01/S04组合、缓存及后继恢复；实际执行只消费经过适配与R04组合资格的能力/策略，保留具体实现和来源谱系。

**评价与验收：** 先一首实际授权歌跑通原生source-to-SAP，再V01；测试有界选择和真实尝试费用、共享总预算、并行P06、无ASR正常技术资产、篡改/重启/失败和后继不重复运行；不只serving replay。

**范围与继承：** P09不是第二执行器；不强制跑全部候选，技术路径不等待可选语义/影子；适用变更合同做限定审核。

### K02 — 跨歌曲知识、模式及查询
**交付物：** 从已封存SAP形成可重建版本化成员视图、跨歌/翻唱/变体/编曲模式、支持反例和分母。

**评价与验收：** 实际查询及回溯到精确SAP和可播放区间，6首仅限定开发证据；required review。

**范围与继承：** 不作缅语音乐总体推断，不另建歌曲事实源。

### D01 — 任务型独立数据及权利合格数据交付
**交付物：** 源/标签/音频片段/歌词候选/音符/节奏和声/语义/适用范围及训练权利收据，候选与eligible分开。

**评价与验收：** 真实读回/播放、组别/用途/来源/独立标签及权限，不允许模型输出自行授予训练权；required review。

**范围与继承：** 有或无P07皆可；单独报告实际交付或明确阻塞，不阻塞核心V01；不训练。

### V01 — 六首实际歌曲端到端与自适应消费验证
**交付物：** 精确授权开发歌曲、可查询可播放SAP与知识、实际策略/触发/成本/恢复及适用性报告，核心和部分/数据伴随状态；验证实际消费者使用的能力、实现、策略和来源证据可追踪；将实际失败反馈给相应能力条目。

**评价与验收：** 实际6首（授权不足则明确交付缺口，不宣称6首完成），同消费者比较基线/增强/自适应复用R04，查看不同策略是否必要而非强制多样；评估有效覆盖、资源、独立正确性和失败、实际非空源绑定知识与11维/有依据建议，累计独立产品验收。

**范围与继承：** 不可只计文件数；未授权语义PARTIAL，独立音乐真值另核；D01单独报告不阻塞。

### V02 — R8.2 100首新增真实歌曲反馈驱动优化（候选）
**交付物：** 100新增去重来源、60/20/20分组隔离，实际处理与SAP知识消费、能力缺口、同输入配对整改、迭代及锁定最终验证。详见 [R8.2执行合同](R82-V02-CORPUS-FEEDBACK-METHOD.md)。

**评价与验收：** B0–B7，实际100交付或明确不足、真实资源与策略分布、独立参考和正确性边界、实际配对收益或负结果、累计独立产品验收；原V01证据保留。

**范围与继承：** 只调整V02；100->200+须新决策；不运行全组合或模型训练，不从规划取得运行权限；不把20秒Mix称为全曲。不重复已验收31节点。

## 5. Technical asset registry and paper-to-capability contract
Logical asset kinds (stable typed IDs, versioned relationships, files in existing monorepo, no forced top-level restructuring):
| Record kind | Minimum content | Evidence / qualification |
|---|---|---|
| TOOL | tool_id, name, code/version, model checkpoint/weights if relevant, license separately, environment, callable interface, source reference | availability and actual version/rights/run where claimed, unknown explicit |
| ALGORITHM | algorithm_id, method and mechanism, inputs/outputs/units, assumptions, failure modes, source paper or standard | mathematical method/known limitation separate from implementation and measured accuracy |
| PAPER | paper_id, title/DOI/arXiv/official URL, relevant contribution, SAP role/consumer, applicability, exact section/method/limitations, disposition and reason | source inspection, not proof of local results; existing implementation or new target or evaluation-only/defer/reject |
| IMPLEMENTATION | implementation_id, tool/algorithm/paper IDs, concrete repository/path/revision/function/CLI/weight/config, license/runtime and source/clock contract, runnable example, test/receipt | existing verified runnable asset, newly implemented, reused, tested, blocked, failed; exact pins, paper fidelity/differences, no unsupported production grant |
| CAPABILITY | capability_id, role/consumer, implementation IDs and version, input/output scope and units, actual applicability/failure/quality evidence, cost, constraints, decision and qualification scope | implemented+actually evaluated; specific role+conditions; separate implementation evaluation, P adaptation, R04 production-combination decision; unknown not qualified |
| COMBINATION | combination_id, capability/implementation version(s), dependency/compatible shared compute, trigger, conflict/stop, cost and evidence, scope/rights | R04 actual matched combination qualification, P09 runtime actual receipt; no forced multi-algorithm |

State is evidence-bearing and typed, not a single misleading promotion flag. Discovery entries may be incomplete with explicit missing reason; IMPLEMENTED requires executable path/identity, not a promise; EVALUATED binds actual execution evidence and reference conditions; ADAPTED binds actual P-stage receipt; QUALIFIED requires authorized applicable use and exact adapted/combination qualification for production. LIMITED, REJECTED, DEFERRED, BLOCKED carry reason and scope; a failed/unknown route cannot be production selected. A reusable implementation may have several capability records with distinct scope; a capability can refer to multiple implementations and combination candidates. Historical retained actual receipts are reusable only if exact comparable and permission scope permits, no repeat solely for new registry. Tool and weight rights separate, no private audio/weights in Git. Scope-compatible actual tests and use of code required, not a paper/README name or placeholder. Referenced paper-only methodology can be evaluation/knowledge evidence but not a callable capability.

Concrete initial inventory and research targets (candidate scope, not claimed validated):
| Role family / SAP consumer | Initial asset targets | Owner and actual implementation target |
|---|---|---|
| Native clock, metadata, quality | existing FFmpeg/SoundFile/NativeClock, R128/ebur128 and decoded QA/periodicity | R00A register actual existing code; P02 reuse decoder, diagnostics and resampling/clock; no new decoder |
| Waveform/stems and vocal reference | Demucs, hybrid separation research, BS-RoFormer paper/implementation and role-specific checkpoint if viable | R01Q existing evidence and actual gap; R01I reusable callable separation route and only justified paper method; P03 actual SAP four-stem alignment and role qualification |
| Rhythm/harmony/structure | Librosa STFT/CQT, tempo periodicity, chord template and beat sync, recurrence/novelty, Beat This!, All-In-One research where material | R02A predeclare reliable pulse/ambiguous-window and structure gaps; R02AI concrete shared-feature/CQT beat-sync and fixed fallback implementation, diagnostic and bounded candidate; P04/P05 actual use |
| Melody/expression/timbre | YIN/pYIN, harmonic/independent periodicity, spectral envelopes; already investigated RMVPE/WORLD as scoped candidates, not mandatory | R02B preserve octave/reverb failure; R02BI implement actual bounded conflict diagnostic and quality-limited envelope/interval method as warranted, verify on independent conditions; P05 role integration |
| Lyrics/music semantics/creative | existing Gemini/Drive and source-bound snapshot/semantic imports, existing OmniASR/Whisper observations and evaluation methods | R03Q and P06 own existing concrete interfaces, limited/authorized audio and evidence; P07 optional independent, not production truth |
| Combination feasibility | existing formal-tools typed constraint execution where trusted and necessary | R04 actual finite witness or explicit blocked enumeration; not music correctness |

R00A owns actual seeded catalog, validator and callable queries (role→capability→implementation→tool/algorithm/paper/evidence; reverse paper→implementation/status); stable IDs and validation of relations, not invent a new plugin framework. Build on existing `docs/architecture/v020/sap-v2/`, `tools/music-analysis/research/`, `pipelines/music-analysis/` and other actual code paths. New internal algorithm code remains modular callable functions with tests; no mass relocation or copying existing mature implementations just to fill directories. Proposed catalog and successor files in existing repository; exact filenames and schema version chosen by R00A; no untracked hidden authoritative inventory. Each I task publishes actual implementation and tests plus registry successor, method/limitations, role/consumer, concrete source/recipe pins, command/example and actual result. Use existing tools where appropriate, implement core valuable research mechanism when no usable implementation. No arbitrary paper or implementation quota, no claim of full paper reproduction, no blanket candidate model sweep.

Paper decision sequence: consumer gap → inspect actual original research and existing code/weights/license → choose REUSE_EXACT / ADAPT / IMPLEMENT / EVALUATION_ONLY / DEFER / REJECT with reason → pin evaluation card/metric/denominator/limits/rights → actual reusable implementation and test → register implementation-level capability and observed limits → P-stage SAP specialization and qualification → R04 actual combination decision → runtime and real consumer feedback. Paper claims and local measured evidence distinctly recorded. If code/license/runtime absent or gap not justified, explicit state and scoped alternative; no paper-to-capability shortcut. R00A must initially list all 24 role mappings with explicit gaps, not pretend all roles have already qualified implementations.

## 6. Common strategy handoff and execution
R01Q/R02A/R02B/R03Q return preliminary versioned candidate records; R01I/R02AI/R02BI return actual implementation and evaluated capability successors under R00A registry. R03Q returns actual existing implementation/interface record; P06 reconciles R00A schema when consuming it. Each record includes: capability_id/role/consumer and task, concrete recipe pin and code/checkpoint/version/license, exact input/clock/units/track or native interval scope, applicability and observed failure indicators (measured evidence, not speculative threshold), independent/correlated evidence and limitations, costs measured or explicitly bounded (unknown stays unknown), required dependencies/shared compute compatibility, alternatives/trigger/stop conditions, actual reference and evaluation card/receipt pins, disposition REUSE_EXACT/ADAPT/DEFER/REJECT/BLOCKED or limited scope. Candidate and adaptation receipt are separate; P03–06 qualify actual changed implementation via exact scoped tests and authority. P09A implements reusable bounded execution with existing P01 production and trial intent modes, no circular grant: before R04, actual experiments run ONLY through authorized bounded qualification intent; component adaptation evidence is not final combined production approval. R04 compiles immutable exact role/recipe/decision index of actually adapted and combined-eligible choices, rule version, constraints, known limitations and accepted scope. P09 production only within accepted policy and current actual source/right/lease; runtime trigger evidence separate from historical selection. No need to write the full catalog before specialist studies; research handoff fields are mandatory at closure.

Default scope and resource constraints: P01 already supports finite up to 3 routes, at most one primary+one distinct supplement per stage/song, native intervals; no provider expansion (P06 separately one call). This is engineering default, not universal quality threshold. P09A must account all static and adaptive work/failed and attempted reservations under one current source/intent lineage, not merely sum the supplied adaptive chain; transactional check/reserve and append under current head, replay idempotence, uncertain interrupted attempt not refunded without evidence, actual observed cost separate from reserved; one actual input/recipe+decision/policy/evidence/interval/prerequisite/code identity for cache, never silently substitute; exact externally authorized current source/clock and no production bypass. Stage owns limits/lease/tool behavior; no solver truth or general planner.

## 7. Evaluation and delivery sequence
- Before trials: actual consumer gap, precise historical evidence reuse scope, matched input/baseline/candidate and reference, predeclare metrics/denominator/limits/stop, real version/license/host/source rights. R01Q–R03Q need not rerun old controls. No tuning to evaluation set, no self-label or agreement-as-truth, no unknown as zero. If no reference report proxy/coverage and NOT_ASSESSED accuracy.
- R04: paired actual fixed baseline, fixed enhancement only when eligible and meaningful, bounded adaptive using P09A. Measure actual quality where independent reference exists, coverage, trigger false/missed supplements, costs, actual extra processing, compatibility. If no eligible alternative, scoped baseline/blocked alternative not an invented adaptive gain. Actual same inputs and output consumer. Formal-tools trusted pinned typed bounded SMT where useful; actual engine receipt and feasible/infeasible/unknown distinct; if unavailable transparent finite enumeration + explicit blocked; solver cannot prove music correctness. Keep output normalization P08, use thin predeclared comparator and actual stage evidence here; not duplicate pipeline or reclassify partial as full.
- P09 first actual authorized single song source-to-SAP before V01 six authorized development songs, read/query/playback/knowledge plus actual time/storage/cost/choice/partial/recovery. D01 companion separate; V02 R8.2 100-source feedback candidate, gated exact admission. Six development songs not population-wide. If actual audio transfer not authorized, preserve technical partial and meaningful deterministic/source-bound knowledge, explicit semantic absence; no full completion claim.
- Reuse 44 canonical EXP, existing R29/#229/#235/#236, EXP45/46 staged positive and negative experiments (not overwritten). Each new observed result exact evidence, condition, denominator, recipe, limitation and application state, append only on scoped integration; engineering methods separately. Methodology: actual consumer deficit→conditional capability evaluation→independent counterevidence→minimal complementary route→matched strategy comparison→bounded real execution→actual consumer feedback. No repeat experiments or audit for count.
- Common execution: pinned ADS claim/JIT, exact source/receipt/test tree, real CPU or V100 shared exclusive lease, aliyun-sg only jump/temp, pre-PR actual checks, required scoped review and independent product acceptance #242; preserve #238/#239/#241/#254/#256/#257 requirements and other material authority/ledger/schema/knowledge changes. No new authorization, training, provider transfer, GPU dispatch from planning. CI NOT_RUN not PASS when not configured.
- New paper-derived methods: implementation-level scoped actual test precedes capability eligibility; compare against matching actual existing baseline, record method fidelity and divergence, preserve negative results, no mandatory GPU/model trial if no justified/authorized alternative. No re-run of exact historical evidence to populate list. R00A inventory implementation and verification is not a quality experiment; update engineering methods separately from measured EXP. Actual improvements/failed experimental outcomes may enter EXP only with evidence.

## 8. Parallelism and critical path
Topological layers (not runtime barrier):
- 1: S01, S02
- 2: R00
- 3: R00A, R01, R02, R03, P01
- 4: R01Q, R02A, R02B, R03Q, P02, P09A
- 5: R01I, R02AI, R02BI, P06
- 6: P03, P04
- 7: P05, P07
- 8: R04
- 9: P08
- 10: S03
- 11: K01
- 12: S04
- 13: P09, K02, D01
- 14: V01
- 15: V02
Seven DONE, five existing active. After approval R00A and P09A ready, alongside P02 and four ongoing Q tasks; I tracks start when their own Q and R00A finish (not a global research finish). P06 can start when P02/R03Q/R00A available, not wait I nodes. P03/P04 start per relevant I qualification; P05 after P03 and both feature I outputs; optional P07 independent. R04 waits actual stage and P09A evidence; P08→S03→K01→S04; P09 and K02 parallel, D01 independent companion. V01 then V02 R8.2 gated corpus feedback. More explicit nodes and one extra dependency layer vs R8, but not a global serial barrier. Do not artificially stall current research by treating registry/schema as permission to read a paper. Native edges describe implementation readiness, not per-song success requirements.

## 9. Historical targeted author adversarial check (pre-freeze)
| Attack / issue | Correction and remaining verification |
|---|---|
| R04 claims adaptive result before actual execution | Split P09A; use real bounded qualification invocation and durable receipts, not P09 or replay-only. |
| P09A creates circular production approval | Explicit existing trial intent, no combined production authority before R04; actual component qualification remains separate. |
| New node becomes generic scheduler/duplicates ledger | Only original unified/SQLite single-stage path and transactional reservations/cache; P09 owns cross-stage orchestration, no second runtime. |
| A completed P01 contract is reopened or treated as runtime | Keep 14/14 and merged state; P09A must demonstrate actual transaction/failure/resume, not fixture flag. |
| Budget reset by interval/concurrency/failure/static work | Atomic aggregate intent accounting, static+adaptive attempts, complete external head, conservative reservation, no refund without evidence. |
| Incorrect strategy selects due to correlated evidence | Reference where available, preserve correlated conflict and actual false/missed triggers; failure gate remains. |
| Different recipes/segment share cache or old completed asset overwritten | Exact policy/recipe/decision/input/evidence/native interval/prior/code identity; successor, no silent mutation. |
| R04 blocks on full P08/P09 or mandatory new provider | Original staged path, no P08/P09 dependency; limited/blocked semantic scope and compatible partial route. |
| New catalog or global barrier delays independent work | Closed R00 retained, four task-owned records, R04 index; no extra global node. |
| Excessive experiments or forced diverse output | Only measured consumer gap, existing evidence reused, no unsupported alternative or diversity claim. |
| Status/authority drift on migration | Candidate branch only; verify exact current base, preserve claims, create only the five proposed native tasks, reconcile exact 32/67 with approved R8; retain all original edges and #243 deferred. |
| Paper described as implemented capability | Require actual code/recipe, executable test or compatible verified retained run, separate paper-only evaluation and unimplemented status. |
| R00A becomes catalog-only or giant global research gate | Actual populated catalog, executable validation/query, 24 role coverage or explicit gap, not blank schema. Existing Q/P02/P09A continue; I tasks consume stable contract. |
| Q waits I and I waits Q | Q closes scoped discovery/existing evidence and new method card, not new implementation results. I consumes Q and owns actual new implementation evaluation. |
| I and P duplicate code or re-run controls | I delivers reusable standalone method and evidence; P uses same exact version, tests changed SAP adapter/scope only. Existing Q evidence inherited, failed methods not forced. |
| Forcing a new implementation for every paper delays delivery | Implement valuable mechanisms only; reuse actual mature code, or explicit deferred/rejected/evaluation-only; deliver actual scoped baseline. No required model training. |
| R03 semantic catalog is late or duplicate model task | R03Q supplies existing callable interface and evidence; P06 depends R00A and reconciles registry; no invented new paper gap. |
| Catalog lists licensed code but unlicensed weights or unverified capabilities | Separate version/weights/rights and evidence status; production requires actual adapted and R04 combined scope. |
| List completeness confused with full SAP quality | 24 role mappings include gaps; no qualified label from discovery, no product COMPLETE claim; V01 actual consumption independent. |

Author disposition: new task split removes documentation-only ambiguity without inventing broad research programme. Actual implementations, registry, real execution and quality remain future evidence. Targeted self-check, not independent reviewer verdict. Five new nodes total vs live R7, no native mutation until review and approval. Existing seven complete and five implementing remain unchanged. New node boundaries/edges are author proposals for final review. No GPU/provider execution or actual empirical EXP in this planning turn.
