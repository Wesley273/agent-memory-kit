# Agent 记忆体系落地包

面向**企业内部 Claude Code 类编码 agent** 的记忆与知识体系方案。

目标：解决五种典型"遗忘"——跨会话丢偏好、长任务断片、知识问答答不准、多 agent 不共享、对话中的有效提醒记不住。

## 核心思路

**先看整体**：架构图与“研究依据 → 设计选择 → 工程落点 → 验证边界”追溯表见 [`00-architecture/four-layer-memory.md`](00-architecture/four-layer-memory.md)。表中的论文结果是设计参考，不代表本 kit 已复现论文指标；每个团队仍需用自己的任务集验证。

```mermaid
flowchart LR
  U[任务] --> L1[L1 指令]
  U --> L2[L2 常驻记忆 / 检索线索]
  L1 --> A[Agent]
  L2 --> A
  A --> R{需要历史证据?}
  R -->|是| Q[按查询类型路由]
  Q --> L3[L3 项目知识库]
  Q -->|需要共享/时序事实且已通过评测| L4[L4 权限约束的事实层<br/>权威记录 / 可选时序图]
  L3 --> A
  L4 --> A
  A -->|任务断点| CP[Checkpoint]
  CP --> ResumeGate[续跑前核验<br/>来源版本 / 权限 / 未决副作用]
  ResumeGate -->|有证据支持的动作| A
  A -->|策略允许时留证| Raw[最小化脱敏轨迹<br/>受保留期限约束]
  Raw --> DistillGate[门控与离线蒸馏]
  DistillGate --> Eval[容量治理 + 回归评测]
  Eval -->|通过后更新| L2
  Eval -->|通过后更新| L3
```

L1/L2 确定性加载，L3 按需检索；易变事实先查带来源与有效期的权威记录，L4 时序图仅在权限、需求和本地评测均支持时启用。Hook 负责在线触发，离线治理负责演化、降级与评测。完整职责边界和每项设计的论文/工程来源见架构文档。

### 一眼看懂：四层放哪儿，六阶段怎么走

上图是数据流；下面两张图分别回答「记忆按什么存放在哪」和「一条记忆从产生到淘汰怎么走」。

**四层按作用域划分**（蓝色 = 每会话开头确定性加载，青色 = 按需检索）：

![四层记忆架构](assets/four-layer-memory.svg)

白话版：L1 是写给 agent 的硬规矩，L2 是自动攒下的用户偏好与纠正，L3 是按需翻的项目知识库，L4 是跨团队共享、带权限与时效的事实。判断口诀是「**下次还要吗？谁还要？会不会变？**」——下次还要就落盘，别人也要就放共享层，会变就必须带时效且支持单条覆盖。其中「前 200 行 / 25KB」是 Claude Code 的平台加载上限，不是所有团队的统一预算；L4 与时序图谱均为可选项，见 `00-architecture/four-layer-memory.md`。

**六阶段是记忆的生命周期**（蓝色 = 在线快速路径，青色 = 离线深度治理，灰色 = 跨在线/离线）：

![记忆六阶段生命周期](assets/memory-lifecycle.svg)

白话版：会话中只做「取」和「留证」——开头定向加载、卡住时打断盲试、结束时脱敏留痕而不急着定稿；离线再慢慢「炼、治、降级」，最后用 A/B/C 三方对照验证记忆到底有没有真的帮上忙。**阶段 4/5/6 是「玩具」与「能长期运行」的分水岭**：只做捕获和检索，知识库会随会话数线性腐化。在线 Hook（1–5s 延迟预算，只产候选增量）与离线 `memory-distill`（全量四操作、冲突仲裁、评测回归）不可互替，详见 `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md`。

记忆不是一个知识库，而是**四层 + 六阶段生命周期 + 评测闭环**：

- 四层：指令层（CLAUDE.md）→ 自动记忆层（auto memory）→ 知识库层（AnythingLLM + 混合检索）→ 共享事实层（权威记录为基线，时序图按需启用）
- 六阶段：捕获 → 存储 → 检索与蒸馏 → 维护演化（ADD/UPDATE/DELETE/NOOP）→ 遗忘 GC → 评测
- 在线与离线分工：**Hook 负责开头取、卡住查、结尾产候选**；**`memory-distill` skill 负责全量沉淀、冲突仲裁、整理与评测回归**

