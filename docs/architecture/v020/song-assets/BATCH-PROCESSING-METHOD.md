# Audio-KG 批量生产方法论：从实际结果积累经验

## 当前运行原则
沿用 EXP16–19、EXP26–28、EXP35–42。以真实交付物为中心，以精确歌曲身份和已封存输入为起点，保留候选边界。不建立新的数据库、任务服务或综合模型；Gemini+Drive 是当前辅助语义路线，原生专项模型仍负责实际音乐观测。原生 GPU 批次和 Gemini 语义批次是不同的资源/资格域：当前 live_alignment 仅允许每次精确两首；语义交换可将已经封存的独立任务按最多六首组织，20–50首后续验证拆成若干有限批次。该数量为当前工程默认上限，不是 Gemini 官方额度或已测吞吐。

## 可复用执行顺序

|阶段|输入、动作及可交付成果|经验及停止边界|
|---|---|---|
|1. 入库|按明确歌曲集合、来源记录、真实字节及SHA固定内容；已有精确本地文件优先复用|EXP26/27，源身份不匹配就停止，不替换曲目|
|2. 原生观测|在实际准入、资源守卫及共享租约下使用阶段式管线；保留原始阶段、失败、音轨与时间坐标|EXP30–36，成功阶段不因语义失败重跑；坐标资格另行校验|
|3. 证据准备|从可验证SAP生成证据摘要，保留原始观测、未知和冲突；选择相关知识根、必要闭包、反例与来源|EXP16–18/38，不能把知识或模型候选当歌曲事实|
|4. 批次交换|gemini_batch.prepare_batch 生成逐首独立任务及manifest；TASK.md字节固定，任务和知识profile哈希绑定；操作方按既有授权上传Drive并逐文件读回|EXP39，只有完整manifest才是可交付任务，未授权不发外部数据；不重复盲听或已有结果|
|5. 返回验证|gemini_batch.validate_batch 使用调用方独立持有的manifest SHA、选定源包/密封和实际下载文件；整批输入漂移阻断，单首返回缺失或无效分别标记|EXP35/39，不因一个返回错误丢弃其他通过结果，不虚构Provider运行；结构通过不是专业质量|
|6. 语义后继|对VALIDATED_CANDIDATE单独执行已有DriveReturnRunner及SAP后继封装；必要时按已验证EXP13复用稳定质量证据，保留实际重放耗时；实际查询与可播放回读|EXP11/13/37，完整保留原响应与上下文，不自动重绑或提升权利；原生结果不重跑|
|7. 反馈及经验|从真实输出定位数据、规则、知识、上下文、模型、流程问题；新发现优先补充或修订既有EXP；仅整改实际受影响资产，下一批验证|EXP41/42，不以经验数或审核次数为完成度；技术/知识/权利分离|

## 轻量实现（已在真实历史输入验证）
`gemini_batch.prepare_batch(destination,batch,sources,contract,guide_path)`，sources 为调用方明确提供的 alias -> (package path, exact seal) 映射。每项源内容唯一、1–6首、任务<=96KiB、清单<=16KiB校验、原64KiB返回限制不变。输出目录必须全新，不覆盖历史。调用方保存返回的manifest SHA256，按照既有Drive权限和上传/下载校验执行交换；此函数不连接Drive、调用LLM或进行原生推理。

`gemini_batch.validate_batch(batch_root,expected_manifest_sha,sources,results_root,contract)`，使用相同源集合，兼容已固定历史manifest；新manifest额外绑定TASK.md哈希。结果为逐首只读报告：VALIDATED_CANDIDATE、MISSING或REJECTED，成功项带原验证收据和计数；不更改manifest、输入、已验证响应或资产。返回缺失/不合格时下一次只请求该项，重新验证时已有实际有效返回可以复用；本入口不自动上传、重试或发布。整批清单/任务/源身份不合格应停止，不伪造已完成结果。报告的结构成功不能直接用作审美、生成或知识准入。现有DriveReturnRunner用于后续实际语义入包，不新增第二套生产路径。

新任务说明 [GEMINI-DRIVE-BATCH-TASK.md](GEMINI-DRIVE-BATCH-TASK.md) 将最近实际反馈进一步明确：Side/Mid与相关度不是声源位置或听感宽度真值；未渲染、未复测不能保证流媒体合规、无失真或艺术改善；网格跨度/中位/复制全局值不能混同；改编建议必须包含可核验的行动和前置。这些是下一批指导，不修改原任务、返回或冻结Schema，也不宣称新规则已在真实新歌曲验证。

## 实际验证及当前进度
job job_01M92XH6WH00X5X469MNNZWT31 EXIT0：使用真实 G01/G02 知识增强任务、两份原始 Gemini 返回和原几何 SAP；实际旧清单两份返回全部 VALIDATED_CANDIDATE，收据与原验证结果相同。仅复制真实G01至临时返回目录，报告1成功1缺失；再加入不合格空对象，报告1成功1拒绝，成功行完全一致。新本地试验批次2/2任务生成、2/2未返回状态；未发送Gemini、未制作新响应。错误manifest SHA、修改TASK.md、重复源内容三项拒绝。原清单/源seal/实际响应SHA保持不变。精确测试代码 blobs gemini_batch.py a891f4baf7eb1705635f86788c1639f1b7eb5cdb、verify_gemini_batch.py b40f8d2defef783442a3780b3e8f4b55fca59bdd、GEMINI-DRIVE-BATCH-TASK.md d93295a04db6d729915c4da3af02fe34b97d1db9。实际历史运行环境+增量代码，非最新完整集成checkout或新四首运行验收。

本轮资源及准入复核 job job_01M92XD0RJ00317H9Y0DWFBARK EXIT0：剩余四首A/B候选及准备收据哈希不变，V100当时0MiB/0%、四锁FREE、约163GiB可用。GitHub #236截至本轮初次读取尚未有剩余四首累计执行准入，因此未启动新GPU推理，不以空闲代替正式运行资格。A/B候选继续使用原有native HEAD/TREE/config和精确源范围；本次新增批次语义代码不改变已固定候选，待原生完成后使用新批次入口。首六首资产交付仍2/6，剩余四首均已完成来源、解码及加载器准备。无需重复G01/G02 Gemini任务。
