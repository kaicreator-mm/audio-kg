# R4.1 Task DAG — candidate (frontier increment)

22 nodes / 42 edges, 19 P0 / 3 P1; 27 capability work items (22 required, 5 optional), two mandatory frontier research lanes. No runtime authority or activation.

| ID | Priority | Depends | Task | Acceptance |
|---|---|---|---|---|
| A00 | P0 | — | 继承与限定激活 | 核对 R4/R3.1 历史及 PR400 exact 集成；独立接受本增量、Owner 激活、native mapping/readback；不豁免未结门禁或授予新素材权利 |
| A01 | P0 | A00 | 研究和能力缺口对账 | 逐项核定 ALGORITHM-SUPPLEMENT.json，论文/工具实际来源、版本/代码/权重/数据许可、已有入口/测试/证据/消费者；每项 REUSE/ADAPT/NEW/REJECT/DEFER/NOT_AVAILABLE，未证实不冒充缺失；按能力族增量锁定；成熟技术必须先调查可用成熟实现（项目内、上游库、插件/CLI/模型），记录可复用性/接口/平台/许可/维护与性能；只有已证实缺口才自研，F01 复用同一记录而非另建论文库 |
| A02 | P0 | A00 | ACU 最小合同与复用边界 | 能力 ID/版本、typed artifact/clock、参数及单位、输入/权限/证据、实现/评价/结果/资源/旁路；复用原 registry/runner/experience；不建第二套基础设施 |
| A03 | P0 | A01, A02 | 纵切 ACU 原型 | 既有 WSOLA/atempo 作为同一能力的两个候选，用现有正负证据完成一次 discovery→describe→plan→受限执行或历史回读→evaluate；真实权限/引用分离，拒绝跨路线复用，默认 NO_CHANGE；仅构建最小公共适配 |
| A04 | P0 | A00 | 独立评价材料与准入 | 先确定合法权限、数据隔离、成熟基线与独立自然参考/盲听方案；保留固定20 B5及 PJS heldout，未授权不得解封或获取新素材；按能力族锁定指标、阈值、预算、最小分母、失败条件和性能目标，缺资源显式 BLOCKED |
| F01 | P0 | A01 | 前沿研究筛选与能力缺口映射 | 沿用 A01 统一候选记录，核定真实论文/算法/代码/权重/数据版本与许可、可复现性和实际专业需求；按收益、风险、成熟基线、硬件成本选择并冻结每族研究切片。至少自然修音 B01、音乐音源恢复 C03 两条核心研究线各选择一个可执行关键方法；无可行候选则显式 HOLD 或另行独立审定调整，不以论文数量或检索完成替代 |
| F02 | P0 | F01, A03 | 前沿算法解构、实现与特化适配 | 逐切片拆出可复用的核心方法，优先采用作者实现或可靠实现、合法权重；无可用实现且有实际收益才实现关键算法。明确复现/适配/重新实现的差异、接口、理论与实际测试、运行成本；产出可运行信号处理或目标推断实现及测试；未验证训练/下载/模型不得擅自执行 |
| F03 | P0 | F02, A04 | 前沿方法与成熟基线实际配对评价 | 同源原样旁路、合格成熟实现、前沿实现的预注册配对实验；按能力族固定分母与独立参考、实际渲染、质量/听感/成本/适用边界；记录不劣约束、失败及退出，不强求前沿胜出；模型/目标推断必须经过实际渲染消费链评价，不以模型分数替代音频 |
| F04 | P0 | F03 | 有价值研究成果 ACU 化及资格登记 | 对独立合格且有实际价值的研究切片注册可消费 ACU/implementation、版本、许可、测试、参数、适用条件、限制与经验；其余记录明确拒绝/失败/阻塞及原因。两条必需核心研究线各有实际实现及对照证据，不能仅分析；无可执行或无证据则 HOLD；无提升允许保留成熟实现、负结果或非采用裁决，不放松原功能资格。F04 不授予产品运行权限 |
| F05 | P1 | F01, A04 | 高潜力前沿探索 | 按需探索风格保持歌唱编辑、生成式恢复、可微 DSP/智能参数等，不复制已有 F02/F03 或 D01；明确限定实验预算、合法来源、保真与安全约束；有可验证核心收益时通过独立变更准入 F01–F04，不阻塞无关 P0 |
| B01 | P0 | A03, A04 | 专业音高能力族 | 补自然音符目标、偏差/漂移、局部/整体变调、颤音/滑音/辅音保护；优先成熟适配与已有 TD-PSOLA，评价候选 Signalsmith/Rubber Band/phase vocoder；按原子能力逐项实际渲染、对照、限定资格及经验；成熟实现优先封装/特化适配；前沿候选按 F01–F04 对应切片消费（非全部 F 任务结束后才开始），保留成熟基线独立推进 |
| B02 | P0 | A03, A04, B01 | 专业共振峰与音色族 | 补独立 formant 控制、source-filter 重建、变调伪影和身份/语音保持；核定 WORLD/LPC/倒谱等候选；消费限定 B01 输出，不把谱包络代理当共振峰真值；成熟实现优先封装/特化适配；前沿候选按 F01–F04 对应切片消费（非全部 F 任务结束后才开始），保留成熟基线独立推进 |
| B03 | P0 | A03, A04 | 专业时序能力族 | 补多音符局部时间拉伸、音素/瞬态保护、时钟组合；WSOLA/atempo 实证基础与成熟 stretch/phase vocoder 候选；保留 X47 FAIL 和 X48 基线风险；成熟实现优先封装/特化适配；前沿候选按 F01–F04 对应切片消费（非全部 F 任务结束后才开始），保留成熟基线独立推进 |
| C01 | P0 | A03, A04 | 专业人声 EQ/动态能力族 | 参数 EQ/动态 EQ、压缩/多频段、de-ess、前瞻/真峰值限制、爆破音和呼吸处理；FFmpeg/Pedalboard/LSP/Faust 等许可核定后适配；真实信号、增益/响度匹配、参数和回退；成熟实现优先封装/特化适配；前沿候选按 F01–F04 对应切片消费（非全部 F 任务结束后才开始），保留成熟基线独立推进 |
| C02 | P0 | A03, A04 | 专业诊断与修复能力族 | 未知缺陷诊断、噪声/非平稳噪声、削波、爆音、局部频谱修补；Wiener/频谱抑制/插值/时频 inpainting 等、DeepFilterNet 限音乐资格；自动检测单独评价，保留干净旁路与失败；成熟实现优先封装/特化适配；前沿候选按 F01–F04 对应切片消费（非全部 F 任务结束后才开始），保留成熟基线独立推进 |
| C03 | P0 | A03, A04, C02 | 专业干声与分轨后恢复族 | 复用 MSS，补真实去混响、泄漏估计与抑制、MSR 处理；核定 WPE/Restore-Separate-Restore/BandSplit-RoFormer/HiFi++；独立干声参考或 NOT_ASSESSED、separation-only 对照及实际收益，不训练默认不调用 GPU；成熟实现优先封装/特化适配；前沿候选按 F01–F04 对应切片消费（非全部 F 任务结束后才开始），保留成熟基线独立推进 |
| C04 | P1 | C01, C02 | 空间/谐波/参考音色补充 | 卷积/FDN、谐波饱和、参考 EQ、Mid-Side/相位；仅已证实需求驱动，逐项有处置，常用 P0 不等待无关 P1；完整母带仍属 R5 |
| D01 | P1 | B02, B03 | 研究型歌唱编辑及神经 DSP | 原 R4 研究型歌唱编辑及神经 DSP 的专业能力需求与可选消费，消费 F05/F01–F04 已有证据，不重复前沿实现/评估。未选明确理由；无参考修音及真实音源恢复核心需求归 B01/C03+F01–F04，不得降级至 P1。无新训练权利 |
| D02 | P0 | B01, B02, B03, C01, C02, C03, F04 | 累计专业质量资格 | 分族独立实际参考、同源旁路/成熟基线/候选、盲听及自然音高/共振峰/辅音/真实修复、资源证据；只承认实际通过的 scope；保留所有失败、固定评价分母；未过的核心义务显式 HOLD 而非关闭；同时核对 F01–F04 核心两线实际成果、适用边界及独立处置，不能用论文清单或成熟路线替代前沿实证 |
| E01 | P0 | A03 | SDK/CLI/MCP 渐进发现与消费 | 复用同一 ACU 合同和 runner；有限 search/describe/check/plan/execute/evaluate 接口，引用音频不传 PCM，SDK/CLI/MCP 合同一致；真实 Agent/本地调用、异常/权限/资源测试；不全量暴露 DSP 函数 |
| E02 | P0 | D02, E01 | 组合、全歌与工业运行验证 | 以合格能力构建非破坏性任务 DAG，实际全歌/长短/单声道立体声及授权批次按范围验证，连续时钟/延迟/真峰值/质量/性能/回收、盲听和成熟基线；无通用最优，失败回退，不把单项通过推成组合通过 |
| Z01 | P0 | E02 | 累计交付与 R5 逐项准入 | 核对每个 P0 必需功能及实际独立资格、R4 原义务和未结 P1 处置、ACU 注册/经验/消费映射；签发具体 scope 或 HOLD，禁止笼统工业级/全 R5 激活；R5 可在相应消费者独立满足资格及激活后分项消费，不等无关 P1；F01–F04 核心研发义务及实际研究转化账本闭环，未达门槛保留 HOLD，F05 独立处置 |

Mature implementation first; search and adapt before new code. F01–F04 required core research transfer; F05 optional. Per-family slices run in parallel with mature work, F03 consumes available same-slice mature baseline, F04 receipt required before frontier adoption, D02 consumes aggregate F04. See FRONTIER-TRANSFER.md for exact scoped dispatch semantics and avoiding cycles. ALGORITHM-SUPPLEMENT.json retains 27 work items. Full core exit Z01; unmet P0 HOLD. Original R4/R5/R6 frozen DAGs unchanged pending independent acceptance/activation. No new rights.
