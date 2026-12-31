# 分阶段实施清单

把 `08-tech-selection` 的推荐路径落成可执行计划。适用于企业内部 Claude Code 类编码 agent。

**版本基线**（调研时核准，部署时锁定具体版本，勿用 `latest`）：

| 组件 | 版本 | 用途 |
|---|---|---|
| **AnythingLLM** | **v1.21.0** | **L3 本地知识库载体（阶段 1，内置 LanceDB）** |
| Cognee | 1.6.15 | 代码/文档/对话图记忆（阶段 2） |
| Qdrant Server | v1.20.4 | 外置向量库（文档量上千后的升级选项） |
| qdrant-client | 1.20.1 | 应用侧 SDK（升级选项） |
| Mem0 (mem0ai) | 2.2.1 | 偏好记忆（可选，阶段 1） |
| Graphiti (graphiti-core) | 0.32.1 | 时间知识图谱（阶段 3） |
| Ollama | v0.40.23 | 本地 Embedding/LLM 推理 |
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

### 验收标准

- 新开会话问"我的偏好是什么"，agent 能复述出写入的内容
- 故意重复一个已纠正过的错误，agent 能拦住
- 两个 agent 读同一份共享 CLAUDE.md，行为一致
- 知识库目录无任何密钥/PII（正则扫描通过）
- 一次含用户纠正的会话结束后，L2 对应条目被**更新而非新增第二条**，且有脱敏校验
- 制造一个知识库已有解法的错误并连续复现 3 次，hook 触发检索并给出解法，agent 停止盲试
- 三方对照基线已记录；待沉淀队列能接收 Hook 候选增量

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
5. **零结果处理**：相似度低于阈值时明确返回"知识库中没有"，不硬凑 top-k——向量 kNN 永不返回空，这是幻觉的直接来源。
6. 索引时为块补所属章节标题（Contextual Retrieval），成本可接受时启用。
7. 检索链路全本地，文档切片不出内网。

### 验收标准

- 评测集**按四类分组**（编号组/改写组/带约束组/列全清单组），各 10 题，分别量 Recall@k、答案正确率、清单覆盖率——不只看"随机 10 题的整体准确率"
- 编号组（型号/错误码/条款号）正确识别并走词法路由，无误召回相邻编号
- 库里不存在的问题能明确回答"没有"，不编造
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

## 阶段 2：Cognee 代码上下文图记忆（预计 2 周）

**解决**：多跳关系、依赖链、每次重读项目结构、多 agent 上下文恢复
**为什么必需**：向量切块后块与块之间的连接不存于任何块中，多跳查询在原理上无解（见 `10-retrieval-paradigm` 劣势 #4）。这不是"锦上添花"，是关系类查询的唯一解。

### 部署方式

```bash
pip install cognee==1.6.15
# Cognee 通过 MCP 对接 Claude Code，配置 MCP server 指向本地实例
# 数据源：项目 README、源码结构、docs、对话沉淀
```

### 步骤

1. 本地部署 Cognee，接入 Qdrant（复用阶段 1）。
2. 配置 MCP，让编码 agent 可查询图谱。
3. 把项目结构、技术决策、模块关系喂入，生成持久图谱。
4. 查询采用"向量命中实体 → 扩展子图"的模式，不让 agent 裸写图查询（生成式 Cypher 失败会直接导致错检）。
5. 更新 CLAUDE.md：新增"启动时先查图谱恢复上下文"的规则。

### 验收标准

- 新 agent 会话启动后，通过图谱查询即可恢复项目上下文，无需重读整个仓库
- 多 agent 查询同一图谱，得到一致的架构理解
- 图更新后，各 agent 下次查询拿到最新版本

---

## 阶段 3：Zep/Graphiti 事实时效层（按需，预计 2–3 周）

**触发条件**：出现事实过期问题（配置变更、人员变动、工单状态）、需要审计"某时间点的真值"，或否定/全称/聚合/时序类查询占比高——这几类查询向量在原理上无解，只能靠结构化查询（见 `10-retrieval-paradigm` 劣势 #2/#5）

### 部署方式

```bash
pip install graphiti-core==0.32.1
# 需图数据库：Neo4j / FalkorDB / Amazon Neptune（选其一自托管）
```

### 步骤

1. 部署图数据库 + Graphiti。
2. 把易变事实（配置、状态、人员、版本）建模为带时间窗口的事实。
3. 变更时旧事实置为历史，不删除；支持时间点查询。
4. agent 查询事实时优先取"当前有效值"。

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
- **动作**：快照 → raw_log 写入门控筛选 → 逐条 ADD/UPDATE/DELETE/NOOP → 有界区域重写（可 git worktree 并发分片）→ 按 survival_score 可逆降级 → 结构整理 → AnythingLLM diff 同步与索引对账 → 跑评测集 + **三方对照**（无记忆 / 纯轨迹搜索 / 蒸馏记忆）
- **验收**：净收益 > 0、蒸馏增量 > 0、记忆税不高于上批次、过期命中率下降、同一事实只有一条当前有效版本、活跃层 ≤80% 预算、索引对账差异为 0

> 决策规则：净收益 ≤ 0、**蒸馏增量 ≤ 0** 或边际收益 ≤ 0 时收紧写入门控或回滚高置信度变更，**不要继续扩量**。

### Token-space 落地顺序（穿插在阶段 0–1 之间即可启动）

1. 在 L2 `MEMORY.md` 写检索线索表（≤500 字，只写「何时查、查哪里」，不写答案）
2. 先跑 A/B/C 三方对照建立基线，再改任何蒸馏逻辑
3. 动态 pin/unpin 制度化：受 L2 字符硬上限约束，先出后进，禁止改 L1 只读规则
4. 在 `memory-distill` 开 2 个 worktree 试点并发分片，验证冲突仲裁流程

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
- [ ] 原始记录进冷链、不进向量库；写入门控按复现/确认触发，不每轮强制抽取
- [ ] 向量库有 doc_chunk_registry、稳定 chunk ID、软删除与定期对账
- [ ] 监控净增长率、边际收益、误降率、记忆滞后与索引对账差异
- [ ] L2 有检索线索表且常驻区支持动态 pin/unpin（先出后进、L1 只读）
- [ ] 蒸馏可 worktree 并发分片，冲突显式仲裁而非静默覆盖
- [ ] 卫生四维（adherence/retrieval/generalization/hygiene）有监控
- [ ] 每阶段验收通过再进入下一阶段

## 时间线一览

| 阶段 | 周期 | 解决痛点 | 依赖 |
|---|---|---|---|
| 0 | 1 周 | 丢偏好、记不住、不回想不沉淀 | Hook 三触发点（纯文件起步） |
| 1 | 2–3 周 | 答不准、文档沉淀 | AnythingLLM + Ollama |
| 1.5 | 1 周（可选） | 跨来源复杂查询答不准 | 阶段 1 + 查询分类器 |
| 稳态 | 1 周（建议与阶段 0–1 并行） | 笔记/memory/向量库无限增长 | 预算上限 + 写入门控 + 索引对账 |
| 2 | 2 周 | 多跳关系、重读项目、上下文恢复 | 阶段 1 + Cognee |
| 3 | 2–3 周 | 事实过期、约束型查询、审计 | 图数据库 + Graphiti |
| 4 | 3–4 周 | 多 agent 隔离、合规 | Sentra/Engram |

> 从阶段 0 开始，通常 1 周就能看到明显改善。阶段 1 完成后，五种遗忘已解决三种。阶段 2–4 按实际瓶颈触发，不必全做。
