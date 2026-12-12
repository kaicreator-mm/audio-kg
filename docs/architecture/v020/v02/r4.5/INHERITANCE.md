# R4.5 继承与遗留合同（设计候选）

本文件仅定位源资产，正式继承由后续 Stage 2 / 原控制器适用准入完成，不能绕过未完成的 R4.4 正式激活。

| 资产 | 精确身份/位置 | 使用边界 |
|---|---|---|
| R4.4 scoped handoff | PR480 HEAD d1ae189bc7ccb7cc4323c84aeb74cae2804ad7a4 TREE b293f82e067f93a2fba9a24548339fe5162fea9e | #402/7660793289、7660831701，原始独立范围不变 |
| 原设计 | PR479 5e1851d3a5d43b3c81dbd7e8a905f131fcb5db69 | 40/109 计划未激活，不能当 live DAG |
| 248 候选 | pipelines/music-analysis/music_algorithms/r44_candidates/CAPABILITIES.json blob d17cd3fe99c755d3394a4b307c099500d67e0c8b | synthetic-only, execution_authority=false；按用途选取，不重建目录 |
| 248 关联 | 同目录 ASSOCIATIONS.json blob 7f79283dc15fc79c3d85ed40971efb68abd2d134 | 源、测试、证据、经验、限制；不可直接转质量等级 |
| 10 轮/75 场景 | ../r4.4/closeout/RESEARCH-HANDOFF.{md,json} | 保留599源码 pin、10 manifest、248 replay及历史210回归，负结果不删除 |
| EX / EXP | r44_candidates/experience/ 与 use_lab/ 经验索引；../../song-assets/EXPERIENCE-INDEX.md | 先查询相关经验，再用实际反馈补证；不另建全球经验账本 |
| R2 Gemini | ../r2/BIDIRECTIONAL-CONTRACT.md | 原逐批授权、Drive 私有、source/clock、证据与模型反馈合同保留 |
| P06 | r44_candidates/p01_p05_focused/P06-INHERITANCE.json blob 12fb64ae3a5ba53eda92db8668552c86f30e79db | 三必需能力/六路线 HOLD，历史 locators 未新增重放，不推导真实恢复 |

19/22 原始候选覆盖、12/15 双路线数量覆盖、31条机制 shortlist 不是可在真实共同合同下的独立资格。正式 R4.4/Z01、PR479/480 合并、native claim/transition 与原有真实素材准入全部保持，未授权运行或替代原任务。R4.5 设计可在独立候选分支继续，但实际真实研究使用必须先拥有适用的权威 source/runtime、rights、JIT/claim、ACU、独立范围及资源条件；依赖 R4.4 激活/正式采用的任务保留明确阻塞，不通过更名或新 DAG 消除原依赖。未解决的 P06 不派发、无新实验；只考虑既有合法独立 stem 来源的路线。正式 native graph 仅由已有受支持序列化控制器和审定合同变更。历史失败、负结果、原证据和所有未完成义务保持，不在本轮修改。

## 多参考范围继承
原PR483 exact 0a512cfd1480c83c952c9b7a5b1783bb3e7100ab 的听评及七条能力通过项继续继承；PR484 exact 19294c82cf4119236df453dbd496f5a8a53c6633 的静态源证据、47个路线候选及U1 #485计划保留，新增范围冻结前不升级旧L2草案为新权威。可复用R44音高/时序/音色/动态/修复机制，不推导已具备完整MIDI对齐、真实表达迁移或重合成能力。新增参考权利、目标/表达/评分角色隔离、片段编辑与替换授权需独立验收；P06/R44原约束不变。
