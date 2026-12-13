# V02-R4.6 — 音乐表现力增强与实际使用驱动进化

Status: PROPOSED / NOT ACTIVATED. Owner requested successor. Parent #522; predecessor #482. Baseline c53fd798932e6081f61e80573de50b47487fc4d9 / e4114e530587add5808e64ff878815a902d88f9a; R4.5 last formal 7/26. No change to old graph or grants.

## 产品与架构
L1 工程可用：独立七线开发、可复用接口、真实算法测试、代码入库，不要求听者或参考素材。L2 实际使用：合法私有歌曲、实际执行、失败保留、按使用反馈改进。L3 正式采用：独立真实听评和技术资格，不阻塞 L1/L2。不以“内部处理”冒充质量提升或生产资格。

## 任务图（21 节点 / 30 基础边）
| ID | 层级 | 任务 | 基础依赖 | 有限关闭边界 |
|---|---|---|---|---|
| E00 | L1 | 迁移、准入与单控制器交接 | — | 逐项核验7个已关闭R4.5工作项及全部补充证据，冻结继承清单；源码/许可/运行时/权限明确；新旧控制器交接，禁止重复执行。历史未闭义务保留。 |
| E01 | L1 | 统一观测与分离能力 | E00 | 集成人声分离、F0/节拍/歌词/周期标记接口，明确未知和拒绝；单元及配对波形测试，统一原生时钟。无需真实听者或全五首成功；保留泄漏负结果。 |
| E02 | L1 | 可选多参考适配 | E00 | 继承R01P/R02P，MIDI解析、score/guide角色、独立时钟对齐、缺失及错配拒绝；有合格参考才使用，不把转录或重复歌词当真值。 |
| E03 | L1 | V01 自然演唱与音高 | E00 | 集成PSOLA/Rubber Band/旧pitch route和目标规划；实测等时长、外部保护、音高/频谱/颤音、错误标记拒绝；不把oracle测试当真实资格。 |
| E04 | L1 | V02 音色与声音质感 | E00 | 继承可用formant/EQ/气息能力；有界幅度、身份与音色保护、信号测试，明确不支持项。 |
| E05 | L1 | V03 情感乐句与动态 | E00 | 有界力度/局部动态曲线与原曲保护；相对表达可用时消费，不强制情感推断。 |
| E06 | L1 | V04 微时序与律动 | E00 | 继承原有局部时序算法，验证长度、锚点、瞬态、失败回退；不要求MIDI。 |
| E07 | L1 | V05 Hook与段落反差 | E00 | 基于段落动态/空间的可逆候选，保护旋律歌词；重复结构仅作提示，非Hook真值。 |
| E08 | L1 | V06 智能混音与母带 | E00 | 继承真峰值余量恢复、动态EQ、限幅等；原生几何、真峰值复测、响度和相位；无合法独立stem只用全局低风险路由。 |
| E09 | L1 | V07 AI伪影修复 | E00 | 显式掩膜、可定位缺陷、适用路由及拒绝测试；P06 HOLD保留；不盲目重建歌词/干声。 |
| E10 | L1 | 组合、SDK/CLI与非破坏渲染 | E00 | 继承I01P/I01E及R03P，实际调用端校验、权限/时钟/保护区、失败与取消恢复；组合入口可独立实现，逐选路由验收后才调用，不等全能力池。 |
| U00 | L2 | 素材与内部使用合同 | E00 | 继承固定Muse五首A01，缅语生成素材另册；来源/权利/模型权重/派生用途/保留区/预算分开；缺失显式登记。不得替换固定分母、不得使用MM16–20独立候选调参。 |
| U01 | L2 | Muse五首内部处理 | U00, E01, E10 | 固定5/5逐首真实观测及候选处置；复用已有mix结果，补足F0、beat、phrase、lyrics、defect或可信未知及原因。至少尝试一条合格实际处理路由，其他明确拒绝；不能虚报处理成功。无质量声称。 |
| U02 | L2 | 缅语音乐内部处理 | U00, E01, E10 | MM01/MM02优先，继承真实分离及consensus，完成17个周期标记区间验证、泄漏敏感观察及候选渲染或有据拒绝；扩充仅限已核权DEV成员，先两首；不将字幕当音素，不用独立集调参。 |
| U03 | L2 | 实际可选MIDI/真人参考精修 | U00, E02 | 至少一个可获得合法参考的实际对齐试验；缺失时记录实际检索/取得尝试及不可用原因、结束本次研发处置但不称实际参考成功；不阻塞普通精修，原R01/R02未完成义务列入Q03。 |
| U04 | L2 | 使用反馈与有界改进 | E00 | 由首个实际U01/U02批次终态触发（显式选择依赖）；选1–3项高价值缺陷，真实同源复验，负结果/成本纳入经验；非选中批次不阻塞。 |
| U05 | L2 | 内部交付与批量处理 | E10, U00 | 按选中已完成U批次与合格路由组装私有可恢复交付；每次最多5首，按实际资源扩展，不承诺20首成功。保留全部拒绝/失败/未知、源哈希、回滚；至少一项实际候选产物才称内部处理交付。 |
| Q00 | L3 | 独立评价协议与真实听者锁定 | U00 | 继承A02 #513准备；真实独立听者/盲码/阈值/角色/固定分母锁定，在正式评分前完成。无听者HOLD，不阻塞L1/L2。不得基于已听候选后改门槛。 |
| Q01 | L3 | 固定Muse五首独立正式评价 | Q00, U01 | 继承E01固定5、15 N/E/H槽、>=3名有效独立听者及3/5探索目标或明确未达，独立技术保护与整曲听评，所有终态计入；缺听者或合格候选不称通过。已用于DEV的素材不充当独立确认。 |
| Q02 | L3 | 后续20首及独立确认 | Q00, Q01, U04 | 继承E02新批次权利和固定20分母；预先锁定选择/独立确认分组，独立集不得用于优化；MM16–20仅候选，不能冒充已核权/已锁定独立集。真实评价未完成保留HOLD。 |
| Q03 | L3 | 限定采用与历史义务交接 | Q01, Q02 | 逐条回写R4.5 19个未闭工作项及R44/P06遗留义务的实际完成/拒绝/HOLD；I01P精确门槛及I01真实调用验证不降低。未达到正式质量要求不准生产；独立接受或HOLD。 |

