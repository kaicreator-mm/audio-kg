# V01–V02 累计研发经验化（D02 后继入口）

本次按照 Owner 要求，将早期 v0.1.0 知识产品、v0.2.0 A/B/C、SAP v1/v2、SAP V01 六首交付及 V02 R8.2/R1/R2/R3/R3.1 的可核查历史归纳成工程经验。**不另建经验系统**：唯一原累计索引仍是 [experience.json](experience.json) 的44条 EXP；保留9个既有任务局部后继。本次 34 项为局部 X-ID 经验补强/导航（含旧经验复用与新增负结果），不是 34 项新独立发现或新正式全局规则。原账本字节、原DAG、所有旧资格、代码和收据保持不变。

## 命名、版本及任务

| 阶段 | 原合同/步骤 | 继承及后继 |
|---|---|---|
| KG-V01 | v0.1.0 G01–G07/F00/K01–K19/T07/T08 | EXP14、EXP15、EXP18、EXP19、EXP41；X01 |
| KG-V02-A-B-C | v0.2.0 A/B/C、A2 R1–R29、F01–F08/O01–O08 | EXP16、EXP17、EXP20、EXP21、EXP22、EXP23、EXP24、EXP25、EXP26、EXP27、EXP28、EXP29、EXP30、EXP31、EXP32、EXP33、EXP34、EXP35、EXP44；X02、X03 |
| SAP-V1 | SAP #236（六首试点前后） | EXP01、EXP02、EXP03、EXP04、EXP05、EXP06、EXP07、EXP08、EXP09、EXP10、EXP11、EXP12、EXP13、EXP36、EXP37、EXP38、EXP39、EXP43；X04 |
| SAP-V2-V01 | SAP v2 #237 R3–R8.1 / V01 六首 | EXP19、EXP24、EXP25、EXP35、EXP36、EXP37、EXP40、EXP41、EXP42、EXP44；X05、X06 |
| V02-R82 | R8.2 B0–B5，批次内优化R1–R11与扩展E01–E07 | EXP05、EXP06、EXP08、EXP19、EXP23、EXP24、EXP29、EXP42；X07、X08、X09、X10、X11、X12、X13、X14 |
| V02-R1 | 独立 V02-R1 E08/E09/E10 | EXP26、EXP28、EXP35、EXP36、EXP44；X15 |
| V02-R2 | 独立 V02-R2 #319 E01/E02/E03 | EXP04、EXP13、EXP21、EXP25、EXP38、EXP39、EXP40；X16、X17 |
| V02-R3 | 独立 V02-R3 #373 R00–R11 | EXP19、EXP21、EXP24、EXP25、EXP40、EXP42；X18、X19、X20、X21、X22、X23、X25 |
| V02-R3.1 | 独立 V02-R3.1 A00–D03 | EXP19、EXP24、EXP25、EXP29、EXP35、EXP38、EXP39、EXP40、EXP41、EXP42、EXP43、EXP44；X24、X25、X26、X27、X28、X29、X30、X31、X32、X33、X34 |

早期 R8.2 的 R1–R11 是每20首优化轮，不是独立 V02-R1/R2/R3/R3.1；v0.1.0 知识产品与 SAP V01 六首是不同层。使用 phase:step_id。 [步骤索引](V01-V02-STEP-INDEX.json) 收录六份原计划的 134 个任务定义（22+32+25+31+12+12），保持原计划状态，不能作为实时进度；790 个选定源文档/结果 Git Blob 定位（包括原经验、方法、历史校准及实际收据），非逐个文件内容独立审核。更早 G01–G06 与 A2/R1–R29 的详细步骤由原校准文件及 R29 交付证据索引、旧经验继续消费。并非逐字转录全部跨会话消息。

## 经验卡（机器可读内容见 [累计后继](V01-V02-EXPERIENCE-SUCCESSOR.json)）

### X01 · KG-v0.1.0 · knowledge

- 实际发现：G01–G07 以19专业域、22正式执行任务、60依赖组织；直接根与支持知识分离，真实LLM评分预封、25任务×4臂。
- 可执行经验：先按真实问题/来源/能力及必要依赖建域；保留D/S、条件、反例、来源资格；独立评分在揭盲前锁定。
- 范围和限制：历史冻结/独立裁决按原subject；1024候选不等于事实；T07有限任务不泛化。
- 状态：INHERITED_SCOPED；继承 EXP14、EXP15、EXP19；消费：知识构建/查询及资格 → K01、K02、D01、Gemini知识上下文。
- 原始证据：[TASK_DAG.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/implementation/v0.1.0/TASK_DAG.md)、[TASK_PACKS.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/implementation/v0.1.0/TASK_PACKS.json)、[experience.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/song-assets/experience.json)；#150。

### X02 · KG-v0.2.0-B · knowledge

- 实际发现：F01–F08/O01–O08 暴露自由文本条件、跨语言依赖泄漏、静态选根、来源/证据丢失；既有4266检索反例，实际知识+正负例有限任务优于无KG。
- 可执行经验：结构化三态适用性，先检索相关根及必要依赖，再注册方法/工具/补测；保持语言传统隔离及版本证据，反例参与提示词。
- 范围和限制：不等于B原生运行、通用音乐准确率或新增事实；规则不自动授权执行。
- 状态：INHERITED_SCOPED；继承 EXP16、EXP17、EXP18、EXP20、EXP25；消费：知识消费失败与语义上下文 → B02、K01、K02、prompt compiler。
- 原始证据：[experience.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/song-assets/experience.json)、[BIDIRECTIONAL-CONTRACT.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r2/BIDIRECTIONAL-CONTRACT.md)；#157。

### X03 · KG-v0.2.0-A2 · performance

- 实际发现：R29真实三首及合成整曲配对，四对端到端1.076/1.040/1.121/1.063倍；组件常驻收益大于总流程收益。
- 可执行经验：按阶段共享模型及等价中间量；优先端到端配对，固定数值环境、完整输入与recipe，不乘组件加速比。
- 范围和限制：R29研究候选非默认；GPU差分部分由原engine执行，性能非质量。
- 状态：INHERITED_SCOPED_RESEARCH；继承 EXP29、EXP30、EXP32、EXP33、EXP34、EXP44；消费：实际分轨与模型驻留瓶颈 → P09、B03、D01。
- 原始证据：[r29-final-delivery.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/r29-final-delivery.md)、[experience.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/song-assets/experience.json)；#203、#233。

### X04 · SAP-v1-236 · semantic

