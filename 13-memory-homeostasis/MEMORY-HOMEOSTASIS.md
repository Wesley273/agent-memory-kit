# 记忆稳态：解决原子笔记、memory、向量库的无限增长

> 第四次范式升级：前三次解决「怎么组织 → 何时触发 → 怎么演化与评测」，这一次解决**反向问题：只进不出，系统会熵增到失效**。
>
> 触发来源：实际落地中原子笔记、L2 memory、AnythingLLM 向量库三处同时无限增长；去重与单条覆盖只能减缓，不能建立稳态。
>
> 配套：`HOMEOSTASIS-POLICY.md`（可执行阈值与操作清单）、`12-lifecycle-and-evaluation/`（生命周期与评测）、`11-hook-driven-memory/`（在线 Hook）、`anythingllm-config.md`（载体配置）。
>
> 第五次升级补充：本文件强调「原始记录留证」，容易被误读成「留证就够、不必蒸馏」。Letta 2026-12 的对照实验证明冷链条留证 ≠ 拿现场搜索当记忆（活跃层仍需门控蒸馏），二者互补关系见 `14-token-space-learning/TOKEN-SPACE-LEARNING.md` 第二节。

---

## 一、先把问题拆开：三处增长不是同一个病

| 增长对象 | 典型症状 | 根因 | 该用什么治 |
|---|---|---|---|
| **原子笔记（L3 Markdown）** | 同主题碎片越攒越多、旧版与新版并存、孤立笔记堆积 | 每次会话都「产候选→定稿」，只有 ADD/UPDATE，没有容量预算与降级 | 写入门控（复现才沉淀）+ 有界区域重写 + 降级阶梯 |
| **memory（L2 / 记忆库条目）** | 偏好、纠正、结论叠加，检索噪声稀释信号 | 写入时即做不可逆抽取与压缩，且没有「访问强化 / 时间衰减」信号 | 延迟巩固、生存价值评分、显式遗忘 |
| **向量库（AnythingLLM / LanceDB）** | 索引体积和检索延迟持续上升、命中过期或已删除内容 | 典型的 insert-only：文档改了留旧 chunk、文档删了留幽灵 chunk、重叠切分放大冗余 | 稳定 chunk ID + 墓碑 + 对账 + 冗余块过滤 |

**关键诊断**：`ADD/UPDATE/DELETE/NOOP` 四原语和「单条覆盖」解决的是**正确性**，不解决**容量**。只要没有「容量硬上限 + 超限时的确定性降级动作」，写入速率 > 清理速率，系统迟早失效。这也是 2025–2026 论文把重心从「记忆提取」转向「**记忆治理 / 巩固与遗忘**」的原因。

---

## 二、2025–2026 论文地图（按对本问题的价值排序）

> 口径说明：以下 2026 年编号论文多为 arXiv 预印本，数字为作者自报或第三方解读，**不同基准与 harness 不可横向直接比较**；引用时已标注证据强度。

