# 记忆稳态策略配置（可执行基线）

> 配套 `MEMORY-HOMEOSTASIS.md`。所有阈值为**示例基线**，请用你自己的查询分布与容量实测校准；不要照抄后当硬指标。
>
> 目标：把「无限增长」变成「有上限、可降级、可恢复、可观测」的稳态系统。

---

## 一、三层容量预算（先设边界）

| 层 | 载体 | 建议上限（示例） | 80% 触发 | 100% 硬动作 |
|---|---|---|---|---|
| L1 指令 | CLAUDE.md / .claude/rules/ | 单文件 ≤8KB，总计 ≤25KB | 提醒分流到 skill / rules | 禁止新增，改现有条目 |
| L2 自动记忆 | `MEMORY.md` | 200 行 / 25KB（Claude Code 原生截断线） | 合并同实体条目 | 低生存价值条目降级到 L3 |
| L3 活跃知识 | 原子笔记 FULL + AnythingLLM 活跃 workspace | 按团队定，例如 500 篇 / 3000 chunk（起步可取当前规模的 1.2×） | 启动 `memory-distill` 区域重写 | 门禁：新候选只能进冷链，直到腾出配额 |
| L3 冷链 | raw-log / Archive / TRACE 索引 | 容量预算与保留期限分开配置；按已批准的期限到期处置 | — | 保留期内供溯源/再结晶，不进活跃向量库；到期后按删除流程清理 |

**配置示例**（`memory-budget.yaml`）：

```yaml
budget:
  l2_max_lines: 200
  l2_max_kb: 25
  l3_active_notes: 500
  l3_active_chunks: 3000
  demote_at_ratio: 0.80
  admit_freeze_at_ratio: 1.00
  raw_log_retention_days: 90    # 仅为示例；由数据负责人按用途/类别批准，表示期限而非最低保留期
  quarantine_retention_days: 7  # 仅为示例；敏感命中暂存的短期限，之后删除或由授权人员处理
```

容量预算不等于保留期限。生产配置必须明确数据类别、用途、责任人和保留期限；未获批准的期限不得以本例数字替代。原始轨迹在期限内保持可追溯、避免覆盖，**不表示必须永久保存**。敏感数据应在持久化前尽量剔除；无法安全脱敏的候选不进入普通 raw-log 或索引，若业务确需暂存则放入隔离、加密、访问受限且有短期 TTL 的 quarantine。加密降低未授权访问风险，不延长数据保留必要性。

Git 中删除工作树文件不会删除旧 commit、远端副本或其他 clone。优先将原始轨迹放在有访问控制和 TTL 的数据存储中；若团队选择 Git 版本化，必须把仓库历史、远端、clone、备份纳入保留/删除范围，并避免提交密钥或不应长期保留的敏感原文。不能保证所有副本同步处置时，不应把 Git 当作有 TTL 的原始轨迹存储。

### 到期与删除传播

批次执行和回执字段见 [`RETENTION-DISPOSITION.md`](RETENTION-DISPOSITION.md)。

1. 每条原始记录和派生笔记绑定数据类别/保留策略标识与 `retention_until`；该字段表示数据删除期限，和 `valid_until`（事实何时失效）不同。
2. 到期扫描先按 `source_refs` / `archive_ref` 找出派生笔记、向量文档/chunk、评测副本、缓存和可控副本；先阻止检索与再结晶，再按存储系统能力执行删除，并在 registry 记录完成状态。
3. 对暂时无法逐项删除的备份，记录备份保留上限和到期清除流程；恢复演练必须再次应用已完成的删除清单，防止过期数据复活。
4. 审计只留最小必要的操作时间、对象 ID/哈希、处置结果和失败类别，不复制被删除的正文或敏感片段。失败项进入重试/告警队列，不标记为已完成。
5. 法定/业务保留例外只能由责任人显式批准并记录范围、依据和复核/终止时间；例外到期后回到常规处置流程。

---

## 二、状态机与保真度阶梯