## 继承与义务
- #489 R00 → E00：继承已验收范围，不自动关闭新节点。
- #505 I01P → E10：继承已验收范围，不自动关闭新节点。
- #514 R01P → E02：继承已验收范围，不自动关闭新节点。
- #516 R02P → E02：继承已验收范围，不自动关闭新节点。
- #518 R03P → E10：继承已验收范围，不自动关闭新节点。
- #520 I01E → E10：继承已验收范围，不自动关闭新节点。
- #490 A01 → U00：继承已验收范围，不自动关闭新节点。

- #491 A02 → Q00：未完成义务继续追踪，不以迁移冒充完成。
- #492 O01 → E01,U01：未完成义务继续追踪，不以迁移冒充完成。
- #493 G01 → U05 optional authorized：未完成义务继续追踪，不以迁移冒充完成。
- #494 R01 → E02,U03：未完成义务继续追踪，不以迁移冒充完成。
- #495 R02 → E02,U03：未完成义务继续追踪，不以迁移冒充完成。
- #496 I00 → E10,U05：未完成义务继续追踪，不以迁移冒充完成。
- #497 V01 → E03,selected U01/U02：未完成义务继续追踪，不以迁移冒充完成。
- #498 V02 → E04,selected U01/U02：未完成义务继续追踪，不以迁移冒充完成。
- #499 V03 → E05,selected U01/U02：未完成义务继续追踪，不以迁移冒充完成。
- #500 V04 → E06,selected U01/U02：未完成义务继续追踪，不以迁移冒充完成。
- #501 V05 → E07,selected U01/U02：未完成义务继续追踪，不以迁移冒充完成。
- #502 V06 → E08,selected U01/U02：未完成义务继续追踪，不以迁移冒充完成。
- #503 V07 → E09,selected U01/U02：未完成义务继续追踪，不以迁移冒充完成。
- #504 R03 → E10,U03,U05：未完成义务继续追踪，不以迁移冒充完成。
- #506 I01 → E10,U05：未完成义务继续追踪，不以迁移冒充完成。
- #507 E01 → Q01：未完成义务继续追踪，不以迁移冒充完成。
- #508 X01 → U04：未完成义务继续追踪，不以迁移冒充完成。
- #509 E02 → Q02：未完成义务继续追踪，不以迁移冒充完成。
- #510 Z01 → Q03：未完成义务继续追踪，不以迁移冒充完成。

## 执行机制
- E00 controller handoff after independent review; old claims must be terminal or explicitly reconciled; no authority now
- Before each candidate dispatch instantiate selected engineering route(s) and required reference/observation dependencies, bind same source/clock and exact runtime. Optional unselected reference or lane never blocks. U04 must choose at least one actual terminal U01/U02 batch. U05 selects at least one actual U01/U02 batch and U04 if revised route used; no success-only denominators. Materialize both native directions and recheck acyclicity before activation/claim. Q02 cannot treat DEV corpus as independent confirmation.
- L1 closure = implementation+tests+repo integration or explicitly unsupported capability boundary with real engineering deliverable; L2 closure = finite actual execution and dispositions, separate success count; L3 = real independent evidence or explicit HOLD (not PASS). No synthetic or candidate count as adoption. No expanding DAG for routine substeps; close node before new unbounded research.
- R45 rights and original source seals preserved; no new authorization from plan, no private media in Git; derived edit only with source-specific applicable scope; missing reference/unknown voiced spans preserved. No old R44/P06 bypass. Preserve exact I01P gate and actual caller/transport obligations. GPU only when justified and release immediately; local agent only unavailable execution, Drive full bundle + visibility + SHA.

首批实际工作：E00 迁移与证据入库计划；优先 E01/E03/E08/E10 并行，E02/E04–E07/E09 独立推进。已有17段周期标记试验归入U02，需实际源绑定；O01不再容纳无限制新研发。真实听者只阻塞Q。正式独立验收前不激活，不伪造R46完成率。
