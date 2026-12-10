# V02-R4 — 新增声乐处理算法与工具

冻结候选，待独立审核/激活；参见 [共同 Product/L2 与继承合同](../R4-R5-R6-ROADMAP.md)。13 nodes / 18 internal edges. No runtime authority.

Entry predicates: R3.1 scoped design acceptance/activation inherited (not repeated); relevant implementation exact integration or authorized independently qualified slice required; see [continuity checkpoint](../R3.1-CONTINUITY-RECOVERY.md).

| ID | Priority | Dependencies | Task | Acceptance |
|---|---|---|---|---|
| A00 | P0 | — | 继承门禁及增量激活 | 继承 R3.1 已接受设计及限定激活；核对相关实现累计独立验收和 exact 集成/经准入的限定消费切片；不关闭旧义务 |
| A01 | P0 | A00 | 新增处理缺口与现有能力核对 | 对每项定位实际入口、测试、证据、许可、消费者；已有能力 REUSE，部分能力 DELTA，缺失 NEW；未证实不称缺失；以 PR387 最新精确实现及 X38 为起点，不能将已有 DEV 渲染认定为 NEW |
| A02 | P0 | A01 | 最小处理合同与评价夹具 | 复用 PCM/clock/registry/runner；非破坏性输入输出、编辑映射、参数单位、延迟、旁路、失败回退；预先锁定评价及权限 |
| B01 | P0 | A02 | 自然音高修正与变调 | 音符级 F0 目标及漂移修正，TD-PSOLA/Signalsmith/Rubber Band 候选；保持颤音滑音及非浊音；真实渲染；复用 R3.1 已有 global pitch renderer/evaluator/tests/三首DEV实际WAV证据，补局部自然修音、时钟/音色/表现力缺口，保留 Rubber Band 负结果 |
| B02 | P0 | B01 | 共振峰保护与音色重建 | 复用原有谱包络证据，新增 WORLD/谱包络补偿或适配；身份和语言保持，变调伪影评价 |
| B03 | P0 | A02 | 演唱时间与局部节奏编辑 | WSOLA/phase vocoder/Signalsmith 候选；消费原对齐证据，时长、辅音瞬态及局部映射验证 |
| C01 | P0 | A02 | 人声音色和动态实际处理 | EQ、动态 EQ、压缩、限制、齿音、爆破音、呼吸声选择性处理；仅缺口封装成熟 DSP，旁路及响度匹配 |
| C02 | P0 | A02 | 人声修复 | 降噪、去削波、爆音、局部频谱修补；非破坏性修复、真实退化与 clean reference；不默认增强 |
| C03 | P0 | C02 | 干声恢复与分轨后修复 | 复用既有 MSS；仅新增 MSR/去混响/泄漏抑制实际收益缺口；对照 separation-only，估计干声非真实原始录音 |
| C04 | P1 | C01, C02 | 人声空间、谐波与参考音色 | 卷积/FDN、饱和、参考 EQ、声场及相位；只消费明确的 vocal production 需求，避免完整母带系统提前建设 |
| D01 | P1 | B02, B03 | 研究型局部歌唱编辑 | 参考无参考修音、演唱技巧转换、变调伪影恢复、局部编辑、神经 DSP；确认来源/许可/实现可得性及实际收益，按需试验，不训练不默认调用 GPU/LLM |
| D02 | P0 | B02, B03, C01, C02, C03 | 核心独立能力资格与真实音频交付 | 同源旁路/成熟基线/候选，单元+合成+独立真实+盲听，保留负结果；按模块资格，不等待 P1 |
| Z01 | P0 | D02 | R4核心增量交付 | 核心能力独立验收、复用/新增对账、经验记录、R5 消费合同；C04/D01 未结以显式独立裁决保留，不以核心交付关闭 |

Core Z01 does not close unaccepted optional tasks or historical obligations; every P1 must have explicit disposition before full scope closure. Cross-version edges are entry predicates validated at consumer admission; no static feedback cycles. Actual iterations use separately bounded run IDs.
