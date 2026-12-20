# Agent 记忆体系落地包

面向**企业内部 Claude Code 类编码 agent** 的记忆与知识体系方案。

目标：解决五种典型"遗忘"——跨会话丢偏好、长任务断片、知识问答答不准、多 agent 不共享、对话中的有效提醒记不住。

## 核心思路

记忆不是一个知识库，而是**四层 + 三套规则**：

- 四层：指令层（CLAUDE.md）→ 自动记忆层（auto memory）→ 知识库层（RAG）→ 共享层（多 agent / 企业）
- 三套规则：**写入**（什么进哪层）、**检索**（每次从哪层取）、**淘汰**（什么该忘、怎么覆盖）

> 关键认知 1：上下文窗口变大解决的是"一次能放多少"，记忆层解决的是"该记什么、记多久、给谁看"，两者不是替代关系。
>
> 关键认知 2：**向量检索有天然劣势**（精确标识、否定/聚合、多跳、时序在原理上无解）。必须命中的信息（偏好/铁律/断点）走文件确定性加载，不进向量库概率召回；检索按查询类型分流，详见 `10-retrieval-paradigm`。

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
| [07-config/hook-examples.md](07-config/hook-examples.md) | 强制规则与权限隔离示例 | 提醒记不住、合规 |
| [08-tech-selection/TECH-SELECTION.md](08-tech-selection/TECH-SELECTION.md) | 技术选型指导（记忆层/向量库/Embedding/RAG/部署） | 全部 |
| [09-implementation/ROLLOUT-PLAN.md](09-implementation/ROLLOUT-PLAN.md) | 分阶段实施清单（版本/部署/验收标准） | 全部 |
| [10-retrieval-paradigm/VECTOR-LIMITATIONS-AND-ALTERNATIVES.md](10-retrieval-paradigm/VECTOR-LIMITATIONS-AND-ALTERNATIVES.md) | **向量天然劣势与替代方案：按查询类型路由** | 答不准 |

## 落地顺序（按见效速度）

1. **P0（1–2 天）**：把 `01-claude-md` 两份模板改成你团队的真实约定，部署 CLAUDE.md；在 `02-auto-memory` 的触发规矩写进全局指令。
2. **P1**：按 `03-knowledge-base` 规范重组知识库；有大量存量文档先读 `04-work-docs`。
3. **P2**：把 `05-checkpoint` 协议接入 agent 的任务循环。
4. **P3**：多 agent 场景按 `06-multi-agent` 选型并落地共享层。
5. **贯穿全程的检索策略**：先读 `10-retrieval-paradigm` 理解向量边界，再按 `08-tech-selection` 的路由表选型，最后照 `09-implementation` 的阶段验收落地。

## 合规红线

- 知识库目录**不要放**密钥、身份证号、银行账号——一旦进入检索链路会被切片并被模型读取。
- 记忆读取权限按角色隔离，越权读取要拦得住。
- 私有化交付时，把记忆层边界、存储位置、读取审计一并说明。

## 来源

本方案基于 2026 年公开资料调研：Claude Code 官方 memory 文档、Agent 记忆层全景（Mem0 / Zep / Graphiti / Letta / Cognee / Sentra 等）、PARA + 原子化笔记 + 本地 Markdown 知识库实践。选型结论见 `06-multi-agent/shared-memory-design.md`。