```
raw_log（带时间戳原始记录，不入索引）
   │ 满足写入门控（复现≥2 / 用户确认 / 重大决策 / 卡住解法）
   ▼
FULL ──降级──▶ COMPRESSED ──降级──▶ SKELETAL ──降级──▶ TRACE ──▶ 归档
 ▲                                                        │
 └── 验证性再结晶（权限/期限/处置状态 + premises 校验） ◀─┘
```

| 字段 | 含义 | 取值 |
|---|---|---|
| `fidelity` | 当前保真度 | `full` / `compressed` / `skeletal` / `trace` |
| `recurrence` | 同类语义簇复现次数 | 仅统计当前有权限且未过保留期的记录；整数 ≥2 才允许从 raw_log 升级 |
| `last_accessed` | 最近被检索并判定有用的日期 | YYYY-MM-DD |
| `survival_score` | 上次计算的生存价值 | 浮点 |
| `archive_ref` | 冷链原始记录 / 归档路径指针 | 相对路径或 doc_id |

**降级规则**：
1. 按 `survival_score` 升序降级，直到活跃层 ≤80% 预算。
2. **受保护条目不降级**：带 `decision_critical: true`、被 ≥3 篇笔记 `[[...]]` 引用、或处于冷启动保护期（入库 ≤14 天）。
3. 降级即从 AnythingLLM 活跃 workspace 移除；COMPRESSED 可留在低优先级 workspace，SKELETAL/TRACE 只留元数据索引。
4. **再结晶**：SKELETAL/TRACE 被连续命中 ≥2 次，或预算恢复时，先核对 `archive_ref` 来源的权限、处置状态与 `retention_until`；到期、已删除/处置中或期限未厘清的来源禁止读取/重建。新条目继承全部来源中最早的 `retention_until`，不得通过再结晶延长；经独立批准的新用途例外须另留依据和期限。合格来源才可重建，并通过 `premises` / 来源一致性校验及回归抽样。

---

## 三、生存价值评分（本项目启发式起点，须用本地数据校准）

下式不是论文给出的通用公式，也没有被上述论文验证为最优。它把可解释的因素组合成一个可实现、可审计的初始排序器；除 `recall_count`、验证结果等可观测信号外，所有权重与阈值均为**工程起始值**。上线时先以影子模式记录排序，不自动删除；用历史评测集统计误降率，再决定是否启用自动降级。

```
U = ln(1 + recall_count) + v_new                 # v_new = 0.5，冷启动保护
T_half = T_base + mu × ln(1 + recall_count)      # T_base = 30 天，mu = 20
D = 1 / (1 + exp(beta × (days_since_last_access - T_half)))   # beta = 0.15
R = max(0, 1 - 0.25 × verification_failures)
B = 1 + 0.3 × bayesian_surprise                  # 高影响/反常事件加权
C = decision_distinction                         # ∈ {0.5, 1.0, 2.0}

survival_score = U × D × R × B × C
```

- `decision_distinction` 判定：问「把这条和同类条目合并成一句后，agent 的决策会不会变？」
  - 会变（例如 `R-8` vs `R-80`、接口 v2 vs v3、两种互斥方案）→ `2.0`，强保护
  - 不会变但仍是独立事实 → `1.0`
  - 已被其他条目蕴含 → `0.5`，优先合并/降级
- **硬门槛**：`R` 曾因验证失败归零、或 `status: outdated` 的条目不参与评分，直接降级。
- 参数每季用「误降率」回标一次。校准按小步进行：冻结评测集与任务分层 → 只改一个权重/阈值 → 对照基线统计排序变化、下游正确率与误降率 → 未证明改善则保留旧值。`decision_distinction` 先由人工标签或明确规则产生，不让模型未经验证地自评后直接触发删除。

### 公式组成与来源边界

