# SAP v2 / Pipeline v2 — Task DAG R8 (完整重组候选)

**Status: CANDIDATE — self-adversarial check included; independent review and Owner final freeze pending.** This is the complete successor proposal, not a live native issue graph or new execution authority. Current integration base bf17dff88a6d14121007e0d04d8c7ec3451d6b24, tree 903d5ee5ee7679c4cd99866f12d2e5419255cac6. R7 live graph 27/52 remains authoritative until exact approval and native reconciliation. R8 candidate **28/55**; seven completed nodes, five current implementation branches preserved, 16 pending including one proposed new node P09A. #243 historical deferred outside active graph, #236 unchanged. Live baseline readback job job_01M93VW7AJ00CP2ZS56GQTPD34 EXIT0. R7 independent #237/7440984197 and Owner #7441424476 preserved. Owner asked for full regeneration, not a claim of independent R8 acceptance. No new native issue/claim/merge/runtime from this candidate. [Machine-readable complete DAG](TASK_DAG_R8.json) is the sole proposed R8 node/edge/goal/deliverable/acceptance definition; this readable rendering mirrors it. On approval reconcile both and replace live TASK_DAG.md, update affected issue contracts once, no obsolete competing increment.

## 1. Product and design direction
以 SAP 的实际输出质量和消费需求为目标，建立具有明确适用条件、质量特征、失败特征、资源成本及组合关系的音乐处理能力库；根据歌曲及局部音频的实际特征、处理中间证据和资源约束，选择、特化并组合经过评价的处理方案；优先复用已有计算和证据，采用有界渐进处理与独立质量评价，最终生成统一、可追溯、可复用的音乐资产及音乐知识，并通过实际业务结果持续优化处理策略。

One source-to-SAP product with existing 16 components, 24 roles, Profile, native time, Markdown+SQLite catalog, source-bound knowledge/actual playback/query, versioned partial and successors. Deterministic fixed decode/identity and reliable DSP first; capability not algorithm name; selected strategy finite, appropriate to consumer, source, track/interval and real evidence; never global champion or all algorithms every song. Baseline first when sufficient, one material scoped supplement by default, genuine complementary evidence, shared compatible compute, no invented quality. All attempts share one source/intent budget including static stages, no reset by scope/retry/restart; stop if sufficient/uncertain/no qualified alternative/insufficient resource. Actual choice and output identity immutable; out-of-envelope successor; no automatic second Gemini request. Whole song/track primary, bounded native interval only when meaningful, no per-frame general scheduler. Model training/promotion, new general service/database/scheduler out of phase. Professional music knowledge, creative advice and rights remain explicit, independent of raw status. R8 replaces R7 implementation task descriptions, not the accepted SAP contracts, historical evidence or prior approvals. Supporting existing engineering method is not a competing task plan.

## 2. Why topology changes (not just a new heading)
R7 left durable actual adaptive choice execution and aggregate budget in late P09. R04 then had to compare adaptive combinations before that execution existed, risking fake replay or duplicate research runner. Split **P09A** from P09; actual SQLite receipt/atomic reservation/cache/attempt/resume seam early after P01, in parallel with P02 and R01Q/R02A/R02B/R03Q. P03–06 adapt component implementations independently; R04 uses P09A bounded qualification path to evaluate actual combinations; P09 reuses that path for the final runtime instead of building another engine. Only add edges P01→P09A, P09A→R04, P09A→P09 (direct consuming contract). No removal of existing 52 edges. Do not add a global capability registry barrier: existing closed R00 plus task-owned successor capability records, R04 consolidates the selected index. Do not require P04 completion for P05 or P06: compatible already-available evidence may be consumed, otherwise explicitly absent; final fusion P08. Do not move R04 after P08/P09, which would make qualification depend on future production; actual stage outputs and thin comparison suffice. No new research node to duplicate the four open specialties. P09A is substantive actual implementation, not extra review. New # pending native creation on approval. Preserve active claims and exact branch heads; JIT revalidate changed task contracts, do not restart work or claim current tests cover new runtime. Required scoped review for materially changed ledger/authorization/publication/KG contracts; inherited required/recommended distinctions otherwise.

