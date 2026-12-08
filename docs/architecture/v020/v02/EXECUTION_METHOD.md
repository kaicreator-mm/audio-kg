# 执行方法：双向生产 + 有界进化

继承 R8.2 [双向合同](../sap-v2/R82-V02-ALTERNATING-FEEDBACK-OPTIMIZATION.md) 及 [一次完成一轮](../sap-v2/R82-ONE-CYCLE-EXECUTION-CADENCE.md)。一个版本中的每个批次为独立固定20成员，原生最多4首仅调度单位。主力方案、至少一个有实质不同工具/算法/组合的挑战者、同源/时钟/目标、代表子集选择规则、指标、资源及失败规则先固化。候选未执行不能称比较完成。

1. 源及权限登记：本地MM源及历史排除/新组，源hash、原生时钟、recipe、精确实现、模型/提示词、每阶段资源与实际保留位置。B5不参与工程批次。
2. 同批实际执行：共享一次解码/重采样/等价特征；确定性工具先执行、授权语义异步并行、可选本地模型独立学习观测；不重复工具负责的确定性工作。子模块失败不抹去兄弟资产。原始返回保留本地、结构化组件校验，不泄露私有源、歌词或凭据到Git。
3. 双向反馈：实际逐维知识缺失与候选、工具/组合比较、失败、成本；生成优化卡。采用决策 ACCEPT_SCOPED/LIMITED/REJECT/NO_CHANGE/NOT_ASSESSED；有实质比较的NO_CHANGE可闭环。
4. 实施/实际复验：只重跑受影响阶段；独立算法/单元测试/真实同源测试；保留未影响资产与旧版本。新证据以不可变后继更新。
5. 知识消费和固化：Markdown/SQLite/query/播放及源证据回读，原始hash+当前后继hash；双向receipt含 music_delivery、tool_pipeline_evaluation、feedback_links、optimization_revalidation、next_batch_policy；记录算法、组合、来源、成本、适用范围与经验。下一轮仅当前轮退出后派发。

## 可靠运行
B02 源端持久job与不可变manifest，稳定job_id/attempt_id；SSH只用于控制，断连不应杀掉实际工作；保留实际日志和源端状态。每源/每阶段原子写/校验收据，状态分PENDING/RUNNING/DONE/FAILED/INTERRUPTED；lease/互斥、防重入、禁止已验证步骤重跑，未持久化尝试仍计预算；精确源码、源/输出hash、预算不一致fail-closed。恢复前先检查存活进程、lease、完整/半写产物；仅重试批准的缺失阶段，失败样本不替换。真实测试断连、进程终止、半写、重复启动、资源不足和恢复。不可在跳板 /tmp 保存唯一资产。E06历史12首18区间复用、一次丢失时钟重放与严格元数据错误证据为回归案例；E07已完成12首复用与8首后缀恢复，原错误回读保留，后继回读校验通过；B02通用恢复仍需验证。

## 一轮收据最低结构
batch_id / exact_head / tree / fixed_membership_pin / source_receipts / clock / recipe / tool+model+prompt version / scope / attempt / actual terminal / resource / independent_accuracy / professional coverage / music_delivery / tool_pipeline_evaluation / feedback_links / optimization_revalidation / next_batch_policy。工程成功、候选覆盖、独立正确性、业务价值及训练资格分别报告。

## 运行授权
原本地范围 #244/7493178647 延续；明确外部provider/Drive来源及关联、上传范围、数据保留、费用、权限后才运行。GPU仅具体预算和共享租约；不抢占其它项目。基于原现有音乐授权不推断训练或商业权。若关键能力不可执行，限定交付并明确阻塞；不虚报完成，不用空壳比较。设计者提出E08–E10有限计划，每批运行预算另核定；不因计划存在自动执行。

P2-02：D04规则映射可并行，综合语义/人声创作结论必须等B05/E10实际消费合格D02/D03输出；F03仅冻结候选及资格前置，F04参考冻结后F05另行精确准入，不提前暴露B5。
