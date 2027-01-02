# 变更记录

按主题归并提交，便于审阅体系演进；完整逐条记录见 `git log`。

## 2027-01-02 README 图示与白话导读

- 新增 `assets/four-layer-memory.svg` 与 `assets/memory-lifecycle.svg`：把「四层作用域分层」和「六阶段生命周期 + 在线/离线分工」做成独立 SVG 插图（内嵌浅色/深色主题配色，无需额外运行时或外链依赖）。
- README「核心思路」在数据流 Mermaid 图后加「一眼看懂」小节与两张配图，并补白话解读（判断口诀、L2 加载上限适用范围、L4 可选项、阶段 4/5/6 为长期运行分水岭、Hook 与 `memory-distill` 分工），降低入口门槛；原有 Mermaid 图与规范口径未改动。

## 2027-01-02 恢复与安全重试权衡（接 Codex 中断轮次）

- 核对远程同步（`main` 与 `origin/main` 一致 @ `31c43f2`）与现有评测协议，确认缺口：`ROLLOUT-PLAN.md` 已要求记录「已验证进度保留、误阻断、恢复耗时」，但评测模板没有对应字段，也未把「保留进度」与「安全重试」放在同一批故障注入场景里量化权衡。
- `8df2cc9` **评测协议**：`EVALUATION-REPORT-TEMPLATE.md` 新增「多步任务恢复与安全重试」节，定义已验证进度保留率、重执行开销、非幂等重放违规（= 0 硬护栏）、误阻断率与恢复成本，并要求按 `strict / balanced / permissive` 三档做 Pareto 对照（不合成单一总分）；`ROLLOUT-PLAN.md` 对齐引用。依据 *Recoverability as a System Primitive*（arXiv:2609.13672）与 *AgentRewind*（arXiv:2608.14380），只迁移指标结构与归因纪律，不移植论文数值或阈值。
- `332ea10` **README 显性化**：新增「架构、优化主线与参考来源」节（主线图 + 六项优化点 → 参考来源 → 工程落点 → 验证边界映射表）；末节「参考文献与产品文档」改名为「参考文献」并同步模板交叉引用；扩展两篇恢复论文条目，显性标注其支撑的评测指标与不照搬边界。

## 2027-01-02 最小 P0 样例（TDD）

- `d52a9c3` **RED**：先提交 21 条失败测试，覆盖四原语、写入/读取门控、checkpoint 续跑门禁与三方对照配对判定。
- 随后的 **GREEN** 提交：零第三方依赖实现 `examples/minimal/memory_kit/{store,checkpoint,eval}.py`、`run_demo.py` 与样例 README，21 条测试全绿；测试过程中还捕获并修复了 `Verdict.reasons` 误返字符串的缺陷。

## 2027-01-02 文档收口（本轮维护）

- 新增本 `CHANGELOG.md`：把当天 88 条 `docs:` 提交按 8 个主题归并，标注被取代的中间提交，降低逐条审阅成本。
- 修 README 架构图：`Gate` 节点 ID 被「续跑前核验」与「门控与离线蒸馏」重复定义，拆为 `ResumeGate` / `DistillGate`。
- 修 README 两处「成本 kit」笔误为「为本 kit」（原文误把「外推为本 kit」写成「外推成本 kit」）。
- 修 `14-token-space-learning/TOKEN-SPACE-POLICY.md` 失效链接：评测报告模板路径改为 `../12-lifecycle-and-evaluation/EVALUATION-REPORT-TEMPLATE.md`。
- README 落地顺序标注 **P0 必做 / P1 推荐 / P2 可选** 分层，并明确 P0 最小闭环。
- 明确论文文献的单一登记入口：`00-architecture/four-layer-memory.md` 追溯表为权威，README 同步精简说明，避免重复条目漂移。

## 2027-01-02 Codex 系统性护栏补齐（`b93a377^..b764817`，88 commits）

> 基线：`b93a377` 之前为 2026-12-31 的 `6a28537`（第五次范式升级）。本批次全部为文档变更，未引入可执行 Hook 脚本、schema migration 或评测 harness；下列「验收」均指文档中的验收口径，尚未在真实部署中复现。

### 1. 研究引用与证据边界校准（09:06–09:46）

- 修正论文归属与口径：MemoryAgentBench 版本、SEC 检索归因、LightMem 效率「最高报告值」、FrontierMemory 发布方表述、Context-Bench V2 维度映射（`2c972c4`、`12345ad`、`69efde2`、`d4fef79`、`8ff720c`）。
- 为图记忆、多跳重排、Contextual Retrieval、swarm 记忆等路线加上「本地评测通过后再启用」的门控，明确区分 Letta 产品主张与独立研究证据（`bcbfc45`、`62c6c8f`、`c2318aa`、`d5aac7c`、`f09285c`、`337caae`、`c6fead0`）。
- README 加入架构图、链接化参考文献与 Hook 保证限定；`00-architecture/four-layer-memory.md` 补齐「研究依据 → 设计选择 → 工程落点 → 验证边界」追溯表（`7b664cc`、`b0d9e8c`、`9199bad`、`126e137`、`42ab067`、`453fd74`）。
- 稳态评分与本地阈值统一标为「试点启发式」，不是论文通用阈值（`a3c61c8`、`21e9970`、`8405914`）。