## 3. Full task map
| ID | Priority | Status at base | Native issue | Prerequisites |
|---|---|---|---|---|
| S01 | P0 | DONE | #238 | none |
| S02 | P0 | DONE | #248 | none |
| R00 | P0 | DONE | #258 | S02 |
| R01 | P0 | DONE | #259 | R00 |
| R02 | P0 | DONE | #260 | R00 |
| R03 | P0 | DONE | #261 | R00 |
| P01 | P0 | DONE | #247 | S02, R00 |
| R01Q | P0 | IMPLEMENTING | #268 | R01 |
| R02A | P0 | IMPLEMENTING | #269 | R02 |
| R02B | P0 | IMPLEMENTING | #270 | R02 |
| R03Q | P0 | IMPLEMENTING | #271 | R03 |
| P02 | P0 | IMPLEMENTING | #246 | P01, R01 |
| P09A | P0 | NEW | NEW (unassigned) | P01 |
| P03 | P0 | PLANNED | #249 | P02, R01, R01Q |
| P04 | P0 | PLANNED | #251 | P02, R02, R02A |
| P05 | P0 | PLANNED | #250 | P03, R02, R02A, R02B |
| P06 | P0 | PLANNED | #239 | P02, S02, R03, R03Q |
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

## 4. Complete execution contracts (not deltas to old task rows)
### S01 — 统一源身份、原生时间坐标及关系基础
**交付物：** 已合并的源身份/区间/关系契约、实际两首歌曲观察和播放证据；PR245，33/33回归。

**评价与验收：** 继承既有独立验收，不重跑；S03消费时按真实源钟及可播放区间校验。

**范围与继承：** 保留历史成果，不声称完整SAP。

### S02 — 统一SAP输出与消费合同
**交付物：** 16组件、24角色、两Profile、Markdown/SQLite入口、preseal/输出索引/兼容约束；PR263。

**评价与验收：** 继承10/10契约+1/1旧版真实发布接口回归；后续按具体角色实际消费。

**范围与继承：** 不修改SAP输出标准，不把fixture视为实际音乐质量。

### R00 — 从SAP角色建立历史能力和评价证据基线
**交付物：** 12评价卡、24角色、44条经验及R00登记表；PR264。

**评价与验收：** 继承5/5登记验证及准确历史证据；R8能力/策略后继由各专项输出，R04整合。

**范围与继承：** 关闭任务不重开，不把基线登记当生产资格。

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
**交付物：** 四分轨基线/可选人声增强的能力记录、模型权重与许可/角色/版本、触发与停止规则、比较结果和P03适配卡。

**评价与验收：** 复用历史几何/性能；仅对实质人声或伴奏质量缺口做有界同输入比较，SI-SDR仅有真分轨参考时，泄漏/音色损伤/资源/可播放性；未核定BS-RoFormer权重则明确限用或延后。

**范围与继承：** 同一首歌不能默认跑双分离；双分轨权重不得替代必需四分轨。现有1f7c8a019b4965d0ac9442e7262f082f5b3e1e7f继承。

### R02A — 节奏—和声—结构协同策略
**交付物：** 条件化能力卡、节拍同步CQT及固定窗口候选、节拍歧义诊断、Beat This!/All-In-One具体适用性和共享计算设计，P04/P05适配卡。

**评价与验收：** 复用393/402等历史合成证据；比较匹配真实输入或有独立标注的控制样本，评价节拍误差、和声正确/错误/弃权、边界/标签覆盖、成本与触发错误；新增候选只填核心缺口。

**范围与继承：** STFT历史兼容；HPSS不默认；无真实标注不得声称真实准确率，当前CPU缺依赖；8ed429f58f16cdeb4df466399e9fc5850dc3653e继承。

### R02B — 音高、音符、演唱与歌手音色局部策略
**交付物：** pYIN/YIN/独立周期性或专业候选能力卡、八度冲突/混响/泄漏诊断、适用片段和音色特征、P05适配卡；保留EXP45/46。

**评价与验收：** 继承24 oracle和18 non-oracle实验；清洁与混响门槛失败不得放宽；只处理实际发现的八度/音色污染缺口，预声明对照及停止；真实歌手用途须源绑定、权利和实际证据，合成结果仅限定原型。

**范围与继承：** 不因高voicing判定F0正确；无独立身份参考不推断歌手身份，不开展训练/克隆；b51d36b80c86d4c479310fdcd9397dd9bbd57688继承。

