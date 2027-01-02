# `memory-distill` skill 规范：全量沉淀、更新与知识库整理

> 离线记忆治理 skill。与在线 Hook 分工：Hook 负责「开头取、卡住查、结尾产候选」，本 skill 负责「全量炼、全局治、评测验」。
>
> 生命周期定位见 `MEMORY-LIFECYCLE.md` 的阶段 4–6。本文件把 skill 的行为规范写清楚，便于团队复用、审计与迭代。
>
> 稳态升级：`memory-distill` 现在还承担**有界区域重写、容量降级与索引对账**，详见 `13-memory-homeostasis/HOMEOSTASIS-POLICY.md`。
>
> Token-space 升级：区域重写可在固定模型、任务和总预算下做 **git worktree 并发分片试点**；先跑三方对照，再比较单 agent 与并行组的质量、成本和仲裁量，见 `14-token-space-learning/TOKEN-SPACE-POLICY.md`。

---

## 一、定位与边界

| | 在线 Hook | `memory-distill` skill |
|---|---|---|
| 处理对象 | 单条事件、增量候选 | 待沉淀队列 + 全量知识库 |
| 时间预算 | ≤1–5s，失败降级 | 允许数分钟，可深度推理 |
| 决策范围 | 只产候选，不做全局冲突仲裁 | 全局视角做 ADD/UPDATE/DELETE/NOOP 与合并 |
| 回滚能力 | 弱（只写草稿区） | 强（git 快照 + 批次可回滚） |

**不要做的事**：
- 不做实时检索（那是 Hook + AnythingLLM 的职责）
- 不把整段会话原文塞进知识库（只处理结构化候选增量）
- 不在无快照、无评测的情况下直接改主干知识库

---

## 二、触发时机

| 触发方式 | 场景 |
|---|---|
| 定时 | 每日/每周固定跑一次全量收敛 |
| 队列驱动 | 待沉淀队列积压达到阈值（如 ≥20 条候选） |
| 事件驱动 | 重大技术决策、上线事故复盘、批量文档导入后 |
| 评测驱动 | 评测集更新、净收益异常下降、发现过期/冲突命中时 |
| 手动 | 用户显式要求「整理知识库」「全量沉淀」 |

---

## 三、输入源

1. **待沉淀队列**：Hook 产出的候选增量（用户纠正 / 新决策 / 卡住解法 / 未完成任务），每条带来源、日期、置信度、轨迹指针
2. **L2 自动记忆**：`MEMORY.md`（前 200 行 / 25KB 上限）
3. **L3 知识库**：PARA 目录下的全部原子笔记与 frontmatter
4. **AnythingLLM**：对应 workspace 的文档清单与向量状态
5. **评测集与上次报告**：分层评测集、三方对照（无记忆 / 纯轨迹搜索 / 蒸馏记忆）基线、记忆税指标

---

## 四、六步执行流程

### 步骤 1：快照与盘点（可回滚前提）

```bash
git tag "pre-distill-$(date +%Y%m%d-%H%M)"
# 记录当前笔记数、workspace 文档数、上次评测基线
```

- 若不在 git 仓库中，先复制整目录到带时间戳的备份
- 盘点异常：重复标题、缺 frontmatter、过期标记、冲突对、超长笔记

### 步骤 2：先按写入门控筛 raw_log，再消费待沉淀队列（四操作决策）

**先做门控**：Hook 的 SessionEnd 只在数据策略允许时追加最小化、带时间戳和 `retention_until` 的记录并累计复现计数，不强制产出定稿笔记。本步骤只消费授权、未到期且不在处置队列中的 raw_log；仅满足「复现 ≥2 / 用户确认 / 重大决策或事故 / 卡住解法 / 前提变化」的记录才升级为候选。其余只在期限内留证；过期/来源期限不明的记录不读入、不计数、不蒸馏。活跃层占用 ≥100% 时冻结候选准入。

对每条候选 `x`：
1. 检索相关旧记忆 `M_old`（词法精确 + 混合检索）
2. 按 `{ADD, UPDATE, DELETE, NOOP}` 决策（见下表）
3. 执行并写变更日志（含操作类型、理由、来源）

| 操作 | 判定 | 防误判要点 |
|---|---|---|
| **ADD** | 全新事实，与旧记忆不重叠 | 确认不是同一实体的另一种表述 |
| **UPDATE** | 补充/修正/演进，**指向同一实体同一属性** | 相似 ≠ 覆盖；两条不同事实不可合并（Memory-R1 案例） |
| **DELETE** | 明确矛盾或过时，且无历史保留价值 | 优先「逻辑遗忘」：标 `status: outdated` 而非物理删 |
| **NOOP** | 无关紧要、重复、或可从代码/文档推导 | 低置信推断与一次性任务细节一律 NOOP |

**写入门控**（任一命中即拒绝入库）：
- 密钥 / PII / 客户敏感数据（正则扫描）
- 无来源、无法复核的推断
- 纯流水、临时调试信息
- 与现有条目重复且无新增信息

