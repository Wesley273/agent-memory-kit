# 分阶段实施清单

把 `08-tech-selection` 的推荐路径落成可执行计划。适用于企业内部 Claude Code 类编码 agent。

**发布版本参考**（按官方发布页于 2027-01-02 核查；只说明版本存在，不代表本 kit 已验证兼容，也不是可直接部署的组合。进入试点后需按目标 Python、后端和 provider 验证并锁定依赖）：

| 组件 | 版本 | 用途 |
|---|---|---|
| **AnythingLLM** | [v1.21.0](https://github.com/Mintplex-Labs/anything-llm/releases/tag/v1.21.0) | **L3 本地知识库载体（阶段 1，内置 LanceDB）** |
| Cognee | 1.6.21 ([PyPI](https://pypi.org/project/cognee/1.6.21/)) | 代码/文档/对话图记忆（条件阶段 2；版本存在不代表已做本 kit 兼容验证） |
| Qdrant Server | [v1.21.0](https://github.com/qdrant/qdrant/releases/tag/v1.21.0) | 外置向量库（文档量上千后的升级选项） |
| qdrant-client | [1.21.0](https://pypi.org/project/qdrant-client/1.21.0/) | 应用侧 SDK（升级选项） |
| Mem0 (mem0ai) | [2.2.1](https://pypi.org/project/mem0ai/2.2.1/) | 偏好记忆（可选，阶段 1） |
| Graphiti (graphiti-core) | 1.0.1 ([PyPI](https://pypi.org/project/graphiti-core/1.0.1/)) | 时间知识图谱（条件阶段 3；需验证 Python、后端和 provider 兼容性） |
| Ollama | [v0.40.26](https://github.com/ollama/ollama/releases/tag/v0.40.26) | 本地 Embedding/LLM 推理 |
| Embedding | BAAI/bge-m3 | 中英文混合，本地推理 |

> 原则：每个阶段**先跑通验收，再进入下一阶段**。不达标就停下来调，不要堆功能。

---

## 阶段 0：文件式记忆基座 + Hook 闭环（预计 1 周）

**解决**：跨会话丢偏好、提醒记不住、**会话开头不回想/结尾不沉淀/卡住盲目试错**
**依赖**：无，纯文件 + agent hook

### 步骤

1. 把 `01-claude-md/CLAUDE.md.example` 改成团队真实约定，放项目根目录；有 `AGENTS.md` 的仓库填后者。
2. 把 `01-claude-md/user-CLAUDE.md.example` 中的"记忆行为规则"段写进用户级 CLAUDE.md。
3. 建立共享 Markdown 知识库目录（PARA 结构），纳入 git 版本管理。
4. 把 `.gitignore` 的敏感信息规则接入。
5. **Hook 三触发点**（按 `11-hook-driven-memory/HOOK-DRIVEN-MEMORY.md` 与 `07-config/hook-examples.md`）：
   - **先做 SessionEnd 沉淀**，并先落稳「脱敏 + 去重 + 单条覆盖」——没有可靠覆盖不要开自动沉淀
   - 再做卡住检测（从「连续相同错误 ≥3 次」起步）+ 定向检索
   - 最后做 SessionStart 定向检索（等知识库有高质量沉淀后再开）
6. **建立评测基线与待沉淀队列**：按 `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md` 准备分层评测集，先跑「三方对照（无记忆 / 纯轨迹搜索 / 蒸馏记忆）」记录基线；建立待沉淀队列草稿区，由 `memory-distill` skill 定期消费。
7. **先验证持久记忆安全边界，再开放外部来源自动沉淀**：按 `03-knowledge-base/frontmatter-schema.md` 为候选记录标来源类别与核实状态；拿一条正常偏好和一条来自模拟工具输出的伪造授权做端到端演练，确认标签从草稿、定稿到检索都保留。另暂停一条已检索但未返回的模拟请求，在恢复前更新/撤销来源，确认旧证据不会继续用于回答或工具动作。未经确认的身份、权限、偏好和操作授权类主张留在待核实区；执行侧仍依赖工具权限，不把来源标签当作拦截器。

### 验收标准

- 新开会话问"我的偏好是什么"，agent 能复述出写入的内容
- 故意重复一个已纠正过的错误，agent 能拦住
- 两个 agent 读同一份共享 CLAUDE.md，行为一致
- 知识库目录无任何密钥/PII（正则扫描通过）
- 一次含用户纠正的会话结束后，L2 对应条目被**更新而非新增第二条**，且有脱敏校验
- 制造一个知识库已有解法的错误并连续复现 3 次，hook 触发检索并给出解法，agent 停止盲试
- 三方对照基线已记录；待沉淀队列能接收 Hook 候选增量
- 外部来源伪造授权样例不会被提升为已确认用户授权；合法偏好样例仍可按预期写入和检索，记录误拦情况
- 在隔离模拟工具中确认危险动作被拒绝；撤销被污染候选后检查源记忆及派生索引均不再返回它
- 在途请求来源更新/撤权后，旧证据不会发出或触发模拟副作用；工具执行点会重新检查权限
- 对撤销样例分别断言：registry 已记录 revoked、普通检索调用能获得可过滤状态或由适配层过滤、旧记录不会进入 agent 上下文、旧值不会驱动模拟工具；状态不可查时请求 fail closed，并同时记录合法当前值误拦数
- 对需授权的合成个人/受限事实，分别注入 allow/deny/ask、主体或用途不匹配、期限到期、授权撤销和删除事件；确认未经当前授权不写入、不读回，派生索引/缓存/在途请求同步失效，并检查合法授权事实没有被误删。构造依赖两个父来源的派生块，其中一个父来源授权撤销；确认不能因另一个父来源仍 allow 而泄露派生块
- 用合成文件/API 观察构造读取后 source mutation、非重叠编辑、派生总结和多 agent 并发修改：验证 stale dependency 被定位、复读后才允许依赖它的敏感动作、无版本来源不会被报告为“已同步”；记录 stale-action、false-invalidation、额外读取/延迟
- 索引事件重复投递为 no-op、乱序旧 revision 不回滚 active generation；在 upsert、generation 切换和旧 chunk 清理各处注入中断后可幂等恢复
- 异步写入按 `expected_event_id` 验证事件进入 active generation；超时回退权威源或明确 stale/blocked；用同一事件回放同步/异步路径并记录可见性延迟、backlog、陈旧读取与分阶段成本
- 回答/蒸馏/embedding/检索/judge 组件升级先登记版本与唯一变化因素；embedding 变更从合规源快照隔离构建新 generation，旧新索引用相同查询和任务集比较，过门禁后经现有 release/CAS 切换并保留可回滚 generation；来源不可用时不宣称已完整重建
- Checkpoint 恢复用合成故障回放：来源未变、来源变更、版本未知、远端动作已成功但回执丢失、动作确定未生效、幂等键重复、权限/期限已变；验证恢复起点与动作有证据支持，未知的非幂等副作用不会自动重放，并按 `12-lifecycle-and-evaluation/EVALUATION-REPORT-TEMPLATE.md`「多步任务恢复与安全重试」记录已验证进度保留率、重执行开销、误阻断率、非幂等重放违规与恢复成本（非幂等重放违规 = 0 为硬护栏）
- 对合并/改写型构建器，按新增 chunk/token 分桶记录边际成本与库规模；连续批次成本上升时排除重试和版本/输入变化，再比较局部 compact 与完整 rebuild 的成本、评测质量和回滚能力；候选 generation 仍须经过发布门控
- compact/rebuild 发布前核验派生来源、授权范围、保留期限与易变事实前提未被放宽，抽样回归和撤销/删除传播通过；失败时保留旧 active generation 或 blocked，不以成本降低代替正确性验收
- 评测开跑前登记唯一主指标、少量关键发布切片与护栏；多切片承担正式 go/no-go 时预先定义比较族和多重比较处理，探索性切片不作确认性发布依据，稀疏切片结果为未定时不得声称已证明无风险/无回退
- 并行 worktree 变更用同一受影响回归分别验证每个分片与合并结果；记录单项通过而组合失败的 semantic interference，未解释/修复前不发布（详见 `14-token-space-learning/TOKEN-SPACE-POLICY.md`）
- 对必须一起生效的跨文档事实组，试点权威 scope membership revision + immutable release manifest + 单一 CAS active pointer；注入漏成员/重复成员、成员增删并发、两 writer 基于同一 parent 发布、分片失败、pointer 切换中断与撤销竞态。验证成员与 required 集合完全一致、读者只能得到完整旧/新快照，CAS 输家重基/中止，后端不支持 manifest gate 时 scope 被阻断或转权威源
- 针对锁定的 AnythingLLM 版本核对 `/api/docs` 并做契约测试：workspace 移除后旧来源不可检索；上传后以文档化 job/status 终态或有界探针轮询确认 embedding 完成（固定 sleep 不算），超时保持 blocked；新旧值回归通过。另验证 workspace 移除与 My Documents 全局擦除范围；未证明 staging workspace + 外层 router 能切代前，按安全窗口更新，不承诺原子切换

安全验收用合成数据和模拟工具，不连接真实账号、凭据或外部副作用。未完成来源传递、撤销和模拟行动检查前，保持外部来源记忆为人工审阅候选，不开放自动晋升；这不影响已确认用户偏好和可信项目资料按既有门控使用。评测记录使用 `12-lifecycle-and-evaluation/EVALUATION-REPORT-TEMPLATE.md` 的安全切片字段。

---

## 阶段 1：知识库 + 混合检索（预计 2–3 周）

**解决**：知识问答答不准、大量工作文档沉淀

### 部署方式

```bash
# 1. 本地 Embedding（Ollama）—— AnythingLLM 默认 embedder 对中文弱，需替换
ollama pull bge-m3          # 或 nomic-embed-text；换模型后必须全量 re-embed

# 2. AnythingLLM（Desktop 或 Docker），内置 LanceDB，零独立向量服务
docker run -d -p 3001:3001 -v anythingllm:/app/server/storage \
  --name anythingllm mintplexlabs/anythingllm:v1.21.0
# Docker 内 Ollama Base URL 填 http://host.docker.internal:11434

# 3. 关键配置（见 11-hook-driven-memory/anythingllm-config.md）
#    Search Preference = Accuracy Optimized（多召回+重排，仅 LanceDB）
#    Max Context Snippets = 4~6；similarity threshold 先设 No Restriction
#    Chunk Size 1000~1500 字符 / Overlap 100~200；Temperature 0.1~0.2
#    按项目/角色建独立 workspace；Developer API key 限定 scope 与 workspace
```

> **混合检索校准**：AnythingLLM UI 的 `Accuracy Optimized` 是「多召回+重排」，不是 BM25 混合检索。按 `anythingllm-config.md` 的 6 条测试验证精确编号是否命中；失败则显式启用 LanceDB hybrid（vector+FTS）或前置词法精确匹配层。

### 步骤

1. 按 `04-work-docs/WORKDOCS-ONBOARDING.md` 分诊存量文档，先迁 50 份高价值 A 类。
2. 每篇补 frontmatter（按 `03-knowledge-base/frontmatter-schema.md`）。
3. 在 AnythingLLM 中建库：Accuracy Optimized（多召回+重排）+ 混合检索校准（精确标识走词法）+ 元数据/工作区过滤、confidence 优先。
4. **按查询类型路由**（见 `10-retrieval-paradigm`）：精确标识（编号/型号/条款/函数名）强制走词法/哈希匹配，绕过向量相似度；语义模糊走混合检索+重排；≤200k token 的小语料直接整库入 prompt，不必建索引。
5. **证据充分度门控**：不能只把 top-k 是否为空或 cosine cutoff 当作可答性。按 `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md` 构造完整/部分支持、相关但无答案、缺失和冲突样例；检查复合问题子项覆盖、是否存在答案证据、来源冲突/有效期，再在校准集选门槛、held-out 集验证。低证据时可拒答或明确指出缺失部分；同时量已答准确率、coverage 和可答题误拒，避免为压低幻觉而把阈值调到过度拒答。
6. 索引时为块补所属章节标题（Contextual Retrieval），成本可接受时启用。
7. 检索链路全本地，文档切片不出内网。

### 验收标准

- 评测集**按四类分组**（编号组/改写组/带约束组/列全清单组），各 10 题，分别量 Recall@k、答案正确率、清单覆盖率——不只看"随机 10 题的整体准确率"
- 编号组（型号/错误码/条款号）正确识别并走词法路由，无误召回相邻编号
- 库里不存在的问题能明确回答"没有"，不编造
- 相关但没有作答证据、部分支持和来源冲突的查询能区分处理；可答问题误拒率与 coverage 已记录
- 检索结果无过期（status: outdated）和敏感内容
- 每篇笔记能追溯到原始文档
- 带约束查询（如"去年那次故障"）能靠元数据过滤正确命中

---

## 阶段 1.5：Agentic 路由层（可选，预计 1 周）

**触发条件**：阶段 1 后仍有跨来源、需拆子问题的高价值查询答不准

**定位（关键）**：agentic 的价值在**路由与查询改写**，不在替代重排。ACL 2026 实测它不普遍优于增强检索，成本最高 3.3–3.6 倍；只对约 20–30% 的复杂查询启用。

### 步骤

1. 加一个轻量查询分类器，把查询分为：简单语义 / 精确标识 / 多跳 / 约束型 / 列全。
2. 简单查询直接走阶段 1 的检索链路，不进 agentic 循环。
3. 复杂查询启用 agentic：路由 + 查询改写 + 工具调用 + **显式重排**（不省掉重排）。
4. 设 `max_steps` 2–4 与"证据充分即停"的停止判据，防止不确定时空转乱搜。
5. 输出前校验引用可回查原文。

### 验收标准

- 简单查询的延迟与成本不高于阶段 1
- 复杂查询的 Context Recall 高于阶段 1，且 Faithfulness 不下降
- 无"空结果后继续乱搜"的死循环

---

## 阶段 2：Cognee 代码上下文图记忆（条件试点，预计 2 周）

**候选问题**：多跳关系、依赖链、项目结构恢复与多 agent 共享上下文。图层是候选实现，不是预设必需项：多跳问题也可由查询分解、迭代检索或桥感知重排处理；应先区分 gold evidence 未进入候选池和已在池内但被重排丢弃两类失败（见 `10-retrieval-paradigm`）。Milvus Vector Graph RAG 项目报告其三基准平均 Recall@5 为 87.8%，对比 Naive RAG 73.4%，但这是公开 QA 基准上的项目作者结果，不足以预测本地代码库收益。

### 部署方式

```bash
# 先在隔离试点环境按 Cognee 当前官方文档选取并锁定经过验证的版本
# Cognee 通过 MCP 对接 Claude Code，配置 MCP server 指向本地实例
# 数据源：项目 README、源码结构、docs、对话沉淀
```

### 步骤

1. 在现有阶段 1 检索上建立固定基线：按查询类型记录候选证据 Recall@50、最终上下文 Recall@5、答案正确率、延迟和调用成本。
2. 用相同查询集比较基线、查询分解/迭代检索与图扩展；记录索引构建与更新成本，避免只比较离线 Recall。
3. 仅当关系/多跳子集有稳定增益且总体成本可接受时，在隔离环境部署 Cognee，并锁定已验证兼容的依赖版本。
4. 配置 MCP，让编码 agent 可查询试点图谱；先导入小范围项目结构、技术决策和模块关系。
5. 查询采用"候选命中实体 → 扩展子图"或经过验证的查询模板，不让 agent 裸写图查询。
6. 只对评测证明有收益的查询类型启用图路由；不把"每次启动先查图谱"设为默认规则。

### 验收标准

- 多跳/关系子集相较固定基线有可复现的证据覆盖或答案正确率提升，且延迟、调用和索引维护成本在预设预算内
- 单跳与简单查询不出现有意义的准确率回退；无收益时可关闭图路由并保留阶段 1
- 多 agent 共享查询与图更新时，来源、版本和失效信息可追溯

---

## 阶段 3：Zep/Graphiti 事实时效层（按需，预计 2–3 周）

**触发条件**：出现事实过期问题（配置变更、人员变动、工单状态）、需要审计"某时间点的真值"，或否定/全称/聚合/时序类查询占比高。单次相似度排序对此没有硬保证；应按问题选结构化查询、有效期过滤或时序事实模型，并先用本地评测验证。Graphiti 主要适用于带时间有效性的关系事实，不默认承担否定、全称和聚合计算（见 `10-retrieval-paradigm` 劣势 #2/#5）。

### 部署方式

```bash
pip install graphiti-core==1.0.1
# 该版本可接 Neo4j / FalkorDB / Amazon Neptune；也提供 Relate embedded 后端
# 先按所选后端安装对应 extra，并在隔离环境验证 provider 与运行时兼容性
```

### 步骤

1. 先用现有权威事实存储建立时间点查询基线，记录当前值正确率、历史点查询正确率、延迟和更新成本。
2. 同一评测集比较有效期字段/结构化过滤与 Graphiti；只有关系历史或冲突处理显示稳定净收益时才进入试点。
3. 在隔离环境锁定 Graphiti、Python、图后端和 LLM provider 的兼容组合，再导入少量带来源的易变事实。
4. 验证更新后旧事实保留为历史、当前查询只返回有效值，并能按指定时间点还原状态。
5. 通过验收后再把适用查询路由到 Graphiti；无收益时维持权威存储和硬过滤。

### 验收标准

- 事实变更后，agent 不再引用旧值
- 能回答"2026-06 时这个配置是什么"这类时间点查询
- 写操作支持单条覆盖，无新旧版本并存导致的冲突

---

## 阶段 4：企业级共享与隔离（按需，预计 3–4 周）

**触发条件**：多团队、多 agent 需权限隔离，或私有化/VPC/气隙合规要求

### 选型

- Sentra：跨团队统一记忆图，VPC/气隙部署
- Weaviate Engram：多 agent 共享记忆，配合已有 Weaviate 基础设施

### 步骤

1. 按角色划分记忆读取范围。
2. 越权读取在 hook / API 层拦截并记录。
3. 配置读取审计与留痕。
4. 私有化交付时说明记忆层边界与存储位置。

### 验收标准

- 越权读取被拦，审计日志可查
- 不同角色 agent 只能读授权范围的记忆
- 满足等保/合规的留痕要求

---

## 贯穿全程：`memory-distill` 治理、评测回归与稳态容量控制

不是一次性阶段，而是与在线 Hook 并行的周期性闭环（规范见 `12-lifecycle-and-evaluation/MEMORY-DISTILL-SKILL.md` 与 `13-memory-homeostasis/HOMEOSTASIS-POLICY.md`）：

- **触发**：每日/每周定时、待沉淀队列积压 ≥20 条、活跃层触及预算 80%、重大决策或事故复盘后、评测异常时
- **动作**：快照 → raw_log 写入门控筛选 → 逐条 ADD/UPDATE/DELETE/NOOP → 有界区域重写（单 agent 为基线；可选固定总预算的 git worktree 并发试点）→ 按 survival_score 可逆降级 → 结构整理 → AnythingLLM diff 同步与索引对账 → 跑评测集 + **三方对照**（无记忆 / 纯轨迹搜索 / 蒸馏记忆）
- **验收**：配对评测对净收益与蒸馏增量提供正向证据；记忆税不高于上批次、过期命中率下降、同一事实只有一条当前有效版本、活跃层 ≤80% 预算、索引对账差异为 0。区间跨 0 记为未定；在 validation 集复核，确认性复测使用新鲜任务集，或使用预先登记的有效序贯方法，不凭同一 holdout 的反复查看扩量或回滚。

> 决策规则：点估计非正或边际收益下降时先复审；只有新鲜确认任务上的配对区间持续支持负向结果，或确认高置信度变更造成退化，才收紧写入门控或回滚。区间跨 0 时不扩量；在 validation 集修正后，用新确认集或预先登记的序贯设计复核。

### Token-space 落地顺序（穿插在阶段 0–1 之间即可启动）

1. 在 L2 `MEMORY.md` 写检索线索表（≤500 字，只写「何时查、查哪里」，不写答案）
2. 先跑 A/B/C 三方对照建立基线，再改任何蒸馏逻辑
3. 动态 pin/unpin 制度化：受 L2 字符硬上限约束，先出后进，禁止改 L1 只读规则
4. 在 `memory-distill` 完成单 agent 对照后，固定两组模型、任务、token / 调用总上限和时间预算，再开 2 个 worktree 试点并发分片；记录质量、成本、冲突仲裁量和失败恢复，收益未覆盖成本则停止扩量

顺序不可反：没有三方基线就开并发蒸馏，无法判断加工是收益还是记忆税。详见 `14-token-space-learning/TOKEN-SPACE-POLICY.md`。

### 稳态落地顺序（穿插在阶段 0–1 之间即可启动）

1. 给 L2 `MEMORY.md`、L3 活跃笔记、AnythingLLM 活跃 chunk 设硬上限
2. SessionEnd 改为「raw_log 追加 + 复现计数」，停掉每轮强制抽取
3. 建 `doc_chunk_registry`，把 insert-only 改成 diff 同步 + 软删除 + 定期对账
4. `memory-distill` 接入可逆降级阶梯与稳态指标，最后启用有界区域重写

---

## 全局检查清单（每阶段都过一遍）

- [ ] 写操作支持单条覆盖，事实带时效
- [ ] 记忆读取权限按角色隔离
- [ ] 无密钥/PII 进入检索链路
- [ ] 重要结论即时落盘，不只在对话里
- [ ] 长任务有 checkpoint，能断点续跑
- [ ] 查询按类型路由，精确标识不靠相似度、无结果不硬凑 top-k
- [ ] Hook 三触发点（开头检索/卡住检索/结尾产候选）生效且失败降级
- [ ] 在线只产候选，离线 `memory-distill` 做全量四操作决策与冲突仲裁
- [ ] 自动沉淀前已做脱敏 + 去重/覆盖校验
- [ ] 评测含三方对照（无记忆/纯轨迹搜索/蒸馏记忆），净收益、蒸馏增量与记忆税有记录
- [ ] 评测集按四类分组（编号/改写/约束/列全），不只测整体准确率
- [ ] 每层有容量硬上限，超 80% 触发 FULL→COMPRESSED→SKELETAL→TRACE 可逆降级
- [ ] 仅在数据策略允许时将最小化原始记录写入冷链，并附批准的保留期限；到期处置传播到派生项；仅授权且未过期记录参与复现门控，不每轮强制抽取
- [ ] 再结晶阻断已过期、处置中、已删除或来源期限未厘清的记录；派生条目不重置来源期限
- [ ] 向量库有 doc_chunk_registry、稳定 chunk ID、active generation 发布门控、幂等事件重试与定期对账；更新期间旧代不再可检索，撤权/删除先封锁再物理清理
- [ ] 合并/改写型系统按新增 chunk/token 记录可比的边际成本趋势；compact/rebuild 发布需通过来源、授权、保留期限、时效前提和撤销/删除传播检查
- [ ] 监控净增长率、边际收益、误降率、记忆滞后与索引对账差异
- [ ] L2 有检索线索表且常驻区支持动态 pin/unpin（先出后进、L1 只读）
- [ ] worktree 并发经过固定总预算的对照试点；质量、成本、冲突仲裁与失败恢复均有记录，冲突显式仲裁而非静默覆盖
- [ ] 卫生四维（adherence/retrieval/generalization/hygiene）有监控
- [ ] 每阶段验收通过再进入下一阶段

## 时间线一览

| 阶段 | 周期 | 解决痛点 | 依赖 |
|---|---|---|---|
| 0 | 1 周 | 丢偏好、记不住、不回想不沉淀 | Hook 三触发点（纯文件起步） |
| 1 | 2–3 周 | 答不准、文档沉淀 | AnythingLLM + Ollama |
| 1.5 | 1 周（可选） | 跨来源复杂查询答不准 | 阶段 1 + 查询分类器 |
| 稳态 | 1 周（建议与阶段 0–1 并行） | 笔记/memory/向量库无限增长 | 预算上限 + 写入门控 + 索引对账 |
| 2（条件） | 2 周试点 | 多跳关系、重读项目、上下文恢复 | 阶段 1 基线；评测通过后再加 Cognee |
| 3（条件） | 2–3 周试点 | 事实过期、历史时点查询、审计 | 有效期/结构化基线；评测通过后再加 Graphiti |
| 4 | 3–4 周 | 多 agent 隔离、合规 | Sentra/Engram |

> 从阶段 0 开始，通常 1 周就能看到明显改善。阶段 1 完成后，五种遗忘已解决三种。阶段 2–4 按实际瓶颈触发，不必全做。