- 实际发现：本地综合模型有限配置感知/语义存在错判，真实Gemini通过结构校验仍有解释越界；历史保留原始返回。
- 可执行经验：本地工具测量与确定性验证，Gemini综合语义；无音频控制、证据范围、原始请求及返回分别绑定；不把返回当真值。
- 范围和限制：模型配置限定，不能推断所有模型；当前无新增调用授权。
- 状态：INHERITED_POLICY；继承 EXP01、EXP02、EXP03、EXP04、EXP09、EXP10、EXP12、EXP38、EXP39；消费：音频理解模型、提示词、返回校验 → P06、C02、D01。
- 原始证据：[SAP-V1.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/song-assets/SAP-V1.md)、[GEMINI-DRIVE-AND-EXPERIENCE.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/song-assets/GEMINI-DRIVE-AND-EXPERIENCE.md)、[experience.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/song-assets/experience.json)；#236。

### X05 · SAP-v2-R3-R8.1 · architecture

- 实际发现：SAP输出先确定，R7工具选择及R8.1实现/登记独立算法、真实消费者和评价；已有9个任务局部经验后继。
- 可执行经验：先输出合同→现有资产→实际缺口→独立模块/单测/实际对照→组合消费；固定/候选与发布资格独立。
- 范围和限制：不要求每篇论文复现，不因注册表存在或历史验收自动采用。
- 状态：INHERITED_POLICY；继承 EXP19、EXP36、EXP40、EXP41、EXP42；消费：新增技术能力与组合 → R00、R04、P02-P09、K01、K02。
- 原始证据：[R81-CLOSEOUT-INDEX.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/R81-CLOSEOUT-INDEX.md)、[PIPELINE-ENGINEERING-METHOD.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/PIPELINE-ENGINEERING-METHOD.md)、[TASK_DAG.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/TASK_DAG.json)、[R7-ADAPTIVE-PROCESSING-METHOD.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/R7-ADAPTIVE-PROCESSING-METHOD.md)；#237。

### X06 · SAP-V01-six · delivery

- 实际发现：六首限定技术/知识交付：7/7定向续跑、4新SAP、107查询、4 sample-equal；六首PARTIAL；20/60和声候选、2全弃权；95候选/0训练资格。
- 可执行经验：仅恢复真实缺失阶段，检查下层OS资源限制与精确时钟；回读/查询/播放实际有效资产；保留PARTIAL、失败与无资格。
- 范围和限制：first20s技术范围，四首缺专业语义；不是六首完整整曲理解或训练权。
- 状态：INHERITED_SCOPED；继承 EXP11、EXP21、EXP24、EXP35、EXP36、EXP37、EXP40；消费：实际歌曲任务恢复与交付 → P09、S04、K02、D01。
- 原始证据：[R81-CLOSEOUT-INDEX.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/R81-CLOSEOUT-INDEX.md)、[V01-ACTUAL-CONTINUATION-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V01-ACTUAL-CONTINUATION-RESULT.json)、[V01-CONSUMER-FIT-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V01-CONSUMER-FIT-RESULT.json)、[V01-NATIVE-OUTPUT-LIMIT-METHOD.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V01-NATIVE-OUTPUT-LIMIT-METHOD.md)；#237、#244。

### X07 · V02-R8.2-B0-B5 · method

- 实际发现：原100固定分区，B1首20为PARTIAL，73/200候选、5首零覆盖；B4累计80终态78有效2严格解码失败，B5原20锁定。
- 可执行经验：20首处理→实质不同工具配对→有界整改→复验→固化，1–4首仅内部资源单位；失败不替换；锁定B5不回流。
- 范围和限制：工程分母非独立准确率；扩大范围不扩大外部/训练权限。
- 状态：INHERITED_POLICY；继承 EXP19、EXP24、EXP26、EXP40、EXP42；消费：真实批次工程进化 → E01、C01、C03、D01。
- 原始证据：[R82-V02-ALTERNATING-FEEDBACK-OPTIMIZATION.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/R82-V02-ALTERNATING-FEEDBACK-OPTIMIZATION.md)、[V02-B1-FIRST20-ACTUAL-FEEDBACK.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-B1-FIRST20-ACTUAL-FEEDBACK.json)、[V02-B4-R4-ENGINEERING-LOOP-EXIT.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-B4-R4-ENGINEERING-LOOP-EXIT.md)。

### X08 · V02-R8.2-R1-R4 · harmony

- 实际发现：B4 R4同30区间原始与gap_all语义相等，28条件HPSS调用、2无gap跳过；测量组件可避免6.758%而非总流程。
- 可执行经验：按已测缺口启用增强工具，保留无条件对照及冲突/弃权；只在相同支持上比较候选与成本。
- 范围和限制：LIMITED工程候选；未独立核定和声真值，不能外推端到端节省。
- 状态：LIMITED_ENGINEERING；继承 EXP05、EXP06、EXP23、EXP29；消费：和声、节奏条件增强 → P04、B03、D03。
- 原始证据：[V02-B2-FULL-CAPABILITY-FEEDBACK.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-B2-FULL-CAPABILITY-FEEDBACK.json)、[V02-B3-FULL-CAPABILITY-ACTUAL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-B3-FULL-CAPABILITY-ACTUAL-RESULT.json)、[V02-B4-R4-ENGINEERING-LOOP-EXIT.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-B4-R4-ENGINEERING-LOOP-EXIT.md)。

### X09 · V02-R8.2-E01-R5 · rhythm

- 实际发现：实际E01 20/30区间节拍多路线；19/30基线脉冲门不确定，Librosa与能量包络路线补充30发现/30条件检查。
- 可执行经验：半倍速、网格/周期冲突和弃权分开；独立工具同源同钟对照，不把候选共识当真值。
- 范围和限制：NO_CHANGE_DEFAULT，参考不足，组件不等成本。
- 状态：DEV_NO_CHANGE；继承 EXP06、EXP19、EXP24；消费：节奏和拍网不确定 → P04、D03。
- 原始证据：[V02-E01-R5-BIDIRECTIONAL-ACTUAL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E01-R5-BIDIRECTIONAL-ACTUAL-RESULT.json)、[V02-E01-R5-BIDIRECTIONAL-RHYTHM-METHOD.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E01-R5-BIDIRECTIONAL-RHYTHM-METHOD.md)。

### X10 · V02-R8.2-E02-R6 · pitch

- 实际发现：pYIN与频谱谐波候选实际比较，27补充发现/19源绑定后继；原默认不改。
- 可执行经验：同样帧中心和范围比较双/单/空候选、50cent与八度差；用于混音音高证据，非主唱身份。
- 范围和限制：混音候选非旋律真值；保留原始缺失，独立准确性未知。
- 状态：DEV_NO_CHANGE；继承 EXP21、EXP24、EXP42；消费：混音音高缺口 → P05、D03、R04。
- 原始证据：[V02-E02-FEEDBACK-CONSUMPTION-ACTUAL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E02-FEEDBACK-CONSUMPTION-ACTUAL-RESULT.json)、[V02-E02-R6-PITCH-PAIR-METHOD.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E02-R6-PITCH-PAIR-METHOD.md)。

