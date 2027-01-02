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
| `SessionEnd` / `Stop` | 会话结束 | **策略允许时才留最小记录 + 门控筛选**：先脱敏与判保留类别，再追加带 TTL 的 raw_log、计复现；命中门控才入待沉淀队列 | 写 checkpoint |
| `PreToolUse` | 工具调用前 | 卡住计数与阻断盲试 | 拦截危险操作 |
| `PostToolUse` | 工具调用后 | 更新卡住状态机（失败/无进展计数） | 自动格式化、日志 |
| `PreCompact` | 上下文压缩前 | 保底 checkpoint，防信息丢失 | — |

> 说明：「卡住」不是原生单一 hook 事件，需由 `PreToolUse` / `PostToolUse` 挂一个轻量状态计数器实现（见示例 3）。具体事件名以你所用 agent 的 hook 规范为准，以下为配置骨架。
>
> 双层保险（第五次升级）：L2 常驻的「检索线索表」让 agent 主动想起何时查什么；Hook 计数器在它没想起来时强制打断。两者互补，详见 `14-token-space-learning/TOKEN-SPACE-POLICY.md`。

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

这是 Claude Code 风格的配置骨架，不是可直接复制到所有 agent 的通用配置。Claude Code 的事件名是 `Stop`；若平台提供独立 `SessionEnd`，按其文档改名并确认触发语义。命令字段中的 `$TOOL_INPUT` 也只是占位说明，实际输入变量与 JSON 编码方式必须按平台替换，避免把 shell 字符串拼接当作安全的参数传递。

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
- **超时 1 秒即降级放行**，绝不阻塞会话启动；将超时/连接失败计入本地计数器（不记录检索正文或密钥），便于排查持续故障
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
4. 注入 ≤2KB 命中解法；超时 5 秒放行，并记录脱敏后的失败类别与耗时，避免把“未检索到”误报为“没有相关记忆”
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

`Stop` hook 与 `SessionEnd` 的语义可能不同（例如停止后继续、hook 再次触发）；部署前需按平台文档确认递归/重入行为，并让脚本幂等。生产配置应直接调用脚本，由脚本分别执行写入、状态检查和提示输出，不依赖 `&& echo` 代表保存成功。

沉淀链路（在线留证 + 门控准入 + 离线全量定稿）：

```
SessionEnd hook（在线，≤几秒）
  → 最小化与脱敏检查（scanner 只是 best-effort；敏感内容不进普通 raw-log）
  → 策略允许时追加带时间戳和 retention_until 的记录到 raw-log/YYYY-MM.md（不进向量库、不调 LLM 抽取）
  → 复现计数（规范键 + 轻量 embedding；仅查授权且未到期记录，窗口为 30 天与该类批准保留时长中的较短者）
  → 仅命中写入门控（复现≥2 / 用户确认 / 重大决策 / 前提变化）才入待沉淀队列
  → 活跃层占用 ≥100% 时冻结候选准入；raw_log 也必须符合保留策略

memory-distill skill（离线，定期/队列积压触发）
  → 全量 ADD/UPDATE/DELETE/NOOP 决策与冲突仲裁
  → 有界区域重写（同主题 ≤30 条，supersede 原区域，原区域入冷链）
  → 按 survival_score 降级到预算 80% 以下 + AnythingLLM 文档同步/对账
  → 跑分层评测集 + 三方对照（无记忆/纯轨迹搜索/蒸馏记忆），输出净收益、蒸馏增量与稳态指标报告
```

> 用「触发指令」而非「脚本直接写死」：沉淀需要语义判断，hook 只保证**原始证据一定留下、门控一定执行**。全局一致性、容量降级与评测交给离线 `memory-distill` skill（见 `12-lifecycle-and-evaluation/MEMORY-DISTILL-SKILL.md` 与 `13-memory-homeostasis/HOMEOSTASIS-POLICY.md`）。**不要把会话结束等同于必须定稿抽取**：RecMem 评估了复现触发对构建成本的影响，LightMem 将部分巩固移到离线阶段，Mnemon 保留带时间戳原始记录并延后整理；另有受控实验报告连续巩固可能损害任务表现。这些结果支持分离留证与巩固，并在本地验证触发策略，不证明所有在线抽取都会损坏记忆。

### Hook 失败处理约定

| Hook | 超时/服务不可用时 | 记录方式 |
|---|---|---|
| SessionStart / 卡住检索 | 放行主任务，不注入不完整结果 | 计数、阶段、耗时、错误类别；不写 query 原文、命中片段或凭据 |
| SessionEnd 原始留证 | 先本地原子追加到受限目录；失败时保留待重试状态，不声称已保存 | 仅记文件写入状态与错误类别；重试需幂等键防重复 |
| PreToolUse 安全检查 | 对明确命中的密钥风险阻断；检查器自身崩溃时按团队策略显式失败关闭或告警，不能静默当作检查通过 | 脱敏后的规则 ID 与结果，不记录完整工具输入 |

在线检索是增强项，可降级放行；安全门禁与原始记录写入的故障语义不同，必须分别定义。尤其是 Stop hook 中串联的示例命令只展示触发概念，生产脚本应分别检查退出码，避免 `&&` 失败后既没提示也被误认作完成。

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