| 论文 | 核心机制 | 与无限增长直接相关的证据 | 证据强度 |
|---|---|---|---|
| [**CrystalMem**](https://arxiv.org/abs/2608.00303) | 提出「记忆滞后」：预算先收紧再恢复后，能力回不去，因为删除/单向压缩毁掉了重建材料。论文提出多级保真度降级 + 验证性再结晶 | 作者报告：50% 字节预算下恢复能力匹配满预算最强 budgeted baseline；等预算平均 +4.6pp | 预印本自报结果。kit 的 FULL / COMPRESSED / SKELETAL / TRACE 是工程化借鉴，不表示论文验证了这组状态名称 |
| [**Useful Memories Become Faulty When Continuously Updated by LLMs**](https://arxiv.org/abs/2605.12978) | 连续巩固在所测设置中可能让效用先升后降；原始轨迹保留有竞争力，作者建议将其视为一等证据并显式门控巩固 | 作者报告在 ARC-AGI Stream 受控设置中，保留 raw episodes 的策略优于强制巩固策略 | 预印本；支持“不要默认每轮巩固”，不证明所有抽取策略或团队数据必然退化 |
| [**Human-Inspired Memory Architecture for LLM Agents**](https://arxiv.org/abs/2605.08538) | 提出睡眠期巩固、干扰式遗忘、痕迹成熟、检索时再巩固、实体图和多线索检索 | 作者报告 VSCode issue 集去重巩固保留精度 97.2%、存储减少 58%；LongMemEval 大规模设置与 raw retrieval 精度接近（置信区间重叠） | 预印本自报；删除了摘要无法核实的“默认每 6 小时”细节 |
| [**Auto-Dreamer**](https://arxiv.org/abs/2605.20616) | 将在线采集与离线巩固解耦；选定区域作为只读证据，结合来源轨迹生成替代集并 supersede 原区域 | 作者报告 ScienceWorld 比最强 baseline 高 7 点且活跃记忆小 12×；held-out ALFWorld 记忆小 6× | 预印本自报；kit 借鉴有界重写和来源回查，不要求训练论文中的 consolidator |
| [**RecMem**](https://arxiv.org/abs/2605.16045) | 轻量 embedding 暂存交互，仅在语义相似交互持续复现时调用 LLM 抽取，并进行 semantic refinement | 作者报告记忆构建 token 成本最多降低 87%，且所测系统准确率更高 | ACL 2026 Findings；kit 借鉴“复现门控”，不承诺同等成本降幅 |
| [**LightMem**](https://arxiv.org/abs/2510.18866)（ICLR 2026） | 感官记忆预压缩 + 主题感知短时缓冲 + **睡眠期离线更新**；在线与离线巩固解耦 | 作者报告在 LongMemEval / LoCoMo 的最高降幅：在线 token 106×/117×、API 调用 159×/310×；总 token 38×/20.9×。这些是各项实验的最高报告值，不是统一的常态收益 | ICLR 2026；数字依赖论文所测 backbone、数据集与设置，本 kit 不承诺同等降幅 |
| **Mnemon**（arXiv:2609.36059） | **写入时不做任何决定**：只存带时间戳原始记录；System 1 小决策模型做大量快判断（是否需要/是否过时），System 2 LLM 规划搜索；离线只建指向原始记录的索引 | BEAM 从 100K 到 10M token，每题成本仅增 **1.11×**；LoCoMo 91.7% / LongMemEval-S 83.8%（<4k 上下文 token） | 预印本 |
| **Darwinian Memory**（arXiv:2601.22528） | 把记忆当生态系统：效用驱动自然选择，生存价值 = 边际效用（含冷启动保护）× Sigmoid 时间衰减 × 可靠性惩罚；用肘部法做稳态剪枝，加概率变异防局部最优 | GUI 多应用基准成功率 +18.0%、执行稳定性 +33.9%，同时降低延迟 | 预印本 |
| **DeMem / 率失真框架**（arXiv:2605.10870） | **决策中心压缩**：记忆价值不是「描述得多忠实」，而是「保住哪些区分会改变决策」；给出精确遗忘边界。只在共享状态会造成决策冲突时才细分记忆槽 | LoCoMo 描述性相似度与证据兼容性的 Spearman ρ 仅 0.103；同等预算下金证据恢复 83% vs 描述性检索 66% | 预印本，含理论保证 |
| **ACE**（arXiv:2510.04618） | 增量 delta 维护 playbook，反对整体重写；指出 **brevity bias / context collapse** | 1.8 万 token 有效上下文被摘要压缩到 122 token 后，性能跌至 57.1% | 预印本 |
| **Reducing Redundancy in RAG via Chunk Filtering**（arXiv:2604.24334） | 实体/主题/语义冗余块过滤，在入索引前去重 | 基于实体的过滤使向量索引缩小 **25%–36%**，recall 下降 <6%，precision 降 3%–8% | 预印本，多语料实验 |
| **Memory in the Age of AI Agents: A Survey**（arXiv:2512.13564） | 总纲：把 Consolidation / Updating / Forgetting 列为 Agent Memory Evolution 三核心操作，划清 Agent Memory 与 RAG / Context Engineering 边界 | 综述性结论：记忆是「持续自演化的认知状态」，不是静态知识访问 | 综述 |

**一句话提炼**：**别再做「每轮都抽取、只增不减」的记忆系统；改为「原始证据留存 + 复现触发巩固 + 有界可逆降级 + 稳态预算」**。

---

## 三、五条可落地机制

### 机制 1：写入门控 + 延迟巩固（治「源头涨得太快」）

旧范式里 SessionEnd hook 每次都产出候选，`memory-distill` 再把候选定稿成笔记——**这会把一次会话结束直接绑定到一次 LLM 抽取**。RecMem 的复现触发、LightMem 的离线更新和 Mnemon 的原始记录优先架构都提供了可比较的调度思路；不同论文的成本、效果口径并不相同，因此本 kit 把它们作为解耦依据，并要求用本地评测确定门控阈值。

新规则：

1. **按策略留最小原始记录**：仅在数据策略允许时，把脱敏、最小必要且带 `retention_until` 的会话片段（含来源轨迹指针）写入**冷链日志**，不进向量库、不要求 LLM 抽取。留证只在批准期限内；对应 Mnemon「写入时不做决定」与 2605.12978「原始情节是第一类证据」的机制参考。
2. **复现触发巩固**：候选只在满足以下任一条件时才升级为「待沉淀候选」：
   - 语义簇**持续复现**（同类问题/纠正/错误码出现 ≥2 次，RecMem）
   - 用户**明确确认**或显式要求记住
   - 关联**重大决策 / 线上事故 / 卡住后解法**（业务价值高，不等复现）
3. **显式允许 NOOP**：`NOOP` 是合法且常见的动作，不是失败。看 2605.12978 的警示——**巩固太勤会把有用记忆改坏**，宁可先留原始证据。
4. **入口预压缩**：先过滤寒暄、重复确认、过期工具输出（LightMem Light1），再判断是否需要沉淀。

> 对 Hook 的具体修改见 `HOMEOSTASIS-POLICY.md` 与 `07-config/hook-examples.md`：SessionEnd 在策略允许时「写带期限的最小记录 + 复现计数」，仅授权且未过期的数据可入待沉淀队列。

---

### 机制 2：可逆保真度阶梯（治「删不得、压不得」）

直接删除会丢证据；一次性摘要会触发 brevity bias 与 context collapse（ACE）；删完预算恢复又回不去（CrystalMem 的记忆滞后）。**解法是把「保留 / 丢弃」的二元操作换成可逆的四级保真度**：

| 状态 | 内容形态 | 是否进向量库 | 恢复方式 |
|---|---|---|---|
| **FULL** | 完整原子笔记（100–300 字 + 完整 frontmatter + 引用） | 是 | — |
| **COMPRESSED** | 精炼结论 + `premises` + 原始记录指针（保留时间、例外、条件） | 是（可单独 workspace） | 从原始记录再结晶 |
| **SKELETAL** | 索引卡：规范键 + 一句话结论 + 来源/归档指针 | 否（仅元数据/关键词索引） | 仅在来源仍可用且未过保留期时，从 COMPRESSED 或原文再结晶 |
| **TRACE** | 仅留 `doc_id` / 墓碑 / 归档位置，证明「曾经存在过」 | 否 | TRACE 自身不含可恢复内容；只有 `archive_ref` 指向仍获准保留的来源时，才能走来源校验再结晶 |

**降级顺序**（CrystalMem + Darwinian）：按**生存价值**从低到高降级，先降边际效用低的；**依赖锚点**（被大量笔记 `[[...]]` 引用、或支撑多条派生结论的）最后降级；新条目给冷启动保护期，避免刚入库就被剪掉。

**恢复语义**：预算恢复或某条 SKELETAL 被高频命中时，可从冷链原始记录**验证性再结晶**回 FULL。读取来源前先检查 `retention_until`、处置状态和权限；已到期、删除中/已删除或期限缺失未厘清的来源一律阻断，不读取也不重建。新条目继承来源中最早的 `retention_until`，不得因再结晶重置时钟；要延长保存需走独立的数据用途/保留审批，不能借再结晶绕过原处置。随后还必须通过 `premises` 与来源一致性校验（CrystalMem 消融显示去掉其验证门禁掉 2.8pp）。

---

### 机制 3：显式遗忘 + 稳态预算（治「无限增长」本身）

必须给每层设**字节/条数硬上限**，超限不是「再想想」，而是**触发确定的降级动作**。这是从「无界增长」到「稳态」的分水岭。

**生存价值评分**（融合 Microsoft 五因子 + Darwinian 生存价值 + DeMem 决策中心原则）：

```
survival(m) = U(m) × D(m) × R(m) × B(m) × C(m)

U(m) = ln(1 + recall_count) + v_new          # 边际效用递减 + 冷启动保护
D(m) = 1 / (1 + exp(β × (Δt - T_half)))     # 休眠衰减；T_half 随复用次数对数增长
R(m) = 1 - λ × verification_failures        # 可靠性惩罚（验证失败越多越该淘汰）
B(m) = 1 + w_bayesian × surprise            # 高惊讶度/高影响事件加权
C(m) = 决策区分度                            # 与其他记忆合并后是否改变决策（DeMem）
```

- `C(m)` 是**最关键也最容易被忽略的一项**：若两条笔记合并后不会改变任何决策，就允许合并/降级；反之必须保留区分（例如「R-8」与「R-80」、「v2 字段」与「v3 字段」）。
- **优先级**：`C(m)` 与 `R(m)` 是硬门槛（决策关键、验证失败的条目不参与常规淘汰）；其余按分数排序降级。
- 遗忘要**可观测**：记录每次降级的条目、分数、理由与回滚指针，月度抽检「误降率」。

**分层 TTL 参考**（Microsoft 的 hot/warm/cold 映射到你现有四层）：

| 层 | 存储 | TTL / 上限 | 超限动作 |
|---|---|---|---|
| L1 / L2 | CLAUDE.md、MEMORY.md | 200 行 / 25KB（硬上限） | 合并、移到 L3 或删过时项 |
| L3 活跃 | 原子笔记 + AnythingLLM 活跃 workspace | 按预算设上限（见 POLICY） | 降级 COMPRESSED → SKELETAL，移出活跃 workspace |
| L3 冷链 | 原始记录、归档笔记、TRACE | 容量预算与批准的保留期限分别管理 | 保留期内不覆盖以供溯源/再结晶；到期后按策略删除，并清理派生索引 |

> 注意：**冷链不是垃圾场**。它的价值在于让活跃层敢于降级和重写——CrystalMem 证明「可逆」的前提就是保留重建材料。

---

### 机制 4：有界区域重写（治「只合并不消除冗余」）

`memory-distill` 现在的「全量去重与合并」仍是**逐条增量式**的；增量式容易让早期错误锚定后续重写（2605.12978 实测：一次性全池巩固 > 流式增量）。

升级为 **Auto-Dreamer 式有界区域重写**：

1. 每次只选一个**同主题/同任务族**的「工作区域」（例如 `Areas/缓存-related`、某项目的踩坑集合），不做跨主题大锅烩（2605.12978：按任务族分组显著优于混合）
2. 把该区域视为**只读证据**，允许有限步工具调用核查来源轨迹与 `premises`
3. 一次性合成**紧凑替代集**，显式 **supersede 原区域**——旧条目默认不留在活跃层（自动带来抽象、去重、冲突消解与遗漏式遗忘）
4. 单次重写条目数设上限（建议 ≤30 条），原区域完整移入冷链，git tag 可回滚
5. **评测门禁**：重写后跑分层评测 + 三方对照（无记忆/纯轨迹搜索/蒸馏记忆）；点差只作方向信号。按配对区间判断净收益与蒸馏增量，区间跨 0 时在 validation 集复审；确认性复测使用新鲜任务集或预先登记的序贯方法，不在同一 holdout 上反复查看并调参；负向结果可复现或有高置信度退化证据时才回滚本批次

> 与 `12-lifecycle-and-evaluation` 的四原语不冲突：四原语用于**日常队列增量**；区域重写用于**周期性全量收敛**。两者叠加，才同时具备局部低成本与全局紧凑性。

---

### 机制 5：向量库与索引卫生（治「AnythingLLM 无限膨胀」）

这是最工程化、也最容易立刻见效的一块。RAG 索引默认「只增不删」，有三种典型故障（orphaned chunks / ghost documents / shifted chunk boundaries）：

1. **文档注册表（doc registry）**：维护文档当前 `source_revision / active_generation / acl_version / state`，并以 `(doc_id, generation_id, chunk_id)` 追踪分代 chunk 的 hash、来源和处置状态。`doc_id` 用源文件路径/ID，**不用自增计数**；`chunk_id` 用 `hash(doc_id + 规范化后的 chunk 文本 + 文档内序号)`，文本未变则 ID 不变。registry 的 `state` 是读时有效性权威（至少区分 `active`、`updating`、`revoked/deleting`、`blocked`）；索引或模型看到旧记录的 revoked 标记不代表它会被拦截，所有召回出口都要 gate 到当前 active revision/generation 和 ACL。registry/权限查询不可用时 fail closed，不可把相似度排序或 prompt 指令当撤销 enforcement。
2. **分代发布，不让新旧版本同时可检索**：单文档更新用 staged generation，经数量、hash 和 ACL 校验后切换 active generation；同一任务约束/实体状态必须由多篇文档共同成立时，再用 consistency scope 的 immutable release manifest 和单一 active pointer 整批切换。所有检索先过逐文档 gate，再过当前 release manifest gate。旧代切换后立即不可见，再异步清理。删除/撤权/到期先阻断当前 generation、release、缓存和在途请求，不能等待物理清理或宽限期。具体契约见 `HOMEOSTASIS-POLICY.md`。
3. **显式删除信号**：源文档删除必须触发 `delete_by_doc(doc_id)`；定期做「源清单 vs 索引清单」集合差对账，找出幽灵文档，单次删除超阈值（如 5%）要告警而不是静默执行。
4. **入库前冗余过滤**：重叠切分与重复段落先做实体/语义去重（arXiv:2604.24334 实体过滤可减 25%–36% 索引且 recall 下降 <6%）；相邻 chunk 设最小信息增量门槛。
5. **AnythingLLM 侧落地**：降级/删除时同步调用 Developer API 删除对应 workspace 文档并触发重嵌，不能只改本地 Markdown——否则本地瘦了、向量库还胖着。更新发布按 `11-hook-driven-memory/anythingllm-config.md` 先封锁旧来源、按实例 `/api/docs` 替换/上传并等待验证；未证实 workspace 原子切换前接受短暂不可用，不暴露新旧重叠版本。换 embedding 模型必须全量 re-embed。
6. **检索/答案缓存一致性（若部署缓存）**：优先缓存带 `chunk_id`、`doc_id`、来源版本/content hash 和授权范围的证据引用；每次复用前重新确认请求者仍有权访问、来源版本仍是当前有效版本、证据未被撤销/到期。文档更新或删除、ACL 变化时按 `doc_id` 失效依赖它的检索结果和答案缓存；缓存项保存依赖 ID，避免只能全量清空或无法定位。若失效事件延迟或失败，逐请求的来源版本/权限校验仍是安全门，不得服务未验证缓存。若缓存生成答案，必须重新验证缓存引用的证据仍足以支持该答案；不能只凭 query 语义相似就复用。模型、提示词、检索策略或权限策略改变时，使用带版本的 key 或显式清缓存。没有可靠变更事件/依赖追踪时，关闭答案缓存或采用保守短期策略，并在报告里说明其新鲜度限制。
7. **在途请求复核**：请求开始时记录 principal/tenant、权限策略版本和所用来源 `doc_id + version/hash`。文档更新、删除、撤权或处置启动后，缓存失效不够：在回答发出前、以及每次工具副作用执行前复核这些来源仍可用且当前请求仍获授权。发现依赖变化时丢弃基于旧证据生成的答案/待执行工具参数，重新检索或拒绝；权限服务/来源状态不可核实时，对受限内容 fail closed。若后端不能提供原子“复核并执行”，高影响工具仍需在工具侧重新授权或要求用户确认，不宣称单次预检消除了竞态。

---

## 四、稳态监控指标（没有这些，等于没治理）

除 `12-lifecycle-and-evaluation` 的净收益 / 记忆税 / 保真度外，新增容量与可逆性指标：

| 指标 | 定义 | 告警条件 |
|---|---|---|
| **活跃条目数 / 向量数** | FULL 笔记数 + AnythingLLM 活跃 workspace chunk 数 | 触及预算 80% 启动降级，100% 硬门禁 |
| **净增长率** | 每周新增条目 − 降级/合并条目 | 连续 2 周 > 0 且评测净收益未升 → 收紧写入门控 |
| **边际收益** | 每增加 100 条笔记带来的评测正确率变化 | ≤ 0 即停止扩量，进入区域重写 |
| **记忆滞后** | 压缩降级后预算恢复，评测正确率与压缩前的差 | > 2pp → 冷链或再结晶校验有问题 |
| **误降率** | 降级后 30 天内被重新检索并判定为必需的条目占比 | > 5% → 生存价值权重需重标 |
| **索引对账差异** | 源清单与索引清单的 missing / extra chunk 数 | 非 0 即安排同步 |
| **缓存失效违规** | 来源已更新/删除/撤权后仍被缓存返回的证据或答案数 | 非 0 即暂停对应缓存路径并做依赖清理与回归 |
| **在途陈旧证据提交** | 依赖更新/删除/撤权后仍发出的答案或执行的工具动作数 | 非 0 即暂停受影响路径、检查请求追踪并重放回归 |
| **陈旧命中率** | 命中 SKELETAL/TRACE/outdated 的比例 | 上升 → 前提复核或区域重写 |

---

## 五、对现有 kit 的改动与落地顺序

1. **先建预算与门控**（成本最低、见效最快）：给 L2/L3/AnythingLLM 设硬上限；SessionEnd 改为「原始记录 + 复现计数」，切断每轮强制抽取。
2. **再做索引对账**：doc registry + 软删除 + 冗余块过滤，先止住向量库膨胀。
3. **再接入降级阶梯**：FULL→COMPRESSED→SKELETAL→TRACE 与验证性再结晶，接入 `memory-distill`。
4. **最后做区域重写**：按主题/任务族有界 supersede，配评测门禁与冷链归档。

> 顺序不可反：没有冷链和门控就先压缩，会重演「删除后不可恢复」和「巩固把记忆改坏」。

---

## 六、来源

- CrystalMem: *Elastic Memory for Self-Evolving LLM Agents via Knowledge Crystallization*, arXiv:2608.00303
- *Useful Memories Become Faulty When Continuously Updated by LLMs*, arXiv:2605.12978
- Microsoft, *Human-Inspired Memory Architecture for LLM Agents*, arXiv:2605.08538
- Auto-Dreamer: *Learning Offline Memory Consolidation for Language Agents*, arXiv:2605.20616
- RecMem: *Recurrence-based Memory Consolidation*, arXiv:2605.16045
- LightMem: *Lightweight and Efficient Memory-Augmented Generation*, ICLR 2026, arXiv:2510.18866
- Mnemon: *Raw Records, Fast Judgments, Slow Thoughts*, arXiv:2609.36059
- Darwinian Memory: *A Training-Free Self-Regulating Memory System for GUI Agent Evolution*, arXiv:2601.22528
- *Remember the Decision, Not the Description: A Rate-Distortion Framework for Agent Memory* (DeMem), arXiv:2605.10870
- ACE: *Agentic Context Engineering*, arXiv:2510.04618
- *Reducing Redundancy in Retrieval-Augmented Generation through Chunk Filtering*, arXiv:2604.24334
- *Memory in the Age of AI Agents: A Survey*, arXiv:2512.13564
- 工程实践：stable chunk ID + content hash + tombstone + reconciliation（RAG index staleness 生产实践综述，2026）
