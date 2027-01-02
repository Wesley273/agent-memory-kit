# Checkpoint 模板（中期记忆）

长任务每推进一个关键步骤，写入一份 checkpoint。续跑时第一步读它，从断点继续，而不是从头再来。
存放建议：项目内 `.agent/checkpoints/` 或 `docs/checkpoints/`，按任务命名。

```markdown
# Checkpoint: {任务名}

updated: 2026-12-17 23:30
status: in_progress   # in_progress / blocked / done
resume_gate: not_checked   # not_checked / current / revalidate / blocked

## 目标

{这个任务要达成什么，一句话。}

## 已完成

- [x] 步骤 1：{做了什么，关键结果}
- [x] 步骤 2：{做了什么，关键结果}

## 当前进度

{做到哪一步，卡在哪，正在做什么。}

## 易变来源（任务涉及文件、服务或共享数据时填写）

| source_id / selector | 观察 revision/hash | 最近核验时间 | 状态 | 依赖的结论/动作 |
|---|---|---|---|---|
| {opaque source ID / 文件行或资源键} | {revision、ETag 或内容 hash} | {时间} | {current / stale / unknown} | {checkpoint 项或待执行动作} |

若源无法给出 revision，填写内容 hash 和核验策略；续跑时遇到 `stale` / `unknown`，先重读权威源，再继续依赖它的动作。

## 恢复核验（每次续跑前更新）

- 核验时间与执行者：{时间 / agent 或人}
- 目标、分支/工作区、权限/期限是否匹配：{证据 / current / blocked}
- 来源依赖：{current / stale / unknown；对应 source_id}
- 已发出但结果不确定的工具/远端操作：{operation_id 或幂等键；权威状态；无状态查询时说明}
- 逐项恢复动作：{continue / revalidate / replay / rollback / stop；证据和理由}
- 放行状态：{current / revalidate / blocked}

## 下一步

1. {下一个动作}
2. {再下一个}

## 关键决策与理由

- 决策：{选了什么}
  理由：{为什么}
  排除方案：{排除了什么，为什么}

## 已排除的坑

- {试过什么不行，别再试}

## 阻塞 / 待确认

- {需要谁确认什么，缺什么信息}
```

> 作用：agent 重启后读这份文件即可恢复上下文，不必重读整个仓库和对话历史。
> Cognee 这类图记忆工具能把这个能力自动化——把文档、代码、对话转为持久图谱，下次启动直接查询恢复上下文。
