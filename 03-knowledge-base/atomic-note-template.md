---
title: {一句话核心观点}
created: 2026-12-17
updated: 2026-12-17
tags: [标签1, 标签2]
source: {项目复盘/会议/文档/用户口述}
source_refs:
  - type: {paper/spec/code/ticket/observation}
    title: {来源标题或对象}
    url: {可选；外部来源的稳定直链}
    path: {可选；本地仓库路径或工单 ID}
    locator: {可选；节、页码、表格、commit}
evidence_type: {primary_source/secondary_source/observation/inference}
verified_at: 2026-12-17
# 易变事实可选：业务有效区间是 [valid_from, valid_until)，缺失边界表示来源未提供
# valid_from: 2026-12-01
# valid_until: 2027-01-01
# premises:
#   - 适用于 API v2
confidence: medium
scope: 3-Resources
status: current
---

# {核心观点标题}

## 结论

{一个段落说清核心观点，50–150 字。}

## 背景 / 为什么

{什么场景下得出这个结论，解决了什么问题。}

## 证据 / 来源

{具体数据、代码位置、文档链接、事故编号。}

> `source_refs` 用于机器可读溯源，正文保留足够上下文让人理解证据如何支持结论。找不到一手来源时注明二手来源或推断，不要填造链接。

## 相关

- [[相关笔记1]]
- [[相关笔记2]]

---

> 原子化原则：一张笔记只讲一个核心观点。
> 如果发现写了多个观点 → 拆成多篇，用链接关联。
> 篇幅建议 100–300 字，超过就考虑拆分。
