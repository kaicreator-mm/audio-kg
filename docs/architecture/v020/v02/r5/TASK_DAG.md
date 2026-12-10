# V02-R5 — 专业声学处理系统

冻结候选，待独立审核/激活；参见 [共同 Product/L2 与继承合同](../R4-R5-R6-ROADMAP.md)。11 nodes / 13 internal edges. No runtime authority.

Entry predicates: R4 individual capability scoped qualification for each B01–B04 consumer; no waiting on unrelated P1; R3.1 baseline reuse and inherited gates.

| ID | Priority | Dependencies | Task | Acceptance |
|---|---|---|---|---|
| A00 | P0 | — | 增量激活 | R4核心资格按消费者逐项满足；R3.1 旧义务不豁免；独立 exact review |
| A01 | P0 | A00 | 专业处理合同与能力消费矩阵 | 复用既有 runner/registry/analysis，用户目标、素材权利、非破坏性版本和范围；不建平行基础设施 |
| B01 | P0 | A01 | Melodyne-like 人声编辑 | 消费 R4 B01/B02/B03 独立资格；音符级修音/时序/共振峰、保留原音 |
| B02 | P0 | A01 | RX-like 修复 | 消费 R4 C02/C03 资格；先诊断后最小修复，分轨后干声恢复，输出残余问题 |
| B03 | P0 | A01 | Nectar-like 人声制作 | 消费 R4 C01，C04 可选合格能力；EQ、动态、齿音、声场，参数可编辑 |
| B04 | P0 | A01 | Ozone-like 混音与母带 | 复用现有混音、响度及 R4 合格效果器；分轨平衡、参考匹配、响度/true peak；专用缺口另审，不扩张R4 |
| C01 | P0 | B01, B02, B03, B04 | 按任务组合处理链及非破坏性渲染 | 不同场景可独立交付；可试听/可回退、输出音频+recipe+局部编辑映射，不盲目全链执行 |
| C02 | P1 | A01 | Gemini 可选制作建议与反馈 | 复用 R2 交换；历史返回仅回放；新调用另准；结构化建议经本地校验，不阻断本地可用输出 |
| D01 | P0 | C01 | 实际歌曲配对评价 | 小批真实人声/分轨/完整混音，后续按已获准每轮20首，响度匹配盲听、技术指标与回归，保留无处理候选 |
| D02 | P0 | D01 | 专业处理能力与经验登记 | 实际输出、参数、成本、失败、用户可用性；现有 SAP/KG 仅作引用不污染 canonical |
| Z01 | P0 | D02 | R5核心累计独立验收 | 四类引擎各自限定资格及集成；C02 未授权则明确 NOT_RUN，不冒充协同完成；旧 R2/R3 gate 保留 |

Core Z01 does not close unaccepted optional tasks or historical obligations; every P1 must have explicit disposition before full scope closure. Cross-version edges are entry predicates validated at consumer admission; no static feedback cycles. Actual iterations use separately bounded run IDs.