### X11 · V02-R8.2-E03-R7 · structure

- 实际发现：全曲recurrence与checkerboard novelty共享CQT/STFT；17首源绑定发现、68候选，novelty高召回候选、recurrence稀疏稳定。
- 可执行经验：全曲结构用完整时间轴；边界匹配不是段落真值，保留多路线及共享特征相关性。
- 范围和限制：NO_CHANGE_DEFAULT，未确认主副歌；同源路线不独立投票。
- 状态：DEV_NO_CHANGE；继承 EXP08、EXP24、EXP29；消费：结构或重复段落需要 → P04、K02、B03。
- 原始证据：[V02-E03-FEEDBACK-CONSUMPTION-ACTUAL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E03-FEEDBACK-CONSUMPTION-ACTUAL-RESULT.json)、[V02-E03-R7-WHOLE-PAIR-METHOD.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E03-R7-WHOLE-PAIR-METHOD.md)。

### X12 · V02-R8.2-E04-R8 · production

- 实际发现：全曲RMS/频率加权能量比较，163 weighted-only与18 RMS-only转折，方向无冲突；加权组件约13倍RMS成本。
- 可执行经验：保留互补的相对动态候选，区分数字能量、标定SPL、响度、true peak及审美解释。
- 范围和限制：不是LUFS/SPL合规或母带质量，NO_CHANGE_DEFAULT。
- 状态：DEV_NO_CHANGE；继承 EXP19、EXP38；消费：制作动态证据不足 → P04、Gemini专业解释。
- 原始证据：[V02-E04-FEEDBACK-CONSUMPTION-ACTUAL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E04-FEEDBACK-CONSUMPTION-ACTUAL-RESULT.json)、[V02-E04-R8-PRODUCTION-PAIR-METHOD.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E04-R8-PRODUCTION-PAIR-METHOD.md)。

### X13 · V02-R8.2-E05-R9 · tonal

- 实际发现：全局音级profile与时序三和弦/V→I/i候选实际比较，19源绑定调性发现。
- 可执行经验：按全曲支持比较全局与时序；断开弃权，不跨缺口连接和弦；保留冲突、无确定调。
- 范围和限制：启发式不是调性或功能和声真值，NO_CHANGE_DEFAULT。
- 状态：DEV_NO_CHANGE；继承 EXP05、EXP23；消费：全曲调性候选 → P04、D03。
- 原始证据：[V02-E05-FEEDBACK-CONSUMPTION-ACTUAL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E05-FEEDBACK-CONSUMPTION-ACTUAL-RESULT.json)、[V02-E05-R9-TONAL-PAIR-METHOD.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E05-R9-TONAL-PAIR-METHOD.md)。

### X14 · V02-R8.2-E06-R10/E07-R11 · timbre

- 实际发现：频带JS与log-mel倒谱距离共享FFT；19源绑定变化发现；R11结构、动态、谱变化融合实际回读，保持默认。
- 可执行经验：共享谱、显式间隙；按指标支持报告单域/交集/缺失；协同事件仅候选，不凭多路相关性确认乐器、段落或音色。
- 范围和限制：NO_CHANGE_DEFAULT；缺独立标签；同源谱路线相关。
- 状态：DEV_NO_CHANGE；继承 EXP08、EXP19、EXP24、EXP29；消费：音色变化、编配和事件对照 → P04、B02、B03。
- 原始证据：[V02-E06-FEEDBACK-CONSUMPTION-ACTUAL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E06-FEEDBACK-CONSUMPTION-ACTUAL-RESULT.json)、[V02-E06-R10-TIMBRE-PAIR-METHOD.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E06-R10-TIMBRE-PAIR-METHOD.md)、[V02-E07-R11-ACTUAL-TERMINAL.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E07-R11-ACTUAL-TERMINAL.json)、[V02-E07-R11-ALIGNMENT-METHOD.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/sap-v2/V02-E07-R11-ALIGNMENT-METHOD.md)。

### X15 · V02-R1 · execution

- 实际发现：E08/E09各20/18/2，累计260/247/13工程终态；E08结构附包18回读，E09两D03内层450s超时，后继不是全部齐全。
- 可执行经验：源端job/attempt终态、源时钟、独立阶段恢复；K02读实际候选内容，保留兄弟产物及失败，不靠hash虚构缓存。
- 范围和限制：技术终态不是完整语义退出，E10/B5锁定，原未合并/未验证项仍保留。
- 状态：INHERITED_SCOPED；继承 EXP26、EXP28、EXP35、EXP36、EXP44；消费：断连恢复、源/分轨与知识消费 → A02、B02、D03、E08/E09。
- 原始证据：[EXECUTION_METHOD.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/EXECUTION_METHOD.md)、[E08-D03-K02-MULTIROUTE-STRUCTURE-SUPPLEMENT-ACTUAL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/E08-D03-K02-MULTIROUTE-STRUCTURE-SUPPLEMENT-ACTUAL-RESULT.json)、[E09-D03-WAVE09-TIMEOUT-SUCCESSOR19-ACTUAL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/E09-D03-WAVE09-TIMEOUT-SUCCESSOR19-ACTUAL-RESULT.json)、[MIGRATION-AND-EVIDENCE.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r2/MIGRATION-AND-EVIDENCE.md)。

### X16 · V02-R2-pilot/E01 · semantic

- 实际发现：Pilot01几何边摘要被误读；五次实际Gemini Web 2严格候选/3隔离，三份自报全曲端点短34/19/20帧。
- 可执行经验：按源native frame精确端点及明确部分/全曲覆盖，保留原始请求、五原始返回及失败；诊断partial不自动导入；不自动重试。
- 范围和限制：合法引用/schema通过不等于覆盖或语义准确；5次已耗尽。
- 状态：INHERITED_SCOPED；继承 EXP04、EXP21、EXP25、EXP38、EXP39、EXP40；消费：授权Gemini批次及原始返回校验 → C01、C04、C02、D01。
- 原始证据：[MIGRATION-AND-EVIDENCE.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r2/MIGRATION-AND-EVIDENCE.md)、[BIDIRECTIONAL-CONTRACT.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r2/BIDIRECTIONAL-CONTRACT.md)、[C01-SEMANTIC-EXCHANGE.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r2/C01-SEMANTIC-EXCHANGE.md)；#336/7541326668、#336/7541551406。

### X17 · V02-R2-D02-D04-E02 · feedback

