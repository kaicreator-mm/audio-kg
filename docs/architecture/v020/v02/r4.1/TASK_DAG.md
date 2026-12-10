# R4.1 Task DAG — candidate

17 nodes / 33 edges, 15 P0 / 2 P1. 27 capability work items (22 required, 5 optional), not completed units. No runtime authority or activation.

| ID | Priority | Depends | Task | Acceptance |
|---|---|---|---|---|
| A00 | P0 | — | 继承与限定激活 | 核对 R4/R3.1 历史及 PR400 exact 集成；独立接受本增量、Owner 激活、native mapping/readback；不豁免未结门禁或授予新素材权利 |
| A01 | P0 | A00 | 研究和能力缺口对账 | 逐项核定 ALGORITHM-SUPPLEMENT.json，论文/工具实际来源、版本/代码/权重/数据许可、已有入口/测试/证据/消费者；每项 REUSE/ADAPT/NEW/REJECT/DEFER/NOT_AVAILABLE，未证实不冒充缺失；按能力族增量锁定 |
| A02 | P0 | A00 | ACU 最小合同与复用边界 | 能力 ID/版本、typed artifact/clock、参数及单位、输入/权限/证据、实现/评价/结果/资源/旁路；复用原 registry/runner/experience；不建第二套基础设施 |
| A03 | P0 | A01, A02 | 纵切 ACU 原型 | 既有 WSOLA/atempo 作为同一能力的两个候选，用现有正负证据完成一次 discovery→describe→plan→受限执行或历史回读→evaluate；真实权限/引用分离，拒绝跨路线复用，默认 NO_CHANGE；仅构建最小公共适配 |
| A04 | P0 | A00 | 独立评价材料与准入 | 先确定合法权限、数据隔离、成熟基线与独立自然参考/盲听方案；保留固定20 B5及 PJS heldout，未授权不得解封或获取新素材；按能力族锁定指标、阈值、预算、最小分母、失败条件和性能目标，缺资源显式 BLOCKED |
| B01 | P0 | A03, A04 | 专业音高能力族 | 补自然音符目标、偏差/漂移、局部/整体变调、颤音/滑音/辅音保护；优先成熟适配与已有 TD-PSOLA，评价候选 Signalsmith/Rubber Band/phase vocoder；按原子能力逐项实际渲染、对照、限定资格及经验 |
| B02 | P0 | A03, A04, B01 | 专业共振峰与音色族 | 补独立 formant 控制、source-filter 重建、变调伪影和身份/语音保持；核定 WORLD/LPC/倒谱等候选；消费限定 B01 输出，不把谱包络代理当共振峰真值 |
| B03 | P0 | A03, A04 | 专业时序能力族 | 补多音符局部时间拉伸、音素/瞬态保护、时钟组合；WSOLA/atempo 实证基础与成熟 stretch/phase vocoder 候选；保留 X47 FAIL 和 X48 基线风险 |
| C01 | P0 | A03, A04 | 专业人声 EQ/动态能力族 | 参数 EQ/动态 EQ、压缩/多频段、de-ess、前瞻/真峰值限制、爆破音和呼吸处理；FFmpeg/Pedalboard/LSP/Faust 等许可核定后适配；真实信号、增益/响度匹配、参数和回退 |
| C02 | P0 | A03, A04 | 专业诊断与修复能力族 | 未知缺陷诊断、噪声/非平稳噪声、削波、爆音、局部频谱修补；Wiener/频谱抑制/插值/时频 inpainting 等、DeepFilterNet 限音乐资格；自动检测单独评价，保留干净旁路与失败 |
| C03 | P0 | A03, A04, C02 | 专业干声与分轨后恢复族 | 复用 MSS，补真实去混响、泄漏估计与抑制、MSR 处理；核定 WPE/Restore-Separate-Restore/BandSplit-RoFormer/HiFi++；独立干声参考或 NOT_ASSESSED、separation-only 对照及实际收益，不训练默认不调用 GPU |
| C04 | P1 | C01, C02 | 空间/谐波/参考音色补充 | 卷积/FDN、谐波饱和、参考 EQ、Mid-Side/相位；仅已证实需求驱动，逐项有处置，常用 P0 不等待无关 P1；完整母带仍属 R5 |
| D01 | P1 | B02, B03 | 研究型歌唱编辑及神经 DSP | 原 R4 ProSing、无参考修音、SRF-SVB、MeloDISinger、pitch-shift restoration、SonicMaster、DDSP/dasp 逐项来源和许可核定；按必要收益选择实际候选，未选明确理由；不假定论文复现，不训练 |
| D02 | P0 | B01, B02, B03, C01, C02, C03 | 累计专业质量资格 | 分族独立实际参考、同源旁路/成熟基线/候选、盲听及自然音高/共振峰/辅音/真实修复、资源证据；只承认实际通过的 scope；保留所有失败、固定评价分母；未过的核心义务显式 HOLD 而非关闭 |
| E01 | P0 | A03 | SDK/CLI/MCP 渐进发现与消费 | 复用同一 ACU 合同和 runner；有限 search/describe/check/plan/execute/evaluate 接口，引用音频不传 PCM，SDK/CLI/MCP 合同一致；真实 Agent/本地调用、异常/权限/资源测试；不全量暴露 DSP 函数 |
| E02 | P0 | D02, E01 | 组合、全歌与工业运行验证 | 以合格能力构建非破坏性任务 DAG，实际全歌/长短/单声道立体声及授权批次按范围验证，连续时钟/延迟/真峰值/质量/性能/回收、盲听和成熟基线；无通用最优，失败回退，不把单项通过推成组合通过 |
| Z01 | P0 | E02 | 累计交付与 R5 逐项准入 | 核对每个 P0 必需功能及实际独立资格、R4 原义务和未结 P1 处置、ACU 注册/经验/消费映射；签发具体 scope 或 HOLD，禁止笼统工业级/全 R5 激活；R5 可在相应消费者独立满足资格及激活后分项消费，不等无关 P1 |

Each family task has machine-readable required units in ALGORITHM-SUPPLEMENT.json. Use bounded sub-dispatch and per-unit independent acceptance as work proceeds; completed unrelated P1 not required for scoped consumer handoff. Full core exit remains Z01; unmet P0 remains HOLD. Keep frozen R4 and R5/R6 DAGs unchanged pending exact independent acceptance and activation of affected Product/L2/Task DAG.