| 项 | 设计动机参考 | 公式里的具体形式/系数来源 | 落地校准 |
|---|---|---|---|
| 复现与冷启动（`U`） | RecMem 的复现触发；Darwinian Memory 的冷启动保护思路 | `ln(1+n)` 与 `v_new=0.5` 是本 kit 启发式，不是论文原公式 | 对比不同复现次数条目的后续有用率，调 `v_new` |
| 时间衰减（`T_half`, `D`） | 记忆需随时间衰减；DeMem 提醒压缩应服务决策 | 30 天、20 天、`beta=0.15` 是示例值 | 用带时间标签的评测切片比较保留/降级后的正确率和过期命中率 |
| 验证可靠性（`R`） | 可靠性惩罚的设计动机参考 Darwinian Memory | 每次失败扣 0.25 是本 kit 启发式 | 先审阅验证失败的实际分布；错误来源不同则分级计权 |
| 惊讶度（`B`） | Human-Inspired Memory 讨论惊讶度等重要性线索 | 系数 `0.3` 与线性形式是本 kit 启发式 | 检查高惊讶条目是否真的改善下游决策，防止意外/噪声过度加权 |
| 决策区分（`C`） | DeMem 的 decision-centric rate-distortion 观点 | `{0.5,1.0,2.0}` 是本 kit 的离散实现建议，不是 DeMem 的理论值 | 通过同类合并前后工具行动/答案变化标注；未验证前不自动淘汰 |

**安全顺序**：先影子排序 → 抽样人工复核 → 小范围可逆降级 → 评测通过后扩大范围。任何“论文启发”的指标都不能绕过原始证据归档与回滚能力。

---

## 四、写入门控（SessionEnd / 卡住后）

**在线 Hook 只做三件事，不做定稿**：

1. 把最小必要的脱敏后片段追加到 `raw-log/YYYY-MM.md`（含会话 ID、轨迹指针、`retention_until`），**不调用 LLM 抽取、不进向量库**；无法安全脱敏的内容拒绝写入普通冷链，按隔离暂存策略处理。
2. 计算复现信号：规范键 + 轻量 embedding 只查有权限且未到期的 raw_log，统计 `min(30 天, 该数据类别保留期限)` 窗口内的同类语义簇次数；到期或处置中的记录不得用于计数/蒸馏。
3. 仅命中下列任一条件，才写入「待沉淀队列」供 `memory-distill` 定稿：

| 准入条件 | 判定 | 来源 |
|---|---|---|
| 复现触发 | 同类语义簇 ≥2 次 | RecMem |
| 用户确认 | 明确「记住 / 以后都这样」或用户纠正 | 原有规矩 |
| 高业务价值 | 重大决策、线上事故、卡住后解法、部署变更 | 原有规矩 |
| 前提变化 | 已有结论的 `premises` 失效 | StaleWorld 防护 |

其余一律 `NOOP`；若策略允许，仅在保留期内留 raw_log，不产生长期记忆。这条门控能把「每轮强制抽取」的 token 与噪声同时压下来。

---

## 五、AnythingLLM 索引对账与卫生

### 5.1 文档注册表（必备）

```sql
CREATE TABLE doc_chunk_registry (
  doc_id TEXT NOT NULL,
  chunk_id TEXT NOT NULL,
  generation_id TEXT NOT NULL,
  retention_policy_id TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  source_revision TEXT NOT NULL,
  source_event_id TEXT NOT NULL,
  acl_version TEXT,
  status TEXT NOT NULL DEFAULT 'staged',  -- staged | active | superseded | blocked | deleted
  fidelity TEXT NOT NULL DEFAULT 'full',
  retention_until TIMESTAMPTZ NOT NULL,
  disposition_reason TEXT,
  ingested_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  deleted_at TIMESTAMPTZ,
  PRIMARY KEY (doc_id, generation_id, chunk_id)
);
```

另外维护每份文档的一行 `doc_sync_state(doc_id, active_generation, source_revision, acl_version, state, last_event_id, updated_at)`；`state` 至少区分 `active`、`updating`、`revoked`、`deleting`、`deleted`。`doc_sync_event(event_id PRIMARY KEY, doc_id, source_revision, operation, state, attempts, last_error_code)` 作为幂等重试记录；事件 ID 用来源身份、revision/hash 和操作类型确定，不能含正文或用户 PII。

