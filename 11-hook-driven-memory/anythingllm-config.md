# AnythingLLM 作为 L3 本地知识载体：配置与混合检索校准

> 落地选型记录：以 AnythingLLM 作为本地知识库载体，搭配混合检索实现知识召回，由 hook 驱动检索与沉淀（见 `HOOK-DRIVEN-MEMORY.md`）。
>
> 核查基线：AnythingLLM v1.21.0（2026-12），默认内置 LanceDB。

---

## 一、先校准定位：它不是「向量库」

AnythingLLM 是**一体化本地 RAG 应用**，不只是向量库：

| 组件 | 默认/可选 | 作用 |
|---|---|---|
| 向量库 | 内置 **LanceDB**（嵌入式、文件存储、零独立服务） | 存向量与全文索引 |
| LLM | Ollama / 内置引擎 / OpenAI 兼容 | 生成与重排 |
| Embedding | 内置 all-MiniLM-L6-v2（默认，中文弱）/ Ollama bge-m3 | 文档与查询向量化 |
| 工作区 Workspace | 多工作区隔离 | 对应项目/角色边界 |
| Developer API + MCP | 原生支持 | **供 hook 调用的关键接口** |

**选型理由**：数据全本地、零运维、工作区天然隔离、MCP/Developer API 便于 hook 自动化。适合约 1,000 份文档以内；文档量上到数千份再评估外置 Qdrant/Milvus。

**要注意的边界**：向量库是系统级配置，不能按工作区单独指定；**切换向量库或 Embedding 模型不会自动迁移，必须删除并重新 embedding 所有文档**。

---

## 二、关键校准：「混合检索」的三种可能形态

这是最容易产生误解的地方，必须区分清楚：

| 形态 | 具体实现 | 是不是 BM25 混合检索 |
|---|---|---|
| **UI 的 Accuracy Optimized** | 工作区 Settings → Search Preference → 多召回更多 chunk，再用 reranker 精排（仅 LanceDB 可用） | ❌ **不是**。它是「向量扩大召回 + 重排」，底层没有 BM25 词法路 |
| **LanceDB 原生 hybrid** | `query_type="hybrid"`（vector + FTS 全文索引，RRF 融合） | ✅ 是（vector + FTS）；需显式走 LanceDB hybrid 接口 |
| **自建词法层** | 在 AnythingLLM 之外加 BM25/关键词索引，与向量结果 RRF 合并后送入上下文 | ✅ 是，但要自己维护 |

> 2026-12 的第三方评测明确说明：**未在 AnythingLLM 界面中发现内置 BM25 混合搜索开关**。如果你配置的是 UI 里的 Accuracy Optimized，拿到的是「多召回 + 重排」，不是严格意义的混合检索。
>
> 这不是否定你的选型——「大召回 + 重排」本身也是高性价比方案（见 `10-retrieval-paradigm` 方案 A）。但**它补不上精确标识的短板**（SKU/错误码/条款号），所以必须做下面的验证。

### 混合检索真伪验证（必做，5 分钟）

准备 6 条测试，观察命中的 `sources`：

| 测试类型 | 样例 | 期望 |
|---|---|---|
| 精确编号 | 查 `ERR_4092` 或 `SKU-90412-A` | 命中含该编号的原文，且不串到 `-B`/`-C` |
| 近似编号干扰 | 库里同时有 `R-8` 和 `R-80` | 只命中 `R-8` |
| 同义改写 | 用口语问「怎么取消合同」，文档标题是「合同终止流程」 | 命中对应文档 |
| 否定 | 「不含自动续约条款的合同」 | 不把所有含「自动续约」的合同排前面 |
| 不存在的事实 | 查一个库里绝对没有的政策 | 明确回答「没有」，不硬凑引用 |
| 中文长文档 | 问文档中段的具体参数 | 能命中（若用默认英文 embedder 这里大概率失败） |

**只要第 1、2 条失败，就说明精确标识路没打通**——按上面的三种形态补齐词法路，或按 `10-retrieval-paradigm` 的路由表在 AnythingLLM 前加一层精确匹配。

---

## 三、推荐配置基线