### R03Q — 综合语义策略及证据需求
**交付物：** 单次授权Gemini音频任务的版本化输入/输出、角色适用/缺失规则、11维专业评价/2–4项有依据创意建议、时间与证据边界、P06适配卡。

**评价与验收：** 复用两个文本返回及接口；只在真实授权、精确音频与预算具备时验证一次音频请求，实际覆盖/事实支持/成本，歌词准确率仅独立参考；无权利时明确BLOCKED音频及可用有限接口。

**范围与继承：** 不默认第二次请求；局部补充必须额外权限和收益；12b1327c87e1efaed68b728f20677a6f963ef11f继承。

### P02 — 共享音频准备与选择诊断
**交付物：** 现有FFmpeg/NativeClock/QA、持久可验证PCM、明确重采样/区间映射、源钟与便宜诊断、最小preseal及实际可传输音频映射。

**评价与验收：** 继承15/15及32,000帧合成独立回读；完成持久化、重采样映射、授权保留真实材料、源漂移/恢复测试；不重跑全曲分析。

**范围与继承：** P02不依赖四专项或P09A；不制造节拍/音色标签，外部传输权限另核；2344408949d3d97b13964a0fe1a5bed91b400ba4继承。

### P09A — 提前完成有界策略执行与真实账本/预算底座（由旧P09拆出）
**交付物：** 基于现有unified/SQLite的实际选择、预留/尝试/终止收据、完整链头原子更新、跨阶段累计资源、现有缓存身份和恢复适配；限定实验与生产模式明确分离；一个共享调用适配器。

**评价与验收：** 用实际SQLite和有界本地处理验证主方案/补充、同输入复用、候选变更不误命中、不同片段不冲突、失败/重启/并发预留不超预算、缺权/不合格拒绝；包含固定阶段和GPU/外部调用预算预留接口但不真实调用；不依赖P02或P03–06完成，复用原NativeClock或合成fixture。R04前可执行限定实验，不冒充最终生产资格。

**范围与继承：** 不建第二调度器或账本；现有P01选择纯函数不是实际事务。P09A负责单阶段执行与持久预算，P09负责整条管线；新增实质权限/账本合同须限定独立审核。

### P03 — 分离能力特化与可播放技术资产
**交付物：** 复用Demucs驻留和已有分轨，合格四分轨/可选人声增强的有限实现，实际质量诊断、精确recipe/decision和波形收据，独立ASR的选定技术对齐。

**评价与验收：** 真实保留/授权样本，校验headers/hash/native frames/playable和局部补充适用性，适配卡实际回归；质量不充分保留部分或限制。

**范围与继承：** 不得无条件双模型，不能用二分轨冒充四分轨，P03不等待P09A才能独立适配；R04共同验证。

### P04 — 混音节拍、和声、结构、声学能力的特化
**交付物：** 共享PCM/兼容频谱；确定性QA/节拍候选、CQT策略及备选、边界与重复性；局部质量诊断和证据收据。

**评价与验收：** 同输入参考与既有合成控制的受影响增量；实际角色、数值、时钟及节拍歧义/错误标签/弃权，适配卡与成本。

**范围与继承：** 不强制拍号、和弦或主副歌标签；P04与P03/P06并行，不依赖未来R04。

### P05 — 分轨音乐特征、局部音高与音色能力特化
**交付物：** 复用vocal_runs/stem_activity/harmony_evidence；有条件F0/voicing/音符、音色/演唱、低音/鼓/伴奏及编曲观测，保留真实源区间和互补证据。

**评价与验收：** 适配后的真实/控制输出、时间和有效覆盖；八度歧义、混响、缺失和局部弃权，读回可用NPZ/事件；不能凭相关一致性确认为真。

**范围与继承：** 可消费已存在兼容P04证据但不加P04硬依赖；区分音色候选与可用歌手资产，权限单独核验。

### P06 — 有界综合语义请求与组件导入特化
**交付物：** 实际P02最小preseal、精确请求/音频映射/权限、单次请求及独立组件校验、原始返回/可用结果/未评估状态、专业评价及改编。

**评价与验收：** 实际授权或明确有限接口的可重复验证；兄弟组件失败隔离、迟到证据、缺失、篡改及返回范围，真实音频访问不得从文本推断。