`last_event_id` 同时定义了写入可见性边界。普通查询可读取当前 `active_generation`，并携带 `source_revision`、`last_event_id` 和 `updated_at` 供审计；要求本轮刚发生事件已生效的调用方传入 `expected_event_id`，在有界等待内确认该事件（或已验证包含该事件的后续 revision）已进入当前 active generation。等待超时必须回退权威源，或返回 stale/blocked 状态；不能把旧 generation 当作满足该依赖。记录事件到 active 的可见性延迟、未完成 backlog 与最老事件年龄。若后端不能验证 generation 包含关系，就只接受精确 `last_event_id` 匹配并走权威源回退。

### 跨文档一致性范围（仅用于必须一起生效的事实组）

逐文档 active generation 不能保证跨文档更新原子性。若一个任务约束、实体状态或派生事实需要多篇文档共同成立，给它们登记稳定的 `consistency_scope_id`；互不依赖的笔记继续走现有逐文档流程，不要求全库事务。scope 需要权威成员登记及单调递增的 `membership_revision`，否则无法发现被漏出 manifest 的文档。对该 scope 用不可变 release manifest 列出完整可读快照（每个 `doc_id + generation_id + source_revision`，包括本批未修改但仍属于该 scope 的成员），并维护唯一 `active_release_id` 指针。检索候选除逐文档 gate 外，还须命中当前 release manifest；因此整个 scope 只会暴露上一份完整快照或新完整快照。

scope 成员清单由维护流程随原子笔记的创建、移动或退役显式更新，作为该 scope 的权威成员集合；不能依赖候选检索结果来推断“所有相关文档”。推荐的最小控制表（实际列类型按后端调整；这是接口草案，不是已执行 migration）：

```text
consistency_scope_member(consistency_scope_id, membership_revision, doc_id,
                         state: required|removed,
                         PRIMARY KEY (consistency_scope_id, membership_revision, doc_id))
memory_release(release_id, consistency_scope_id, membership_revision, parent_release_id,
               manifest_hash, state: staged|active|aborted, created_at, activated_at)
memory_release_member(release_id, doc_id, generation_id, source_revision,
                      PRIMARY KEY (release_id, doc_id))
memory_release_current(consistency_scope_id PRIMARY KEY, release_id, membership_revision)
```

发布顺序：读取并记下 `parent_release_id` 与 `membership_revision` → 为受影响文档准备 staged generations → 从 parent 快照复制未变成员并替换本批成员 → 校验 manifest 与该 membership revision 中全部 `required` 文档一一对应、generation/revision/source/授权/保留期限有效、跨文档冲突和回归通过 → 在一个 registry 事务中以 parent release 和 membership revision 条件更新同一 current row（`release_id` 与 `membership_revision` 一起切换）。成员增删也必须先准备新的 membership revision，并在同一 release manifest 中体现；移除成员时先执行适用的撤权/删除阻断。若后端不支持事务，用单个具备 CAS 的 pointer store 作唯一发布点，manifest 必须先完整且不可变。CAS 失败说明另一 writer 已发布：基于新 parent 重建/重放并重验，或中止交由仲裁；禁止 last-writer-wins。旧 release 保留用于审计/回滚，但当前检索 gate 只允许 active pointer 指向的 release；授权撤销/删除仍立即 block 相关来源，不等待 release 切换或清理。

每个查询在第一次检索前读取并固定一个 `release_id`，该请求的所有检索轮次、缓存键和证据引用都绑定此 release，不能每轮重新读取 pointer。回答/工具动作发出前若当前 pointer 已变更，丢弃该请求基于旧 release 的证据并重查，或返回 stale/blocked；撤权、删除和到期按更严格的在途请求规则立即丢弃，不因固定快照而继续提供。

