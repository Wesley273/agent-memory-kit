# 最小 P0 可运行样例（TDD 守护）

这是 `agent-memory-kit` 的**最小可执行切片**：只覆盖 P0 最小闭环的语义纪律，零第三方依赖（Python 3.10+ 标准库），用来把规范里最容易退化的几条约束变成持续可跑的测试。

## 运行

从仓库根目录：

```bash
python -m unittest discover -s examples/minimal/tests -v   # 21 条规约测试
python examples/minimal/run_demo.py                        # 最小闭环演示
```

## 覆盖的护栏

| 模块 | 守护的规约 | 对应规范 |
|---|---|---|
| `memory_kit/store.py` | `{ADD, UPDATE, DELETE, NOOP}` 四原语；相似 ≠ 覆盖（同实体同属性才 UPDATE）；单条覆盖不产生重复笔记 | `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md`、`02-auto-memory/auto-memory-rules.md` |
| `memory_kit/store.py` | 写入门控：未核实的外部内容不得成为偏好；推断需复现 ≥2 次才进活跃层 | `03-knowledge-base/frontmatter-schema.md`、`13-memory-homeostasis/HOMEOSTASIS-POLICY.md` |
| `memory_kit/store.py` | 读取时撤销强制：frontmatter `status` 只是提示；registry 指向 revoked/blocked 则拦截；受限记录遇 registry 不可用 fail closed；到期记录拦截 | `09-implementation/ROLLOUT-PLAN.md`、`frontmatter-schema.md` |
| `memory_kit/checkpoint.py` | 续跑门禁：来源 stale/unknown → revalidate；远端已成功不重放；未知且非幂等副作用 → stop；done/目标不匹配/有更新 checkpoint → stop | `05-checkpoint/checkpoint-protocol.md` |
| `memory_kit/eval.py` | 三方对照（A 无记忆 / B 纯轨迹搜索 / C 蒸馏记忆）：主指标须预注册；小样本只报逐题配对差值，不自动扩量或回滚；负向结果只给 review 诊断 | `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md`、`14-token-space-learning/TOKEN-SPACE-POLICY.md` |

## 不覆盖（P2 及需要真实运行时的部分）

本样例**不**实现 AnythingLLM 检索与混合校准、跨文档 release manifest / CAS active pointer、授权账本持久化、worktree 并发分片、L4 时序图或环境快照回滚。它们是接口草案或部署相关能力，需按 `09-implementation/ROLLOUT-PLAN.md` 在真实试点中验证。

## TDD 节奏

提交历史刻意保留了两步，便于审计「规格先行」：

1. `d52a9c3` **RED**：先只提交 21 条失败测试（模块不存在）。
2. 紧随其后的 **GREEN** 提交：实现使全部测试通过。

开发新护栏时沿用同一节奏：先加一条描述规约的失败测试，再改实现到全绿；不要为了让测试通过而放宽断言。替换存储后端（内存 → 文件/SQLite）时保持门控逻辑与测试用例不变。
