# 四层记忆架构

## 架构图：从会话事件到可验证的记忆

```mermaid
flowchart LR
  subgraph Online[在线：当前任务路径]
    U[用户任务] --> L1[L1 指令 / 约束]
    U --> L2[L2 常驻偏好与检索线索]
    L1 --> A[Agent 执行]
    L2 --> A
    A --> R{需要历史或证据？}
    R -->|是| Router[按查询类型路由]
    Router --> L3[L3 项目知识库<br/>词法 / 混合检索 / 重排]
    Router -->|部署并通过评测时| L4[L4 共享事实<br/>权限与时效过滤]
    L3 --> A
    L4 --> A
    A -->|读源| Src[文件 / API / MCP]
    Src -->|返回快照| Obs[易变工具观察<br/>source + revision + selector]
    Obs --> A
    Mut[外部源变更事件] --> Obs
    A -->|长任务状态| CP[Checkpoint]
  end
  subgraph Offline[离线：治理与学习路径]
    A -->|结束 / 解决卡点| Raw[脱敏原始轨迹<br/>冷链留证]
    Raw --> Gate[复现 / 价值 / 敏感信息门控]
    Gate -->|候选| Distill[memory-distill<br/>ADD / UPDATE / DELETE / NOOP]
    Distill --> Budget[容量与时效治理<br/>降级 / 索引对账]
    Budget --> Eval[分层回归评测<br/>无记忆 / 搜轨迹 / 蒸馏记忆]
    Eval -->|通过后版本化更新| L2
    Eval -->|通过后版本化更新| L3
  end
```

在线路径只注入当前任务需要的有限上下文；离线路径保存来源证据、治理候选并评测变更。L4 是否部署取决于共享范围、权限和时效需求，并非所有团队的必选依赖。

易变工具观察是**当前 run 的短时证据**，不属于新增持久记忆层。能检测源变更的 runtime 可登记并失效关联观察；不能接收变更事件的环境，在敏感答案或副作用前重新读取权威源。具体边界见 `11-hook-driven-memory/HOOK-DRIVEN-MEMORY.md`。

## 设计依据到工程落地的追溯

> **文献单一登记入口**：新增或修订论文时先在本表登记「研究依据 → 设计选择 → 工程落点 → 验证边界」，README 的参考文献清单只同步链接与一句话说明；两处勿各自维护摘要，以免口径漂移。