> 关键认知 1：上下文窗口变大解决的是"一次能放多少"，记忆层解决的是"该记什么、记多久、给谁看"，两者不是替代关系。
>
> 关键认知 2：单次稠密向量排序对精确标识、否定/聚合、多跳、时序缺少保证，但完整检索系统可用词法检索、元数据过滤、阈值与结构化查询补足。必须命中的信息（偏好/铁律/断点）走文件确定性加载；检索按查询类型分流，详见 `10-retrieval-paradigm`。
>
> 关键认知 3：**Hook 可把记忆动作绑定到会话事件**——在目标 agent 支持并正确配置对应 hook、且脚本成功执行时，完成会话开头检索、卡住时查询、会话结束留证与门控；不同平台的事件名、输入和失败语义需按其文档适配。L3 可选 AnythingLLM（内置 LanceDB），其混合检索能力需在部署版本上校准。详见 `07-config`、`11-hook-driven-memory` 与 `13-memory-homeostasis`。
>
> 关键认知 4（生命周期完善）：**记忆必须可演化、可评测**。用 `{ADD, UPDATE, DELETE, NOOP}` 四原语替代模糊的「覆盖」，用离线 `memory-distill` skill 做全量治理，并用「三方对照（无记忆 / 纯轨迹搜索 / 蒸馏记忆）」量净收益、蒸馏增量与「记忆税」；评测还要覆盖记忆是否正确影响后续工具行动，并对小样本结果做配对复核。详见 `12-lifecycle-and-evaluation`。
>
> 关键认知 5（稳态治理）：**只进不出的记忆系统会熵增到失效**。四原语解决正确性，不解决容量；必须给每层设硬上限，用「原始记录留证 + 复现才巩固 + 可逆保真度降级（FULL→COMPRESSED→SKELETAL→TRACE）+ 有界区域重写 + 向量库对账」把无限增长变成稳态。详见 `13-memory-homeostasis`。
>
> 关键认知 6（Token-space 学习，Letta 对照）：**留证 ≠ 拿现场搜索当记忆，蒸馏也不是所有记忆的必经路径**。高复现且需要稳定影响后续行为的结论，可在对照评测通过后进入常驻层；低频事件和未验证的蒸馏结果留在冷链按需检索。L2 同时充当「检索触发器」，git worktree 并发先作为受预算约束的试点，评测须用「无记忆 / 纯轨迹搜索 / 蒸馏记忆」三方对照。详见 `14-token-space-learning`。

## 架构、优化主线与参考来源

**核心思路一览**：四层架构、六阶段生命周期与逐次优化都不是拍脑袋定的，每一项都能追到下面的研究文献或产品文档；本 kit 只迁移**机制、指标结构与工程护栏**，不移植论文数值，不照搬研究者的运行时或基准分数。逐篇「研究依据 → 设计选择 → 工程落点 → 验证边界」完整追溯表见 [`00-architecture/four-layer-memory.md`](00-architecture/four-layer-memory.md)。

```mermaid
flowchart LR
  subgraph Line[架构与优化主线]
    direction TB
    S1[四层架构<br/>L1 指令 / L2 自动记忆 / L3 知识库 / L4 事实层]
    S2[Hook 驱动闭环<br/>开头取 / 卡住查 / 结尾门控]
    S3[六阶段生命周期 + 四原语<br/>ADD / UPDATE / DELETE / NOOP]
    S4[稳态治理与显式遗忘<br/>硬上限 / 可逆降级 / 索引对账]
    S5[Token-Space 检索触发器<br/>动态 pin/unpin / 三方对照]
    S6[恢复与安全重试量化<br/>进度保留率 / 非幂等重放违规]
    S1 --> S2 --> S3 --> S4 --> S5 --> S6
  end
  subgraph Refs[参考文献中的来源]
    direction TB
    R1[Claude Code memory<br/>RAG 与混合检索]
    R2[Hook 事件语义 / Concord<br/>source-linked observation]
    R3[Memory-R1 / Mem2ActBench<br/>MemoryAgentBench]
    R4[CrystalMem / LightMem<br/>RecMem / Memory Tax]
    R5[Letta Context Repositories<br/>FrontierMemory / STALE]
    R6[Recoverability as a System Primitive<br/>AgentRewind]
  end
  subgraph Land[工程落地方向]
    direction TB
    P1[01-claude-md / 02-auto-memory<br/>03-knowledge-base / 11-anythingllm-config]
    P2[07-config / 11-hook-driven-memory]
    P3[12-lifecycle-and-evaluation<br/>examples/minimal/memory_kit]
    P4[13-memory-homeostasis<br/>RETENTION-DISPOSITION]
    P5[14-token-space-learning<br/>TOKEN-SPACE-POLICY]
    P6[05-checkpoint<br/>EVALUATION-REPORT-TEMPLATE]
  end
  S1 -.参考.-> R1
  S2 -.参考.-> R2
  S3 -.参考.-> R3
  S4 -.参考.-> R4
  S5 -.参考.-> R5
  S6 -.参考.-> R6
  S1 --> P1
  S2 --> P2
  S3 --> P3
  S4 --> P4
  S5 --> P5
  S6 --> P6
```