- 实际发现：五首原包同源复现；组合增加逐通道满幅计数与run统计，90文件回读；满幅不是削波证明；策略NO_CHANGE_DEFAULT。
- 可执行经验：证据补充以实际反馈为依据，保留源钟、原引用、旧失败、测量限定；优化后对新歌无历史返回入口实测。
- 范围和限制：D02 LIMITED诊断/D03 LIMITED端点合同/D04 NO_CHANGE；无新provider或因果收益，冻结非生产资格。
- 状态：INHERITED_SCOPED；继承 EXP19、EXP21、EXP38、EXP41、EXP42；消费：反馈卡、确定性测量及提示词 → C03、D02、D03、D04。
- 原始证据：[TASK_DAG.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r2/TASK_DAG.md)、[MIGRATION-AND-EVIDENCE.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r2/MIGRATION-AND-EVIDENCE.md)；#340/7542321087、#340/7542653116。

### X18 · V02-R3-R01-F0 · pitch

- 实际发现：SwiftF0 pilot优于pYIN但多样集、选择性共识与fallback指标不同，未证明通用最优；FCPE权重NC-SA暂缓。
- 可执行经验：保留pYIN基线、Swift CPU候选，按错八度/覆盖/假接纳/耗时及独立参考评价；先许可，不继续无消费需求基础F0。
- 范围和限制：Annotated VocalSet算法标注DEV，非独立自然发音真值，FCPE不得默认采用。
- 状态：DEV_CANDIDATE；继承 EXP21、EXP24、EXP42；消费：旋律或F0疑难的实际消费者 → R04、B01、B03。
- 原始证据：[SWIFTF0-REFERENCE-PILOT-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/SWIFTF0-REFERENCE-PILOT-RESULT.json)、[DIVERSE-DEV-FUSION-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/DIVERSE-DEV-FUSION-RESULT.json)、[GATED-PITCH-FEASIBILITY-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/GATED-PITCH-FEASIBILITY-RESULT.json)、[CPU-FEASIBILITY-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/CPU-FEASIBILITY-RESULT.json)。

### X19 · V02-R3-R01-decision · polyphony

- 实际发现：K-best跳变先验可能压掉真实跳变；多F0/NMF/自适应谐波重构改善仍可过预测，solo 5139/5649双候选。
- 可执行经验：保留单/多/无候选与不确定；仅实际重叠难例启用；重构、top-k oracle、候选覆盖与真值准确率分离。
- 范围和限制：合成含真值候选非独立实歌资格，不将K-best当多歌手或校准概率。
- 状态：DEV_CANDIDATE；继承 EXP19、EXP23、EXP24；消费：多声部和强干扰难例 → R07、B03、C03。
- 原始证据：[PROTOTYPE-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/PROTOTYPE-RESULT.json)、[DECISION-FEASIBILITY-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/DECISION-FEASIBILITY-RESULT.json)、[MULTI-F0-FEASIBILITY-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/MULTI-F0-FEASIBILITY-RESULT.json)、[ADAPTIVE-HARMONIC-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/ADAPTIVE-HARMONIC-RESULT.json)。

### X20 · V02-R3-R01-expression · expression

- 实际发现：声学起音补充纯音高分段候选；合成真值与真实双轨候选不同，调制拟合可作为颤音辅助证据。
- 可执行经验：保留声学起音与拒绝、音高段、调制窗口的真实时间支持及证据质量；不要把局部颤音候选当演唱技巧标签。
- 范围和限制：合成对照与估计分轨不具独立技巧/音符真值。
- 状态：DEV_CANDIDATE；继承 EXP07、EXP21、EXP24；消费：音符、乐句、颤音/滑音 → R08、B01、B02。
- 原始证据：[NOTE-SEGMENT-FEASIBILITY-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/NOTE-SEGMENT-FEASIBILITY-RESULT.json)、[ACOUSTIC-ONSET-FEASIBILITY-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/ACOUSTIC-ONSET-FEASIBILITY-RESULT.json)、[PITCH-MODULATION-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/PITCH-MODULATION-RESULT.json)。

### X21 · V02-R3-R01-resonance · timbre

- 实际发现：双阶LPC合成对照支持候选但高F0稀疏降低召回；20真实role仅描述；谱/共振变化也受音高、泄漏和动态影响。
- 可执行经验：保存频率、带宽、阶数一致、谐波稀疏/未知F0、窗口支持；高音避免把LPC极点解释为真实共振或生理。
- 范围和限制：无自然音素/人声独立标签；不可自动生成声部、性别或声带判断。
- 状态：DEV_CANDIDATE；继承 EXP24、EXP38；消费：人声音色或发音测量 → R05、R08、B02。
- 原始证据：[VOCAL-RESONANCE-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/VOCAL-RESONANCE-RESULT.json)、[PROFESSIONAL-EVIDENCE-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/PROFESSIONAL-EVIDENCE-RESULT.json)。

### X22 · V02-R3-R01-articulation · source

- 实际发现：固定谐波对照32/48方向正确，动态谐波替代0/48，96相关比较。
- 可执行经验：拒绝用频谱变化高低推断人声归属；不反转规则或在暴露对照拟合阈值；保留描述轨迹。
- 范围和限制：合成替代不是物理乐器真值，E08无身份标签。
- 状态：REJECT_RULE_KEEP_DESCRIPTOR；继承 EXP19、EXP24；消费：人声归属及发音变化 → R05、B02、C03。
- 原始证据：[ARTICULATION-SOURCE-CONTROL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/ARTICULATION-SOURCE-CONTROL-RESULT.json)。

### X23 · V02-R3-R01-vowel · phonetics

- 实际发现：6歌手×5元音30录音，频带24/30；构造序列HSMM 783/840，等长708/840，96边界名义38ms；错误序列仍可行。
- 可执行经验：使用歌手隔离、给定序列、声学发射、时间约束与未知状态；自然音素时间真值单独准入，报告条件任务与覆盖。
- 范围和限制：录音标签非自然音素时钟；构造特征拼接非真实转音、辅音或实歌对齐精度。
- 状态：DEV_CANDIDATE；继承 EXP19、EXP24；消费：音素边界和条件对齐 → R06、B02、D01。
- 原始证据：[VOCAL-VOWEL-CONTEXT-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/VOCAL-VOWEL-CONTEXT-RESULT.json)、[VOCAL-VOWEL-ALIGNMENT-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/VOCAL-VOWEL-ALIGNMENT-RESULT.json)。

### X24 · V02-R3.1-round0 · source

- 实际发现：420已知窗强制336/420，联合260/297；真实教育器乐59/1890接纳，集中m8折，距离筛选同59。
- 可执行经验：保留弃权、覆盖率及跨歌手失败；元音候选不得作为人声检测器，限制教育参考用途，不继续孤立阈值调参。
- 范围和限制：一个教育AAC片段重复6折，关联决策，不独立、无商业准入；真实评估已完成。
- 状态：DEV_NO_CHANGE；继承 EXP19、EXP24、EXP40；消费：元音开放集与器乐误接纳 → B02、D01。
- 原始证据：[VOCAL-OPEN-SET-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/VOCAL-OPEN-SET-RESULT.json)、[ROUND0-OPEN-SET-ACTUAL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/ROUND0-OPEN-SET-ACTUAL-RESULT.json)。

