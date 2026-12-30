# Hook：强制规则与事件驱动的记忆闭环

CLAUDE.md 和自动记忆是上下文，**不是强制配置**。要无条件执行某个动作，必须用 hook 在工具调用层拦或触发。

> 范式升级（2026-12）：hook 不再只做「拦截危险操作」，而是**记忆循环的执行器**——会话开头检索、卡住时打断盲试并检索、会话结尾沉淀。完整设计见 `11-hook-driven-memory/HOOK-DRIVEN-MEMORY.md`。

## 为什么需要 hook

- 写在文档里的「禁止提交密钥」只是建议，agent 可能忽略
- 合规要求「越权读取要拦得住」，只能靠 hook 强制
- **记忆动作（检索/沉淀）靠 agent 自觉不可靠，必须绑定确定性事件**

## Hook 类型与记忆职责

| 类型 | 触发时机 | 记忆职责 | 其他用途 |
|---|---|---|---|
| `SessionStart` | 会话开始 | **定向检索**：恢复项目上下文与历史决策 | 注入 CLAUDE.md |
| `SessionEnd` / `Stop` | 会话结束 | **知识沉淀**：脱敏、去重、覆盖、写回知识库 | 写 checkpoint |
| `PreToolUse` | 工具调用前 | 卡住计数与阻断盲试 | 拦截危险操作 |
| `PostToolUse` | 工具调用后 | 更新卡住状态机（失败/无进展计数） | 自动格式化、日志 |
| `PreCompact` | 上下文压缩前 | 保底 checkpoint，防信息丢失 | — |

> 说明：「卡住」不是原生单一 hook 事件，需由 `PreToolUse` / `PostToolUse` 挂一个轻量状态计数器实现（见示例 3）。具体事件名以你所用 agent 的 hook 规范为准，以下为配置骨架。

---

## 示例 1：阻止提交密钥（PreToolUse，拦截型）

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "python scripts/check-secrets.py \"$TOOL_INPUT\""
          }
        ]
      }
    ]
  }
}
```

`check-secrets.py` 检查常见密钥模式（`sk-`、`AKIA`、私钥头等），命中则返回非零退出码阻止执行。

---

## 示例 2：SessionStart 定向检索（恢复上下文）

确定性加载（CLAUDE.md / MEMORY.md / checkpoint）之后再补一次轻量定向召回：

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python scripts/kb_recall.py --stage session-start --budget-kb 2048"
          }
        ]
      }
    ]
  }
}
```

`kb_recall.py` 的行为约束：
- 按当前工作目录映射到 AnythingLLM 的对应 workspace，调用 Developer API（`mode="query"`）
- 只取 **3–5 条**高相关摘要，注入 ≤2KB，避免挤占 25KB 记忆上限
- **超时 1 秒即静默降级**，绝不阻塞会话启动
- 检索词来自项目标识 / 近期任务关键词，不做泛化全库搜索

---

## 示例 3：卡住检测 → 强制检索（最高价值）

### 3.1 状态计数器（PostToolUse）

维护滑动窗口状态（如 `.agent/stuck-state.json`），记录：工具名、目标文件、错误码/异常文本、是否有有效产出。

判定阈值（任一命中即卡住）：

| 信号 | 阈值 |
|---|---|
| 连续相同错误 | ≥3 次 |
| 同一命令/同一文件读且内容未变化 | ≥3 次 |
| 连续工具调用但无文件写入/无测试通过 | ≥8 次 |
| 最近 10 次调用失败 | ≥6 次 |

### 3.2 阻断与定向检索（PreToolUse）

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|Read|Edit|Grep",
        "hooks": [
          {
            "type": "command",
            "command": "python scripts/stuck-guard.py \"$TOOL_INPUT\""
          }
        ]
      }
    ]
  }
}
```

`stuck-guard.py` 命中阈值后：
1. 返回一条明确提示，要求 agent **先停下盲试，执行一次知识检索**
2. 提取检索词：报错文本 + 涉及的文件/符号/编号 + 模块名
3. **按查询类型路由**（见 `10-retrieval-paradigm`）：含精确标识先走词法精确匹配，语义类走 AnythingLLM 混合检索 + 重排
4. 注入 ≤2KB 命中解法；超时 5 秒放行
5. 同一会话内最多触发 2–3 次，防抖
6. 标记本次为「待沉淀候选」，问题解决后必须补写「现象 → 根因 → 解法」笔记

> 关键：卡住时手里往往是精确错误码或字段名，正是纯向量弱项——**绝不能只走向量检索**。

---

## 示例 4：SessionEnd 知识沉淀（写入 + 淘汰）

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python scripts/session-distill.py --check-only && echo '触发沉淀指令：按清单输出增量'"
          }
        ]
      }
    ]
  }
}
```

沉淀链路（在线产候选 + 离线全量定稿）：

```
SessionEnd hook（在线）
  → 触发沉淀指令（只输出四类候选：用户纠正/新决策/踩坑解法/未完成任务）
  → 脱敏校验（密钥/PII 正则，命中拒绝入库）
  → 写入待沉淀队列（草稿区，带来源/日期/置信度/轨迹指针）
  → 轻量去重标记（不做全局冲突仲裁）

memory-distill skill（离线，定期/队列积压触发）
  → 全量 ADD/UPDATE/DELETE/NOOP 决策与冲突仲裁
  → 合并去重、结构整理、frontmatter 补全
  → 定稿 L2/L3 并同步 AnythingLLM 触发 embedding
  → 跑分层评测集 + 无记忆对照组，输出净收益报告
```

> 用「触发指令」而非「脚本直接写死」：沉淀需要语义判断，hook 只保证**一定触发候选捕获**。全局一致性与评测交给离线 `memory-distill` skill（见 `12-lifecycle-and-evaluation/MEMORY-DISTILL-SKILL.md`）；没有可靠覆盖之前，不要开启自动沉淀。

---

## 权限隔离

- 记忆读取范围按角色隔离：不同 agent / 用户只能读授权范围的记忆
- AnythingLLM 按项目/角色划分 workspace；v1.21.0 起 Developer API key 可限定 scope 与 workspace，hook 只用最小权限 key
- 越权读取在 hook 层拦截并记录
- 私有化交付时说明：记忆层边界、存储位置、读取审计

## 提醒

- 指令越具体简洁，agent 遵循率越高
- 真正「不允许」的事，用 hook；「建议这么做」的事，写 CLAUDE.md
- **hook 失败必须降级放行**：检索/沉淀是增强，不能把主流程卡死
