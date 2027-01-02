# 向量检索的天然劣势与替代方案

> 面向企业内部 Claude Code 类编码 agent。回答一个问题：**向量检索是不是有天然劣势？有没有更好的办法？**
>
> 结论先行：**有些限制来自单向量表示和相似度排序的目标函数，有些是可由稀疏检索、重排、结构化过滤或多步检索缓解的工程问题。** 正确做法不是"抛弃向量"，而是按查询类型分层路由，并用自己的查询集验证收益；不能把特定压力测试的结果外推为所有向量系统的上限。

---

## 一、先说清楚：向量检索到底是什么

把查询和文档各自压成一个固定维度向量，用余弦/内积算"语义远近"，取 top-k。对单次 dense kNN 来说，它是**连续相似度排序，默认不自带时间有效性或关系结构，也通常会按 k 返回候选**；系统可额外接入阈值、元数据过滤、稀疏索引和多阶段检索，因此以下讨论要区分单向量检索器与完整检索系统。

凡是能表达成"语义远近"的查询，它通常很有用；需要**逻辑（否定/全称/聚合）、关系（多跳桥接）、时间（生效/失效）、精确标识（型号/条款/ID）**的查询，单一相似度排序往往缺少保证，但可以通过组合检索与显式约束改善。只有特定表示能力不足的结果才属于范式边界；低分、漏召回或旧数据命中本身不证明"原理上无解"。

---

## 二、六大天然劣势（按机制，附证据）

### 1. 理论上限：单向量存在硬性表达天花板（最根本的一条）

Google DeepMind / JHU 的《On the Theoretical Limitations of Embedding-Based Retrieval》（ICLR 2026）证明：在 d 维空间里，单个向量能表达的"top-k 相关文档集合"数量受维度 d 与文档数 n 的组合关系约束。当相关性矩阵足够稠密，**存在无法被任何单向量模型表示的检索任务**。

- 作者用"自由嵌入"（直接在测试集上优化向量）做作弊上界，结论依然成立——连作弊都需要远超实用维度的空间。
- LIMIT 数据集实测：SOTA 单向量模型（GritLM、Qwen3-Embedding、E5-Mistral、Gemini Embedding 等）全量任务 recall@100 **难以超过 20%**；仅 46 篇文档的缩小版，recall@20 也解不出。
- 维度是决定性变量：所有单向量模型的表现随维度单调上升；同域微调几乎无效（recall@10 从近 0 只升到 ~2.8）。
- 对照：BM25 因词项维度极高接近满分；交叉编码器一次前向可 100% 解出小规模版本；多向量（ColBERT 类）明显更好。

> ⚠️ 这说的不是"所有向量检索都不行"，而是"存在一类查询，单向量范式在原理上覆盖不了，且随语料增大而恶化"。LIMIT 是专门构造的压力测试，日常 FAQ 类查询不在此列。价值在于：它解释了为什么"换更大模型"经常无效。

### 2. 语义相近 ≠ 逻辑正确：否定、全称、聚合、零结果