**来源追溯**：候选里已有的 `source_refs`、`evidence_type`、`verified_at` 在 ADD / UPDATE / 区域重写时必须保留或显式更新（字段规范见 `03-knowledge-base/frontmatter-schema.md`）。合并多个来源时保留全部仍支持结论的引用；若来源只支持部分结论，拆开事实或明确标为 `inference`。禁止为补齐字段而猜造链接、定位或核验日期；旧条目缺字段时标记待核验，不伪造完整性。

### 步骤 3：有界区域重写（替代无边界的全量去重）

日常队列用四原语做局部增量；周期性收敛用 **Auto-Dreamer 式区域重写**，避免逐条增量让早期错误锚定后续重写：

1. 按**主题 / 任务族**选一个工作区域（≤30 条），不跨主题大锅烩
2. 把该区域视为**只读证据**，允许有限步核查 `source` 轨迹与 `premises`
3. 一次性合成紧凑替代集并 **supersede 原区域**——旧条目默认不留在活跃层，自动完成抽象、去重、冲突消解与遗漏式遗忘
4. 原区域在其批准的保留期内移入冷链（raw_log / Archive），供再结晶；git tag 仅保存非敏感变更快照，不能绕过到期清理
5. 按**规范键**（实体 + 属性 + 作用域）聚类，不只看向量相似度；决策区分度高（`decision_critical`）的条目不可被合并
6. 输出「冲突仲裁清单」：无法自动判定的矛盾条目进入待人工确认列表，不擅自覆盖

> 警示（arXiv:2605.12978）：LLM 反复压缩轨迹会让记忆效用先升后降甚至低于无记忆。**原始记录在批准的保留期限内作为第一类证据保存，不被活跃层重写覆盖**；到期处置按 `13-memory-homeostasis/HOMEOSTASIS-POLICY.md` 执行。重写只针对活跃层替代集，并且必须过步骤 6 的评测门禁。

**并发分片（受控试点，见 `14-token-space-learning/TOKEN-SPACE-POLICY.md` 第三节）**：当待处理区域 ≥2 个且已有单 agent 对照基线时，按主题/任务族/时间窗切为有界区域。固定两组的模型、任务、总 token / 调用上限和时间预算；试点从 2 个 worktree 开始，每个 subagent 在独立 git worktree 内执行上述重写，再 merge 回主分支。冲突生成仲裁清单交主 agent 或人工，**严禁 last-writer-wins 式整体覆盖**；质量收益未覆盖额外调用与仲裁成本时，不扩大并发。

### 步骤 4：结构与元数据整理

- 归位 PARA 目录（Projects / Areas / Resources / Archive + Inbox）
- 补齐 frontmatter：`title / created / updated / tags / source / confidence / status`；易变事实在有依据时记录 `valid_from / valid_until / premises`，并保留可定位的 `source_refs / evidence_type / verified_at`。未知边界不得编造，缺失不表示永久有效
- 一文件一事，100–300 字；过长则拆分，过短则合并
- 补双向链接 `[[...]]`，孤立笔记补索引或归档
- 标记事实过期与逻辑遗忘：通常保留可追溯历史；到达数据保留期限时按策略物理处置，并清理派生项
- 补保真度字段：`fidelity / recurrence / last_accessed / survival_score / archive_ref`（见 `03-knowledge-base/frontmatter-schema.md`）

### 步骤 4.5：容量降级（稳态硬动作）

按 `13-memory-homeostasis/HOMEOSTASIS-POLICY.md` 计算 `survival_score`，把活跃层降到预算 **80% 以下**：

- 依次降级 `full → compressed → skeletal → trace`，受保护条目（决策关键、被 ≥3 篇引用、冷启动保护期）最后处理
- 降级即从 AnythingLLM 活跃 workspace 移除；SKELETAL/TRACE 只留元数据与归档指针
- 写降级审计日志（条目、分数、理由、回滚指针），供月度「误降率」抽检
- 预算恢复或高频命中时，只从权限允许、未到期且不在处置队列中的来源做**验证性再结晶**；新条目继承来源中最早的 `retention_until`，不得重置期限；过 `premises` 与来源校验才重进活跃层

### 步骤 5：同步 AnythingLLM 与索引对账

- 按 `13-memory-homeostasis/HOMEOSTASIS-POLICY.md` §5.1–5.3 做 **分代 diff 同步**：以 source revision/event ID 幂等处理。后端经契约测试支持 staging/routing 时，新 generation 校验后切 active；否则使用目标载体的安全窗口流程，先封锁/移除旧来源，再更新、等待 embedding 并校验后恢复。删除/撤权/到期先封锁检索、缓存与在途请求，再异步物理处置；不能把 AnythingLLM workspace API 直接当作原子 generation alias，也不能只依赖宽限期
- 按变更清单维护 `doc_chunk_registry` 的稳定 `chunk_id`、generation 和 `content_hash`；重试复用同一 event ID，拒绝乱序旧 revision 覆盖当前版本。中断后从 registry 状态恢复，并对照来源/索引清单，杜绝孤儿 chunk 与幽灵文档
- 入库前做冗余块过滤（实体/语义去重），避免重叠切分放大索引
- 每周做「源清单 vs 索引清单」集合差对账，差异 >5% 先人工确认
- 换过 Embedding 模型时执行全量 re-embed（向量空间不通用）
- 验证：抽查精确编号、改写、约束三类查询的命中 `sources`
- 确认 API key 权限与 workspace 隔离未被破坏

