# Hook 与权限隔离示例

CLAUDE.md 和自动记忆是上下文，**不是强制配置**。要无条件拦截某动作，必须用 hook 在工具调用层拦。

## 为什么需要 hook

- 写在文档里的"禁止提交密钥"只是建议，agent 可能忽略
- 合规要求"越权读取要拦得住"，只能靠 hook 强制
- 触发式动作（每次提交前跑检查）适合用 hook 自动化

## Hook 类型

| 类型 | 触发时机 | 典型用途 |
|---|---|---|
| `PreToolUse` | 工具调用前 | 拦截危险操作、校验内容 |
| `PostToolUse` | 工具调用后 | 自动格式化、记录日志 |
| `SessionStart` | 会话开始 | 注入上下文、加载记忆 |
| `Stop` | 会话结束 | 写 checkpoint、保存状态 |

## 示例 1：阻止提交密钥（PreToolUse）

思路：在 `PreToolUse` 阶段检查待提交内容，命中密钥正则则拒绝。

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

## 示例 2：会话结束自动写 checkpoint（Stop）

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "echo '检查是否需要写 checkpoint' >> .agent/hook.log"
          }
        ]
      }
    ]
  }
}
```

> 实际项目中，Stop hook 更适合触发一个 agent 指令（提示写 checkpoint），而非直接写死内容。

## 权限隔离

- 记忆读取范围按角色隔离：不同 agent / 用户只能读授权范围的记忆
- 越权读取在 hook 层拦截并记录
- 私有化交付时说明：记忆层边界、存储位置、读取审计

## 提醒

- 指令越具体简洁，agent 遵循率越高
- 真正"不允许"的事，用 hook；"建议这么做"的事，写 CLAUDE.md