### 2. 评测可复现性与行动评测（09:04–10:19）

- 加入记忆对工具行动影响的评测用例与门槛；区分「结果驱动指标」与汇总正确率（`b93a377`、`247ec53`、`88635c8`、`ac0b430`）。
- 新增可复现评测报告模板，登记组件版本、提示/配置哈希、数据隔离、预算口径与摊销成本；对齐主指标与配对证据的发布/回滚门控（`c241608`、`559f478`、`d633f9a`、`09394ac`、`c3207c3`、`b5c52fc`）。
- 加入 Judge 盲化/重复判分/顺序互换校准，以及陈旧记忆在行动评测中的诊断切片（`9cf7ac8`、`312462b`）。

### 3. 蒸馏记忆作用范围与配对回滚（10:11–10:15）

- 界定蒸馏记忆何时进入活跃上下文、何时留在冷链按需检索（`65d26ca`）。
- 回滚决策绑定逐题配对证据，避免按单次汇总差值扩量或回滚（`b5c52fc`、`559f478`）。

### 4. 记忆安全与投毒防护（10:37–10:47）

- 补齐持久化记忆投毒防护、安全评测分项报告与外部记忆写入的安全门禁（`6ce9660`、`44e13fb`、`fd2791f`）。
- 生成前评估证据充分度，区分「相关但无答案」与「证据缺失」；自适应检索预算按同等平均预算公平对比（`4036831`、`bac30d1`）。
- 缓存复用按当前请求者权限与来源版本校验，在途请求复核来源证据（`212d93b`、`abd7f4e`）。

### 5. 保留期治理与索引发布（10:24–10:56）

- 新增保留期/到期治理与处置 runbook，并把 rollout 与复用门禁对齐到保留状态（`2eecb82`、`fa80afe`、`310b982`、`06a30a7`）。
- 明确 AnythingLLM 索引修订的原子发布、安全窗口、删除与 embedding 就绪语义；不把外部 registry 的 `active_generation` 误当作 AnythingLLM 原生能力（`aeb7d18`、`c97f11f`、`487b466`）。

### 6. 授权、撤销与易变上下文（10:58–11:08）

- 撤销在**读取时**由 registry/read adapter 强制执行，registry 不可用时 fail closed；frontmatter `status` 仅作提示（`b2f16c9`、`2d7fd69`）。
- 定义授权账本 schema 与写入 gate，保留多作用域授权检查（`31f95e7`、`38a7619`）。
- 追踪易变工具观察的新鲜度与来源变更失效（`6895436`）。

### 7. 统计护栏与跨文档原子发布（11:12–11:27）

- 记录边际维护成本与完整生命周期成本/新鲜度；重建以来源 provenance 检查为门禁（`4d51abe`、`5e75d21`、`2ace299`）。
- 并行蒸馏加入分片单独回归 + 合并后组合回归，记录 semantic interference 并做可审计报告（`97f802b`、`c6050f0`）。
- 跨文档耦合更新的 release manifest + CAS active pointer：**`84d96ce` 取代 `97abd30`**，补上权威 `membership_revision` 与 `required` 成员集合校验，堵住「漏出 manifest 的文档」漏洞。审阅时以 `84d96ce` 为准，`97abd30` 为废弃中间态。
- 评测防 holdout 复用，预注册少量关键发布切片与唯一主指标（`dec0a19`、`ff4137a`）。

### 8. 模型迁移与续跑门禁（11:30–11:31）

- 受控模型/索引迁移协议：单变量对比、embedding 变更从合规源隔离重建候选 generation、保留旧 generation 供回滚（`1b0aeb9`）。
- Checkpoint 续跑前核验来源版本、权限与未决副作用，显式选择 `continue / revalidate / replay / rollback / stop`，未知的非幂等操作不自动重放（`b764817`）。

## 已知冗余与后续可选收敛

- **文献双写**：README 的 59 个外链中有 45 个与 `00-architecture/four-layer-memory.md` 追溯表重合，两边各自维护摘要与验证边界，是漂移风险最高的一处。当前已明确追溯表为单一登记入口；若后续要进一步压缩体积，可把 README 参考文献缩为按主题分组的索引（预计可省约 12 KB）。
- **评测口径多处复述**：三方对照与决策规则同时出现在 `MEMORY-LIFECYCLE.md`、`TOKEN-SPACE-POLICY.md`、`EVALUATION-REPORT-TEMPLATE.md` 与 `ROLLOUT-PLAN.md`，口径目前一致；后续修订应只改 `MEMORY-LIFECYCLE.md` §6.1 主规范，其余处仅保留操作表或字段引用。
- **可执行件仍限于 P0 最小切片**：`examples/minimal/` 已用 TDD 落地四原语、写入/读取门控、checkpoint 门禁与配对评测判定；CAS release pointer、授权账本持久化、AnythingLLM 索引同步与真实评测 harness 仍是接口草案，建议在试点跑通后再实现。