### X25 · V02-R3-R01-evidence/R3.1-B01 · evidence

- 实际发现：已有声乐20 role证据、16 sidecar、2整曲4片段457卡；R3.1实际8/8 role和457/457字段精确复现，18原整曲文件不改。
- 可执行经验：用source/role/原生clock/区间/recipe/精确引用；新anchor区分原请求，历史歌词只作候选关联，未知不作否定。
- 范围和限制：精确复现非准确率；只有限定双轨片段；无新provider。
- 状态：IMPLEMENTED_SCOPED_CANDIDATE；继承 EXP11、EXP25、EXP36、EXP39、EXP44；消费：专业证据编译及原生时间对齐 → B01、B02、SAP/K01/K02。
- 原始证据：[PROFESSIONAL-EVIDENCE-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/PROFESSIONAL-EVIDENCE-RESULT.json)、[VOCAL-SIDECAR-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/VOCAL-SIDECAR-RESULT.json)、[VOCAL-OVERLAY-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3/VOCAL-OVERLAY-RESULT.json)、[LOCAL-HANDOFF-PILOT-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/LOCAL-HANDOFF-PILOT-RESULT.json)、[ROLE-CONSUMER-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/ROLE-CONSUMER-RESULT.json)。

### X26 · V02-R3.1-A00-A02 · architecture

- 实际发现：R3.1冻结12节点13依赖，25候选处置、117精确路径锁；独立设计限定接受，实际消费合同部分完成。
- 可执行经验：优先复用现有registry、算法、SAP和scheduler；只有真实输出缺口才新增工具；延期/拒绝/替代必须守原独立门禁。
- 范围和限制：锁定路径非可执行资格；设计激活非整个PR验收；原R2/R3义务不取消。
- 状态：ADOPTED_WORK_PRIORITY；继承 EXP17、EXP40、EXP41、EXP42；消费：设计/工具选型及任务分派 → A01、A02、C03。
- 原始证据：[ACTIVATION.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/ACTIVATION.json)、[REUSE-INDEX.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/REUSE-INDEX.json)、[REUSE-LOCK.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/REUSE-LOCK.json)、[TASK_DAG.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/TASK_DAG.json)；#373/7553894016。

### X27 · V02-R3.1-B03 · resource

- 实际发现：两首独立CPU worker 1.287/1.310s，六次非启动回退；临时253668B释放，10384B收据；实际小程序超时/非零/流超限。
- 可执行经验：复用已有策略与Local Process限额；按实际需求/输入/预算选择；先消费再释放任务scratch，保存紧凑收据；缺失/失败安全回退。
- 范围和限制：固定pilot，非生产调度；总输出后验而非硬配额，非通用多消费者GC；真实故障为独立小程序。
- 状态：IMPLEMENTED_SCOPED_CANDIDATE；继承 EXP29、EXP33、EXP35、EXP44；消费：候选调度与资源清理 → B03、P09A。
- 原始证据：[OPTIONAL-ROUTE-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/OPTIONAL-ROUTE-RESULT.json)、[PROFESSIONAL-CONSUMER-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/PROFESSIONAL-CONSUMER-RESULT.json)。

### X28 · V02-R3.1-B02 · timbre

- 实际发现：两首SAP timbre PARTIAL/expression NOT_RUN，复用共振及频谱工具增加507字段，457原字段保留；964实际回读。
- 可执行经验：由真实SAP role缺口触发；保留完整样本支持、指标种类、估计角色和不确定性；无需新算法即可增加证据。
- 范围和限制：145极点×3等相关字段非507音乐事实；未将role置AVAILABLE或验证技巧。
- 状态：IMPLEMENTED_SCOPED_CANDIDATE；继承 EXP08、EXP25、EXP42；消费：音色与演唱测量缺口 → B01、B02、B03。
- 原始证据：[PROFESSIONAL-CONSUMER-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/PROFESSIONAL-CONSUMER-RESULT.json)。

### X29 · V02-R3.1-C01 · cohort

- 实际发现：固定E08 18/20有效、06/20失败保留；36片段288s、8808字段。剩余14首216.858s，分离202.416s约93.34%；4组加载、无新PCM。
- 可执行经验：先复用分轨、一次模型驻留、按需选择片段；只按实际消费者扩大支持；失败保留、明确全曲与片段、组件与端到端分母。
- 范围和限制：两8s窗/歌非全曲专业分析或独立准确率；18/18声学候选不等于C01闭环。
- 状态：IMPLEMENTED_SCOPED_CANDIDATE；继承 EXP19、EXP24、EXP26、EXP30、EXP40；消费：批次执行、性能及声学工具优化 → B03、C01、C03。
- 原始证据：[NEW-SOURCE-PILOT-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/NEW-SOURCE-PILOT-RESULT.json)、[FIXED20-BOUNDED-ACOUSTIC-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/FIXED20-BOUNDED-ACOUSTIC-RESULT.json)。

### X30 · V02-R3.1-C03-selection · sampling

- 实际发现：18结构附包中1满足结构+时间（未改），17时间回退；04/13实际起点24→40、8→80s，但低活动比.151→.713/.478→.520，重构误差增大。
- 可执行经验：区间选择依具体目的：声源对照保活动差；段落差异可用时间分散；不把低活动当纯器乐或机械边界当真段落。
- 范围和限制：两暴露歌曲、实际均时间分散；结构路线未有声学正向资格，保持默认。
- 状态：DEV_NO_CHANGE；继承 EXP08、EXP19、EXP24；消费：代表性/低人声/音色区间选择 → B03、C03、D01。
- 原始证据：[FIXED20-BOUNDED-ACOUSTIC-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/FIXED20-BOUNDED-ACOUSTIC-RESULT.json)、[STRUCTURE-SELECTION-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/STRUCTURE-SELECTION-RESULT.json)。

### X31 · V02-R3.1-B02-compact · evidence

- 实际发现：18首8808字段无损重建、本地回放，等价编码2243229→978448B，37负例拒绝。
- 可执行经验：按clip/role/metric/unit/kind分组，保留ref/数值/时间支持/条件；导航统计不是独立证据；原Schema/提示不改。
- 范围和限制：56.38%仅等价编码缩减，非token/费用/模型质量；源包仍在。
- 状态：IMPLEMENTED_SCOPED_CANDIDATE；继承 EXP25、EXP37、EXP39、EXP44；消费：专业证据紧凑传输和回读 → B02、C02、prompt compiler。
- 原始证据：[COMPACT-VOCAL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/COMPACT-VOCAL-RESULT.json)。

### X32 · V02-R3.1-C02-preflight · semantic

