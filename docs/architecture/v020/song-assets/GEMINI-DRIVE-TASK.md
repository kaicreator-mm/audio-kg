# Gemini 专业音乐分析 · SAP G01/G02 第二轮（文本证据）
本次只做文本证据推理，不重复原始音频盲听，不打开歌曲音频。此前音频感知结果保留为独立候选，本轮不得当成已核定事实。读取本目录 manifest.json、inputs/G01.task.json、inputs/G02.task.json，逐首执行 task.request.task，严格遵循每份 task.request.response_schema，复制该 request 的 content_sha256（在 evidence 中）、profile_sha256、run_provenance_id。
输出中文专业分析，目标语言 zh/en。分析歌曲特色、可能优势、不足、原因、具体改善、可迁移创作技术及2–4项有价值的翻唱/改编建议，至少考虑中文及英文适配；证据不足则 PARTIAL。使用实际 evidence.cards 的 artifact_id、locator、start_frame、end_frame，区分冲突和不确定性。不要声称已听过本轮音频，不编造歌词、真实曲式、拍号、乐器、调性、歌手身份。候选时间重叠不是歌词或音节对齐。跨语种计划保留 NEEDS_INPUT 或 NEEDS_QUALIFICATION。不得把分析局限称为作品缺陷。所有 acceptedClaims=0。
将每首严格 JSON 对象（仅 review、adaptation 两个键，不加 Markdown 围栏）分别保存到 results/G01.json、results/G02.json。不要修改 manifest.json 或 inputs 文件，也不要覆盖此前其他批次。每个输出文件不超过65536字节。无需生成音频、歌词或训练数据。
