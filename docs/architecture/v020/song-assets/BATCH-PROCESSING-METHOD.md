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

## 执行交接与环境故障恢复（剩余四首实际准备）

执行准备、独立准入、当前资源、主机连通性和实际运行结果是五个不同的状态，不能用其中一个代替其他状态。此次实际读取 #236，截至 #7436834590 尚无剩余四首的正式累计准入；原生运行候选仍为 #7436725526 固定的 A/B 两批，代码和输入不变。实际主机读回 job job_01M92XVH5300P6RA93N6P3CHN1 EXIT0：V100 0MiB/0%，原生 checkout 7f8ca05，当前集成提交尚不在该 checkout 中。GPU 空闲仅为瞬时资源观察，不是执行许可。

集成验证应使用独立的精确 Git checkout（当前软件验证目标 ddaebaa64e7b8d7eda9cdfac1139f33c552751cc / 3b16f17da9b3dfe1f9730dc0404d22ea8e5ff60d），不能覆盖已固定原生 checkout、历史观测及收据。GitHub compare 实际显示该版本相对原生 7f8ca05 为24个后继提交、0 behind；代码来源可追溯，但这不代表完整版本已实测。隔离检出 job job_01M92XWMXD0056BPXQ3Q75GFGM TIMED_OUT/143、无输出；两次轻量状态检查 job job_01M92XYXK50063SMPXFZN29APT 和 job_01M92Y0CVS006TN4RAMHJKQRTT EXIT255，均为 SSH banner exchange timeout。未确认远程检出目录状态，未进入集成测试；不能把连接或拉取失败记作模型/分析失败。未启动新GPU推理，未改动已固定的两组准入对象。恢复时先查原生 checkout 和隔离检出目录的实际状态；如不完整，保留原记录，使用新隔离目录或在明确安全时恢复，不自动删除文件，不重拉大模型。核对精确 HEAD/TREE 及干净状态后，仅运行受影响 SAP/语义集成测试及实际历史回读；不再运行已结束的综合音乐模型实验。新软件验证与旧原生准入分别记录，不因新增非原生文档和语义模块反复申请同一运行资格。

交接顺序：先取得 #7436725526 对应的一次累计独立裁决，逐批 A/B 验证真实授权及源、config、plan、原生代码；恢复主机访问后核对现场资源，符合守卫才按原生 max2 串行执行。保留每批实际终态；成功批立即进入 CPU 后继和语义任务生成，另批失败或不可运行不阻塞该批合法有效资产。没有合格裁决或主机不可达即明确停止该路径；不以持续新增文档、虚构收据或重复验证当作进度。

## 实际集成恢复结果：精确运行代码范围，不夸大完整仓库资格

此前SSH超时后的远程读回 job job_01M92YAPRN00CKCPBB99SZAR1H EXIT0：访问恢复，旧隔离检出仍为7f8ca05，目标新commit对象未见，GPU当时5813MiB/5%（不占用、不干预）。不再依赖远程完整fetch，使用已冻结原生HEAD/TREE的独立git archive基线；job job_01M92YC9PZ00EMDHNHJCFSNTDE EXIT0，约79MB。GitHub compare 7f8ca05→ddaebaa 的SAP顶层运行/测试变更全部20个文件分别从精确目标commit读取，按git blob SHA校验写入独立目录，原native checkout未修改。文件批次 jobs job_01M92YDHMT006Y6B4DHWXB7M8K / job_01M92YE6MW00WHNAVJT4SC56WE / job_01M92YEW1X00T0STJ3WA0GD3AP / job_01M92YFW0S00EVDSSGQVFPQRMA / job_01M92YGNSK00F63RJ5ETGN7ZTE / job_01M92YHD0J004DZ3SQCV4DVTQR 均EXIT0，20/20精确blob。首次尝试一次调用过多文件触及工具调用上限，分成上述有界批次完成；非运行或模型失败。

实际CPU验证 job job_01M92YJNVD00MJ405AWF86JH1S EXIT0：33个SAP Python文件AST通过，10个核心模块从独立运行目录正确导入；全部29个SAP unittest通过（25.522s）。复用此前已验证的verify_gemini_batch.py精确blob b40f8d2defef783442a3780b3e8f4b55fca59bdd，实际历史G01/G02 KG返回验证2/2，单首缺失及错误返回时保留另一首，fresh本地任务2/2 pending，3项负例拒绝，历史源密封、返回、清单pin不变。使用CPU专用环境，无其他增量模块PYTHONPATH，不启动GPU模型。实际验证目录 integrated-runtime-slice-ddaebaa-v2。此证据是当前SAP运行/测试代码范围集成（基线未改变依赖与冻结合同）；并非整个仓库最新HEAD/TREE clean checkout，不宣称全仓库集成、发布或新四首运行通过。文档和历史研究脚本不是这次SAP运行代码范围。原两组运行候选及独立准入对象仍保持不变。下一步取得真实A/B累计裁决并按现场资源执行；不再重复已完成的29项测试或两首Gemini任务，除非实际影响其执行路径。