- 实际发现：18统一候选、36本地fixture、92负例；05/08历史返回只在原请求回读。
- 可执行经验：单次综合语义保留原整曲/声乐子合同，专业解释须clip、精确回显引用、限制、替代解释；无访问弃权。
- 范围和限制：非实际Gemini、未接原持久attempt/权限/传输、未SAP导入；新调用预算0。
- 状态：LOCAL_PREFLIGHT_ONLY；继承 EXP04、EXP38、EXP39、EXP40；消费：实际语义协同前的准备 → C02、D01。
- 原始证据：[COMBINED-LOCAL-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/COMBINED-LOCAL-RESULT.json)。

### X33 · V02-R3.1-acoustic-first · separation

- 实际发现：E08-04重构相对RMS约9.65%；三投影合成控制：等分最适共享误差，TF功率适分频带，抵消误差不可检测；本地7测试。
- 可执行经验：混音约束与独立分轨正确性分开，保存局部/频带残差与信号扰动；不要用重构零残差决定采用；本地声学深化，Gemini语义。
- 范围和限制：真实04/13执行被拦截未启动；165历史源测试+7隔离测试，非实歌改善、无生产采用。
- 状态：LOCAL_SYNTHETIC_ONLY_SOURCE_BLOCKED；继承 EXP19、EXP24、EXP38、EXP42；消费：分轨质量、声学可靠性及声学优先 → C03、B02、D01。
- 原始证据：[MIXTURE-CONSISTENCY-DEV-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/MIXTURE-CONSISTENCY-DEV-RESULT.json)、[ACOUSTIC-FIRST-EMPHASIS.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/ACOUSTIC-FIRST-EMPHASIS.md)；#376/7556387490。

### X34 · V02-R3.1-lifecycle · resource

