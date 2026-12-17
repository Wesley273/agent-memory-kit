# Agent 记忆体系落地包

面向**企业内部 Claude Code 类编码 agent** 的记忆与知识体系方案。

目标：解决五种典型"遗忘"——跨会话丢偏好、长任务断片、知识问答答不准、多 agent 不共享、对话中的有效提醒记不住。

## 核心思路

记忆不是一个知识库，而是**四层 + 三套规则**：

- 四层：指令层（CLAUDE.md）→ 自动记忆层（auto memory）→ 知识库层（RAG）→ 共享层（多 agent / 企业）
- 三套规则：**写入**（什么进哪层）、**检索**（每次从哪层取）、**淘汰**（什么该忘、怎么覆盖）

> 关键认知：上下文窗口变大解决的是"一次能放多少"，记忆层解决的是"该记什么、记多久、给谁看"，两者不是替代关系。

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

## 落地顺序（按见效速度）

1. **P0（1–2 天）**：把 `01-claude-md` 两份模板改成你团队的真实约定，部署 CLAUDE.md；在 `02-auto-memory` 的触发规矩写进全局指令。
2. **P1**：按 `03-knowledge-base` 规范重组知识库；有大量存量文档先读 `04-work-docs`。
3. **P2**：把 `05-checkpoint` 协议接入 agent 的任务循环。
4. **P3**：多 agent 场景按 `06-multi-agent` 选型并落地共享层。

## 合规红线

- 知识库目录**不要放**密钥、身份证号、银行账号——一旦进入检索链路会被切片并被模型读取。
- 记忆读取权限按角色隔离，越权读取要拦得住。
- 私有化交付时，把记忆层边界、存储位置、读取审计一并说明。

## 来源

本方案基于 2026 年公开资料调研：Claude Code 官方 memory 文档、Agent 记忆层全景（Mem0 / Zep / Graphiti / Letta / Cognee / Sentra 等）、PARA + 原子化笔记 + 本地 Markdown 知识库实践。选型结论见 `06-multi-agent/shared-memory-design.md`。