**范围与继承：** 默认并行P03/P04，不等P05或最终seal，不默认第二次调用；required scoped review。

### P07 — 可选独立本地数据观测
**交付物：** 已有Omni/Whisper候选及必要独立推理、精确模型/音频/上下文/粒度、来源和候选状态。

**评价与验收：** 有必要且权限具备才新增推理；验证真实候选及拒绝、独立输入、无答案泄漏。

**范围与继承：** 不作主线歌词真值或强制补充模型；不阻塞R04/P08/S04/V01。

### R04 — 实际策略组合资格、能力索引及有限约束验证
**交付物：** 收集各专项能力后继和实际适配收据，形成统一可读能力/策略索引、适用规则、有限可执行配置、同输入固定基线/固定增强/自适应对照报告及formal-tools见证。

**评价与验收：** 使用P09A实际有界实验调用，不借P09完整流水线；至少一个代表性匹配开发输入的基线与有资格增强/自适应（若没有增强则明确NOT_ASSESSED/有限基线，不虚构）；真实费用/耗时/存储/资源、有效覆盖/参考质量、触发误报漏报/停止、共享计算/时间一致性；可信formal-tools一次有界SMT或明确blocked+透明枚举。

**范围与继承：** 不依赖P08/P09/S04，不重复构建规范化引擎；用实际适配输出与薄比较器，P08后续统一归一化，不能以代理或模型一致当真值。实际生产配置由此资格登记，未通过的路由不得调度。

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
**交付物：** 复用P09A调用/账本/预算执行；现有stage-major引擎串并行、CPU/GPU/provider lane、共享租约/驻留、P08/S03/K01/S04组合、缓存及后继恢复。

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
**交付物：** 精确授权开发歌曲、可查询可播放SAP与知识、实际策略/触发/成本/恢复及适用性报告，核心和部分/数据伴随状态。

**评价与验收：** 实际6首（授权不足则明确交付缺口，不宣称6首完成），同消费者比较基线/增强/自适应复用R04，查看不同策略是否必要而非强制多样；评估有效覆盖、资源、独立正确性和失败、实际非空源绑定知识与11维/有依据建议，累计独立产品验收。

**范围与继承：** 不可只计文件数；未授权语义PARTIAL，独立音乐真值另核；D01单独报告不阻塞。

### V02 — 有条件20–50首批量交付与策略反馈
**交付物：** 实际批次质量/资源/选择分布、失败及方法经验，针对真缺口提出有界后继。

**评价与验收：** 仅在V01实用性和资源证据支持、实际授权时运行，记录样本范围、吞吐和策略改进效果。

**范围与继承：** 非核心验收、无全组合扫测或模型训练。

## 5. Common capability and strategy handoff (no new SAP schema)
Research R01Q/R02A/R02B/R03Q return versioned JSON/Markdown successor records to closed R00 registry: capability_id/role/consumer and task, concrete recipe pin and code/checkpoint/version/license, exact input/clock/units/track or native interval scope, applicability and observed failure indicators (measured evidence, not speculative threshold), independent/correlated evidence and limitations, costs measured or explicitly bounded (unknown stays unknown), required dependencies/shared compute compatibility, alternatives/trigger/stop conditions, actual reference and evaluation card/receipt pins, disposition REUSE_EXACT/ADAPT/DEFER/REJECT/BLOCKED or limited scope. Candidate and adaptation receipt are separate; P03–06 qualify actual changed implementation via exact scoped tests and authority. P09A implements reusable bounded execution with existing P01 production and trial intent modes, no circular grant: before R04, actual experiments run ONLY through authorized bounded qualification intent; component adaptation evidence is not final combined production approval. R04 compiles immutable exact role/recipe/decision index of actually adapted and combined-eligible choices, rule version, constraints, known limitations and accepted scope. P09 production only within accepted policy and current actual source/right/lease; runtime trigger evidence separate from historical selection. No need to write the full catalog before specialist studies; research handoff fields are mandatory at closure.