- **否定反转**："找出不含自动涨价条款的合同"——仅靠语义相似排序可能把含该条款的块排得更高。[《Negation is Not Semantic》](https://arxiv.org/abs/2603.17580) 在 **SciFact proxy benchmark** 上报告：某 adversarial dense 变体 contradiction MRR 为 0.023，BM25 方案为 0.750，Weighted MRR 为 0.790。论文另行报告 TREC 2025 BioGen 官方 track 排名；上述 MRR 不是官方 TREC 分数，也不能由单一 biomedical proxy 推成所有领域的通用差距。
- **全称/交集/聚合**："有多少家供应商同时出现在两张清单上""列出所有含自动涨价条款的合同"——相似度是连续分数，约束是离散逻辑，只能让生成模型裸算，条目一多就错。
- **检索命中不等于证据充分**：未经阈值或拒答校准的 top-k 检索，在没有可回答证据时仍可能返回候选；即使命中正确实体，片段也可能没有答案所需事实。除允许返回零结果外，还要在生成前检查子问题覆盖、是否存在 answer-bearing passage、来源冲突/过期，并在本地校准集上共同测量已答准确率、coverage 与可答问题误拒率。仅调整 cosine cutoff 不能保证识别「相关但未支持答案」的片段；门控信号应保留可替换性，避免把特定论文的判别器当成通用标准（见 RINSE，arXiv 2609.37469）。

### 3. 精确标识盲区：SKU / 错误码 / 条款号 / 函数名

SKU-90412-A / B / C 共享 99% 上下文，余弦相似度可达 **0.992**，检索器返回错的那个，模型给出错误保修条款。错误码、法律条款号、API 字段名、函数名同理。反过来，"500ms" 与 "0.5秒" 的向量距离可能大于两个无关文本。

> 这也是上一轮调研里"BM25 的 top-5 准确率（71%）高于顶级向量模型（68%）"的根本原因——企业高频查询里大量是这类非语义内容。

### 4. 多跳：答案在"块与块的连接处"，而向量不存连接

向量把文档切块后，每块只对"一个片段"负责，把两块接起来的桥接实体不在任何一块里。

- MultiHop-RAG 基准（2,556 查询 / 609 篇新闻）展示了多跳检索的难点：在论文测试的 embedding + reranker 组合中，Voyage-02 与 bge-reranker-large 的 **Hits@4 为 0.6625**（这是论文定义的检索命中指标，不应解读为“完整证据集召回率”）。生成实验中，GPT-4 使用 top-6 检索片段时准确率为 0.56；使用标准证据时为 0.89，但标准证据实验排除了 null 查询。因此这组结果说明检索上下文与答案表现相关，不能直接将 0.33 的差值归因于检索阶段，也不是对完整证据召回率的估计。
- 更细的诊断（《Reranking Misses the Bridge》，arXiv 2612.06892）：作者在其 PropRAG 实验中观察到，Wikipedia 多跳基准的部分 gold passage 已进入 top-50 候选池，但普通 cross-encoder 仍会把其中一些排出 top-5；recall@50 与 recall@5 相差 9–24 个百分点。MultiHop-RAG 上同一差距为 45.7 个百分点，属于不同新闻域基准，不能与 Wikipedia 结果混为一谈。作者将“query-invisible bridge”作为解释：后续证据依赖中间桥实体，却与原问题表面词汇重合较少。其 54.2%→74.6% 是 MuSiQue/PropRAG 的 768 例子集上，把标注的 oracle 桥实体追加到 query 后，对同一候选池用同一 cross-encoder 重排的末跳 top-5 命中率；这是机制诊断实验，不是无需桥实体标注即可获得的部署收益。它支持评估多跳系统中的候选池覆盖和重排损失，但不足以断言所有 RAG 的瓶颈都在重排。
- 失败的隐蔽性：部分证据常能给出"看似合理"的答案，引用也是真来源，直到有人核对另一份文档才发现错。

### 5. 时序与版本失效（agent 记忆里最致命）

消息嵌入编码"说过什么"，不编码"何时说的、是否还有效"。

- "现在的报销上限是多少"——2022 年 50 页的详尽 PDF 与 2026 年新发的两句话备忘录相似度接近，长文档反而胜出，模型自信地引用过期政策。
- 编码 agent 里同理：接口字段改名后，新旧两版文档并存，旧版相似度高反复命中，agent 持续报 KeyError。这是之前强调"写操作必须支持单条覆盖"的原因——**它不只是整洁问题，是向量范式的固有缺陷**。

### 6. 分块破坏上下文 + agent 记忆特有的演化缺失

- "公司营收环比增长 3%" 这样的块不含公司名和季度，无法被"ACME 2023 Q2"召回。Anthropic 的 Contextual Retrieval 正是为此设计。
- 大多数记忆系统只是静态"堆积"，缺合并、纠错、遗忘，噪声随时间累积；且不区分"事实性知识"与"体验性记忆"（成功/失败轨迹→策略）。静态向量库适合"相似回忆"，不适合"矛盾消解"和"何时失效"。
- 写时 LLM 抽取有成本与 provenance 丢失风险；有研究主张改为"查询时对事件日志做 agentic 搜索"或零 LLM 写。

---

## 三、替代/互补方案：有效性证据与边界

按性价比排序。**注意每个方案都有边界，没有一个能通吃。**

### A. 混合检索 + 重排序 —— 性价比最高的"默认修复"

- 机制：BM25 管型号/编号/术语的字面匹配，稠密管同义改写，RRF 融合（score = Σ1/(rank+c)），cross-encoder 精排。
- 证据：金融 SEC 检索预印本 [*Rethinking Retrieval*](https://arxiv.org/abs/2511.18177) 在 1,200 份 SEC 文件、150 道问题上报告：向量 agentic RAG 胜过层级节点系统的 judge win rate 为 68%；交叉编码器在该论文最优设置下报告 MRR@5 提升 59%（摘要称 absolute improvement，需以论文正文的基线与计算定义解读）。这是单一金融任务集的作者报告，不能写作 T2-RAGBench 成绩或外推为普遍收益。
- Anthropic 官方数据（top-20 检索失败率）：基线 5.7% → 上下文嵌入 3.7% → 加上下文 BM25 2.9% → 加重排（150 候选取 20）**1.9%**（相对下降 67%）。
- **边界**：重排只能重排已在候选池里的文档，找不回没召回的；"检索 30 个再重排"大多只是在重排噪声。且多跳场景下常规 reranker 可能错杀桥接段（见二.4）。

### B. 上下文检索（Contextual Retrieval）—— 修复分块失真，不是万能药

- 索引时给每个块补 50–100 token 的文档级背景（所属章节、文档主题），再同时进向量索引和 BM25 索引。
- T²-RAGBench 的独立检索比较（23,088 个金融文本/表格问题）以整份约 920-token 文档为索引单位，而非分块语料：Contextual Hybrid 的 Recall@5 为 0.717，普通 Hybrid RRF 为 0.695；Hybrid RRF + cross-encoder 为 0.816。论文没有评测“上下文增强 + cross-encoder”的组合，因此不能据此判断上下文增强与重排是否互相替代，也不能外推到 chunk-level 检索。
- 结论：上下文增强在该金融整文检索设置下带来小幅召回提升；索引时多一次 LLM 调用的成本，以及对本 kit 分块知识库的收益，仍需单独测量。

### C. 知识图谱 / GraphRAG —— 关系、多跳、时序、可追溯

- 有效性：Milvus Vector Graph RAG 项目报告的三基准平均 Recall@5 为 Naive RAG 73.4%、Vector Graph RAG 87.8%，相差 **+14.4 个百分点**；MuSiQue 单项为 55.6%→73.0%（+17.4 点）。这是项目作者在公开 QA 基准上的报告，基线与配置见其评测表，不代表企业语料收益。此前流传的“+19.6pp / MuSiQue +31.4pp”与该表不符，且本章未找到“企业实体解析 15/15 对 6/15”的可追溯一手出处，因此移除这两项数字。
- Agent 记忆场景：Zep 的论文描述 Graphiti 以 `valid_at` / `invalid_at` 表示事实在现实时间中的有效区间，并区分系统记录时间；这是时序记忆的一种工程设计参考，不代表它在所有记忆基准上都胜过向量方案。
- **代价与失败模式**：微软 GraphRAG 文档估计，图抽取约占其标准索引流程成本的 75%；这是该流程内部的占比，不等于相对传统 RAG 的总成本倍数。抽取、实体解析、社区摘要和增量更新的费用会随语料、模型及配置变化，应在小样本上实测。GraphRAG-Bench 中 DALK 和 G-Retriever 在论文设置下的平均生成准确率低于无检索 GPT-4o-mini 基线，说明结构化上下文也可能引入噪声；不能据此断言所有图方法在简单事实题上都会退化。自由生成图查询还可能产生语法或语义错误，应优先使用类型约束、模板和结果校验。
- 正确用法：**候选检索命中实体 → 扩展关系/子图**，或使用经过验证的查询模板，再用原文证据校验答案。微软报告 LazyGraphRAG 在其评测配置下将索引成本降至与向量 RAG 相同、约为 full GraphRAG 的 0.1%；这是特定方法和评测范围的作者报告，不可当作任意图方案的成本保证。

### D. Agentic Search / Agentic RAG —— 解决问题，但代价高、收益有条件的

- 正面：AWS《Keyword Search Is All You Need》（AAAI 2026）用同一 Claude 3 Sonnet，仅给 pdfgrep/rga 等工具、不要向量库，Faithfulness 94.5%、Context Recall 88.0%，FinanceBench 反超向量 RAG。Braintrust 编程 agent 评测里 agentic 搜索与向量准确率相同但成本仅 25%。Claude Code 本身就选择 grep + 文件系统而非嵌入索引（准确率、新鲜度、不复制数据、组件少）。
- **反面同样重要**：ACL 2026《Is Agentic RAG worth it?》结论是不普遍优于增强 RAG，意图路由与查询改写更好，但文档重排不如显式 reranker，成本最高 **3.3–3.6 倍**；298 题受控实验里 agent top-5 命中率只 +1.2pp（置信区间含 0），只有重排显著。Oryx 企业模拟里 BashAgent 覆盖率 59% 高于向量 33%，但答案正确率反而 35% vs 40%。
- 结论：**Agentic 的正确定位是"路由/改写 + 显式重排"，不是替代重排，也不是默认全量启用。** 只给分类器判定为复杂/多步/高价值的查询用，设 max_steps 2–4 与"证据充分即停"的停止判据。

### E. 其他互补手段

- **元数据硬过滤**：按时间/部门/租户/版本先缩候选空间，往往比换 embedding 更能解决实体错配。你已有 frontmatter，直接用起来。
- **查询分解**：多跳查询拆成子问题分头检索再合并，成本乘以跳数，但直击机制。
- **桥感知重排（GBR）**：单次 LLM 链式推理找回桥实体 + 命名实体索引落地。作者在四种 retriever、六个基准、合计 7,255 条多跳/单跳/新闻域查询的实验中，报告每个 retriever×基准组合 recall@5 均排名第一（相对不重排最高 +15 点），解码 token 数为 listwise reranking 的 1/3.5；这些是论文实验结果，不代表本 kit 已验证同等收益。它不需要知识图谱，但仍需要候选池和一次 LLM 调用。
- **记忆蒸馏（检索后主动过滤）**：Memory-R1（arXiv 2508.19828）在回答前从 Top-K（60 条）候选中主动筛出最小充分子集，消融证明蒸馏有效。重排之后再加一步提纯，把真正进上下文的内容压到 ≤2KB/4–6 条，对抗「重排不了没召回的」和 Lost in the Middle 的残留噪声。与离线的 `memory-distill` skill 是两件事（详见 `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md`）。
- **小语料整库入 prompt**：知识库 <200k token（约 500 页）时，prompt caching 让全量上下文比 RAG 更快更便宜。这是最容易被忽略的"更优办法"——**如果语料够小，最好的检索就是不检索**。
- **自适应检索预算（可选）**：若固定平均检索量太贵，可试 closed-book 判断后分配 0/少量/更多候选，但比较对象必须是同一平均 passage/token 上限下表现最好的固定深度或固定深度混合策略，并把判断器调用的延迟和成本计入。`Know Before You Fetch` 在其 QA 设置中发现，极紧的平均预算下 confidence gating 较稳定地胜过简单基线；平均至少一个 passage 时，收益主要出现在特定 Wikipedia 检索设置，且 confidence 对“取 1 还是 5 条”的判断接近随机。故先量本地有多少问题本可不检索、判断成本是否抵得上省下的检索，再决定是否加门控；不能只和“每题都取很多条”比较。

---

## 四、按查询类型路由的决策框架

| 查询类型 | 首选机制 | 是否值得上图/Agent | 依据 |
|---|---|---|---|
| 单跳语义查找、FAQ、同义改写 | 混合检索（BM25+稠密+RRF）+ cross-encoder 重排 | 通常否 | 先用轻量基线；图增强的收益需按本地任务证明，额外结构可能引入噪声 |
| 型号/编号/条款/代码/函数名 | BM25/全文/哈希精确匹配，或元数据硬过滤 | 否 | LIMIT 上 BM25 近满分；相似度在这类查询上有害 |
| 长文档、指代多、块脱离语境 | 上下文检索 + small-to-big | 可选 | Anthropic 5.7→3.7→2.9；+0.2 秒 |
| 2–4 跳关系、实体消歧、依赖链 | 先检查多跳证据是否进入候选池，再对比图检索、迭代检索与桥感知重排 | 视证据覆盖与成本决定 | 图检索在特定基准有收益；GBR 论文也展示了无需图的固定候选池重排方案，需按本地语料实测 |
| 否定、全称、聚合、列全清单 | 结构化查询（SQL/图查询）+ 词法约束，Agent 只做抽取 | 是（结构优先） | 否定 MRR 0.023 vs 0.790 |
| 时序/版本/"当前有效" | 带生效-失效时间和来源的事实存储 + 硬过滤；关系历史复杂时再评估时序图谱 | 视历史关系与审计需求决定 | 单次相似度排序不编码有效期；图谱是否优于字段过滤需在本地验证 |
| 跨多来源、需拆子问题、高价值/高风险 | Agentic（路由+改写+重排+停止判据） | 是（高，成本 3–3.6×） | 只在约 20–30% 查询上值得付延迟税 |
| 小语料（<200k token） | 整库入 prompt + prompt caching | 否 | Anthropic 明示建议 |
| 检索预算很紧、部分问题可能无需检索 | 可选 confidence gate，与同平均检索量的固定深度策略比较 | 先小样本试验 | 探测调用计入总延迟/成本；较宽预算下论文没有发现稳定的深度选择收益 |
| 代码库/频繁更新语料 | 文件系统检索（grep/ripgrep）+ agentic 循环 | 视规模 | 同等准确率 25% 成本，新鲜度更好 |

---

## 五、Agent 记忆场景的特殊性（与通用 RAG 不同）

编码 agent 的"遗忘"里，只有"答不准"主要靠检索解决。另外几种症状的机制不同：

| 症状 | 真正有效的机制 | 为什么向量帮不上 |
|---|---|---|
| 跨会话丢偏好 | 指令/记忆文件确定性加载（CLAUDE.md + auto memory） | 偏好是**每次必读**的，不是"按相似度召回"的。概率召回做不到 100% 可靠 |
| 提醒记不住 | 写入规则 + hook 强制拦截 | 这是行为约束，不是检索问题 |
| 长任务断片 | checkpoint 文件（结构化状态） | 断点续跑要"精确读到上次状态"，不是"找到相似片段" |
| 多 agent 不共享 | 共享文件/共享图谱 + 权限隔离 | 共享是治理问题，不是召回问题 |
| 知识问答答不准 | 本章的路由框架 | 这才是检索的主战场 |

> **关键推论**：偏好、铁律、任务状态这类"必须命中"的信息，**根本不该走向量检索**。向量是概率召回，天然有漏召率；确定性加载才能做到每次命中。把用户偏好塞进向量库，是选型错误，不是调参问题。

---

## 六、对你现有 kit 的具体修改（已同步到相关文档）

1. **阶段 1（落地载体 = AnythingLLM + 混合检索）**：不能只做"BM25 + 向量 + 重排"就宣布完成。补上 ① 元数据硬过滤（frontmatter / workspace 直接用）② 上下文检索（给块补章节标题，成本可接受时）③ 精确标识查询走词法/哈希路由，绕过相似度 ④ 零结果阈值：相似度低于阈值时明确返回"知识库中没有"，不硬凑 top-k。
   - **载体校准**：AnythingLLM UI 的 `Accuracy Optimized` 是「多召回 + 重排」，不是 BM25 混合检索；LanceDB 底层支持 hybrid（vector + FTS），需显式启用。务必用精确编号测试验证（见 `11-hook-driven-memory/anythingllm-config.md`）。
2. **评测集按查询类型分层并拆开检索/重排诊断**：覆盖编号、改写、约束、列全清单和多跳关系问题。对有 gold evidence 的多跳样例，分别记录候选池 Recall@50、最终上下文 Recall@5（以及证据链是否完整）、答案正确率与延迟/调用成本；若 gold 大多未进候选池，优先改召回或迭代检索；若 gold 在池内却未进 top-5，再评估重排策略。oracle bridge 注入只作离线机制诊断，不计作可部署方案收益。
3. **阶段 2（Cognee 图记忆）**：将图层作为关系查询的候选方案，而不是预设必需层。先用同一分层评测集对比不建图的基线、实体/桥接重排与图扩展；只有图层对本地多跳证据覆盖或答案正确率有稳定增益，且延迟、索引维护和实体解析成本可接受时才引入。若采用图，使用"向量命中实体 → 扩展子图"避免裸写 Cypher。
4. **阶段 3（Graphiti 时序层）**：触发条件包括事实过期、需要审计某时点真值或时序关系查询占比高。否定/全称/聚合应进一步区分：否定可用明确属性/词法约束，全称和聚合优先交给 SQL 或其他结构化查询；不要把这些都归到时序图谱，也不要因单次相似度排序缺少保证就宣称完整系统“原理上无解”。
5. **新增阶段 1.5**：agentic 路由层——只对复杂查询启用，配 max_steps 与停止判据，配合显式重排而非替代它。
6. **路由绑定触发事件（Hook 驱动升级）**：路由表决定「怎么查」，但此前缺「何时查」。落地迭代把 hook 升级为记忆循环执行器：SessionStart 做定向背景检索、卡住检测（连续相同错误 ≥3 次等）强制打断盲试并按路由检索历史解法、SessionEnd 产出候选增量交由离线 `memory-distill` skill 全量定稿。**卡住时手里的精确错误码/字段名正是纯向量弱项，所以卡住检索必须带词法精确路由兜底**——这是「按类型路由」与「Hook 闭环」的耦合点。详见 `11-hook-driven-memory/HOOK-DRIVEN-MEMORY.md`。
7. **评测验证净收益**：路由与检索策略是否真的有效，须用分层评测集 + 三方对照（无记忆 / 纯轨迹搜索 / 蒸馏记忆）验证，监控「蒸馏增量」与「记忆税」，见 `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md`。

---

## 七、避坑清单

- ❌ **换更大 embedding 就能解决** → 理论上限与维度/范式有关，LIMIT 上微调几乎无效。
- ❌ **top-k 调大就能召回更多有效信息** → 噪声同步上升，"中间遗失"反而拉低生成准确率。正确做法是大召回 + 精排。
- ❌ **重排是万能的** → 只能重排候选池内的；多跳桥接段常被错杀。
- ❌ **Agentic 一定比静态检索准** → 简单/小语料上可能无差异甚至更差，成本高 3 倍。
- ❌ **GraphRAG 一定比向量好** → 标准图抽取与社区摘要会增加建索引和维护工作；特定基准中的部分图方法还低于无检索基线。比较时应报告本地质量、延迟、索引/更新成本，不套用无来源的统一成本倍数。
- ❌ **小语料也上 RAG** → <200k token 时整库入 prompt 更快更准。
- ❌ **换 embedding 不重建索引** → 不同模型向量空间不通用，必须全量重建。
- ⚠️ **数字要当方向看**：本文引用的多为 2025–2026 论文与厂商自报数据，口径不一（Anthropic 的 5.7%→1.9% 是失败率相对下降，不是召回提升；Mem0/Zep 在 LongMemEval 上不同来源从 49% 到 94% 不等）。**选型前必须用自己的 query 分布重跑。**

---

## 八、一句话总结

> 向量检索不是坏技术，而是**能力边界明确**的技术。企业 agent 的最优解不是"向量 or 图谱 or agentic"二选一，而是**按查询类型路由**：确定性信息走文件，精确标识走词法，语义相似走混合检索+重排；多跳先分辨候选漏召还是重排丢失，再比较迭代检索、桥感知重排和图扩展；易变事实用有效期与来源约束，只有需要关系时序且评测通过时再上图。高价值复杂查询才走 agentic 循环，小语料直接整库入 prompt。先建评测集量清自己的查询分布，再决定往哪层投入。

## 来源与数字使用约束

本章汇总不同论文、产品说明与厂商评测中的结果；不同语料、相关性标注、候选池、指标和系统配置不可直接横向比较。尤其是表格里的具体百分比，在用于采购或架构决策前应回到原文确认实验设置，并在本地 query 分布上复测。厂商评测只作待验证线索，不作为独立复现结论。

- Weller et al., [*On the Theoretical Limitations of Embedding-Based Retrieval*](https://arxiv.org/abs/2508.21038), ICLR 2026（LIMIT 数据集）
- Sahoo et al., [*Negation is Not Semantic: Diagnosing Dense Retrieval Failure Modes for Trade-offs in Contradiction-Aware Biomedical QA*](https://arxiv.org/abs/2603.17580)：MRR 数字来自 SciFact proxy；论文另报告 TREC 2025 BioGen track 结果。领域与任务限制见正文说明。
- [*MultiHop-RAG*](https://arxiv.org/abs/2401.15391)；Yoon et al., [*Reranking Misses the Bridge: Diagnosing Multi-Hop RAG Failures with Grounded-Bridge Reranking*](https://arxiv.org/abs/2612.06892)：桥接诊断与 oracle 干预的基准、候选池和子集口径见正文对应段落。
- Chen et al., [*Relevance Is Not Sufficient Evidence: Detecting Evidence Gaps Before Generation in RAG* (RINSE)](https://arxiv.org/abs/2609.37469)：成对控制证据支持度，区分实体相关与真正作答证据；论文跨六个数据集的判别结果属于作者实验，不代表该门控器已在本 kit 验证。
- Dong et al., [*Know Before You Fetch: When Does Confidence-Based Retrieval-Budget Allocation Pay Off?*](https://arxiv.org/abs/2606.29959)（arXiv v2, 2026-11）：把零/一/多 passage 分配与同平均 passage 预算的简单策略比较，并计入 probe latency；收益受预算、语料和模型设置影响，不能外推为动态 top-k 的普遍优势。
- Xiao et al., [*GraphRAG-Bench: Challenging Domain-Specific Reasoning for Evaluating Graph Retrieval-Augmented Generation*](https://arxiv.org/abs/2506.02404)：各图方法结果有差异，包含低于无检索模型的具体设置；不把个别方法结果推广到全部 GraphRAG。
- Anthropic, [*Introducing Contextual Retrieval*](https://www.anthropic.com/news/contextual-retrieval)
- [*Rethinking Retrieval: From Traditional RAG to Agentic and Non-Vector Reasoning Systems in the Financial Domain*](https://arxiv.org/abs/2511.18177)（SEC 文件检索；150 道问题，预印本）
- SEC 企业文档 GraphRAG 评测（具体数字及原始来源尚未核实，不用于本章当前决策表）
- Akarsu et al., [*From BM25 to Corrective RAG: Benchmarking Retrieval Strategies for Text-and-Table Documents*](https://arxiv.org/abs/2604.01733)：T²-RAGBench 检索实验，含 Contextual Hybrid 和 cross-encoder reranking；未评测二者组合。
- Microsoft [GraphRAG indexing methods](https://microsoft.github.io/graphrag/index/methods/) 与 [LazyGraphRAG 评测说明](https://www.microsoft.com/en-us/research/blog/lazygraphrag-setting-a-new-standard-for-quality-and-cost/)：标准索引成本构成及 LazyGraphRAG 在作者评测下的成本结果。
- Milvus [Vector Graph RAG 评测表与实现](https://github.com/zilliztech/vector-graph-rag)：项目报告的三基准 Recall@5 平均值和各项配置，属于作者报告，迁移到本 kit 前需本地复测。
- Rasmussen et al., [*Zep: A Temporal Knowledge Graph Architecture for Agent Memory*](https://arxiv.org/abs/2501.13956)：Graphiti 双时间事实建模及论文所用记忆基准；厂商后续产品指标不与该论文实验混用。
- AWS, *Keyword Search Is All You Need*, AAAI 2026；*Is Agentic RAG worth it?*, ACL 2026
