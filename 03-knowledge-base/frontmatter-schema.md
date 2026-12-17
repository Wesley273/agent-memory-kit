# frontmatter 字段定义

每篇知识库笔记开头用 YAML frontmatter。字段是检索过滤和可信度判断的基础。

```yaml
---
title: 缓存穿透的三种应对思路
created: 2026-01-05
updated: 2026-03-12
tags: [后端, 缓存, 排障]
source: 项目复盘
confidence: high
scope: 2-Areas
status: current
---
```

## 字段说明

| 字段 | 必填 | 取值 | 作用 |
|---|---|---|---|
| `title` | 是 | 简短标题 | 检索命中时的显示名，也是链接锚点 |
| `created` | 是 | YYYY-MM-DD | 时效过滤 |
| `updated` | 否 | YYYY-MM-DD | 判断是否为最新 |
| `tags` | 是 | 数组 | 过滤式检索的核心维度 |
| `source` | 是 | 项目复盘 / 会议 / 文档 / 用户口述 | 溯源，判断可信度 |
| `confidence` | 是 | `high` / `medium` / `low` | 生成时优先引用高可信内容 |
| `scope` | 否 | PARA 目录名 | 作用域标注 |
| `status` | 否 | `current` / `outdated` / `revising` | 淘汰标记 |

## confident 使用原则

- `high`：已验证、有据可查、多次复用无误的结论
- `medium`：单次实践、推断、待更多样本验证
- `low`：猜想、 hearsay、未确认

agent 生成答案时应优先引用 high；引用 medium/low 时明确标注不确定性。

## 状态与淘汰

- 结论变了：**更新原文 + updated 日期 + 必要时降级 confidence**，不要新建"修正版"笔记
- 确实过时：标 `status: outdated`，保留历史但检索时排除
- 这是"写操作支持单条覆盖"原则在文件层的落地