首个试点将 consistency scopes 设为不重叠；若一个变更依赖多个 scope，先合并成一个更高层 scope，或阻断并人工协调，不能假设多个 pointer 可原子切换。要求读到某批跨文档更新的调用方传 `expected_release_id`，按 `expected_event_id` 语义有界等待；超时回权威源或 stale/blocked。若检索后端不能在文本进入模型上下文前按 manifest gate，则更新期间 block 该 scope 并回权威源查询；不能先把新旧文档同时放进 prompt，再靠模型消歧。没有显式 consistency scope 的资料不获得跨文档原子性承诺。

对会比较或改写既有记录的构建器，维护计量至少按批次保存 `input_chunks`、库规模、变更类别、重试数、构建/embedding token 与耗时、更新后活跃/冷链字节数。报告每新增 chunk/token 的边际值及分桶趋势；不要只看全期总成本，因为它无法区分语料规模增长与算法成本斜率变化。趋势异常先排除重试、模型/提示版本和输入构成变化，再离线比较局部 compact 与完整 rebuild 的成本、回归质量、写入可见性和回滚能力；重建仅生成候选 generation，须通过现有发布门控后切换，不自动处置冷链源记录。

### 模型与索引版本迁移

回答模型、记忆写入/蒸馏模型、embedding 模型、检索/重排配置和 judge 是不同组件。每次比较固定其余组件并只变一个因素；记录精确版本、提示/预处理配置和索引 generation，避免把模型或检索栈变化的影响归因给记忆策略（MemDelta）。回答模型换代时，对同一冻结记忆快照分别评估旧/新 reader；若写入模型也变更，则从同一冻结原始来源生成独立候选记忆，按迁移方向分别比较，不覆盖现役记忆。保留来源历史以支持修复和重新蒸馏（Memory Portability）。

embedding 或其预处理/prefix 变更时，必须从可用且合规的原始来源完整重建到隔离的候选索引；不得把不同 embedding 空间混放在同一个索引中。用同一 query/task 集评估旧索引与候选索引的检索、端到端质量、成本和可见性。通过后才将候选 generation 接入现有 release/CAS 发布点；保留旧 generation 以支持回滚，并继续执行撤权、删除和保留期限 gate。若原始来源已处置，不能凭旧向量或摘要伪造“完整重建”。judge 换代需另做盲化并行校准，不与被评估的 memory/model 改动同时发生。

这些迁移流程是由小规模受控论文结果启发的工程护栏，不代表论文数值可外推到本 kit，也不要求新建一套迁移服务；复用现有 generation、评测模板和发布门控即可。

对包含个人信息或其他受限内容的部署，再维护独立于 chunk 索引的 `memory_use_authorization` 当前态/事件账本。它记录的是系统对某来源在某主体作用域和用途下的**有效授权判定**，不把模型一句“可以记住”当成持久化权限，也不把用户偏好与组织策略/来源 ACL 混为一类：

```text
authorization_scope_id, source_object_id, subject_scope_ref, purpose_id,
basis, decision, valid_from, valid_until, policy_version,
event_id, state, decided_at
```

- `subject_scope_ref` 使用部署方的 opaque ID，不存邮箱、姓名或其他直接身份信息；`basis` 标明判定依据类别（如明确用户指令、组织策略或来源 ACL），不复制敏感原文。
- `decision` 至少为 `allow` / `deny` / `ask`；current 指针行的 `state` 区分 `current` / `revoked`，历史事件未被 current pointer 指向即为 superseded。`allow` 必须有适用主体、用途和有效区间；不能将缺失期限解释为永久授权。若组织确实允许无固定到期时间，须由显式策略表示并设复核事件，不能靠 NULL 推断。
- 只有当前 policy version 下的 `allow` 才能放行；`deny`、`ask`、撤销、过期、版本不匹配或查询失败均阻止写入/读取。数据类别保留期限、事实有效期和授权有效期是三条独立约束，最终可用期限取各自允许范围的交集。
- 新记忆及其派生项要能追溯到来源对象和授权判定；授权按 `(source_object_id, subject_scope_ref, purpose_id)` 匹配，不把单个 authorization scope 固定写在 chunk 行上。派生项的有效允许范围不得宽于任何父来源；多来源父项应逐个复核并继承交集，无法表达/验证交集时不得合并或晋升。请求检索时重新校验当前授权，授权变化立即阻断检索、再结晶、缓存和在途答案，并触发对应副本处置。授权账本不能替代 ACL、保留策略或组织批准的实际政策。