| 配置项 | 建议值 | 理由 |
|---|---|---|
| Embedding | Ollama `bge-m3`（中文/多语言）或 `nomic-embed-text` | 默认 all-MiniLM-L6-v2 对中文效果差；**换模型必须全量 re-embed** |
| Search Preference | `Accuracy Optimized`（LanceDB） | 多召回 + 重排；响应增加约 100–500ms |
| Max Context Snippets | **4–6**（大上下文模型可到 6–8） | 默认 4；过高引入噪声与「中间遗失」 |
| Document similarity threshold | 先设 `No Restriction`，再按评测收紧 | 默认 20% 可能把含答案的块误杀（官方文档明确指出） |
| Chunk Size / Overlap | 中文长文档 1000–1500 字符 / overlap 100–200 | 默认 overlap 仅 20，易切断跨段语义 |
| Temperature | 0.1–0.2 | 知识问答要严谨，不发散 |
| 工作区划分 | 按项目/角色分 workspace | 避免跨项目语义污染，也便于 hook 隔离 |

**Document Pinning 的正确用法**：对极少数「必须全文进入上下文」的关键文档（如当前项目的核心规范），可 pin 做全文注入，且被 pin 的文档不参与 RAG 重复召回。这其实是 `10-retrieval-paradigm` 里「小语料整库入 prompt」的一种实现——**比调检索更可靠**。

---

## 四、与 Hook 的集成

AnythingLLM 提供两套自动化入口，hook 按需选用：

### 方式 A：Developer API（推荐用于 hook 脚本）

在 Settings → Developer API 生成 key。**AnythingLLM v1.21.0 起**支持把 key 限定到特定 scope（如 Chat / Documents）与特定 workspace；旧版本可能只有全权限 key。hook 应使用仅含所需 scope、且仅授权目标 workspace 的 key。若部署版本不支持 scoped key，优先升级；暂时无法升级时，将 API 仅绑定可信网络、限制本机/服务账户文件权限，并避免把 key 放进仓库或日志。

