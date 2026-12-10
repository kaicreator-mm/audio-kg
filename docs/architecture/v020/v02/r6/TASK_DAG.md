# V02-R6 — LLM + formal-tools 混合智能与经验进化

冻结候选，待独立审核/激活；参见 [共同 Product/L2 与继承合同](../R4-R5-R6-ROADMAP.md)。14 nodes / 17 internal edges. No runtime authority.

Entry predicates: R5 actual scoped baseline for C01–C03; R4 capability qualification; formal-tools exact execution qualification and LLM admission when used.

| ID | Priority | Dependencies | Task | Acceptance |
|---|---|---|---|---|
| A00 | P0 | — | 增量激活及依赖资格 | R5 按场景有真实基线，R4能力已资格；formal-tools exact pin/操作 allowlist/本地实际验证，独立审定 |
| A01 | P0 | A00 | 统一混合智能决策合同 | LLM/KG/solver/optimizer/renderer/evaluator，类型化证据、约束、候选、receipt、预算、abstain |
| A02 | P0 | A01 | LLM provider及分层路由 | 复用 Gemini/既有交换与低成本模型；确定性优先，不强制额外 API，受控结构化输出 |
| A03 | P0 | A01 | formal-tools 消费适配 | 本地 CLI 优先；Z3+cvc5 限定 SMT，计划审核、source SHA/receipt，版本/许可/host pin；HiGHS LP 有条件 |
| A04 | P0 | A01 | 经验/KG 与数值优化适配 | 复用既有 KG/经验、连续数值搜索/多目标；形式化约束不冒充听感 |
| B01 | P0 | A02, A03, A04 | LLM 与求解器双向协作 | LLM 建模/选工具/候选；校验输入语义，求解/反例/冲突反馈；有界再规划与失败回退 |
| B02 | P0 | B01 | 混合模式路由与参数寻优 | M0确定性/M1经验/M2形式化/M3LLM/M4混合/M5限定研究；预算、不可行和原音候选 |
| C01 | P0 | B02 | 人声修音与时序实际决策 | 同源固定R5基线，真实音频渲染、语音及表现力保护 |
| C02 | P0 | B02 | 修复与人声制作实际决策 | 同源固定R5基线，真实修复、音质及伪影盲听 |
| C03 | P0 | B02 | 混音母带实际决策 | 同源固定R5基线，参考目标、响度匹配及质量/资源 |
| D01 | P0 | C01, C02, C03 | 混合智能贡献与错误归因 | 固定策略/KG/LLM/formal-tools/混合/完整有限消融，等预算配对独立测试、实际收益及成本 |
| E01 | P0 | D01 | 经验驱动进化 | E0-E6 证据→参数→边界→规则→组合→泛化→失效；候选规则验证、版本回滚，反馈到 R4/R5 |
| E02 | P1 | E01 | 跨项目及模型进化 | formal-tools 缺口按独立项目反馈、提示词与形式化模型反例修订；小模型训练仅另行授权 |
| Z01 | P0 | E01 | R6核心累计独立验收 | 验证混合决策收益及适用边界，不预设完整系统必胜；E02可后续独立裁决，不自动关闭 |

Core Z01 does not close unaccepted optional tasks or historical obligations; every P1 must have explicit disposition before full scope closure. Cross-version edges are entry predicates validated at consumer admission; no static feedback cycles. Actual iterations use separately bounded run IDs.

## formal-tools integration baseline
Read README, docs/INTEGRATION_V0.0.1.md, docs/releases/v0.0.1.md from formal-tools; observed main 926033e48ab2b0d919313b89f6738b665137f252 is a reference, not yet a qualified dependency. Documentation calls v0.0.1 release candidate, 36 scoped native probes are not 36 arbitrary adapters. Initially use typed Z3/cvc5 SMT and cross-check, on trusted host with actual native executors. HiGHS conditional continuous LP relaxation only, no exact mixed-integer or nonlinear guarantee, known bundle pin drift. Clingo/Soufflé/SHACL/Jena etc. only when actual operation and consumer qualified. CLI subprocess from Python preferred, SDK/MCP optional; no copied engines, no public service, no external redistribution assertion. Domain model correctness and approval belong to Audio-KG. LLM's natural-language translation not proven by solver satisfiability. Use bounded typed model/plan, reject hallucinated tool/params, bind input/source SHA and result/receipt, separate process success, solver result, cross-check and claim verdict. Return conflict evidence if supported; do not promise unsat core without qualification. Numerical optimizer handles nonlinear acoustic objective and real render evaluation, not LP pretending to solve arbitrary DSP. LLM can route/plan/interpret/critique with validated evidence; actual provider authority and budget separate. Compare fixed baseline, KG, solver, LLM, LLM+solver, full hybrid and experience successor on paired sources under equal declared budgets; use staged ablations, no forced full Cartesian sweep.