# Token-Space 可执行规范

> 配套 `TOKEN-SPACE-LEARNING.md`。这里只放能直接落地的模板、规则与操作顺序，不重复论证。

---

## 一、常驻记忆「检索线索表」模板（写入 L2 MEMORY.md）

除用户偏好与铁律外，L2 固定保留一段 ≤500 字的检索线索表，让 agent 在**不触发 hook 的情况下**也知道何时查、去哪查：

```markdown
## 检索线索（何时查、查哪里）

- 涉及项目约定 / 构建命令 / 架构 → 直接读 L1 CLAUDE.md，不检索
- 涉及错误码、型号、API 字段名、条款号 → 走词法/精确匹配，不靠向量相似度
- 涉及历史决策、故障复盘、SOP → 查 AnythingLLM workspace `<project>-kb`
- 涉及「去年那次 / 不含 X 的所有 / 列出全部」 → 先按 frontmatter 元数据硬过滤
- 涉及人员、工单状态、配置真值 → 查 L4 时间图谱，并核对 valid_until
- 连续 2 次检索无命中或同一错误复现 ≥3 次 → 停止盲试，按 `11-hook-driven-memory` 上报
```

**规则**：线索表只写「何时查、查哪里」，**不写具体答案**；具体结论仍走 L3，避免 L2 膨胀。每次 `memory-distill` 检查线索表是否与现有 workspace 名称一致。

---

## 二、动态 pin / unpin 规则

L1/L2 常驻区不是静态文件集，而是**受容量硬约束的动态白名单**（预算见 `13-memory-homeostasis/HOMEOSTASIS-POLICY.md`）：

| 动作 | 条件 | 落点 |
|---|---|---|
| **pin** | 近 30 天命中 ≥3 次，且属用户偏好/铁律/高频检索线索 | L2 常驻索引段 |
| **unpin** | 连续 30 天 0 命中，或 `status: outdated` / 生存价值跌破阈值 | 退回 L3 按需检索 |
| **先出后进** | 常驻区接近字符上限（≥80%）时，pin 必须先 unpin 等量条目 | 不突破 L2 硬上限 |

- `system/`（或等价的常驻目录）目录树 + frontmatter `description` 常驻 system prompt，作为导航信号；正文按需打开（渐进披露）
- **禁止 agent 自行修改 L1 的只读规则**（CLAUDE.md / 安全红线）；pin/unpin 只作用于 L2 与 L3 索引段
- 每次 pin/unpin 必须留 git commit message，可 diff、可回滚

---

## 三、`memory-distill` worktree 并发分片流程

将离线全量治理升级为「分片并行 + 显式仲裁」，与有界区域重写（≤30 条/次）合并执行：

```
1. 快照：git tag distill-YYYYMMDD-HHMM，记录待沉淀队列与知识库基线
2. 分片：按主题 / 任务族 / 时间窗切为 N 个有界区域（每片 ≤30 条）
3. 并发：每个 subagent 在独立 git worktree 内执行
   ├─ 逐条 ADD / UPDATE / DELETE / NOOP（相似 ≠ 覆盖）
   ├─ 有界区域重写：合成替代集 supersede 原区域
   ├─ 补 frontmatter（fidelity / premises / survival_score / archive_ref）
   └─ 输出变更清单 + 冲突标记
4. 合并：merge 回主分支
   ├─ 无冲突 → 自动合入
   ├─ 有冲突 → 生成「冲突仲裁清单」，交主 agent 或人工裁决
   └─ 严禁 last-writer-wins / memory_rethink 式整体覆盖
5. 同步：AnythingLLM diff 更新（先加后删 + 墓碑 + 对账）
6. 门禁：跑三方对照评测（见下）→ 不达标则回滚该批次
7. 报告：净收益、记忆税、卫生四维、稳态指标、变更清单
```

**触发条件**：定时（每日/每周）、队列积压 ≥20 条、重大决策/事故复盘后、评测异常时。并发度建议 2–4，避免过度并行造成仲裁负担。

---

## 四、三方对照评测操作表

把 `12-lifecycle-and-evaluation` 的无记忆对照组扩为三组，用同一套 7 组分层评测集（编号/改写/约束/列全/时序更新/矛盾消解/证据缺失）跑：

| 组 | 配置 | 记录指标 |
|---|---|---|
| **A 无记忆** | 当前上下文 + 基础指令 | 正确率、成本 |
| **B 纯轨迹搜索** | 只给 `raw_log` / 历史文件 + 检索工具，不注入蒸馏记忆 | 正确率、成本、检索耗时 |
| **C 蒸馏记忆** | 完整链路（L1/L2 + L3 蒸馏） | 正确率、成本、注入 token、卫生四维 |

**决策规则（每批次都判）**：

- `C − A ≤ 0` → 记忆体系产生净负收益，收紧写入门控
- `C − B ≤ 0` → **蒸馏白做了**：加工成本高于直接搜原始留证，回滚高置信度蒸馏变更、复查门控
- `C − B > 0` 且成本不高于 B → 本批次通过，可继续扩量
- 低推理预算场景必须单独跑一组：这里是 Dreaming 相对纯搜索优势最大的区间（Letta FrontierMemory 实测 46.7% vs 4.4%）

---

## 五、四维记忆卫生告警

| 维度 | 含义 | 告警条件 |
|---|---|---|
| **adherence** | agent 是否遵循已注入记忆 | 已注入结论被无视的比例上升 |
| **retrieval** | 该查时是否查到 | 有答案却未触发检索的比例 > 10% |
| **generalization** | 能否迁移到新任务 | 同主题换问法后正确率明显下滑 |
| **hygiene** | 重复/冲突/陈旧条目 | 重复率、冲突条目数、过期命中率上升 |

补充定性失效模式巡检（源自 Letta 社区失败模式清单）：`no-retrieval-when-available`、`hierarchy-collapse`（琐碎挤掉关键）、`volume-degradation`（量大后检索退化）、`silent-overwrite`、`temporal-blur`、`threshold-collapse`（几百条正常、几千条悄然崩溃）。出现任一项即纳入 `memory-distill` 复审。

---

## 六、最小启动清单（按顺序，别反）

1. **写检索线索表**：把第一节模板填进 L2 `MEMORY.md`，核对 workspace 名称（1 天）
2. **加三方对照**：先跑 A/B/C 三组建立基线，再改任何蒸馏逻辑（1 天）
3. **pin/unpin 制度化**：加容量硬上限与 commit 留痕，禁止改 L1 只读规则（2–3 天）
4. **并发分片**：在 `memory-distill` 里开 2 个 worktree 试点，验证冲突仲裁流程（1 周）

> 顺序不可反：**没有三方对照基线就开并发蒸馏，无法判断并行加工是收益还是记忆税；没有只读规则保护就开动态 pin，会把 L1 铁律改坏。**