官方说明指出，持有 API key 的人可以调用该 key 有权访问的 API。将 key 放在环境变量或受限权限的本地密钥文件中，不要写入 CLAUDE.md、脚本示例、raw_log、命令行参数或调试输出；轮换 key 时同步更新 hook 运行环境。见 [AnythingLLM API Access & Keys](https://docs.useanything.com/features/api) 与 [v1.21.0 更新说明](https://docs.anythingllm.com/changelog/v1.21.0)。

典型调用（示例使用默认端口 3001；若部署自定义端口或 API 路径，应以该实例 Developer API 文档为准）：

```bash
# 会话开头 / 卡住时：定向检索（mode="query" 避免历史对话污染）
curl -s -X POST "http://localhost:3001/api/v1/workspace/<workspace>/chat" \
  -H "Authorization: Bearer $ANYTHINGLLM_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"message":"<检索问题>","mode":"query"}' \
  | python -c "import sys,json; d=json.load(sys.stdin); print(d.get('textResponse','')); print([s.get('title') for s in d.get('sources',[])])"
```

> `mode="query"` 表示使用 workspace 文档检索回答；它不应被描述成“无历史上下文”的隐私或隔离保证。若 hook 需要可重复的检索行为，应使用独立 `sessionId`（或按部署 API 文档关闭/避免复用会话），并在目标实例的 `/api/docs` 核对请求字段和响应结构。不同版本的 API 行为以部署实例文档为准。

### 方式 B：MCP Server

AnythingLLM 官方兼容 MCP，也可挂社区 `anythingllm-mcp`（提供 `chat` / `upload_document` / `update_embeddings` / `list_workspaces` 等工具）。适合让 agent 自己把 AnythingLLM 当作工具调用；**hook 层的强制触发仍建议走 API**，因为 hook 不依赖 agent 意愿。

### 沉淀链路

```
SessionEnd hook
  → 生成原子笔记（Markdown + frontmatter）
  → 脱敏 + 去重/覆盖校验（见 HOOK-DRIVEN-MEMORY.md）
  → 上传/更新到 AnythingLLM 对应 workspace 并触发 embedding
```

> 注意：上传新文档后需等待 embedding 完成才能被检索到；hook 里不要假设上传即生效。

### 更新发布：AnythingLLM 能力边界

本 kit 的 `active_generation` 是**外部 registry/router 的发布协议**，不是已确认的 AnythingLLM 原生 chunk-generation filter 或原子 alias。官方 Developer API 文档说明 API 可管理、更新、embedding 与 chat，但 endpoint/字段以部署实例 `/api/docs` 为准；不要从 workspace 文档管理 API 推断其具备按 generation 的 chunk 过滤或无停机切换。

使用 AnythingLLM 单 workspace 的默认适配按安全窗口更新：

1. registry 将该来源标 `updating`，调用侧先拒绝使用其旧证据/缓存；若调用侧不能按来源过滤，暂停该 workspace 的回答流量。
2. 从目标 workspace 移除旧文档，并用实际查询确认它不再贡献来源；不要把“已从 workspace 移除”当成全局擦除。
3. 使用实例 `/api/docs` 明确记录的 replace/update 操作上传当前 revision；若没有可验证的替换操作，则用新的版本化 document identity 上传，不复用可能仍指向旧 parsed file 的 library 条目。若该实例文档了异步 job/status 查询，则按该契约等待终态；否则用有上限的轮询检查文档清单和合成探针检索，直到新值出现在 `sources` 且旧值不再出现。仅等待固定时长不算完成信号。再核对 hash/版本映射，并用新值正例和旧值反例做回归。
4. 校验通过后才把 registry 设回 `active`；job 失败、轮询超时、来源身份无法映射或回归不通过时保持 blocked 或 workspace 暂停，记录脱敏错误类别并用相同 event ID 重试。禁止为了可用性重新开放旧版本。

AnythingLLM 官方说明：从 workspace 移除会删除该 workspace 的 vectors，但文件仍留在 My Documents；要求全局擦除时必须从 My Documents 删除，且这会移除所有 workspace 中的文档。若合规或租户隔离要求不能接受这个边界，先用无敏感合成数据验证部署版本的行为并选择适合的存储/隔离方案。

只有在目标版本的 `/api/docs` 与自动化契约测试证明能够构建独立 staging workspace、校验完整来源集合并由外层 router 切换 active workspace 时，才启用双 workspace generation 路径。AnythingLLM UI 直连、没有外层路由控制时，不宣称原子切换；按安全窗口更新并接受该文档短暂不可用。

---

## 五、与「按查询类型路由」范式的配合

AnythingLLM 主要承担 **语义模糊查询** 这一路。其余查询类型的处理：

| 查询类型 | AnythingLLM 能否覆盖 | 补足方式 |
|---|---|---|
| 语义模糊、同义改写 | ✅ 主力 | Accuracy Optimized + 重排 |
| 精确标识（编号/条款/函数名） | ⚠️ 仅靠向量不稳 | 校准混合检索真伪；必要时前置词法/哈希精确匹配 |
| 否定、全称、列全清单 | ❌ | 结构化查询 / 词法约束；不要把「列全」交给 top-k |
| 多跳关系、依赖链 | ⚠️ 有限 | 阶段 2 的 Cognee 图记忆 / 实体索引+子图 |
| 时序、「当前有效」 | ❌ | 带有效期的时序事实层；frontmatter 元数据硬过滤 |
| 必须命中的偏好/铁律 | ❌ **不该进 AnythingLLM** | CLAUDE.md / auto memory 确定性加载 |
| 小语料关键文档 | ✅ 用 Document Pinning | 全文注入比检索更可靠 |

> 一句话：**AnythingLLM 解决了「本地、开箱即用、hook 可调用」，但没有消除向量的天然劣势**。路由表依然有效，只是阶段 1 的载体从「自建 Qdrant + Ollama」换成了「AnythingLLM + LanceDB」。

---

## 六、运维与风险

- **备份**：Desktop 版数据默认在 `%APPDATA%\anythingllm-desktop`（v1.21.0 起可在 Settings → Admin → General Settings 自定义存储位置）；定期备份整个目录。
- **换 embedding 必重建**：向量空间不通用，换模型后移除文档重新加入 workspace / re-embed。
- **解析质量**：扫描 PDF、多栏表格、复杂 Word 版面解析差。入库前先转成干净 Markdown（见 `04-work-docs`）。
- **并发**：多人共用建议 Docker 版 + 多用户权限；Desktop 版不适合团队公共服务。
- **v1.21.0 变更**：旧版内置 Ollama 引擎已移除；Chroma Cloud 支持已移除（自托管 Chroma 仍支持）。

## 来源

- AnythingLLM 官方文档：Using Documents in Chat（RAG 设置 / Search Preference / Max Context Snippets / Document Similarity Threshold / Document Pinning）、Vector Databases、v1.21.0 Changelog
- LanceDB 文档：Hybrid Search / Reranking
- 2026-12 本地 RAG 调优评测（AnythingLLM v1.21.0 混合检索能力核查）