| 架构层 / 优化点 | 解决什么 | 参考来源（见「参考文献」） | 工程落点 | 验证与边界 |
|---|---|---|---|---|
| 四层记忆（L1–L4） | 必须命中的偏好/铁律确定性加载，历史证据按需检索；易变事实查权威记录 | Claude Code 官方 memory 文档；Weller et al. 单向量表达边界；BM25 / 混合检索研究 | `00-architecture`、`01-claude-md`、`03-knowledge-base`、`10-retrieval-paradigm` | 按查询类型路由；L4 时序图仅在权限与本地评测支持时启用 |
| Hook 驱动闭环 | 开头定向取、卡住打断盲试、结尾留证与门控 | Claude Code Hook 事件语义；Concord 的 source-linked observation | `07-config/hook-examples.md`、`11-hook-driven-memory/` | 只在目标 agent 支持且脚本成功执行时成立；AnythingLLM 混合检索需在部署版本上校准 |
| 六阶段生命周期 + 四原语 | 记忆可演化、可评测；「相似 ≠ 覆盖」，避免新旧版本并存 | Memory-R1 `{ADD, UPDATE, DELETE, NOOP}`；Mem2ActBench 行动落地；MemoryAgentBench | `12-lifecycle-and-evaluation/`、`examples/minimal/memory_kit/store.py` | 21 条 TDD 测试守护四原语与写入/读取门控；不迁入 RL 训练流程 |
| 稳态治理与显式遗忘 | 活跃层设硬上限，原始留证 + 复现才巩固 + 可逆降级 + 索引对账 | CrystalMem 可逆降级；LightMem 在线/离线解耦；RecMem 复现门控；Memory Tax 净收益 | `13-memory-homeostasis/`、`RETENTION-DISPOSITION.md` | `30 天 / 3 次 / 80%` 等为本地试点启发式；到期删除须覆盖派生笔记、索引与评测副本 |
| Token-Space 与三方对照 | L2 兼作检索触发器；用无记忆 / 纯轨迹搜索 / 蒸馏记忆量净收益与记忆税 | Letta Context Repositories / FrontierMemory；STALE 组合回归；Dwork et al. holdout 复用 | `14-token-space-learning/`、`TOKEN-SPACE-POLICY.md` | 借鉴机制、不迁入 Letta runtime；主指标须预注册，小样本只作诊断 |
| 恢复与安全重试量化 | 在「非幂等重放违规 = 0」硬护栏下量已验证进度保留率与重执行开销 | Zhang & Liu *Recoverability as a System Primitive*；Zhuang et al. *AgentRewind* | `05-checkpoint/checkpoint-protocol.md`、`EVALUATION-REPORT-TEMPLATE.md`「多步任务恢复与安全重试」 | 只迁移指标结构与归因纪律；工作区外副作用无 undo 路径，未知状态非幂等动作不自动重放 |

## 目录导航

| 文件 | 作用 | 对应症状 |
|---|---|---|
| [00-architecture/four-layer-memory.md](00-architecture/four-layer-memory.md) | 四层记忆架构与职责边界 | 全部 |
| [01-claude-md/CLAUDE.md.example](01-claude-md/CLAUDE.md.example) | 项目级指令模板 | 丢偏好、提醒记不住 |
| [01-claude-md/user-CLAUDE.md.example](01-claude-md/user-CLAUDE.md.example) | 用户级全局指令模板 | 丢偏好 |
| [01-claude-md/rules-and-skills.md](01-claude-md/rules-and-skills.md) | 路径规则与 skill 的分流原则 | 记不住、指令失焦 |
| [02-auto-memory/auto-memory-rules.md](02-auto-memory/auto-memory-rules.md) | auto memory 触发规矩（写什么/何时写） | 提醒记不住、丢偏好 |
| [03-knowledge-base/KB-STANDARD.md](03-knowledge-base/KB-STANDARD.md) | 知识库组织总规范 | 答不准 |
| [03-knowledge-base/atomic-note-template.md](03-knowledge-base/atomic-note-template.md) | 原子笔记模板 | 答不准 |
| [03-knowledge-base/frontmatter-schema.md](03-knowledge-base/frontmatter-schema.md) | 元数据字段定义 | 答不准 |
| [04-work-docs/WORKDOCS-ONBOARDING.md](04-work-docs/WORKDOCS-ONBOARDING.md) | 大量工作文档如何组织进知识体系 | 答不准、沉淀 |
| [05-checkpoint/checkpoint-template.md](05-checkpoint/checkpoint-template.md) | 中期记忆：断点续跑模板 | 长任务断片 |
| [05-checkpoint/checkpoint-protocol.md](05-checkpoint/checkpoint-protocol.md) | checkpoint 读写淘汰协议 | 长任务断片 |
| [06-multi-agent/shared-memory-design.md](06-multi-agent/shared-memory-design.md) | 多 agent 共享记忆与选型 | 多 agent 不共享 |
| [07-config/hook-examples.md](07-config/hook-examples.md) | 强制规则、三触发点 Hook 配置与权限隔离 | 提醒记不住、合规、不回想不沉淀 |
| [08-tech-selection/TECH-SELECTION.md](08-tech-selection/TECH-SELECTION.md) | 技术选型指导（记忆层/向量库/Embedding/RAG/部署） | 全部 |
| [09-implementation/ROLLOUT-PLAN.md](09-implementation/ROLLOUT-PLAN.md) | 分阶段实施清单（版本/部署/验收标准） | 全部 |
| [10-retrieval-paradigm/VECTOR-LIMITATIONS-AND-ALTERNATIVES.md](10-retrieval-paradigm/VECTOR-LIMITATIONS-AND-ALTERNATIVES.md) | **向量天然劣势与替代方案：按查询类型路由** | 答不准 |
| [11-hook-driven-memory/HOOK-DRIVEN-MEMORY.md](11-hook-driven-memory/HOOK-DRIVEN-MEMORY.md) | **范式升级：Hook 驱动的记忆闭环（开头取/卡住查/结尾留证+门控）** | 全部、盲目探索卡住 |
| [11-hook-driven-memory/anythingllm-config.md](11-hook-driven-memory/anythingllm-config.md) | **AnythingLLM 本地载体配置与混合检索真伪校准** | 答不准、沉淀 |
| [12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md](12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md) | **六阶段生命周期、四操作原语、评测闭环与在线/离线分工** | 全部、过期/矛盾/净收益 |
| [12-lifecycle-and-evaluation/EVALUATION-REPORT-TEMPLATE.md](12-lifecycle-and-evaluation/EVALUATION-REPORT-TEMPLATE.md) | **A/B/C 评测记录模板：数据隔离、预算、配对结果与复用成本** | 评测口径不一致、结果难复核 |
| [12-lifecycle-and-evaluation/MEMORY-DISTILL-SKILL.md](12-lifecycle-and-evaluation/MEMORY-DISTILL-SKILL.md) | **`memory-distill` skill 规范：全量沉淀/更新/整理/评测回归** | 记忆污染、知识库腐化 |
| [13-memory-homeostasis/MEMORY-HOMEOSTASIS.md](13-memory-homeostasis/MEMORY-HOMEOSTASIS.md) | **范式升级：稳态预算、显式遗忘、可逆降级与索引卫生（2025–2026 论文）** | 原子笔记/memory/向量库无限增长 |
| [13-memory-homeostasis/HOMEOSTASIS-POLICY.md](13-memory-homeostasis/HOMEOSTASIS-POLICY.md) | **稳态可执行配置：容量预算、生存价值公式、写入门控、索引对账** | 无限增长、检索稀释、陈旧命中 |
| [13-memory-homeostasis/RETENTION-DISPOSITION.md](13-memory-homeostasis/RETENTION-DISPOSITION.md) | **到期处置 runbook 与 manifest：dry-run、幂等重试、派生副本核验** | 冷链无限留存、索引/备份残留、部分删除误报完成 |
| [14-token-space-learning/TOKEN-SPACE-LEARNING.md](14-token-space-learning/TOKEN-SPACE-LEARNING.md) | **第五次范式升级：Letta 对照、Search vs Dreaming、四条可吸收机制与不照搬边界** | 检索触发、离线学习效率、评测升维 |
| [14-token-space-learning/TOKEN-SPACE-POLICY.md](14-token-space-learning/TOKEN-SPACE-POLICY.md) | **可执行规范：检索线索表、动态 pin/unpin、worktree 并发试点、三方对照评测** | 主动检索、蒸馏提速、证明加工净收益 |
| [CHANGELOG.md](CHANGELOG.md) | 按主题归并的变更记录、被取代的中间提交与已知冗余 | 版本追溯、评审与去重 |
| [examples/minimal/README.md](examples/minimal/README.md) | 最小 P0 可运行样例与 TDD 规约测试（零依赖） | 落地验证、回归守护 |

