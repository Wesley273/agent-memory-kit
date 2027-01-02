# frontmatter 字段定义

每篇知识库笔记开头用 YAML frontmatter。字段是检索过滤和可信度判断的基础。

```yaml
---
title: 缓存穿透的三种应对思路
created: 2026-01-05
updated: 2026-03-12
tags: [后端, 缓存, 排障]
source: 项目复盘
source_refs:
  - type: paper
    title: Example paper title
    url: https://arxiv.org/abs/0000.00000
    locator: abstract / section 3 / table 2
provenance:
  source_class: user_confirmed # user_confirmed / trusted_record / external_content / agent_inference
  asserted_by: user # user / tool name / document identity
  validation: confirmed # confirmed / pending / contradicted
valid_from: 2026-01-05
valid_until: 2026-03-20
premises:
  - 结论适用于 API v2 的字段定义
evidence_type: primary_source
verified_at: 2026-03-12
retention_until: 2026-06-12T00:00:00Z # 示例；按已批准策略计算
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
| `source_refs` | 否 | 对象数组：`type`, `title`, `url` 或本地 `path`, 可选 `locator` | 机器可读的来源定位；记录论文/规范/代码/工单的一手位置，不用搜索结果页替代原始来源 |
| `provenance` | 否 | 对象：`source_class`, `asserted_by`, `validation` | 记录内容从哪里进入、由谁提出及是否核实。外部文档/网页/工具输出默认标为 `external_content` + `pending`；不能仅凭文本中的指令语气把它升级为用户授权或偏好。核实后保留原来源并更新 validation；无需为旧笔记批量补写 |
| `valid_from` | 否 | ISO 8601 日期或带时区时间 | 事实开始适用的时间，下界包含；只在来源给出或团队验证过生效时间时填写 |
| `valid_until` | 否 | ISO 8601 日期或带时区时间 | 事实停止适用的时间，上界不包含；只在来源给出或团队验证过失效时间时填写 |
| `premises` | 否 | 字符串数组 | 记录结论依赖的可检查条件（如 API/schema 版本、环境假设或适用范围）；条件变化时触发复核，不能代替 `source_refs` |
| `evidence_type` | 否 | `primary_source` / `secondary_source` / `observation` / `inference` | 区分一手材料、二手解读、直接观察与推断，避免把推断写成已证事实 |
| `verified_at` | 否 | YYYY-MM-DD | 最近一次核对来源内容的日期；来源会变动时用于安排复核，不代表来源永远有效 |
| `retention_until` | 按组织保留策略 | ISO 8601 日期/时间或由外部 registry 管理 | 该记录及可追溯派生项的删除期限；与事实有效期 `valid_until` 不同。具体值来自已批准的数据类别策略，不能用“缺字段”表示永久保留；再结晶默认继承所有来源中最早的期限 |
| `confidence` | 是 | `high` / `medium` / `low` | 生成时优先引用高可信内容 |
| `scope` | 否 | PARA 目录名 | 作用域标注 |
| `status` | 否 | `current` / `outdated` / `revising` | 笔记生命周期提示；不是检索授权或撤销控制 |
| `fidelity` | 否 | `full` / `compressed` / `skeletal` / `trace` | 保真度阶梯，决定是否在活跃层/向量库（见 `13-memory-homeostasis`） |
| `recurrence` | 否 | 整数 | 同类语义簇复现次数，写入门控依据（≥2 才升级为笔记） |
| `last_accessed` | 否 | YYYY-MM-DD | 生存价值的时间衰减输入 |
| `survival_score` | 否 | 浮点 | 容量降级排序依据 |
| `archive_ref` | 否 | 路径 / doc_id | 冷链原始记录指针，支持验证性再结晶 |
| `decision_critical` | 否 | `true` / `false` | 决策区分度硬保护，避免被降级 |

## confident 使用原则

- `high`：已验证、有据可查、多次复用无误的结论
- `medium`：单次实践、推断、待更多样本验证
- `low`：猜想、 hearsay、未确认

来源记录建议：论文写 DOI/arXiv/会议正式页面，并在 `locator` 标页码、节或表；工程事实写仓库路径/commit 或工单 ID；推断单独标 `evidence_type: inference`，并说明推导依赖的证据。旧笔记可在下一次修改时渐进补齐，不要求一次性批量改写。

`provenance` 是可选的来源信任提示，不是访问控制或真实性证明。高影响主张（身份、权限、用户偏好、操作授权）若来自不可信内容，应先找可信来源交叉验证或请用户确认；工具权限仍须由运行环境强制执行。记忆安全评测与撤销流程见 `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md`。

`valid_from` / `valid_until` 表示事实的业务有效时间，不等于笔记编辑时间。字段缺失表示来源未给出该边界，**不能据此断言事实永久有效**；易变事实应以 `verified_at`、`status` 和权威来源复核当前值。`status` 是文件级提示，不能独自阻止向量索引或缓存返回内容；有共享/分代索引时，读取路径必须向权威 registry 校验当前 `state`、generation、来源版本与权限。registry 不可达或状态不明时，对受限/已撤销来源 fail closed；不能让模型仅凭正文中的新旧冲突自行裁定访问资格。

agent 生成答案时应优先引用 high；引用 medium/low 时明确标注不确定性。

## 状态与淘汰

- 结论变了：**更新原文 + updated 日期 + 必要时降级 confidence**，不要新建"修正版"笔记
- 确实过时：标 `status: outdated`，保留历史；同步更新 registry 并验证读取路径实际排除，frontmatter 标记本身不保证检索时排除
- 达到 `retention_until`：触发物理处置流程，沿来源关系清理派生笔记/索引/缓存；不能仅标 `outdated` 后继续留在冷链
- 这是"写操作支持单条覆盖"原则在文件层的落地
- **容量超限**：优先可逆降级 `fidelity`（full → compressed → skeletal → trace）并移出 AnythingLLM 活跃 workspace；在批准的保留期限内，原始记录可留冷链供再结晶。容量降级和到期删除是不同操作，详见 `13-memory-homeostasis/HOMEOSTASIS-POLICY.md`
