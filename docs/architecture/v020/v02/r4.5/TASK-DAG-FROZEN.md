# V02-R4.5 formal task DAG — definition frozen, live materialization pending
Exact L2 c78db9ccf814ca7ec3438a686d0c147309978fed / 237674644f1d9b351529ac7731a7566476c33aea, #482/7667899266; independent review #482/7667869227. Product exact 5d6d4150fb964ed6df23eb29e029559b38f4ef6d. Historical 21 logical tasks/37 base edges retained; I01P extracts the early lifecycle requirement from I01 to avoid a V/R↔I01 cycle. 22 executable work items, 39 base edges, all topologically checked, selected conditional instance edges at JIT. No new product functionality or research gate. I01 retains ownership/closeout obligation; I01P is its prerequisite work phase, not a second runner.
Integration: isolated version/v0.2.0-r4.5 based on exact frozen L2, not a merge/activation of R44 or #402. R00 confirms actual controller and integration/current route gates before implementation. Existing historical integration target remains untouched. No new source/model/GPU authority.
Frozen task packs are in TASK-DAG-FROZEN.json, JIT exact branch/write set/runtime/rights/claim are still required. Native issue dependency is canonical, these files are not live execution authority. All nodes initially planned until real native dependency readback and serialized activation.
| ID | Task | Base blocked-by | Review/risk |
|---|---|---|---|
| R00 | 基线与能力实际准入 | root | required/high |
| A01 | 固定五首来源及权利 | root | required/high |
| A02 | 评价与基线协议 | root | required/high |
| O01 | 真实观察与音乐结构证据 | R00, A01 | required/high |
| G01 | 可选Gemini/LLM音乐意图 | O01 | required/medium |
| R01 | MIDI/乐谱与音频对齐 | O01, A01, R00 | required/high |
| R02 | 真人原唱与相对表达参考 | O01, A01, R00 | required/high |
| I00 | 最小组合计划及每歌路线锁定 | O01, A02 | required/high |
| V01 | 自然演唱 | I00, R00 | required/medium |
| V02 | 音色与声音质感 | I00, R00 | required/medium |
| V03 | 情感乐句 | I00, R00 | required/medium |
| V04 | 微时序律动 | I00, R00 | required/medium |
| V05 | Hook与乐段反差 | I00, R00 | required/medium |
| V06 | 智能混音 | I00, R00 | required/medium |
| V07 | AI伪影修复 | I00, R00 | required/medium |
| R03 | 多参考片段精修与有限重建 | I00, R00 | required/high |
| I01P | 共享ACU重复提交生命周期前置修复 | R00 | required/high |
| I01 | 端到端组合与非破坏渲染 | I00, R00, I01P | required/high |
| E01 | 5首真实试点与实际盲听 | I01, A01, A02 | required/high |
| X01 | 反馈与有界改进 | E01 | required/medium |
| E02 | 后续20首与独立确认 | X01, A02 | required/high |
| Z01 | 综合限定交付与遗留义务 | E02, R00 | required/high |
## Conditional edges
- scope: per_song_per_candidate
- I00: G01 only if selected; R01/R02 results only for reference-guided plans; otherwise explicit no-reference or rejection. R02 consumes R01 when score-conditioned. Expand instances before JIT; no global wait.
- I01: Expand selected V and R03 dependencies per candidate; terminal receipts required, consume only qualified outputs. No implicit fallback. Missing optional reference never blocks unrelated candidate or counts as reference success.
- E01: all fixed candidate dispositions including abstentions; no success-only denominator
- E02: new A01-equivalent rights/member contract per batch, no reuse of initial grant
- R03: I00 selects R03; any selected R01/R02/V01–V07 artifact must be bound to same source/candidate and current clock; reject stale/failed output or use preregistered eligible branch; no cycle with I00 or I01.
- generalized_adapter: Before any V/R selected candidate or I01 uses a new shared generalized adapter, materialize applicable native blocked-by I01P and require exact focused acceptance; no cycle by splitting prerequisite phase from downstream composition. Old independently admitted route may proceed without using new shared adapter. If R01/R02 ever call it, same gate before that candidate; pure read-only observations need not wait.
- materialization: Instantiate selected reference dependencies R01/R02/G01 before per-candidate I00; R02 score-conditioned depends on its selected R01 instance. Instantiate I00→selected V and R03, selected V→R03 as relevant, selected V/R03→I01. Candidate instance edges are additive to base templates, not global mandatory links; reject missing/failed selected dependency or preregistered admitted alternative; E01 consumes every fixed-slot terminal disposition, not only successful ones. Recheck native acyclicity, actual blocked-by/blocking both directions before JIT; no dispatch from mirror.
## Experience
Use exact accepted research PR488 #485, U1/U5 bounded, U4 one observed runtime; no replay of 21 historical cases unless affected. Separate existing-ref terminal and response from Store commit; preflight P2 closure before generalized use. No synthetic or arithmetic qualification for natural songs. Batch feedback 1–3 useful fixes. R44 ACTIVE_R44/P06/Z01 gates retained; independent score/guide/source/scoring roles, fixed 5/15/3-of-5 and listener rules unchanged.
