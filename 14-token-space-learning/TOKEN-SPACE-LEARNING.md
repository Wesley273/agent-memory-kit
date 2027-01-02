# Token-Space 学习：Letta 范式对照与可吸收机制（第五次范式升级）

> 定位：本文件不推翻前四次升级，而是给「四层 + Hook 闭环 + 生命周期评测 + 稳态预算」补上**常驻记忆的主动治理**与**离线学习的三条工程路径**。
>
> 触发来源：2026-12 对 Letta（原 MemGPT）2025–2026 范式的系统性对照评估。结论是**借鉴机制，不换运行时**——Letta 做「记忆即运行时」，本 kit 做「记忆即知识体系 + 治理」，两者互补而非替代。

---

## 一、Letta 范式两年演进（对照坐标）

| 时间 | 进展 | 与本 kit 的关系 |
|---|---|---|
| 2023.10 | MemGPT：上下文当 RAM、外部存储当磁盘，函数调用做 page in/out | 对应 L1/L2 常驻 + L3 按需检索的分层思想 |
| 2025.04 | [Sleep-time Compute](https://arxiv.org/abs/2504.13171) 与 Letta [Sleep-time Agent](https://www.letta.com/blog/sleep-time-compute/)：空闲期预计算 learned context，并可由后台 agent 异步改写记忆；论文在 Stateful GSM-Symbolic 与 Stateful AIME 上报告同准确率约减少 5× 测试时计算需求 | 对应离线 `memory-distill`；这是特定推理任务与实验设置的结果，不代表一般 agent 工作负载都能减少 5× 成本 |
| 2025.08 | [Letta 文件系统记忆实验](https://www.letta.com/blog/benchmarking-ai-agent-memory/)：Letta 报告 GPT-4o mini 在 LoCoMo 上 74.0% | 作为厂商自报的文件检索案例；分数受 harness、数据处理和评测口径影响，不能单独证明纯 Markdown 在本 kit 场景更优 |
| 2025.09 | Letta [Memory Omni-Tool](https://www.letta.com/blog/introducing-sonnet-4-5-and-the-memory-omni-tool-in-letta/) 允许动态创建、编辑和删除记忆块 | 展示可重组记忆结构；与后台巩固组合时，运行频率可配置，本文不假设固定默认步数 |
| 2026.02 | [Context Repositories / MemFS](https://www.letta.com/blog/context-repositories/)：git 版本化记忆目录、渐进披露，以及用 worktree 隔离并行初始化任务 | **与本 kit 高度重合**；把动态 pin/unpin 和并发写入作为可吸收机制，不视作已验证的默认配置 |
| 2026.04 | Letta 发布 [Context Constitution](https://www.letta.com/blog/context-constitution/)：提出 agent 管理 context、保留长期身份与经验的一组原则，并主张 agent 可通过 token-space learning 更新自身 prompt | 属于 Letta 的设计主张；本 kit 只借鉴可审计的记忆治理原则，不把 agent 自改 system prompt 当作默认落地方式 |
| 2026.06 | Letta 的 [Memory Models](https://www.letta.com/blog/towards-agents-that-learn/) 提出以 memory-native RL 训练记忆模型；其 [Context Constitution 红队研究](https://www.letta.com/blog/red-teaming/) 在自家场景中发现提示词可降低部分违规，但不能消除模型对短暂性的自我描述 | 区分训练方向提案与红队观察；提醒 prompt 单独不足以保证长期记忆遵循，不外推为所有模型或任务的定论 |
| 2026.10 | Letta 发布 [FrontierMemory 1.0](https://frontiermemory.com/blog/v1/)，评估从过往轨迹形成的记忆能否提升下游任务表现；Letta 将其定位为首个此类 memory-native benchmark | **值得吸收的评测升维**；“首个”保留为发布方表述，不作为本 kit 对整个领域的独立判断 |
| 2026.12 | *Is Trajectory Search All You Need for Agent Memory?* + Swarm Harnesses | **最关键的新证据**，见下节 |

---

## 二、Search vs Dreaming：与上轮稳态范式的互补（最重要）

上一轮 `13-memory-homeostasis` 引用 arXiv:2605.12978 得出「原始情节必须不可变留证、巩固要显式门控」，容易被误读成「留证就够了，别急着蒸馏」。Letta 2026-12 的对照实验把这件事讲清楚了：

| Letta 博文报告的比较 | 官方页面可确认的结论 | 适用范围 |
|---|---|---|
| 轨迹搜索 vs dreaming | 使用合适的前沿记忆模型时，dreaming 在任务通过率和单任务成本上优于纯搜索；文中报告最高约 1.4× 通过率、1.5× 成本优势 | Letta 自有 FrontierMemory 实验；比较的是指定模型与 harness，不是所有记忆系统的普遍结论 |
| 低推理预算 | 搜索相较无记忆提升有限；常驻的 dreamed memory 在低推理下表现更好 | Letta 博文描述的 minimal-effort 条件；不应外推为任意低预算 agent 的固定效果 |
| 较弱模型生成的记忆 | 可能不如无记忆或纯搜索基线 | 该结果支持给蒸馏记忆加质量门禁，不代表所有蒸馏必然有效 |

**结论不是二选一，而是分工**：

- `raw_log` 留证是**有期限的冷链材料**（防记忆滞后、在保留期内供再结晶）；搜索是可用的检索策略，但 Letta 的指定低推理实验显示，agent 可能没能主动触发搜索，因此不能假设原始记录可自动替代常驻记忆。检索与再结晶均须尊重来源权限、处置状态和保留期限。
- 对需要稳定影响后续行为的高复现结论，可试用**门控蒸馏**（`memory-distill` skill / Dreaming），让已验证规则常驻上下文；低频事件或尚未证明蒸馏质量的内容仅在批准保留期内留在 `raw_log` 按需检索，不把蒸馏设为所有记忆的必经路径。
- 但同一研究给出硬警告：**"Bad dreams are worse than no dreams"**——弱模型产出的记忆可能不如直接搜原始轨迹。这与 arXiv:2605.12978 对特定设置中巩固退化的观察方向相符，所以**蒸馏必须过评测门禁**；单次点差非正先在 validation 集复核，确认性结论用新鲜任务集或预先登记的序贯方法，可复现的负向结果才触发回滚。

> 口径提醒：这里保留 Letta 博文明确写出的最高相对优势，不复述旧表中的通过率和成本绝对值；该表无法从当前官方页面确认版本、模型配对及成本定义。FrontierMemory 已更新至 v1.2，当前 leaderboard 的任务模型、语料、基线和成本字段均有版本口径。官方 v1.2 页面报告 800 条源轨迹、15 个任务、三次独立运行，成本拆分为每次 dream 与每任务成本。故下文只采用有明确来源的机制结论，且不把厂商自报结果当作本 kit 的实测值。

---

## 三、四条可吸收机制

### 1. 常驻记忆的第二职能：检索触发器

本 kit 原先对 L1/L2 的定位是「必须命中的信息确定性加载，不进向量库概率召回」。Letta 补了一个更值钱的职能：**always-in-context 的顶层 `MEMORY.md` 与 skill 描述，不只提供内容，还告诉 agent「什么时候该去检索什么」**。

落地含义：
- L2 除偏好/铁律外，增加一段简短的**「检索线索表」**：哪类问题该查 L3 的哪个 workspace、哪些精确标识走词法路由、哪些事实要查 L4。
- 这与 `11-hook-driven-memory` 的卡住检测形成双层保险：常驻线索让 agent 主动想起来查，Hook 计数器在它没想起来时强制打断。

### 2. 渐进披露 + 动态 pin / unpin

MemFS 把目录树常驻 system prompt，文件名与 frontmatter `description` 充当导航信号；`system/` 目录中的文件被完整加载，agent 可自主把文件移入/移出 `system/` 来控制常驻上下文。

落地含义：本 kit 的 L1/L2 目前是固定文件集，接入**动态升降级**后：
- 高频命中、稳态价值高的笔记 → pin 进常驻区（L2 的索引段）
- 连续 N 次未命中或过期 → unpin 回 L3 按需检索，再按 `13-memory-homeostasis` 的保真度阶梯降级
- 常驻区总量受 L2 字符硬上限约束（见 `HOMEOSTASIS-POLICY.md`），**pin 必须先 unpin**，不突破预算

### 3. git worktree 并发 memory swarm

Context Repositories 的初始化流程用 git worktree 隔离并行 subagent 的记忆写入，再合并结果；Letta 后续报告的 FrontierMemory v1.2 swarm 结果为 Fable 5.2 82.2%、Gemini 4 Neon 73.3%、Opus 5.5 66.7%。这属于 Letta 自报结果：相关博文没有给出这组分数的 token/推理成本对齐数据，也没有单独隔离 worktree 的因果贡献。另一篇架构研究显示 FrontierMemory 得分与成本前沿会随模型和协调架构变化，因此不能据此认定并行本身普遍优于单 agent。

落地含义：将分片并行作为**有预算上限的实验路径**，先在可独立写入的主题/任务队列上验证：
- 按主题/任务族/时间窗切分待沉淀队列与知识库区域
- 每个 subagent 在独立 worktree 内做四操作决策与有界区域重写
- 冲突按 git 合并流程暴露，由主 agent 或人工仲裁，**禁止静默 last-writer-wins**
- 与 `13-memory-homeostasis` 的「有界区域重写（≤30 条/次）」天然契合：每个 worktree 就是一个有界区域
- 对照单 agent 基线时，固定总 token、模型、任务集合和时间预算，并记录成功率、调用成本、冲突处理量与失败恢复情况；没证明质量收益覆盖额外调用和合并成本前，不默认并行。

### 4. 评测升维：三方对照 + 四维记忆卫生

把 `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md` 的「无记忆对照组」升级为**三方对照**：

| 组 | 配置 | 回答什么问题 |
|---|---|---|
| A 无记忆 | 仅当前上下文 + 基础指令 | 基线 |
| B 纯轨迹搜索 | 只给评测主体获准使用且仍在保留期内的原始 `raw_log` / 历史文件 + 检索工具 | 留证本身值多少 |
| C 蒸馏记忆 | 完整链路（L1/L2 + L3 蒸馏） | 加工是否带来**净增量** |

判别规则：先预登记主指标与样本/停止计划，按同一批任务做配对比较并报告区间；点估计只作方向信号。`C − A` 的配对区间整体不高于 0，说明当前设置未显示净收益；匹配回答预算下 `C − B` 的配对区间整体不高于 0，说明未显示蒸馏增量。区间跨 0 或样本偏少时记为证据不足；在 validation 集复核逐题失败，后续确认需用新鲜任务集，或预先登记有效序贯方法。反复查看同一 holdout 并按结果改动会使其不再是独立确认；多 seed 运行也不增加独立任务数。不凭单次正负差自动回滚或扩量。部署决策另计离线构建与维护成本，并按预期复用量摊销。

参考 Context-Bench V2 的两类任务、四个评估维度建立本 kit 自己的观测分类；这不是复刻基准。Letta 将 adherence 与 retrieval 归为 memory usage，将 generalization 与 hygiene 归为 memory generation；其 V2 是基于真实生产轨迹构造的私有基准，因此外部项目无法直接复现相同任务集。对本 kit 可落地为：

| 维度 | 本 kit 的可观测定义 | 工程记录 |
|---|---|---|
| Adherence | 已加载的规则是否在行为中得到遵循 | 预先定义规则触发场景，记录遵循率和违规类型 |
| Retrieval | 需要外部记忆时，是否及时检索到正确来源 | 记录检索触发率、命中来源和无效检索 |
| Generalization | 从一次反馈提炼的规则能否迁移到新场景 | 用未参与写入的相邻任务检查行为迁移，禁止把原反馈原文当答案 |
| Hygiene | 写入后是否保持准确、适用范围清晰、无重复冲突且可导航 | 记录重复/矛盾/过期项及修复前后差异 |

---

## 四、明确不照搬的边界

| 不采纳项 | 原因 |
|---|---|
| 整套迁入 Letta runtime | 需托管服务进程 + Postgres，且要推翻现有 Hook + AnythingLLM 链路；迁移与调试黑盒成本高于收益 |
| Context Constitution / agent 自改 system prompt | 企业内可审计性与合规风险；跨模型身份延续无 benchmark 支撑；红队报告显示模型仍认同自身短暂性，prompt 修不好 |
| 无门控自编辑 memory blocks | 社区已知 block bloat、silent overwrite、poisoned consolidation、并发覆盖；与本 kit 的写入门控 + 复现才巩固直接冲突 |
| LoCoMo 分数横比 | 74.0%（Letta 文件+grep）、68.5%（Mem0 图版）、92.5%（Mem0 自报）、66.9%（第三方复现）口径不一，且 Letta 强结论多来自自家基准，不可当选型依据 |

**口径纪律**：引用任何记忆系统分数必须带「谁测的、怎么测的、自报还是独立复现」。本 kit 只吸收机制，不引用跨系统分数作决策依据。

---

## 五、与既有范式的关系

| 升级 | 核心回答 | 文件 |
|---|---|---|
| 初版 | 记忆怎么组织、怎么分层 | `00-architecture/` |
| 第二次 | **何时**检索与沉淀 | `11-hook-driven-memory/` |
| 第三次 | 记忆怎么**演化**、怎么证明**有效** | `12-lifecycle-and-evaluation/` |
| 第四次 | 记忆怎么**不无限膨胀** | `13-memory-homeostasis/` |
| **第五次（本文件）** | **常驻记忆如何主动引导检索、离线学习如何评测加工增量** | `14-token-space-learning/` |

> 一句话总括更新：**Hook 负责在线的「取与留证」，常驻记忆同时充当「检索触发器」，memory-distill 负责离线的「炼、治与降级」；三方对照评测回答「蒸馏是否真的优于纯留证」，worktree 并发只在预算对齐的试点证明收益后扩大，稳态预算回答「系统会不会被自己的记忆撑死」。**

可执行配置见 `TOKEN-SPACE-POLICY.md`。

## 六、来源

- MemGPT: *Towards LLMs as Operating Systems*（2023.10）；[Sleep-time Compute](https://arxiv.org/abs/2504.13171)（2025.04）；[Letta Sleep-time Compute](https://www.letta.com/blog/sleep-time-compute/)（2025.04）；[Memory Omni-Tool](https://www.letta.com/blog/introducing-sonnet-4-5-and-the-memory-omni-tool-in-letta/)（2025.09）
- Letta: [Benchmarking AI Agent Memory: Is a Filesystem All You Need?](https://www.letta.com/blog/benchmarking-ai-agent-memory/)（2025.08）；[Context Repositories: Git-Based Memory for Coding Agents](https://www.letta.com/blog/context-repositories/)（2026.02）；[Context Constitution](https://www.letta.com/blog/context-constitution/)（2026.04）；[Memory Models](https://www.letta.com/blog/towards-agents-that-learn/) 与 [Red-Teaming the Context Constitution](https://www.letta.com/blog/red-teaming/)（2026.06）
- Letta: [FrontierMemory 1.0](https://frontiermemory.com/blog/v1/)、[current leaderboard](https://frontiermemory.com/) 与 [changelog](https://frontiermemory.com/changelog/)（版本、基线与成本口径）；[Evaluating Memory in Production Agents / Context-Bench V2](https://www.letta.com/blog/evaluating-memory-in-production-agents/)（2026.07）；[Is Trajectory Search All You Need for Agent Memory?](https://www.letta.com/blog/is-search-all-you-need/)（2026.12）；[Swarm Harnesses](https://www.letta.com/blog/swarm-harness/) 与 [Studying Swarm Architectures](https://www.letta.com/blog/studying-swarm-architectures/)（2026.12，分数与成本受模型/架构影响）；[Context Repositories](https://www.letta.com/blog/context-repositories/)（git-backed memory 和 worktree 并行机制）
- 互补证据：arXiv:2605.12978（巩固效用先升后降、原始情节须留证）、CrystalMem（arXiv:2608.00303）
