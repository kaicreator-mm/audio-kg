# Audio-KG

音乐与声乐领域的可追溯、可推理知识图谱。知识资产先行，面向人、LLM 和未来音乐领域应用，不依赖任何特定模型或 SDK。

- 主线：[Issue #1](https://github.com/kaicreator-mm/audio-kg/issues/1)
- 冻结 L1：[范围冻结记录](docs/product/calibration/l1-freeze-record.md)；冻结 L2：[架构冻结记录](docs/architecture/l2-freeze-record.md)
- 当前版本收口：[Issue #107](https://github.com/kaicreator-mm/audio-kg/issues/107)
- [19 域集成检索入口](queries/integration/controller-input.json)；[覆盖证据](queries/integration/coverage.json)；[真实 LLM 对照评分](docs/validation/integration/independent-score-summary.json)
- [SAP v1 音乐资产输出规范及实施原则（设计已冻结，实施中）](docs/architecture/v020/song-assets/SAP-V1.md) · [实施总控 #236](https://github.com/kaicreator-mm/audio-kg/issues/236)
- [文档入口](docs/README.md)
- [Agent 入口](AGENTS.md)
- [ADS pin](.dev-standard/VERSION)

v0.1.0：L1/L2 已限定冻结，19 域正式候选与 T07 集成及实际 LLM 对照实验已限定验收；最终状态以 #107 与版本发布裁决为准。知识仍为 CANDIDATE，acceptedClaims=0，来源权利 UNKNOWN_NO_IMPORT；不代表已发布、可运行生产系统或实际音频验证。根目录可使用 Node 执行有限候选验证，具体入口见各模块和集成证据；无生产安装或部署声明。