| 研究/证据 | 可迁移的发现 | 本架构里的设计选择 | 工程落点 | 验证方式与边界 |
|---|---|---|---|---|
| Hu et al., [*Evaluating Memory in LLM Agents via Incremental Multi-Turn Interactions*](https://arxiv.org/abs/2507.05257)（MemoryAgentBench；arXiv v4，2026-06） | 记忆需覆盖检索、增量学习、长程理解、选择性遗忘 | 生命周期分阶段治理，不以召回率作为唯一目标 | `12-lifecycle-and-evaluation/` 分层用例与维护操作 | 团队回归按自身任务构造；基准维度不等于生产效果证明 |
| [Useful Memories Become Faulty When Continuously Updated by LLMs](https://arxiv.org/abs/2605.12978)（2026 预印本） | 连续巩固可能损害有用记忆；原始轨迹保留在对照实验中有价值 | 在线留证、门控巩固，避免每次会话强制重写 | `07-config/` raw log、`12-lifecycle-and-evaluation/` 离线蒸馏 | 论文实验不能推出所有巩固都失败；用本地 A/B/C 评测确认净效用 |
| [Auto-Dreamer](https://arxiv.org/abs/2605.20616)（2026 预印本） | 慢速离线巩固可在有界工作区重写，并回查来源轨迹 | 主题/任务族分区重写、旧区域 supersede、先留冷链快照 | `13-memory-homeostasis/` 有界重写、git 版本化 | 论文包含训练与特定环境；这里借鉴流程结构，不假设复现其性能数字 |
| [RecMem](https://arxiv.org/abs/2605.16045)（ACL 2026 Findings） | 相似交互持续复现后再调用 LLM 巩固，可降低构建成本 | 复现门控；不把一次会话结束等同于必须抽取 | `13-memory-homeostasis/HOMEOSTASIS-POLICY.md` raw log 复现计数 | 论文收益依赖其基准/系统；本 kit 的 ≥2 阈值是可调起点，不是论文结论 |
| [LightMem](https://arxiv.org/abs/2510.18866)（ICLR 2026）与 [Mnemon](https://arxiv.org/abs/2609.36059)（2026 预印本） | 将快速在线处理与部分离线整理分开；Mnemon 还保留带时间戳的原始记录 | Hook 负责低延迟留证与门控，离线 skill 负责巩固与评测 | `07-config/hook-examples.md`、`11-hook-driven-memory/`、`13-memory-homeostasis/` | 架构机制各异；只借鉴在线/离线分工，不推断所有在线抽取都会损坏记忆或产生同等成本 |
| [CrystalMem](https://arxiv.org/abs/2608.00303)（2026 预印本）与 [DeMem](https://arxiv.org/abs/2605.10870)（2026 预印本） | 记忆容量受限时关注可恢复性与压缩后决策损失 | 保留 archive_ref，降级/再结晶可回滚；按决策影响而非文本长度评估 | `13-memory-homeostasis/` 保真度阶梯、冷链和误降率 | 项目评分公式及参数为启发式，尚未被这些论文验证 |
| [Mem2ActBench](https://aclanthology.org/2026.acl-long.370/)（ACL 2026） | 记忆评测还要看它是否被用于工具选择和参数 grounding | 增加行动落地组，测工具名、参数与约束遵循 | `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md` | 先用模拟工具/人工标注；未与完整 benchmark 对齐时不宣称等价 |
| [Hidden in Memory: Sleeper Memory Poisoning in LLM Agents](https://arxiv.org/abs/2605.15338)（arXiv v2, 2026-05） | 不可信外部内容可污染持久记忆，并跨会话延迟影响工具行动 | 为候选记忆保留来源类别/引用；高风险身份、权限与偏好主张需验证；加入写入、触发、行动、修复闭环评测 | `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md` 记忆安全组；`03-knowledge-base/frontmatter-schema.md` 来源字段 | 论文攻击率依其模型与 harness；本地以模拟工具和合成样例验证，不声称已复现 |
| [MemSecBench](https://arxiv.org/abs/2607.27080) 与 [Trojan Hippo Bench](https://arxiv.org/abs/2605.01970) | 记忆安全要覆盖持久化、延迟触发、行动后果和选择性修复；防御还可能降低正常任务效用 | 分检查点记录安全失败分母、模拟行动、修复复发及合法记忆误拦，单独报告效用变化 | `12-lifecycle-and-evaluation/EVALUATION-REPORT-TEMPLATE.md` 安全切片登记 | 两项工作使用各自 harness、模型和任务；此处只借鉴评测结构，不移植攻击率或阈值 |
| [MERIT](https://arxiv.org/abs/2609.05441)（2026 预印本）与 [Memora](https://arxiv.org/abs/2604.20006)（2026 预印本） | 更新记忆的时序呈现、静默变化和旧值复用会影响下游行动/判断 | 区分新值未召回与旧值仍被采用；按显式更新提示分层 | `12-lifecycle-and-evaluation/` 更新可见性切片与旧值行动率字段 | 论文基准与本地任务不同；此处只借鉴诊断维度，不声称复现论文结果 |
| [The Coin Flip Judge?](https://arxiv.org/abs/2606.13685) 与 Qian et al., [Who can we trust? LLM-as-a-jury for Comparative Assessment](https://proceedings.mlr.press/v306/qian26i.html)（ICML 2026） | 自动评审存在重复判分不稳定、答案位置偏差与评审可靠性差异 | 固定 rubric/model、盲化组别，抽样重复/顺序互换/人工复核并报告一致性 | `12-lifecycle-and-evaluation/` Judge 校准登记与诊断字段 | 评审研究的任务与本 kit 不同；采用诊断方法，不移植其结果或阈值 |
| [RINSE: Relevance Is Not Sufficient Evidence](https://arxiv.org/abs/2609.37469) | 检索片段可能主题相关却缺少作答证据；过度拒答也会损失可答题 | 分层构造证据支持度，分别报告 coverage、已答准确率、正确拒答和误拒 | `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md` 证据充分度组；`EVALUATION-REPORT-TEMPLATE.md` 结果字段；`09-implementation/ROLLOUT-PLAN.md` 阶段 1 门控 | 论文判别器与分数依其六个数据集；本地需在独立 held-out 任务校准和验证 |
| [Know Before You Fetch](https://arxiv.org/abs/2606.29959) | 自适应检索分配的收益依平均预算、语料和 probe latency；宽预算下深度选择未显示稳定优势 | 若试验动态检索量，和同平均 passage/token 预算的最佳简单策略比较，并计入判断成本 | `10-retrieval-paradigm/` 可选自适应预算；`12-lifecycle-and-evaluation/` matched-budget 协议与报告字段 | QA 论文结果限于其模型和语料；不推断本 kit 或企业记忆系统一定受益 |
| Wang, [*MemDelta: Controlled Baselines and Hidden Confounds in Agent Memory Evaluation*](https://arxiv.org/abs/2606.29914)；Goyal and Ray, [*Does Your Agent’s Memory Survive a Model Upgrade?*](https://arxiv.org/abs/2609.05339) | 只换 embedding 也可能改变任务结果；memory 表示对 writer/reader 迁移方向敏感，混合 embedding 迁移和缺少原始来源会妨碍恢复 | 一次只变一个组件；按方向测试 reader/writer 迁移；embedding 变更隔离全量重建并保留源证据与旧 generation 供回滚 | `13-memory-homeostasis/HOMEOSTASIS-POLICY.md` 模型与索引迁移；`12-lifecycle-and-evaluation/EVALUATION-REPORT-TEMPLATE.md` 组件版本字段；`09-implementation/ROLLOUT-PLAN.md` 发布验收 | MemDelta 用 LongMemEval-S 与特定模型/检索栈；Portability 使用 48 个合成历史和两种小模型。只迁移控制变量与回滚设计，不外推数值或普适排名 |
| Zhang and Liu, [*Recoverability as a System Primitive for Long-Horizon AI Agents*](https://arxiv.org/abs/2609.13672)；Zhuang et al., [*AgentRewind*](https://arxiv.org/abs/2608.14380) | 已保存进度/状态不自动证明可以安全续跑；长任务恢复需要把 agent 上下文与环境状态对齐，并单独评估恢复决策 | 续跑前核验来源与外部副作用，显式选 continue/revalidate/replay/rollback/stop；状态未知时不自动重发非幂等操作 | `05-checkpoint/checkpoint-protocol.md` 恢复门禁、`checkpoint-template.md` 核验记录、`09-implementation/ROLLOUT-PLAN.md` 故障回放验收 | Recoverability 提出通用行为契约；AgentRewind 研究受控 runtime/benchmark。此 kit 只采用可落地的证据门禁，不宣称提供环境快照或原子回滚 |
| Amazon Science [Safe and sufficient caching](https://www.amazon.science/publications/safe-and-sufficient-caching-per-request-validated-evidence-reuse-for-production-retrieval-augmented-generation)（EMNLP 2026） | 相似查询可能因来源更新或请求者权限不同而不能复用同一缓存；只设 TTL 不验证来源状态不足以保证安全 | 缓存证据 ID/来源版本/授权范围；每次复用校验权限和新鲜度，按来源更新、删除、撤权失效依赖项 | `13-memory-homeostasis/MEMORY-HOMEOSTASIS.md` 机制 5；`HOMEOSTASIS-POLICY.md` 启动清单与指标 | SSC 在其工作负载上的数据为作者报告；此处借鉴校验结构，不移植性能或零违规保证 |
| OWASP [RAG Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/RAG_Security_Cheat_Sheet.html) | ingestion 时检查权限不够；检索、缓存、输出和工具动作都需要关联授权与来源状态 | 更新/撤权后失效缓存，并在回答输出、工具副作用前复核在途请求；对索引变更做幂等恢复 | `13-memory-homeostasis/` generation 发布协议、处置流程和一致性回归；`09-implementation/ROLLOUT-PLAN.md` 故障注入验收 | 安全清单是工程指导，不证明某个实现已安全；仍需按部署环境实测 |
| Shen et al., [*Revoked but Still Authoritative: An Empirical Study of Revocation Enforcement in Agent-Memory Systems*](https://arxiv.org/abs/2609.08258)（2026） | 撤销标记可能未写入、未暴露给调用方，或暴露后未在读取时执行；提示词处置不能替代检索前 gate | 以 registry/read adapter 的当前状态过滤 revoked/blocked 记录；registry 不可用时对受限来源 fail closed，并量测正常值误拦 | `03-knowledge-base/frontmatter-schema.md` 明确 frontmatter `status` 只是提示；`13-memory-homeostasis/MEMORY-HOMEOSTASIS.md` registry state；`12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md` 分阶段撤销指标；`09-implementation/ROLLOUT-PLAN.md` 合成契约验收 | 论文测 5 种系统与其 scenario/model 网格；结果不外推成本项目效果。语义冲突筛查会误拦当前值，须保留正例与误拦指标 |
| Chen, [*Auth2State: Benchmarking Personalized Privacy in LLM Agent Memory*](https://arxiv.org/abs/2612.40465)（2026 preprint） | 对 60 个合成 persona、491 条事实和 72 次生命周期事件，分别审计授权决策、实际存储与后续回答；默认 ingestion 可使存储状态偏离显式判定，生命周期变化还可能留下可读残留 | 对个人/受限记忆使用可追溯的主体、用途、策略版本与有效期授权账本；写入、检索、再结晶与缓存都重新校验当前判定 | `13-memory-homeostasis/HOMEOSTASIS-POLICY.md` `memory_use_authorization` 契约；`12-lifecycle-and-evaluation/` decision/store/use/delete 切片；`09-implementation/ROLLOUT-PLAN.md` 合成授权变化验收 | 基准是合成主体与其测试系统；结果说明需要测状态闭环，不构成本 kit 的合规或部署效果保证 |
| Liu et al., [*When Agent Context Goes Stale: Incoherence in Volatile Agent Context*](https://arxiv.org/abs/2610.05281)（2026 preprint） | 文件或外部资源的观察已注入 prompt 后，源发生变化仍可能影响后续推理；持久记忆检索 gate 无法自动修复已物化的工具观察 | 易变观察携带源、revision/hash、selector 与依赖；变更后刷新/抑制，重要工具动作前复核权威源 | `11-hook-driven-memory/HOOK-DRIVEN-MEMORY.md` 易变观察协议；`05-checkpoint/` 续跑 freshness 字段；`09-implementation/ROLLOUT-PLAN.md` 注入 race 的验收 | Concord 在受控文件 race 的 40-task benchmark 和三种模型上评估；结果不外推到所有 runtime/MCP。未能编辑旧 prompt block 时，需额外依赖新鲜读取和工具侧校验 |
| NIST [Privacy Framework 1.1](https://www.nist.gov/privacy-framework/using-privacy-framework-11) 与 [SP 800-88 Rev. 2](https://csrc.nist.gov/pubs/sp/800/88/r2/final) | 隐私风险治理需要覆盖数据生命周期；介质处置应按敏感度与风险规划 | 冷链保留期与容量分开；到期清理必须传播至派生记忆/索引并留最小审计证据 | `13-memory-homeostasis/HOMEOSTASIS-POLICY.md` TTL、[处置 manifest](../13-memory-homeostasis/RETENTION-DISPOSITION.md)；`03-knowledge-base/frontmatter-schema.md` `retention_until` | NIST 是治理指导，不给本项目设统一期限；部署方须按数据类别批准策略 |
| [Memory Tax](https://arxiv.org/abs/2610.34073)、[MemTrapBench](https://arxiv.org/abs/2608.20202) 与 [StaleWorld](https://arxiv.org/abs/2611.40585) | 测试净收益、记忆诱发推理陷阱和静默漂移下的过期证据风险 | 固定回答模型/预算做配对 A/B/C 对照，另计离线成本；为易变结论记录可复核前提和业务有效区间 | `12-lifecycle-and-evaluation/` 成本与预算对照、漂移切片；`03-knowledge-base/frontmatter-schema.md` 的 `source_refs`、`valid_from`、`valid_until`、`premises` | 三项研究任务、指标和系统不同；论文结果只说明风险存在，不推断本 kit 有同样幅度 |
| Omri et al., [*Agent Memory: Characterization and System Implications of Stateful Long-Horizon Workloads*](https://arxiv.org/abs/2606.06448v2)（IISWC 2026）及[公开 profiler](https://github.com/Tambe-Lab/agent-memory-profiling) | 生命周期构建、检索与生成的延迟/成本分布差异显著；异步构建可能让跨会话查询读到尚未持久化的旧状态；重复维护成本也需观察 | 分阶段核算构建、增量更新、维护、存储、检索/上下文组装和生成；为有明确事件依赖的查询设置写入可见性验收 | `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md` §6.1、`EVALUATION-REPORT-TEMPLATE.md` 成本/新鲜度字段；`13-memory-homeostasis/HOMEOSTASIS-POLICY.md` `expected_event_id`；`09-implementation/ROLLOUT-PLAN.md` 同步/异步回放验收 | 论文的系统、硬件与 workload 不能外推为本 kit 性能；profiler 是研究工具参考，本项目先定义可复核指标，不要求引入特定 profiler |
| Xia et al., [*Passes Alone, Fails Together: Benchmarking Semantic Coordination in Parallel LLM-Agent Development* (STALE)](https://arxiv.org/abs/2609.25396) | 文本无冲突或各改动单独通过，不保证组合后仍正确；组合引入的失败应与单改动失败分开归因 | 并行蒸馏除了人工解决 merge conflict，还对分片分别及合并结果运行相同受影响回归，只统计组合新增失败 | `14-token-space-learning/TOKEN-SPACE-POLICY.md` worktree 组合回归记录与发布门禁 | 论文 constructed tasks 的高干扰率不估计真实项目发生率，mined PR 对经 grading 修正后仅一对干扰；本 kit 用自身固定回归集测，不外推论文数字 |
| Dwork et al., [*Generalization in Adaptive Data Analysis and Holdout Reuse*](https://proceedings.neurips.cc/paper_files/paper/2015/hash/bad5f33780c42f2588878a9d07405083-Abstract.html)（NeurIPS 2015） | 根据 holdout 反馈反复提出/选择后续方案，会使固定测试集发生自适应过拟合；重复查看不是新的独立确认 | 将 tuning 用 validation 与最终 confirmatory tasks 分开；如需中途多看，预先登记可支持序贯查看的统计方法、最大样本量和停止规则 | `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md` §6.1；`EVALUATION-REPORT-TEMPLATE.md` 评测轮次/停止计划；`14-token-space-learning/TOKEN-SPACE-LEARNING.md` 判别规则 | 论文讨论自适应数据分析的一般风险并提出 reusable holdout 方法；本 kit 采用朴素数据隔离流程，不声称实现其差分隐私机制或统计保证 |
| Sutariya and Petersen, [*meval: A Statistical Toolbox for Fine-Grained Model Performance Analysis*](https://arxiv.org/abs/2512.17409)（2025 preprint） | 细粒度切片需考虑不同样本量/base rate 下的指标可比性、估计不确定性和多重比较；大量事后组合切片会产生解释风险 | 结果揭盲前登记少量关键发布切片；报告分子/分母、效应差与区间；探索性切片与正式 go/no-go 分离，多个正式切片需预登记比较族和 multiplicity 处理 | `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md` §6；`EVALUATION-REPORT-TEMPLATE.md` 关键切片/解释字段；`09-implementation/ROLLOUT-PLAN.md` 发布护栏 | 工具为医疗影像应用设计；本 kit 借鉴统计报告原则，不移植其指标实现、阈值或医疗数据结果 |
| Margalit et al., [*Governed Shared Memory for Multi-Agent LLM Systems*](https://arxiv.org/abs/2606.24535) | 多 agent 共享记忆的失效包括陈旧传播、矛盾持续和来源链丢失；作者报告 near-duplicate admission gate 与后续异步矛盾处理之间存在次序冲突 | 对确实必须共同成立的跨文档事实组使用 consistency scope、完整 release manifest 和单一 CAS 发布指针；其余文档仍逐文档更新 | `13-memory-homeostasis/HOMEOSTASIS-POLICY.md` 跨文档一致性范围；`MEMORY-HOMEOSTASIS.md` 分代发布；`09-implementation/ROLLOUT-PLAN.md` 双 writer 与故障注入验收 | 该预印本在作者实现的 MemClaw/ArgusFleet 上评估，含生产系统作者报告；借鉴 failure mode，不把报告结果当独立验证或本 kit 保证 |
| Akarsu et al., [*From BM25 to Corrective RAG*](https://arxiv.org/abs/2604.01733)；[T²-RAGBench](https://aclanthology.org/2026.eacl-long.8/) | 对整文金融文本/表格检索，context enrichment 提升 hybrid R@5 2.2pp；cross-encoder 结果更高，但论文未测二者组合 | 上下文增强作为可选索引优化，效果不能外推至 chunked kit 知识库 | `10-retrieval-paradigm/` 阶段 1 与 T²-RAGBench 证据说明 | 该实验以整份文档为单元；本地需按相同 query 集对照 baseline、enrichment、reranker 与组合，并记录索引成本 |
| Yoon et al., [*Reranking Misses the Bridge*](https://arxiv.org/abs/2612.06892)；Milvus [Vector Graph RAG 评测与实现](https://github.com/zilliztech/vector-graph-rag) | 多跳失效要区分候选池漏召与 top-k 重排丢失；图扩展和固定池桥感知重排都只是待比较方案 | L3 保持按查询路由；L4/图层不因论文结果自动成为必选 | `08-tech-selection/`、`09-implementation/`、`10-retrieval-paradigm/` | 论文/项目基准不是本地收益证明；用同一 gold evidence 集分别测候选 Recall@50、上下文 Recall@5、答案质量与成本，再决定图或重排方案 |
| Claude Code 官方[记忆文档](https://code.claude.com/docs/en/memory) | auto memory 的 `MEMORY.md` 每会话最多加载前 200 行或 25KB；CLAUDE.md 与 auto memory 的角色不同 | L2 是有限常驻上下文，按需知识应下沉 L3 | `01-claude-md/`、`02-auto-memory/` 与本文 L1/L2 分层 | 这是 Claude Code 的产品行为，不可直接套用到其他 agent；文中“25KB”是平台加载上限，不表示团队所有 L2 文件必须共用同一预算 |
| AnythingLLM 官方 [API 文档](https://docs.anythingllm.com/features/api)、[隐私/删除说明](https://docs.anythingllm.com/features/privacy-and-data-handling) 与 [v1.21.0 更新说明](https://docs.anythingllm.com/changelog/v1.21.0) | API endpoint 依部署实例；workspace 移除向量不等于 My Documents 全局擦除；公开文档未确立 generation filter/原子 alias | 默认安全窗口更新；generation workspace 路由须经目标实例契约测试，未验证则不宣称原子发布 | `11-hook-driven-memory/anythingllm-config.md`、`09-implementation/ROLLOUT-PLAN.md` | AnythingLLM 行为随版本与配置变化；由实例 `/api/docs`、source query 回归及删除演练确认 |

以上是“参考后形成的工程假设”，不是论文对本仓库方案的验证。每个团队都应以查询分布、权限边界、可用工具和回归结果决定是否采用某个可选层。

## 为什么要分层

每个编码 agent 会话都从全新的上下文窗口开始。把"当前对话""这个项目""这个用户的所有项目""整个组织"混在一处，会导致：该记的被淹没、过期的反复命中、越权的信息被读到。

分层解决的是**作用域（scoping）**问题：这条记忆属于当前会话、某个项目、某个用户，还是整个组织？

## 四层职责

| 层 | 名称 | 装载时机 | 典型内容 | 载体 |
|---|---|---|---|---|
| L1 | 指令层 | 每会话开头 | 构建命令、代码约定、架构、"始终/禁止"规则 | CLAUDE.md / AGENTS.md / .claude/rules/ |
| L2 | 自动记忆层 | 每会话开头（前 200 行或 25KB） | 用户偏好、你给过的纠正、无法从代码推导的上下文 | auto memory 的 MEMORY.md |
| L3 | 知识库层 | 按需检索 + hook 触发 | 技术决策、故障复盘、SOP、项目文档 | Markdown + AnythingLLM（LanceDB，混合检索+重排） |
| L4 | 共享事实层 | 按权限与时效按需取用 | 跨 agent / 跨团队的带来源实体、状态、事实 | 权威记录为基线；复杂关系历史可评测后选时序图谱 |

另外有一个**中期层**（任务状态），严格说属于会话内的短时结构化记忆，见 `05-checkpoint/`。它解决"长任务断片"。

## 六阶段生命周期串起四层

分层搭好只是静态结构，真正让 agent "记得住、记得对"靠完整生命周期（初版为「写入/检索/淘汰」三套规则，现扩展为六阶段 + 评测闭环，详见 `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md`）：

### 1. 写入（什么进哪层）

- 当前约束、一次性要求 → L1 指令层（若需长期保留）
- 你的纠正、偏好、无法从代码推导的事实 → L2 自动记忆层
- 可复用的结论、决策、复盘 → L3 知识库（原子笔记）
- 跨 agent 需要共享的实体与状态 → L4 共享层
- 任务进度、中间结果、下一步 → 中期 checkpoint

判断口诀：**"下次还要吗？谁还要？会不会变？"** ——下次还要 → 落盘；别人也要 → 往共享层放；会变 → 必须带时效/可覆盖。

### 2. 检索（每次从哪层取）

- 当前任务先看 L1（约定）和中期 checkpoint（续跑点）
- 续跑/跨会话任务读 L2（偏好纠正）
- 具体技术问题按需查 L3（RAG）
- 涉及人、订单、配置等易变事实时先查带来源和有效期的权威记录；只有部署并通过评测的情况下，才路由到 L4 时序图谱
- **L2 同时充当「检索触发器」**：常驻的检索线索表告诉 agent 何时该查 L3/L4 的哪个库、哪类查询走词法精确路由，与卡住检测 Hook 形成双层保险（见 `14-token-space-learning/TOKEN-SPACE-POLICY.md`）

### 3. 维护与演化（四操作原语）

对每条新事实执行且仅执行一个操作：**ADD**（全新）/ **UPDATE**（同实体同属性的补充或修正）/ **DELETE**（矛盾或过时）/ **NOOP**（无关或重复）。判断「相似 ≠ 覆盖」，合并优先于新增。

- L1：随项目生命周期更新，过时约定直接删
- L2：同一事实多次出现时 UPDATE，不要堆叠多个版本
- L3：按版本与时效更新，**写操作必须支持单条覆盖**
- L4：事实带有效期窗口，变更时把旧事实置为历史而非删除

### 4. 遗忘与 GC（什么该忘、怎么保持稳态）

置信度 + TTL + 逻辑遗忘（标 `status: outdated` 而非物理删除）；原始记录与压缩视图分离；新记忆入库做冲突检测与仲裁。

**第四次升级（稳态约束）**：四原语解决「正确性」，但不能阻止无限增长。每层必须有**容量硬上限**与超限时的确定性降级动作：原始记录进冷链（不入向量库）→ 复现才触发巩固 → 活跃层按生存价值沿 **FULL → COMPRESSED → SKELETAL → TRACE** 可逆降级 → 预算恢复时验证性再结晶；向量库用稳定 chunk ID + 墓碑 + 对账防止幽灵/孤儿 chunk。详见 `13-memory-homeostasis/`。

### 5. 评测（怎么证明有效）

必须有**三方对照**（A 无记忆 / B 纯原始轨迹搜索 / C 蒸馏记忆），量净收益（C − A）、蒸馏增量（C − B）与「记忆税」（C 答错而 A 答对的占比）。按同一批任务做配对比较并报告区间：`C − A` 的区间整体不高于 0，才说明当前设置未显示净收益；匹配回答预算下 `C − B` 的区间整体不高于 0，才说明未显示蒸馏增量。区间跨 0 或样本较少时先复核逐题失败、重复或扩大评测，不凭一次点估计自动回滚或扩量。另将离线构建与维护成本按预期复用量摊销，质量主比较与部署成本比较分开报告（完整协议见 `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md` §6.1 和 `14-token-space-learning/TOKEN-SPACE-POLICY.md`）。

> 记忆污染的教训：某项目每次任务后把脚本整段存为情节记忆，上游字段改名后新旧两版经验并存，旧版累计相似度高反复命中，agent 连续 KeyError 死循环。**根因是写操作不支持覆盖、事实无时效。** Memory Tax 在其测试的系统和配置中发现多种专用记忆方法低于 naive RAG；这提示要把原始历史检索纳入本地对照，不代表加工记忆普遍无效。

## 每层的落地文件

- L1 → `01-claude-md/`
- L2 → `02-auto-memory/`
- L3 → `03-knowledge-base/` + `04-work-docs/`
- 中期 → `05-checkpoint/`
- L4 → `06-multi-agent/`
- 强制约束（hook）→ `07-config/`

## 范式升级：三套动作由事件驱动（Hook 闭环）

初版的三套规则是**描述性的**，靠 agent 自觉执行；实际落地中会把 hook 升级为**记忆循环的执行器**，让动作绑定确定性事件：

| 事件 | 强制动作 | 对应规则 |
|---|---|---|
| `SessionStart` | 确定性加载 L1/L2/checkpoint + 向 L3 定向检索背景 | 检索 |
| 工具调用中命中「卡住」阈值 | 打断盲试 → 按查询类型路由检索历史解法 → 解决后补记 | 检索 + 写入 |
| `SessionEnd` | 脱敏 → 留证 raw_log + 复现计数 → 命中门控才产候选（不做全局定稿） | 写入 + 淘汰 |

这样「开头取、卡住查、结束存」形成闭环，且**淘汰规则（单条覆盖）在自动沉淀链路里是硬门槛**——没有可靠覆盖，自动沉淀会制造记忆污染。完整设计见 `11-hook-driven-memory/HOOK-DRIVEN-MEMORY.md`。

**再升级：在线 Hook 与离线 `memory-distill` skill 分工**。Hook 只写原始带时间戳记录 + 复现计数，命中写入门控才产候选增量（受延迟预算约束，不做全局冲突仲裁）；`memory-distill` skill 定期做四操作决策、有界区域重写、容量降级、索引同步与评测回归。完整生命周期见 `12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md`，skill 规范见 `MEMORY-DISTILL-SKILL.md`，稳态预算与显式遗忘见 `13-memory-homeostasis/`。

**第五次升级（token-space 学习）**：L2 常驻区增加「检索线索表」与动态 pin/unpin；离线蒸馏以单 agent 为基线，git worktree 并发仅作为固定任务与总预算的试点；评测从双组升级为三方对照（无记忆 / 纯轨迹搜索 / 蒸馏记忆）。Letta 范式对照与不照搬边界见 `14-token-space-learning/TOKEN-SPACE-LEARNING.md`。