该账本是可实现的接口契约，不代表本仓库已提供授权服务或任何特定法规合规结论。纯公开、非个人、非受限项目资料可沿用现有来源/ACL 与保留流程，不必建立个人授权记录。

下面是与本文 PostgreSQL 风格 registry 相符的**增量 schema 草案**，不是已运行 migration。事件表保留判定历史，current 表按来源对象、主体作用域和用途保存当前指针；检索时据来源 ID 匹配，不把一条授权写死在 chunk 上。部署时须把源对象/derived lineage 外键接到实际 registry，并制定授权元数据自身的保留期限：

```sql
CREATE TABLE memory_authorization_event (
  event_id TEXT PRIMARY KEY,
  authorization_scope_id TEXT NOT NULL,
  decision TEXT NOT NULL CHECK (decision IN ('allow', 'deny', 'ask')),
  basis TEXT NOT NULL,
  policy_version TEXT NOT NULL,
  valid_from TIMESTAMPTZ NOT NULL,
  valid_until TIMESTAMPTZ,
  review_at TIMESTAMPTZ,
  decided_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (event_id, authorization_scope_id),
  CHECK (valid_until IS NULL OR valid_until > valid_from),
  CHECK (
    (valid_until IS NOT NULL AND review_at IS NULL) OR
    (valid_until IS NULL AND review_at IS NOT NULL)
  )
);

CREATE TABLE memory_authorization_current (
  authorization_scope_id TEXT PRIMARY KEY,
  source_object_id TEXT NOT NULL,
  subject_scope_ref TEXT NOT NULL,
  purpose_id TEXT NOT NULL,
  current_event_id TEXT NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('current', 'revoked')),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (source_object_id, subject_scope_ref, purpose_id),
  FOREIGN KEY (current_event_id, authorization_scope_id)
    REFERENCES memory_authorization_event(event_id, authorization_scope_id)
);

CREATE INDEX memory_auth_lookup
  ON memory_authorization_current (subject_scope_ref, purpose_id, state);
```

每次授权变更先 append 一个事件，再在单个事务中更新 current pointer/state；失败则不改变当前指针。固定期限使用 `valid_until`；无固定期限的 allow 必须给出 `review_at`，过复核点后按过期阻断，直到写入新事件。撤销把 current state 设为 revoked 并指向对应事件，不能只追加一条历史事件却继续保留旧 allow 为 current。

检索适配器先从向量/词法后端拿候选 ID，再用 registry 过滤，只有返回下列 gate 通过的 chunk ID 才可进入模型上下文：

```sql
SELECT c.chunk_id, c.doc_id, c.generation_id, c.content_hash
FROM doc_chunk_registry AS c
JOIN doc_sync_state AS d
  ON d.doc_id = c.doc_id
 AND d.active_generation = c.generation_id
JOIN memory_authorization_current AS a
  ON a.source_object_id = c.doc_id
JOIN memory_authorization_event AS e
  ON e.event_id = a.current_event_id
WHERE c.chunk_id = ANY (:candidate_chunk_ids)
  AND c.status = 'active'
  AND d.state = 'active'
  AND a.subject_scope_ref = :subject_scope_ref
  AND a.purpose_id = :purpose_id
  AND a.state = 'current'
  AND e.decision = 'allow'
  AND e.policy_version = :expected_policy_version
  AND e.valid_from <= :now
  AND (e.valid_until > :now OR (e.valid_until IS NULL AND e.review_at > :now));
```