- 实际发现：历史缓存实际清理释放约53.14GiB（两阶段），37.04GiB项目保留；后续固定批次无新增持久PCM，原源与恢复脚本保留。
- 可执行经验：区分唯一/可恢复/需保留证据；清理前锁定源、配方、hash及复现样本；非确定性重跑视新结果；最后消费者后释放。
- 范围和限制：历史清理经授权，非自动GC；不得删除仍活跃/独立验收pin或扩大授权。
- 状态：IMPLEMENTED_SCOPED_CANDIDATE；继承 EXP26、EXP29、EXP36、EXP43、EXP44；消费：缓存、磁盘及模型生命周期 → B03、P09A、D02。
- 原始证据：[PRODUCT-L2-DELTA.md](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/PRODUCT-L2-DELTA.md)、[FIXED20-BOUNDED-ACOUSTIC-RESULT.json](https://github.com/kaicreator-mm/audio-kg/blob/0cd472e0df9d82786101011ae2bdb8e76aa2e7a9/docs/architecture/v020/v02/r3.1/FIXED20-BOUNDED-ACOUSTIC-RESULT.json)；#244/7549668586、#244/7550531231。

## 后续统一方法

1. 每个真实任务开始查原 EXP 和相关 X 经验及其源证据，复用已验证模块、候选、许可、负面结论，明确真正消费者及输入/时钟/预算。
2. 有实际缺口才做算法或工具组合增量。固定同源同支持、基线/候选、独立参考和失败规则；实测运行、资源、正确性、覆盖、弃权、消费价值分开。不得把重复字段、关联输入或模型自报当独立真值。
3. 采用结论按已有独立合同；NO_CHANGE 是有效结果，REJECT/UNKNOWN/BLOCKED 不重跑无影响部分。语义由 Gemini 处理，本地声学测量、对齐、质量和工具深度优先；Gemini 反馈转成可测试假设。
4. 每轮实际收尾增量写回现有累计索引或任务局部后继：观察/上下文/规则/限制/状态/消费者/精确收据，已有规则补充证据而不重号。保留失败、授权、权限和恢复线索，不引入平行数据库。
5. 用一个真实消费者见证经验是否被执行与是否有用；目前映射仅文档及机器可读导航，未改变运行时。无新训练、外部调用、GPU、发布、独立采用、B5或任务关闭。

## 当前重点

按 R3.1 声学优先实施：先补真实混音一致性评价（源执行被拦截，未运行），随后针对人声归属、音色/高音共振、自然发音/音素、演唱表现开展实际评价，复用所有已存在工具。原五次Gemini授权已耗尽；语义外部新往返仍需单独授权及原账本/传输合同。保留原始20首分母、18限定成功、06/20失败及独立参考资格。历史165源测试和7隔离测试不混称源服务器172测试。


## X35 · 高音谐波包络适用性（隔离合成验证）

- 实际发现：18合成滤波器对照：稳定包络且F0变化时多帧误差.109624 vs 单帧.297189；610–810Hz .166734 vs .394880。固定570Hz 0/11 bracketed、低拟合残差.020393；+3% F0误差.972103；变包络没有共同真值，第一形状差.481740。7隔离单测通过。
- 可执行经验：仅在明确同声源、局部包络稳定且F0可靠时考虑多帧谐波包络候选；报告实际谐波支撑、稀疏和模型估计，不以低拟合残差证明可靠。保留单帧/LPC/倒谱路线，禁止仅按音高跨度启用生产。
- 范围及限制：合成滤波器非独立自然声乐；单一离谐波泄漏控制，真实04/13未执行。复制倒谱基线blob不匹配，比较仅探索，不能宣称已优于原精确版本。无自然音素/共振真值或新生产资格。
- 原始证据：[结果](../v02/r3.1/HARMONIC-ENVELOPE-DEV-RESULT.json)、[方法](../v02/r3.1/HARMONIC-ENVELOPE-METHOD.md)。


## X36 · 多帧包络可靠性诊断及错误门槛反例

- 实际发现：新3种合成滤波器×6场景。稳定→切换前后半段中位差0.06065→1.17367，留一预测0.14657→0.73059；高音仅3/18留一可评分，固定570Hz全部不可评分且拟合残差仅0.02408。±1% F0扰动：正确稳定输入敏感度中位1.94427，+3%错误F0反而0.33250。
- 可执行经验：使用共同频率支持、留一谐波幅度预测和时序半段差异作描述性质量证据；必须显式输出有效分母及不可评分状态。拒绝将拟合残差、F0扰动敏感度单调映射为正确性或直接接受门槛。保持原工具及默认，不在合成结果上反复调阈值。
- 范围及限制：只有18组合成条件，无独立自然歌唱、真实同源分轨、F0真值或站稳性标签；同频干扰不能确定声源身份。跨半段差异亦受采样支持和F0影响，不证明真实元音切换。高音留一结果仅3/18可评分。源执行旧阻塞仍未解除，未接生产消费者。
- 原始证据：[结果](../v02/r3.1/ENVELOPE-QUALITY-DEV-RESULT.json)、[方法](../v02/r3.1/ENVELOPE-QUALITY-METHOD.md)。


## X37 · 同源声学诊断复用、完整支持及真实执行交接

- 实际发现：原X36诊断使用裸导入，无法可靠通过正常包入口消费；改为包/独立入口兼容，原14项测试回归、新7项观察器测试通过。源端复验已具备复用原04/13同源分轨的诊断入口，但本轮源端NOT_RUN。
- 可执行经验：在现有源绑定的分轨任务scratch释放前消费混音及音色诊断，避免为同一证据重复分轨；固定完整非重叠帧组，记录全部时间支持、F0缺失、尾部未覆盖及不可评分分母；只在精确源/时钟/角色哈希一致时比较。独立模块须实际通过正常包导入和旧入口回归测试。
- 范围及限制：仅本地适配器测试，真实源执行、源端完整集成和独立自然歌唱参考仍待验证。固定6帧、128样本匹配容差为实验配方而非通用最优。SwiftF0预测不是音高真值；相对时钟是标称时刻，非滤波器依赖区间。混音投影仅波形扰动，不等于音色质量收益。
- 原始证据：[本地结果](../v02/r3.1/ACOUSTIC-REFERENCE-LOCAL-RESULT.json)、[源执行任务书](../v02/r3.1/ACOUSTIC-REFERENCE-EXECUTION.md)。


## X33/X35/X36/X37 真实 E08-04/13 证据后继

- X33：实际4片段重构相对RMS3.14%–9.65%，局部最高18.98%；3/4残差能量72.11%–93.58%集中于150Hz以下，第4在150–500Hz占63.51%。三校正路线均闭合混音但改变估计角色，04低活动等分改变人声相对RMS20.18%。继续NO_CHANGE，低频残差是定向诊断线索，不是源身份或分轨正确性。
- X35：固定80组实际角色测量中16组满足输入并返回诊断，16/40估计人声、0/40估计伴奏；64组因缺失/无效F0保留未知。多帧包络仍为条件候选；未证明真实高音共振准确性或音色收益。
- X36：16组实际候选均有半段差异及96/96留一预测得分（96/480计划帧位置）。人声半段差异中位数按3有效片段0.449–0.720，留一预测0.621–0.914；无独立稳定性及F0真值。继续报告条件分母、不将低误差或敏感度转为置信度，不把伴奏不可评分当身份判断。
- X37：同一正常反向SSH源端任务EXIT0，四原片段及8角色哈希精确一致；7/7原适配器测试源端通过。一次CPU分轨模型加载、总31.919s、分轨28.544s、诊断CPU2.450s；33873346B临时文件释放，68464B收据回读一致。原执行阻塞对本次已解除，无网络调整。源端集成已实际见证，仍非独立准确性或生产资格。

[实际收据](../v02/r3.1/ACOUSTIC-REFERENCE-ACTUAL-RESULT.json) · [实际方法](../v02/r3.1/ACOUSTIC-REFERENCE-ACTUAL-METHOD.md)。历史记录不覆盖，37卡不增号。本次实际源端成功，但独立准确性及生产默认保持原门禁。


## X21/X28/X35/X37 真实互补音色覆盖后继

- X21：真实同源480帧双阶LPC均返回描述，462帧有一致极点；估计伴奏223/240帧、523候选，人声239/240帧、715候选。不可用一致性判定声源身份、真实共振或音素。严格区分1024样本局部支持与2048样本倒谱支持。
- X28：复用原倒谱和双阶LPC，可为64个未知谐波组的384帧提供独立于F0的描述，268个缺失F0帧两路线均返回；保留原未知状态和测量类型。非语义或准确率提升。原始收据852490B，优先按实际SAP缺口选择、用已有紧凑合同，不默认发送全量系数。
- X35：原16/80多帧谐波诊断及64未知组逐对象精确复现。F0独立倒谱/LPC互补并不增加谐波组覆盖，也不验证包络或共振准确率。无需为通用频谱描述补做F0；仅实际声学需求触发该条件路线。
- X37：同一次分轨复用原诊断及480帧两种工具，4原片段/8角色及mono哈希和原诊断精确一致；6新+7回归测试源端通过。实际32.475s，诊断CPU3.055s，33873346B scratch释放；原始收据从68464B到852490B（+784026B），保留细粒度结果但下游须按需提取。

[实际收据](../v02/r3.1/TIMBRE-COMPLEMENT-ACTUAL-RESULT.json) · [方法](../v02/r3.1/TIMBRE-COMPLEMENT-METHOD.md)。37卡不增号，原谐波未知与原默认不变。


## X28/X31/X35/X37 互补音色按需消费后继

- X28：两首实际timbre缺口触发原64未知谐波组的384帧互补选择；每帧2倒谱RMS、4固定频点、1高频能量比例，2688新标量，985原卡保留。固定频点并非共振，未独立评价选择最优或音乐质量。
- X31：3673选定标量全部通过原compact编译、无损回读及返回回放；同内容完整909493B→298456B（67.18%缩减），原106525B增加191931B。完整852490B原诊断收据保留，选择不等于无损压缩全量原收据；无provider token/质量结论。
- X35：仅原64个谐波未知组补充F0独立描述，保留原未知及既有谐波证据；不补造F0或将4固定频点作为共振峰。
- X37：本轮直接消费原实际收据和原compact，不重解码、分轨或推理；CPU0.4595s，10/10测试（5新5回归），4负例拒绝；两首各低于256KiB。源、角色、PCM、片段及新请求绑定精确，旧返回不重绑。

[实际收据](../v02/r3.1/TIMBRE-CONSUME-ACTUAL-RESULT.json) · [方法](../v02/r3.1/TIMBRE-CONSUME-METHOD.md)。37卡不增号，原未知与默认不变。后续优先真实自然发音参考与低频声源问题，避免重复分轨或纯接口扩展。


## X23/X24/X33/X37 保留教育多轨参考实际后继

- X23：本轮检索已有源端参考，30持续元音录音与历史构造对齐不具自然音素时间标注；所检查保留资产未找到自然音素独立时间真值。继续阻断自然音素准确率声明，不使用模型自标注代替参考；优先合法独立自然歌唱参考准入。
- X24：同一历史暴露教育多轨片段实际解码5轨，重用于分轨参考而非校准元音分类器。真实声轨标签可作为限定参考，但许可限教育用途、单片段且已暴露，不能升级为独立泛化资格或训练/生产资产。
- X33：真实教育多轨参考：加性混音与原参考闭合约2.57e-8，独立编码混音差6.47%，后者仅描述性差异。三校正消除2.64%混音残差但联合角色RMS只改善0.21%–0.56%；均分/TF功率稍增人声误差，保留人声不改善人声。0–150Hz人声相对误差96.59%但该频带仅0.128%参考能量，伴奏该带78.15%能量且原误差2.90%。评价同时保留参考加性一致性、实际分轨误差及频带能量分母，拒绝仅用混音闭合/归一化低频误差决定采用。
- X37：复用原CPU分轨worker一次加载、2个相关输入，14.615s wall，诊断2.047s CPU，14402747B临时文件释放、16585B收据精确回读。6新测试源端通过。原E08固定20未变；不重复同一已暴露参考调参。

[实际收据](../v02/r3.1/EDUCATIONAL-STEM-REFERENCE-ACTUAL-RESULT.json) · [方法](../v02/r3.1/EDUCATIONAL-STEM-REFERENCE-METHOD.md)。37卡不增号；独立参考资格、许可及默认策略不变。


## X20/X23/X24/X37 自然音素参考及边界评价后继

- X23：新增严格HTK 100ns时间区间及一对一边界评分工具。实际回放历史24构造序列96边界，64ms容差逐帧91TP/72FP/5FN、HSMM83/13/13、等长54/42/42；128ms HSMM88/8/8。只报告匹配误差会掩盖误检漏检；区分无标签边界和给定音素序列条件对齐。PJS官方音频与人工v2重标均CC BY-SA4.0，已锁100标签树及12候选；尚无新语料/独立自然真值。
- X24：PJS优先候选仅元数据准入，第三方人工标注自述需验配，单语料歌手组DEV，不将4保留歌曲当跨歌手独立评价；GTSinger NC-SA及额外条款、NUS研究用途、Jingju NC、SingStyle111论文许可非语料许可，暂缓。必须单独授权有界获取。
- X20：无标签边界匹配按最大一对一匹配数再最小时间误差，保留FP/FN、原始相同标签连续区间；历史构造回放逐帧额外72误检而旧ordinal只覆盖少数案例。边界定位不等于音素、音符或技巧识别。
- X37：9项新增源端单测及历史精确收据回放EXIT0，36389B收据同任务SHA和大小回读一致，CPU约0.0021s，无新音频/模型/GPU/provider/PCM。既有经验不增号；后续直接实际自然参考而非再调构造阈值。

[实际回放](../v02/r3.1/NATURAL-BOUNDARY-REPLAY-RESULT.json) · [参考计划](../v02/r3.1/NATURAL-PHONE-REFERENCE-PLAN.json)。37卡不增号，原自然音素与生产门禁保留。


## X20/X23/X37 自然边界评价入口及精确覆盖后继

- X20：将现有起音候选接入HTK参考一对一评分的评价入口，25/50/100ms固定容差，16k样本/100ns标注及等分有理数使用精确共同整数时钟。所有标注内部边界保留在主分母，单独报告探测支持外边界和标注外预测；标签对统计仅参考匹配，不是音素分类。
- X23：本地7项时钟、覆盖、拒绝及重采样适配测试通过，默认真实起音检测和PJS音频配对尚未执行。等长基线使用人工参考区间数及覆盖范围，必须与盲声学检测区别，不将参考序列用于盲检测。不增加构造阈值研究；PJS获取权限仍待明确。
- X37：源端只读检查 job_01M9F3DHDR007E4K89HY8EK572 EXIT255，反向SSH banner exchange timeout；这是本次连接失败，不是算法错误或持久主机故障。隔离环境7/7，实际测试的新模块/测试及两个历史依赖Git Blob精确匹配。保留原网络架构，无源端实测、GPU、provider或新音频。

[本地测试收据](../v02/r3.1/NATURAL-BOUNDARY-CONSUMER-LOCAL-RESULT.json) · [方法](../v02/r3.1/NATURAL-BOUNDARY-CONSUMER-METHOD.md)。37卡不增号；实际自然语料验证与授权未完成。


## X20/X23/X24/X37 PJS 授权真实自然歌唱评价后继

- X20：PJS自然歌唱实际10首733人工参考边界。现有盲起音149候选，50ms 79TP/70FP/654FN，F1 17.91%、召回10.78%、匹配MAE14.43ms。100ms召回仅11.60%。不能用较低匹配MAE证明完整边界能力；起音保留为声学候选，不当作音素检测。等长对照使用人工区间数/范围，条件任务独立。
- X23：实际12对PJS、严格10首评分，2首051/091仅最终标注端点分别超4及200/3个100ns tick，均小于48k单样本，无间隙/重叠/非正区间。保留拒绝与原始时钟，另立仅端点量化调和合同再验证，不静默裁剪或移动内部边界。优先真实自然转换测量及条件对齐，不复用构造准确率作自然真值。
- X24：Owner授权350MB、12首、CPU、研发限定。PJS官方v1.1和第三方人工v2均CC BY-SA4.0，下载body275217584B，12对SHA及标签Blob验证、临时ZIP删除，仅私有保留25900713B。第三方自述人工标注仍未独立审定；单歌手组、同语料heldout已出分，不升格跨歌手独立资格或生产数据。无训练/分发/Gemini。
- X37：正常反向SSH源端实际EXIT0，16原测试通过，7个原隔离测试新增源端记录。soundfile缺失，复用scipy.io.wavfile无需安装。实际评价CPU1.171s，258528B结果与5119B manifest独立回读哈希匹配，12对音频/标注再核验。下载不超过授权，保留失败；205源端+21隔离=226不同测试。

[实际收据](../v02/r3.1/PJS-NATURAL-BOUNDARY-ACTUAL-RESULT.json) · [方法](../v02/r3.1/PJS-NATURAL-BOUNDARY-ACTUAL-METHOD.md)。37卡不增号；原失败、许可、独立及生产门禁保留。


## X38 · 目标驱动声学处理及实际渲染

- 实际发现：真实渲染转向：当前FFmpeg Rubber Band +50c纯音控制失败，两formant模式约+17c目标偏差；重采样+atempo控制近0c偏差，±50c FFT门槛通过。PJS三DEV已知+50c注入后逆向校正，配对模型中位绝对误差50.47/49.72/50.77→1.71/1.86/1.49c，三个私有WAV实际生成；仍损失419/347/281样本，非精确时长。5通过、1预期失败。
- 可执行经验：分析须服务目标明确的处理：先指定编辑目标及约束，再利用已有测量、渲染和客观/听感评价，保留原音频、精确配方、失败路线和可回滚输出。独立控制门槛不能被真实信号自参照结果替代；不以低F0误差证明音色、音质或自然性。无明确目标不自动吸附十二平均律。
- 范围及限制：同处理族注入/逆向全局偏差，单语料歌手DEV三首，真实原唱F0来自同一模型，非独立真值；未完成局部修音、时长锚点、共振峰保留、听感或生产资格。PJS仅授权私有研发，不分发、不训练、不Gemini。方向提案非正式DAG激活。
- [实际收据](../v02/r3.1/PITCH-RENDER-ACTUAL-RESULT.json) · [处理方向提案](../v02/r3.1/ACOUSTIC-PROCESSING-DIRECTION-PROPOSAL.md)。