### 步骤 6：评测回归与输出报告

跑分层评测集（编号/改写/约束/列全/时序更新/矛盾消解/证据缺失）+ **三方对照组**（A 无记忆 / B 纯轨迹搜索 / C 蒸馏记忆）：

```
净收益   = C 组正确率 − A 组正确率
蒸馏增量 = C 组正确率 − B 组正确率
记忆税   = C 组答错而 A 组答对的题目占比
```

**输出四份产物**：
1. `变更清单`：ADD/UPDATE/DELETE/NOOP 各多少条，附具体路径
2. `冲突仲裁记录`：自动仲裁 + 待人工确认
3. `评测报告`：按 [`EVALUATION-REPORT-TEMPLATE.md`](EVALUATION-REPORT-TEMPLATE.md) 记录数据隔离、组别预算、分组正确率、配对区间、净收益、蒸馏增量、记忆税、离线成本摊销和卫生四维（adherence / retrieval / generalization / hygiene）
4. `健康度趋势`：与上次对比（活跃笔记数、向量 chunk 数、重复率、保真度、延迟）
5. `稳态指标`：周净增长率、边际收益（每 100 条的评测变化）、误降率、记忆滞后、索引对账差异数与降级清单

> 决策规则：点估计只作方向信号。若 `C−A` 或匹配预算下的 `C−B` 配对区间整体不高于 0，先复核失败类型并评估收紧门控；区间跨 0 或样本较少时标为「证据不足」，重复/扩大评测，不据此自动回滚或扩量。只有负向结果可复现或高置信度变更有明确退化时才回滚；记忆税上升、边际收益下降也先触发复审。

---

## 五、幂等与回滚

- **幂等**：重复执行同一批次不产生重复笔记（依赖规范键与变更日志去重）
- **可回滚**：每个批次有 `git tag` 与变更清单；AnythingLLM 侧按变更清单反向还原文档并 re-embed
- **分批**：单次处理候选建议 ≤50 条，避免一次大改无法定位问题
- **人工闸门**：涉及 DELETE、跨项目移动、冲突仲裁的条目需人工确认后再执行

---

## 六、安全与审计

- 脱敏在入库前拦，密钥/PII 转本地加密暂存并提示人工处理
- 冷链与暂存区必须有数据类别、责任人和批准的保留期限；到期清理按 [`RETENTION-DISPOSITION.md`](../13-memory-homeostasis/RETENTION-DISPOSITION.md) 生成 manifest 并传播到派生笔记、向量索引、评测副本和可控缓存。加密暂存不等于可无限期留存
- 每批次日志含执行时间、操作人/agent、输入哈希、变更摘要
- 按角色控制 workspace 访问权限，API key 限定最小 scope
- 私有化交付时说明：知识库存储位置、变更留痕方式、回滚流程

---

## 七、验收标准

| 维度 | 达标条件 |
|---|---|
| 沉淀完整性 | 待沉淀队列清零，每条都有明确的四操作处置与理由 |
| 去重 | 规范键无重复；同主题碎片已合并 |
| 覆盖可靠 | 同一事实只有一条当前有效版本，无新旧并存 |
| 元数据 | 笔记 frontmatter 完整率 100%，可追溯原始来源 |
| 索引同步 | AnythingLLM 文档与本地 Markdown 一致，抽样查询命中 |
| 评测 | 配对结果显示净收益与蒸馏增量为正向证据；记忆税不高于上批次，过期命中率下降。区间跨 0 时记录为未定，不凭单次点差验收扩量 |
| 稳态 | 活跃层 ≤80% 预算、raw_log 与活跃层分离、索引对账差异为 0、误降率 ≤5% |
| 可回滚 | 有快照 tag 与变更清单，能在单批次内还原；只有仍获准且未过期的冷链来源可支持再结晶 |

## 来源

规范依据：Memory-R1 的 `{ADD, UPDATE, DELETE, NOOP}` 操作原语与结果驱动评测；2026 Agent 记忆生命周期研究与稳态论文（Auto-Dreamer 区域重写、CrystalMem 可逆保真度、RecMem/LightMem/Mnemon 延迟巩固、arXiv:2605.12978 巩固失效警示、Darwinian Memory 生存价值、DeMem 决策中心压缩、Memory Tax / StaleWorld）；Letta Context Repositories（worktree 并发）与 FrontierMemory（三方对照）；以及落地实践中的 `memory-distill` skill。