这只是单来源 chunk 的授权/版本过滤示例：`candidate_chunk_ids`、主体、用途、策略版本和时间都必须使用参数绑定；实际 ACL/tenant membership 仍需在同一次 gate 中单独校验。若一条派生 chunk 依赖多个受限父来源，检索 gate 必须验证当前主体/用途对**每个必需父来源**均有有效 allow（求授权交集），不能因任一来源允许就放行；复杂 lineage 的递归实现取决于部署 schema，未实现前禁止跨授权范围合并。返回证据前再次确认授权 event/policy version 未变化；若不能与授权写入形成同一事务，需按在途请求规则重检，变更即丢弃旧证据并重新检索或拒答。

- `doc_id`：源文件路径 / 原子笔记规范键（**不要用自增 ID**）
- `generation_id`：一次完整解析/切块版本的稳定标识；同一版本重跑复用，不产生重复 chunk
- `chunk_id`：`sha256(doc_id + 规范化chunk文本 + 文档内序号)`；内容相同则跨 generation 稳定，组合主键允许新旧 generation 暂时并存
- `source_revision`：来源 ETag/版本；没有来源版本时，以处理时重新读取的规范化全文 hash 作为 revision。处理迟到事件前先核对当前来源，旧 revision 不得覆盖新 revision
- `source_event_id`：与 `doc_sync_event` 一致，重复投递为 no-op；失败重试保留同一 ID
- `content_hash`：chunk 内容哈希；文档级 hash/revision 存在 `doc_sync_state`，用于快速判断是否变化
- `retention_policy_id` / `retention_until` / `disposition_reason`：记录策略、过期时间和处置原因；raw-log 与派生项也要能按来源关联到该 registry

### 5.2 同步顺序（先加后删）

```
1. 以 event_id 幂等登记；读取当前来源 revision/hash 和 ACL 版本。重复事件 no-op；来源 revision 可排序时拒绝较旧版本，若 ETag 等 revision 不可排序则重读权威来源并要求事件 hash 匹配当前 hash，不匹配时记录 stale_event 并处理最新状态，不回退索引
2. 对有授权账本的来源，在写入、再结晶、缓存命中和返回证据前读取当前 `memory_use_authorization` 判定；确认主体/用途匹配且 decision 为有效 `allow`。不得依赖提示词或旧的写入时判定；unknown/ask/deny/revoked/expired 一律拒绝并记脱敏结果码
3. 普通内容更新：仅在前一步授权通过后写入 staged generation → 校验 chunk 数/hash/ACL/授权 scope 元数据 → 发布前再次确认相同 policy version 仍是有效 allow，再切换 `active_generation` 和 `source_revision`。若授权在 staging 期间变化，删除/隔离 staged 数据并保持 blocked；无法将授权复核与发布放进同一事务时，记录竞态边界并在每次读取时继续 gate 当前授权
4. 检索只允许读取 doc_sync_state 当前 active generation 且状态为 active 的记录，并通过当前授权 gate；切换后旧 generation 立即不可见，再失效其依赖缓存
5. 对不再属于当前 generation 的旧 chunk 标 superseded；宽限期后幂等硬删除。重试沿用 event_id，半途失败由 registry 对账恢复，不重新暴露旧 generation
6. 删除/撤权/到期处置不走宽限可见期：先原子标记 deleting/revoked、阻断检索与再结晶并使缓存/在途请求失效，再做物理清理；失败时保持 blocked，不能回到 active
7. 记录 added/kept/removed 数、event_id、revision、generation 和各步骤状态；若 added==removed 且 kept==0，说明切分不稳定，告警
```

若向量载体无法按 `active_generation` 过滤，可用每代独立 workspace/collection 并通过受控路由切换当前 generation，但必须先由该部署版本的 API 契约测试证明能建 staging、验证来源集合并切路由。对 AnythingLLM，公开资料没有确立原生 generation filter/atomic alias；默认按 `11-hook-driven-memory/anythingllm-config.md` 的安全窗口流程先封锁旧来源、移除旧文档再重嵌验证。若调用侧无法按来源过滤，就暂停对应 workspace；不以先写后删的重叠窗口冒充原子发布。注册表状态变更、权限变化与工具副作用的原子性取决于具体后端；无法事务化时，按前述在途复核与工具侧授权处理并明确记录竞态边界。