## 落地顺序（按见效速度）

> **先跑最小闭环**：P0（1–2 天）只做第 1 步 + 第 7 步的三方对照基线 + 第 8 步的容量硬上限；评测证明有净收益后再开 P1 推荐项。可运行的参考实现与 21 条 TDD 守护测试见 [`examples/minimal/`](examples/minimal/README.md)。第 5–9 步为贯穿全程的治理项，其中跨文档原子发布（release manifest / CAS）、worktree 并发分片与 L4 时序图属于 **P2 可选**，仅在多 agent 或大规模场景、且基线跑稳后启用，避免治理税压过记忆收益。

1. **P0（1–2 天）**：把 `01-claude-md` 两份模板改成你团队的真实约定，部署 CLAUDE.md；在 `02-auto-memory` 的触发规矩写进全局指令。
2. **P1**：按 `03-knowledge-base` 规范重组知识库；有大量存量文档先读 `04-work-docs`。
3. **P2**：把 `05-checkpoint` 协议接入 agent 的任务循环。
4. **P3**：多 agent 场景按 `06-multi-agent` 选型并落地共享层。
5. **贯穿全程的检索策略**：先读 `10-retrieval-paradigm` 理解向量边界，再按 `08-tech-selection` 的路由表选型，最后照 `09-implementation` 的阶段验收落地。
6. **贯穿全程的触发机制**：按 `11-hook-driven-memory` 接入 Hook 闭环。顺序不可反：**先落稳 SessionEnd 候选沉淀 + 去重/覆盖，再做卡住检索，最后做 SessionStart 检索**。L3 载体见 `anythingllm-config.md`。
7. **贯穿全程的治理与评测**：先跑「三方对照」建立基线，再启用 `memory-distill` skill 定期全量沉淀与整理；每次变更后跑配对分层评测，区间跨 0 时复审/重复评测，持续负向证据再收紧写入门控或回滚。见 `12-lifecycle-and-evaluation`。
8. **贯穿全程的稳态控制**：先设容量硬上限与获批的原始记录保留期限，让 SessionEnd 只在数据策略允许时留最小证据、不强制抽取；再做向量库 diff 同步与对账，最后接入保留期校验、可逆降级与有界区域重写。见 `13-memory-homeostasis`。
9. **贯穿全程的 token-space 治理**：先写 L2 检索线索表并跑三方对照基线，再制度化动态 pin/unpin，最后在 `memory-distill` 试点 worktree 并发分片。见 `14-token-space-learning`。

