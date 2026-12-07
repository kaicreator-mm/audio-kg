# R8.1 交付与恢复索引（限定范围）

本页是已完成证据的导航，不是新验收、运行授权或第二事实源。恢复权威：[主 Issue #237](https://github.com/kaicreator-mm/audio-kg/issues/237#issuecomment-7479799691)、[V01 独立裁决](https://github.com/kaicreator-mm/audio-kg/issues/242#issuecomment-7479262410)、[V01 合并关闭](https://github.com/kaicreator-mm/audio-kg/issues/242#issuecomment-7479763336)、[V02 条件暂缓](https://github.com/kaicreator-mm/audio-kg/issues/244#issuecomment-7479799315)。截至 2026-12-07，冻结 DAG 32 节点 / 67 边，31 非条件节点 DONE，V02 #244 OPEN planned / DEFER_CONDITIONAL / NOT_DISPATCHED。代码集成基线 78e4a7232b20b4bd5eb5ec37d0202ba5ea12269f / tree c6669ea05cc67d0870325a85b3d6e49f1ccee880。#236 独立不变；CI NOT_RUN，未发布。

## 实际交付与边界

| 项 | 实际限定证据 | 不推导 |
|---|---|---|
| 六首 | 6 distinct PARTIAL SAP；2 历史 S04 + 4 新 CPU；190 records，114 nonmissing，63 playable refs，6 sample-equal receipts | 不代表全曲分析、六首完整语义或 63 次渲染 |
| 调度恢复 | 8 DONE + 1 FAILED；7/7 限定续跑，G03 不重做；36s 阶段时间和、433145306 B 阶段输出，580505600 B 单进程最大 RSS | 不代表端到端延迟、吞吐、总存储或 GPU 性能 |
| 策略 | 前20s固定候选 20/60 窗口有标签；2 个全弃权；2 实际 matched fallback、4 fixed-only、0 实际增强 | 不代表正确率、最优策略或总体音乐规律 |
| 专业 | 10/66 历史候选维度，56 缺失，8 历史创作建议均阻塞 | 不代表专业理解或生成资格 |
| D01 | 95 候选 / 95 排除 / 0 eligible | 不代表训练数据、标签或权利授权 |
| 验证 | 85/85 affected tests；独立 ACCEPT_SCOPED，0 P0/P1/P2；合并树一致 | CI NOT_RUN，非完整 clean-checkout 验证或生产资格 |

实际收据：[续跑](V01-ACTUAL-CONTINUATION-RESULT.json)、[六首消费](V01-SIX-SOURCE-CONSUMPTION-RESULT.json)、[策略与数据](V01-CONSUMER-FIT-RESULT.json)、[累计回归](V01-CUMULATIVE-REGRESSION-RESULT.json)。[冻结 DAG](TASK_DAG.md) 保留原规划快照；实时状态以 native Issues 为准。

## 按任务选择经验，不重复登记

原 44 条累计经验保持原样：[经验入口](../song-assets/EXPERIENCE-INDEX.md)、[唯一累计 JSON 索引](../song-assets/experience.json)。本页只是既有规则的证据绑定增量导航，不生成新的 EXP ID，不提升候选为音乐事实。先读对应原规则，再选择以下实际受影响路径。

| 适用场景 | 继承规则 | 新增限定见证 / 执行入口 |
|---|---|---|
| SAP 输出反推技术选择；评价和采用分离 | EXP19,24,40,41,42 | [工程方法](PIPELINE-ENGINEERING-METHOD.md)、[R04 技术索引](R04-UNIFIED-TECHNICAL-INDEX.json)、[自适应方法](R7-ADAPTIVE-PROCESSING-METHOD.md) |
| 源身份、完整中间 PCM、资源实际硬限制 | EXP26,29,31,33,44 | [固定 cohort](V01-FIXED-COHORT-METHOD.md)、[文件上限整改](V01-NATIVE-OUTPUT-LIMIT-METHOD.md)：预算须同时满足下层硬限制；同几何 OS 复现，G04/G05 实际成功，原 stderr 内容未知 |
| 预算、阶段顺序、单次尝试和恢复 | EXP27,30,33,35,41,44 | [P09 阶段调度](P09-STAGE-MAJOR-ADMISSION-METHOD.md)、[精确续跑](V01-CONTINUATION-EXECUTION-METHOD.md)、[实际恢复](V01-ACTUAL-RECOVERY-AND-CONSUMPTION-METHOD.md)：保留旧 DONE/FAILED 和历史成本，原 arm 精确续接 |
| 语义与原生独立、迟到返回 | EXP36,37,38,39,40 | [P09 可选 lane](P09-OPTIONAL-LANE-METHOD.md)、[语义迟到](P09-SEMANTIC-LATE-METHOD.md)：未授权/缺返回不阻断已有效技术范围，不伪造语义 |
| 证据绑定知识、多个物理发布根 | EXP25,26,36,37,40 | [K02 证据消费](K02-EVIDENCE-CONSUMPTION-METHOD.md)、[多根消费](V01-MULTI-ROOT-CONSUMPTION-METHOD.md)：同源一次计数，缺失与否定分开，实际 query/readback |
| 数据候选与独立资格 | EXP24,25,40 | [D01 准入](D01-RECEIPT-ADMISSION-METHOD.md)：训练/标签/分组/权利单独核定，95/0 |
| 真实反馈和规模门禁 | EXP19,24,38,40,41,42 | [V01 能力反馈](V01-CONSUMER-FIT-AND-FEEDBACK-METHOD.md)：同范围比较、候选覆盖不等于准确、从实际缺口追踪能力；规模要同时有业务价值、资源可行及新授权 |

实际组件经验增量保留独立定位：[P04](P04-ACCOMPANIMENT-EXPERIENCE-SUCCESSOR.json)、[P05](P05-EXPERIENCE-SUCCESSOR.json)、[P07](P07-EXPERIENCE-SUCCESSOR.json)、[P09A](P09A-EXPERIENCE-SUCCESSOR.json)、[R02AI](R02AI-EXPERIENCE-SUCCESSOR.json)、[R02B](R02B-EXPERIENCE-SUCCESSOR.json)、[R02BI](R02BI-EXPERIENCE-SUCCESSOR.json)、[音色](R02BI-TIMBRE-EXPERIENCE-SUCCESSOR.json)、[R03Q](R03Q-EXPERIENCE-SUCCESSOR.json)。它们不是新全局编号或通用生产资格。

## 恢复及后继边界

先读取 AGENTS.md 和 pinned ADS，再读取 #237 最新记录及 #244 条件。V02 不自动启动；现有证据只支持限定 CPU 技术产品。优先研究建议：有授权的源绑定专业语义、代表性和声/节拍独立参考、随后有实际消费需求的分轨/F0/音色。仅在可证实的价值、独立参考/适用边界、明确源/实现/预算/用途授权成立时考虑扩大批次。此处不新增任务或改变 R8.1 任何节点，不替 Owner 决定取消 V02，不提升权利或接受知识。原历史 44 EXP 和冻结 DAG 字节保持不变。