### 5.3 定期对账（每周）

- 枚举源清单（本地活跃 Markdown）与 AnythingLLM workspace 文档清单
- 找「幽灵文档」（索引有、源没有）与「孤儿 chunk」（registry 有、源没有）
- 单次差异 >5% 时先人工确认再批量删，避免一次误删
- 换 embedding 模型 → 全量 re-embed 并重建 registry（向量空间不通用）

### 5.4 入库前冗余过滤

- 重叠 chunk 去重：相邻 chunk 重复文本 >30% 则合并或缩小 overlap
- 实体/主题冗余过滤：同一规范键 + 相同实体集的近似块只保留信息量最高的一篇（对应 arXiv:2604.24334 的 25%–36% 索引压缩）
- 切分按标题/段落语义，中文 200–500 字，chunk 前置所属章节标题

---

## 六、`memory-distill` 的新增步骤

在现有六步流程中插入两项（完整规范见 `12-lifecycle-and-evaluation/MEMORY-DISTILL-SKILL.md`）：

- **步骤 2 之前**：消费 raw_log 并按写入门控筛出真正的候选；未命中门控的只累计复现计数。
- **步骤 3 升级为「有界区域重写」**：按主题/任务族选 ≤30 条工作区域 → 只读证据 + 核查轨迹 → 合成替代集 supersede 原区域 → 原区域移入冷链。
- **步骤 4.5 容量降级**：按 `survival_score` 降级到预算 80% 以下，同步 AnythingLLM 移除活跃 workspace 文档，写降级审计日志。
- **步骤 5 增加对账**：执行 5.3，输出 missing / extra chunk 数。
- **步骤 6 增加稳态指标**：净增长率、边际收益、误降率、记忆滞后、索引对账差异。

---

## 七、监控与告警阈值（示例）

| 指标 | 计算周期 | 阈值 | 处置 |
|---|---|---|---|
| 活跃层占用率 | 每次写入后 | ≥80% / =100% | 启动降级 / 冻结准入 |
| 周净增长率 | 每周 | 连续 2 周 >0 且净收益未升 | 收紧写入门控 |
| 边际收益（每 100 条） | 每次评测 | ≤0 | 停止扩量，做区域重写 |
| 误降率 | 月度 | >5% | 重标生存价值权重 |
| 记忆滞后 | 每次容量恢复后 | >2pp | 检查冷链完整性与再结晶校验 |
| 索引对账差异 | 每周 | ≠0 | 执行 diff 同步；>5% 先人工确认 |
| 陈旧/降级命中率 | 每次评测 | 环比上升 | 前提复核或区域重写 |

---

## 八、最小启动清单（第一周只做这四件）

- [ ] 给 L2 `MEMORY.md`、L3 活跃笔记数、AnythingLLM 活跃 chunk 数设硬上限
- [ ] SessionEnd 在数据策略允许时追加带期限的最小 raw_log + 复现计数；复现只统计授权且未到期记录，关掉每轮强制抽取
- [ ] 建 `doc_chunk_registry`，把「插新不删旧」改成 diff 同步 + 软删除
- [ ] 注入 duplicate/out-of-order source event 与 staging、active-generation 切换、cache invalidation、物理清理中断；重试后状态收敛且任何失效版本都不可检索
- [ ] 若启用检索/答案缓存，缓存依赖带来源版本与授权范围的 chunk ID；更新、删除、撤权后验证依赖项失效，版本/权限策略改变时 key 隔离或清缓存；不具备可靠依赖追踪就关闭答案缓存
- [ ] 暂停一个已完成检索但尚未返回答案的模拟请求，再更新/删除/撤权其来源后恢复；确认旧证据不会发给用户，也不会驱动模拟工具动作。权限或来源状态查询失败时确认受限路径 fail closed；工具副作用前单独复核授权
- [ ] 在 `memory-distill` 报告里加上净增长率、活跃占用率、索引对账差异三项