Default scope and resource constraints: P01 already supports finite up to 3 routes, at most one primary+one distinct supplement per stage/song, native intervals; no provider expansion (P06 separately one call). This is engineering default, not universal quality threshold. P09A must account all static and adaptive work/failed and attempted reservations under one current source/intent lineage, not merely sum the supplied adaptive chain; transactional check/reserve and append under current head, replay idempotence, uncertain interrupted attempt not refunded without evidence, actual observed cost separate from reserved; one actual input/recipe+decision/policy/evidence/interval/prerequisite/code identity for cache, never silently substitute; exact externally authorized current source/clock and no production bypass. Stage owns limits/lease/tool behavior; no solver truth or general planner.

## 6. Evaluation and delivery sequence
- Before trials: actual consumer gap, precise historical evidence reuse scope, matched input/baseline/candidate and reference, predeclare metrics/denominator/limits/stop, real version/license/host/source rights. R01Q–R03Q need not rerun old controls. No tuning to evaluation set, no self-label or agreement-as-truth, no unknown as zero. If no reference report proxy/coverage and NOT_ASSESSED accuracy.
- R04: paired actual fixed baseline, fixed enhancement only when eligible and meaningful, bounded adaptive using P09A. Measure actual quality where independent reference exists, coverage, trigger false/missed supplements, costs, actual extra processing, compatibility. If no eligible alternative, scoped baseline/blocked alternative not an invented adaptive gain. Actual same inputs and output consumer. Formal-tools trusted pinned typed bounded SMT where useful; actual engine receipt and feasible/infeasible/unknown distinct; if unavailable transparent finite enumeration + explicit blocked; solver cannot prove music correctness. Keep output normalization P08, use thin predeclared comparator and actual stage evidence here; not duplicate pipeline or reclassify partial as full.
- P09 first actual authorized single song source-to-SAP before V01 six authorized development songs, read/query/playback/knowledge plus actual time/storage/cost/choice/partial/recovery. D01 companion separate, V02 conditional. Six development songs not population-wide. If actual audio transfer not authorized, preserve technical partial and meaningful deterministic/source-bound knowledge, explicit semantic absence; no full completion claim.
- Reuse 44 canonical EXP, existing R29/#229/#235/#236, EXP45/46 staged positive and negative experiments (not overwritten). Each new observed result exact evidence, condition, denominator, recipe, limitation and application state, append only on scoped integration; engineering methods separately. Methodology: actual consumer deficit→conditional capability evaluation→independent counterevidence→minimal complementary route→matched strategy comparison→bounded real execution→actual consumer feedback. No repeat experiments or audit for count.
- Common execution: pinned ADS claim/JIT, exact source/receipt/test tree, real CPU or V100 shared exclusive lease, aliyun-sg only jump/temp, pre-PR actual checks, required scoped review and independent product acceptance #242; preserve #238/#239/#241/#254/#256/#257 requirements and other material authority/ledger/schema/knowledge changes. No new authorization, training, provider transfer, GPU dispatch from planning. CI NOT_RUN not PASS when not configured.

## 7. Parallelism and critical path
Topological layers (not runtime barrier):
- 1: S01, S02
- 2: R00
- 3: R01, R02, R03, P01
- 4: R01Q, R02A, R02B, R03Q, P02, P09A
- 5: P03, P04, P06
- 6: P05, P07
- 7: R04
- 8: P08
- 9: S03
- 10: K01
- 11: S04
- 12: P09, K02, D01
- 13: V01
- 14: V02
Current seven DONE. Immediately after approved reconciliation, P02 and four research tasks continue existing work, P09A newly eligible after P01. P03/P04/P06 start per relevant qualification, P05 after P03 and two feature specialties; optional P07 independent. R04 waits actual component adaptation and real execution seam, P08→S03→K01→S04; P09 and K02 parallel after S04, D01 companion separate; V01 then optional V02. Native graph edges are implementation gates, not per-song success barriers; Gemini and local run overlap from P02 preseal.

## 8. Targeted adversarial self-check (author, not independent review)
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
| Status/authority drift on migration | Candidate branch only; verify exact current base, preserve claims, create only one native P09A, reconcile exact 28/55 with approved R8; retain all original edges and #243 deferred. |
Author disposition: no unresolved design-level P0/P1 identified within this bounded proposal; independent review still pending. Runtime, actual provider/quality and budget enforcement are open implementation evidence, not design PASS. New node and direct edges are author design choices for review. No experiment run or production claim in this planning turn.
