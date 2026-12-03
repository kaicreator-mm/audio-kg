# SAP v1 — Song Asset Package 正式规范入口

状态：DESIGN_FROZEN / IMPLEMENTATION_IN_PROGRESS。输出合同版本 `audio-kg-song-asset/1`。
主实施 Issue：[#236](https://github.com/kaicreator-mm/audio-kg/issues/236)；统一生产集成 [#213](https://github.com/kaicreator-mm/audio-kg/issues/213)。

## 规范权威与版本

已独立冻结设计：HEAD `ef63f0a228cdf8c50d710ab87cd25eae8502280b`，TREE `14e2762dc512d67458da64b2afd32fe49e8c721b`，[独立裁决 ACCEPT_SCOPED_DESIGN_FREEZE](https://github.com/kaicreator-mm/audio-kg/issues/236#issuecomment-7392310773)。以该精确版本的合同、DDL、Schema 及裁决中的两项非阻塞实施说明为基准。本入口是对既有规范的导航与实施约束固化，不重新定义 wire format、不变更已冻结设计、不宣称运行验收。Issue #236 负责实际实施状态、DAG、证据与交付裁决；规范内容以 Git 文档和机器可读合同为准。实质性合同变更须有明确版本/增量、兼容性与适用审核，不静默降级。原始 G1–G5 提议和旧 producer 的 JSON 分析载荷不能取代 SAP。

## 规范文件

| 文件 | 规范职责 |
|---|---|
| [OUTPUT-CONTRACT.md](OUTPUT-CONTRACT.md) | 文件布局、16 类组件、时间轴、输出类型、候选/验证状态和 provenance |
| [MANIFEST-INDEX.md](MANIFEST-INDEX.md) | Markdown + SQLite 双入口、四层索引摘要与目录生命周期 |
| [manifest-index.sql](manifest-index.sql) | 7 张核心索引表；7 类用途授权分别登记 |
| [PROFILE-AND-SEAL.md](PROFILE-AND-SEAL.md) | analysis / generation-assets、完成谓词、plan/build 身份、帧映射与可移植 seal |
| [PIPELINE-DESIGN.md](PIPELINE-DESIGN.md) | P00–P10 处理 DAG、已有能力复用、资源与 T01–T07 交付 |
| [MUSIC-UNDERSTANDING.md](MUSIC-UNDERSTANDING.md) | 歌曲特色、优缺点、原因、改进、创作经验及证据约束 |
| [CREATIVE-ADAPTATION.md](CREATIVE-ADAPTATION.md) | 翻唱、跨语言适配、改编候选方案及缺失条件 |
| [manifest.schema.json](manifest.schema.json) | 内部逻辑描述符（不是必须保存的 manifest.json） |
| [records.schema.json](records.schema.json) | JSONL 事件与虚拟素材 |
| [song-review.schema.json](song-review.schema.json) | 专业评价结构 |
| [creative-adaptation.schema.json](creative-adaptation.schema.json) | 二次创作建议结构 |
| [ADVERSARIAL-REVIEW.md](ADVERSARIAL-REVIEW.md) | 自身对抗审核和八项设计整改历史 |
| [IMPLEMENTATION-PRINCIPLES.md](IMPLEMENTATION-PRINCIPLES.md) | 后续实施必须遵循的原则、重构边界和交付要求 |

示例位于 [examples/](examples/)，仅用于说明结构，不代表真实歌曲结果。Schema 结构验证不能代替实际文件、跨资产关系、来源、质量与用途权限验证。

## 单首歌曲输出

```text
song-assets/<content_sha256>/<build_id>/
├── manifest.md
├── manifest.sqlite
├── seal.json
├── metadata.json
├── quality.json
├── audio/
├── events/
├── features/
├── assets/
└── evidence/
    ├── build-plan.json
    ├── stage-links.json
    ├── song-review.json
    └── creative-adaptation.json
```

以上是标准布局；实际资产文件依 profile 和适用性生成，不得创建空占位文件假装完成。两个 Manifest、seal 和 build-plan 为规范入口与身份验证基础。SQLite 是资产索引权威，Markdown 从已提交的 SQLite 确定性生成；原始 producer ledger 和实际文件仍是观测依据。五类价值：音乐知识、可复用素材、专业评价、创作经验、二次创作方案。区分 COMPLETE/PARTIAL/FAILED 和候选/测量/独立验证；技术封装不授予训练、声音使用、衍生创作或发布权限。

## 实施与验收

T01 核心 → T02/T03/T03U 并行（按实际依赖）→ T04 统一管线针对性重构与集成 → T05 6–8 首开发歌曲 → T06 20–50 首连续处理；T07 仅按真实消费者需求增强。最新实现 HEAD、测试和剩余项以 #236 为准，不把可运行的部分包装或历史观察缓存称为完整 SAP。当前尚未完成真实歌曲 SAP 生产资格或生产发布。