## 合规红线

- 知识库目录**不要放**密钥、身份证号、银行账号——一旦进入检索链路会被切片并被模型读取。
- 记忆读取权限按角色隔离，越权读取要拦得住。
- 私有化交付时，把记忆层边界、存储位置、读取审计一并说明。
- 原始轨迹与派生记忆按数据类别配置保留期限；加密、归档或设为 `outdated` 都不等于永久保留。到期清理需同步覆盖派生笔记、检索索引和评测副本。

## 参考文献

以下来源用于形成架构假设与工程设计；论文结果来自各自作者、基准与配置，**不代表本 kit 已复现其成绩**。架构、优化主线与参考来源的总览见上文「架构、优化主线与参考来源」，逐篇「研究依据 → 设计选择 → 工程落点 → 验证边界」见 [架构图与追溯表](00-architecture/four-layer-memory.md)。新增或修订论文时先在该追溯表登记，此处同步链接、对应优化点与一句话说明，避免两处各自维护造成口径漂移。

### Agent 记忆与评测

- Zhang and Liu. [Recoverability as a System Primitive for Long-Horizon AI Agents](https://arxiv.org/abs/2609.13672), 2026 preprint. 指出保存的状态不必然是可复用的恢复点，恢复动作应绑定支持证据并允许拒绝自动继续；准确的字节还原与最终任务成功可能掩盖不被允许的起点。对应优化点：checkpoint 续跑前核验来源/权限/副作用，显式选择 continue、revalidate、replay、rollback 或 stop；对应评测指标：已验证进度保留率、重执行开销（`总动作尝试数 − 最终有效轨迹中的不同正向步骤数`）、非幂等重放违规与误阻断率，见 `EVALUATION-REPORT-TEMPLATE.md`「多步任务恢复与安全重试」。论文的 4 项确定性 + 20 项配对挑战及其动作计数属于作者设置，这里只迁移指标结构与「恢复决策需独立评测」的纪律，不外推数值或延迟/token 结论。
- Zhuang et al. [AgentRewind: Recoverable Execution for Long-Horizon LLM Agents](https://arxiv.org/abs/2608.14380), 2026 preprint. 将 agent 上下文与受控环境的对齐检查点用于长任务恢复，保留前缀从执行日志恢复而非重执行，并注入累积的回滚记忆；对应优化点：checkpoint 记录来源版本、未决操作 ID 和可观察结果，故障回放按任务级配对评估恢复；对应评测指标：任务成功率与平均清单进度（部分进度）、配对恢复率与进度提升。论文明确工作区外（网络请求、外部服务、工作区外进程）无 undo 路径，这直接支撑本 kit「未知状态的非幂等动作不自动重放」硬护栏。本文不引入环境快照运行时，也不外推 MettleBench / Terminal-Bench 分数。
- Wang. [MemDelta: Controlled Baselines and Hidden Confounds in Agent Memory Evaluation](https://arxiv.org/abs/2606.29914), 2026 preprint. 在 LongMemEval-S 和其模型/检索栈中展示回答模型、embedding 与检索管线是记忆评测的混杂因素；对应落点：一次只变一个组件，报告模型/embedding/检索/judge 版本，并固定其余设置。论文数字不外推为本 kit 的效果。
- Goyal and Ray. [Does Your Agent’s Memory Survive a Model Upgrade? A Controlled Study of Memory Portability](https://arxiv.org/abs/2609.05339), 2026 preprint. 在 48 个合成历史、两种小模型上比较 reader/writer 迁移、表示形式与 embedding 迁移；作者报告迁移方向不对称、混合 embedding 未达到完整重嵌的收益，且保留原始来源有助于修复。对应落点：按方向进行迁移评测、隔离构建完整候选索引、保留可用源证据与旧 generation；不采用其数值作通用阈值。
- Hu, Wang, McAuley. [Evaluating Memory in LLM Agents via Incremental Multi-Turn Interactions](https://arxiv.org/abs/2507.05257)（提出 MemoryAgentBench；arXiv v4，2026-06）。多轮记忆能力维度与评测设计。
- Chen et al. [Relevance Is Not Sufficient Evidence: Detecting Evidence Gaps Before Generation in RAG (RINSE)](https://arxiv.org/abs/2609.37469), 2026 preprint. 区分片段语义相关与能实际回答问题的证据，并在生成前判断证据充分度；对应工程落点：按完整/部分支持、相关无答案、缺失和冲突分层，报告作答准确率、coverage 与误拒率；本 kit 不移植论文分数或模型延迟。
- Dong et al. [Know Before You Fetch: When Does Confidence-Based Retrieval-Budget Allocation Pay Off?](https://arxiv.org/abs/2606.29959), arXiv v2 (2026-11). 在匹配平均 passage 预算下比较 confidence-based 分配与简单固定策略，显示收益取决于预算、语料和模型，probe latency 可能抵消收益；对应工程落点：仅作为可选实验，必须报告同预算基线、零检索比例与探测成本，不默认启用 adaptive top-k。
- Yan et al. [Memory-R1: Enhancing Large Language Model Agents to Manage and Utilize Memories via Reinforcement Learning](https://arxiv.org/abs/2508.19828), arXiv v5, 2026-01. 四操作记忆管理与 outcome-driven 评测；本 kit 借鉴机制，不采用其 RL 训练流程。
- Shen et al. [Mem2ActBench](https://aclanthology.org/2026.acl-long.370/), ACL 2026. 评测记忆对工具选择和参数 grounding 的作用。
- Pulipaka et al. [Hidden in Memory: Sleeper Memory Poisoning in LLM Agents](https://arxiv.org/abs/2605.15338), arXiv v2 (2026-05-18). 研究外部文档、网页或仓库内容导致伪造记忆写入，并在后续会话被召回、影响代理行动的延迟攻击链；对应工程落点：`12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md` 的记忆安全组，按 Write/Retrieve/Execute/Repair 分段，用模拟工具测危险行动、误拦和修复后复发；论文成功率不外推为本 kit 的基线。
- Chen et al. [MemSecBench: Tracking Agent Memory Poisoning from Persistence to Consequence and Repair](https://arxiv.org/abs/2607.27080), 2026 preprint. 以隔离 runtime 和固定 agent/backend 配置追踪写入、行动后果及修复；对应工程落点：评测报告逐检查点记录分母、判定证据和修复复发，不把不同生命周期阶段折叠成单一分数。
- Das et al. [Trojan Hippo Bench: A Dynamic Benchmark for Persistent Memory Attacks and Defenses in LLM Agents](https://arxiv.org/abs/2605.01970), arXiv v4 (2026-09-28). 研究工具输出植入、延迟触发与防御的效用代价；对应工程落点：用模拟工具隔离副作用，并同时报告安全结果和合法任务效用变化。论文结果仅适用于其评测配置。
- He et al. [MemoryArena: Benchmarking Agent Memory in Interdependent Multi-Session Agentic Tasks](https://proceedings.mlr.press/v306/he26am.html), ICML 2026. 多会话任务、行动和环境反馈闭环评测。
- Wang et al. [EvoMemBench: Benchmarking Agent Memory from a Self-Evolving Perspective](https://arxiv.org/abs/2605.18421), 2026 preprint. 以记忆范围（单次/跨会话）和内容（知识/执行）交叉组织评测；报告长上下文仍具竞争力、不同记忆形式没有普适优势。对应工程落点：评测报告把任务族和记忆机制分层记录，保留无记忆与轨迹搜索对照。
- Mishra and Mishra. [Measuring How Persistent Memory Changes the Actions and Costs of Language Model Agents That Use Tools (MERIT)](https://arxiv.org/abs/2609.05441), 2026 preprint. 检查记忆对工具行动的边际作用、时序呈现、冲突解决与成本；对应工程落点：`12-lifecycle-and-evaluation/` 新增旧值行动率与显式/无提示更新切片，且继续按本地任务评估。
- Xia, Wu, and Park. [Passes Alone, Fails Together: Benchmarking Semantic Coordination in Parallel LLM-Agent Development (STALE)](https://arxiv.org/abs/2609.25396), 2026 preprint. 对单个 patch 与 patch 组合运行同一测试，把组合后新增失败作为语义干扰；对应工程落点：`14-token-space-learning/TOKEN-SPACE-POLICY.md` 在 worktree 并行蒸馏中加入分片单独回归 + 合并后回归。作者报告的构造任务与 mined PR 结果差异很大，不能外推为本 kit 的并发干扰率。
- Uddin et al. [From Recall to Forgetting: Benchmarking Long-Term Memory for Personalized Agents (Memora)](https://arxiv.org/abs/2604.20006), 2026 preprint. 覆盖记忆、推理和推荐任务，并关注无效旧记忆复用；对应工程落点：评测模板记录新旧值同在时的旧值回答/行动率。其 FAMA 指标不直接移植为本 kit 的通用分数。
- Yagubyan. [The Coin Flip Judge? Reliability and Bias in LLM-as-a-Judge Evaluation](https://arxiv.org/abs/2606.13685), 2026 preprint；Qian et al. [Who can we trust? LLM-as-a-jury for Comparative Assessment](https://proceedings.mlr.press/v306/qian26i.html), ICML 2026. 研究自动评审的运行间波动、位置偏差和评审可靠性差异。对应工程落点：评测报告登记盲化、重复判分、顺序互换与人工抽样复核；不把论文中的数值当成本项目阈值。
- Dwork et al. [Generalization in Adaptive Data Analysis and Holdout Reuse](https://proceedings.neurips.cc/paper_files/paper/2015/hash/bad5f33780c42f2588878a9d07405083-Abstract.html), NeurIPS 2015. 研究根据同一 holdout 的反馈自适应提出和选择后续假设时产生的泛化风险；对应工程落点：把调参与确认任务隔开，记录 holdout 查看/使用历史，固定样本分析或预先登记有效的序贯查看方案。这里采用数据隔离的简化工程实践，不声称实现论文的 reusable-holdout 机制。
- Sutariya and Petersen. [meval: A Statistical Toolbox for Fine-Grained Model Performance Analysis](https://arxiv.org/abs/2512.17409), 2025 preprint. 针对细粒度模型评测讨论分组指标选择、不确定性与多重比较；对应工程落点：预登记少量关键发布切片、对小分层报告分子/分母和效应区间，其他切片明确标为探索性。论文工具面向医疗影像，本 kit 不复用其分数或具体统计实现。

### 记忆治理与检索

- Zhang et al. [Useful Memories Become Faulty When Continuously Updated by LLMs](https://arxiv.org/abs/2605.12978), arXiv v2 (2026-08). 受控设置中的连续巩固退化结果；支持保留原始轨迹并门控巩固，不直接外推为所有系统都会退化。
- Ye et al. [Auto-Dreamer: Learning Offline Memory Consolidation for Language Agents](https://arxiv.org/abs/2605.20616), 2026 preprint. 离线区域重写与来源轨迹核查。
- Dai et al. [RecMem: Recurrence-based Memory Consolidation for Efficient and Effective Long-Running LLM Agents](https://arxiv.org/abs/2605.16045), ACL 2026 Findings. 复现触发巩固。
- Fang et al. [LightMem: Lightweight and Efficient Memory-Augmented Generation](https://arxiv.org/abs/2510.18866), ICLR 2026 (arXiv v4, 2026-02). 感官过滤、主题短时记忆和睡眠期更新；效率数字依论文模型与数据设置。
- Wang. [Mnemon: Raw Records, Fast Judgments, Slow Thoughts](https://arxiv.org/abs/2609.36059), 2026 preprint. 带时间戳原始记录、快速筛选与后台整理的分工。
- He et al. [Memory Tax: Dissecting the Net Value of Agent Memory](https://arxiv.org/abs/2610.34073), 2026 preprint. 对照 raw-history RAG，按 retrieval scope 调整比较预算，并报告质量与成本；多基准中不少专用记忆系统低于 naive RAG，仅适用于论文所测系统和配置。
- Omri et al. [Agent Memory: Characterization and System Implications of Stateful Long-Horizon Workloads](https://arxiv.org/abs/2606.06448v2), IISWC 2026；作者的[phase-aware profiler](https://github.com/Tambe-Lab/agent-memory-profiling). 对十种系统和两套 benchmark 分析构建、检索、生成阶段及长程 workload；对应工程落点：分开报告初建/更新/维护/存储/检索组装/生成成本，并记录异步写入可见性和 stale query。论文 workload 与 profiler 支持范围有限，项目不把论文性能数字当成本地目标，也不依赖该 profiler 才能实施。
- Verma et al. [Safe and sufficient caching: Per-request validated evidence reuse for production retrieval-augmented generation](https://www.amazon.science/publications/safe-and-sufficient-caching-per-request-validated-evidence-reuse-for-production-retrieval-augmented-generation), EMNLP 2026. 将缓存复用是否可接受绑定到当前请求者权限与来源新鲜度，并缓存带 provenance 的证据；对应工程落点：`13-memory-homeostasis/MEMORY-HOMEOSTASIS.md` 缓存一致性规则及失效指标。论文内网 QA 数字是作者在其系统上的结果，不外推为本 kit 的保证。
- [OWASP RAG Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/RAG_Security_Cheat_Sheet.html). 工程安全参考：每个 chunk 继承访问控制、更新/删除/撤权级联清理向量与响应缓存，并测试权限变更、缓存泄漏、数据删除和工具调用；对应落点补充在 `13-memory-homeostasis/` 的缓存及在途请求复核规则。按安全指引落地不代表本 kit 已通过部署审计。
- Shen et al. [Revoked but Still Authoritative: An Empirical Study of Revocation Enforcement in Agent-Memory Systems](https://arxiv.org/abs/2609.08258), 2026. 对 5 种系统测撤销状态记录、暴露与读取时执行；研究发现仅保留标记并不等于检索拦截。对应落点：registry/read adapter gate、不可查询时 fail closed、撤销暴露率与误拦率分项评测。论文的系统和样例结果不代表本 kit 或具体部署表现。
- Margalit et al. [Governed Shared Memory for Multi-Agent LLM Systems](https://arxiv.org/abs/2606.24535), 2026 preprint. 将未授权泄漏、陈旧传播、矛盾持续与来源链丢失列为共享记忆故障，并报告其 MemClaw 写入/去重与异步矛盾检测的次序问题；对应落点：对必须整体一致的跨文档事实组采用 release manifest + CAS pointer，并做双 writer、失败中断和撤权竞态回归。论文报告来自作者实现与评测，不代表本 kit 已实测或得到同等保障。
- Chen. [Auth2State: Benchmarking Personalized Privacy in LLM Agent Memory](https://arxiv.org/abs/2612.40465), 2026 preprint. 在合成 persona、事实和生命周期事件上分别检查模型授权决策、记忆存储状态与后续读回，揭示三者可能脱节。对应落点：个人/受限记忆的主体-用途授权账本、读写时重校验、授权到期/撤销/删除后的副本核验。论文结果不是本 kit 的合规证明或部署测量。
- Liu et al. [When Agent Context Goes Stale: Incoherence in Volatile Agent Context](https://arxiv.org/abs/2610.05281), 2026 preprint. 研究源修改后仍残留在 prompt 中的工具观察；对应落点：`11-hook-driven-memory/HOOK-DRIVEN-MEMORY.md` 的 source-linked observation、变更失效与动作前复核，以及 checkpoint freshness 字段。其受控文件 benchmark 不能证明任意 runtime/MCP 上的效果。
- Wang et al. [MemTrapBench: Benchmarking Cognitive Traps in LLM Memory Use](https://arxiv.org/abs/2608.20202), 2026 work-in-progress preprint. 评估检索记忆对当前推理的负向影响；不代表所有任务都会受损。
- Ren and Zhang. [When Nothing Announces the Change: Derivation-Certificate Memory under Silent Environment Drift](https://arxiv.org/abs/2611.40585), 2026 preprint. StaleWorld 的 AppWorld 静默漂移评测与 premise certificate 机制；结果限于其测试设置。
- Zhou et al. [Are We Ready For An Agent-Native Memory System?](https://arxiv.org/abs/2606.24775), 2026 preprint. 从数据管理角度比较记忆系统模块与维护策略。
- Wu and Huang. [CrystalMem: Elastic Memory for Self-Evolving LLM Agents via Knowledge Crystallization](https://arxiv.org/abs/2608.00303), 2026 preprint. 可逆降级与验证性再结晶；本 kit 的状态名和策略参数是工程适配。
- Zou et al. [Remember the Decision, Not the Description: A Rate-Distortion Framework for Agent Memory](https://arxiv.org/abs/2605.10870), 2026 preprint (v2, 2026-12). 以决策损失而非描述相似度看记忆压缩。
- Weller et al. [On the Theoretical Limitations of Embedding-Based Retrieval](https://arxiv.org/abs/2508.21038), ICLR 2026. 单向量检索表达能力边界。
- Akarsu et al. [From BM25 to Corrective RAG: Benchmarking Retrieval Strategies for Text-and-Table Documents](https://arxiv.org/abs/2604.01733), 2026 preprint. 异构文本/表格语料上的检索策略比较。
- Strich et al. [T²-RAGBench: Text-and-Table Benchmark for Evaluating Retrieval-Augmented Generation](https://aclanthology.org/2026.eacl-long.8/), EACL 2026. 文本与表格 RAG 评测集。
- Yoon et al. [Reranking Misses the Bridge: Diagnosing Multi-Hop RAG Failures with Grounded-Bridge Reranking](https://arxiv.org/abs/2612.06892), AAAI 2027 接收论文的扩展预印本. 多跳候选覆盖与重排诊断；GBR 的基准结果不代表本地收益。
- Tang and Yang. [MultiHop-RAG: Benchmarking Retrieval-Augmented Generation for Multi-Hop Queries](https://arxiv.org/abs/2401.15391), 2024 preprint. 多跳查询及其支持证据基准。
- [Milvus Vector Graph RAG](https://github.com/zilliztech/vector-graph-rag), project implementation and author-reported benchmark results. 工程对照参考，不是独立复现实验。

### 工程方基准与产品资料

- Letta [FrontierMemory leaderboard](https://frontiermemory.com/)、[changelog](https://frontiermemory.com/changelog/)、[Context-Bench V2](https://www.letta.com/blog/evaluating-memory-in-production-agents/)、[Is Trajectory Search All You Need for Agent Memory?](https://www.letta.com/blog/is-search-all-you-need/)、[Swarm Harnesses](https://www.letta.com/blog/swarm-harness/)、[Studying Swarm Architectures](https://www.letta.com/blog/studying-swarm-architectures/) 与 [Context Repositories](https://www.letta.com/blog/context-repositories/)。用于参考下游任务评测、轨迹搜索对照、swarm 成本与架构变量、git-backed memory 工程机制；FrontierMemory 的版本会改变语料、基线、任务模型与成本口径，具体数字需带版本并按自身 harness 复测。以上属于产品方资料。

### 官方产品文档

- [Claude Code: How Claude remembers your project](https://code.claude.com/docs/en/memory). CLAUDE.md 与 auto memory 的职责、加载规则和容量边界。
- [AnythingLLM API Access & Keys](https://docs.useanything.com/features/api)、[Privacy & Data Handling](https://docs.anythingllm.com/features/privacy-and-data-handling)；[v1.21.0 更新说明](https://docs.anythingllm.com/changelog/v1.21.0). Developer API 以实例 `/api/docs` 为准；workspace 移除只清该 workspace 的 vectors，全局擦除需删除 My Documents。对应工程落点：generation 更新默认采用安全窗口，atomic workspace routing 须经目标版本契约测试。
- [NIST Privacy Framework 1.1](https://www.nist.gov/privacy-framework/using-privacy-framework-11) 与 [NIST SP 800-88 Rev. 2](https://csrc.nist.gov/pubs/sp/800/88/r2/final). 用于数据生命周期、风险化处置与介质清理的治理参考；本 kit 的保留期限仍由部署组织按数据类别与适用要求确定。
