# 记忆保留到期处置清单

> 用途：把 `HOMEOSTASIS-POLICY.md` 的到期删除要求变成可重试、可审计的批次流程。这里是供应商无关的模板；存储 API、备份能力和组织批准的期限由部署团队填写。清单只存对象标识与状态，不复制待处置正文。

## 运行前确认

- [ ] 处置请求/定时任务有授权依据；记录责任人、时间、策略 ID 与截止时间。
- [ ] `retention_until` 已到期，或记录了经批准的例外及其复核/终止时间。
- [ ] 按原始对象 ID、`source_refs`、`archive_ref` 建立 dry-run 影响清单：raw-log、派生笔记、索引文档/chunk、评测语料/导出、缓存、备份、Git 仓库/远端/克隆。AnythingLLM 至少拆成 workspace vectors 与 My Documents parsed source/cache 两项；按要求区分“从检索中撤下”和“全局擦除”。
- [ ] 对每类存储确认可用的删除/过期操作和验证方式；不可控的副本明确标记为 `blocked`，不得假称已完成。
- [ ] 清单和日志不含原始文本、凭据、PII 或可直接还原敏感内容的摘要。

## Manifest 字段

CSV/数据库均可；每个“对象在一个存储中的副本”单独一行，`disposition_id` 用于幂等重试。所有 ID 使用不含正文、凭据、邮箱/用户名等 PII 的 opaque 标识；不要把原路径或用户身份拼入 ID。

```text
disposition_id,source_object_id,derived_from_id,store,object_id,retention_policy_id,retention_until,state,attempts,last_error_code,verified_at,completed_at
```

| 字段 | 说明 |
|---|---|
| `disposition_id` | 对本次对象副本处置稳定且不含内容的幂等键 |
| `source_object_id` / `derived_from_id` | 连接来源与派生物的稳定 ID；无派生关系时留空 |
| `store` / `object_id` | 存储系统名与其中的文档、chunk、缓存条目或备份清单 ID；AnythingLLM 可分别记录 `anythingllm_workspace:<slug>` 和 `anythingllm_my_documents`，不要把 workspace vector 删除记成全局删除 |
| `retention_policy_id` / `retention_until` | 被执行的已批准策略与到期时间 |
| `state` | `planned`、`blocked`、`deleted_unverified`、`verified` 或 `exception_approved` |
| `attempts` / `last_error_code` | 重试次数及脱敏错误类别，不写错误输入或正文 |
| `verified_at` / `completed_at` | 验证无可检索副本的时间、以及该副本处置完成时间 |

## 处置步骤

1. **Dry run**：枚举来源及派生副本，导出 manifest，人工确认命中范围；此时不删除。
2. **阻止复活**：先将对象从检索与再结晶候选中排除，并把处置状态写为 `planned`；使依赖该对象的缓存失效，并取消或标记需要来源/权限复核的在途请求。任何尚未返回的答案或待执行动作在复核前不得继续使用该来源。重试使用相同 `disposition_id`，防止重复操作生成新的对象。
3. **逐存储处置**：按 manifest 删除或设定已批准的到期清除。AnythingLLM 工作区移除用于撤下该 workspace 的 vectors；官方文档说明源文件仍在 My Documents。要求全局擦除时，另行从 My Documents 删除，并评估这会移除其他 workspace 中的关联文档。文档/chunk、评测集、缓存与备份分别处理。Git 中只删工作树文件不够，相关历史/远端/clone 无法按组织能力清理时标为 `blocked` 并升级处理。
4. **验证**：用 object ID 和 registry 检查列表/查询路径中不再可用；AnythingLLM 分别核对 workspace 检索结果与 My Documents 条目，按处置目标确认范围。只验证 workspace 不再命中时只能记作“检索撤下”，不能记作全局擦除。对只支持延迟过期的备份记录其清除时间，并确保恢复流程会重放处置清单。未验证的副本保持 `deleted_unverified`，不能计为完成。
5. **结案**：所有必需副本验证完成后才可报告“处置完成”。被批准保留的例外可以关闭本次处置批次，但必须明确标为“带例外关闭”，列出范围与终止时间，不能算作已删除。保留最小审计回执（ID、存储、结果、时间、责任人）；失败项保留 `blocked`/待重试状态，不留被删除内容。

## 批次结论

- 批次 ID / 策略 ID：`[ ]`
- 责任人 / 执行时间：`[ ]`
- Dry-run 对象副本数：`[ ]`
- 已验证处置 / 延迟到期 / blocked / 批准例外：`[ ] / [ ] / [ ] / [ ]`
- 未完成项、责任人和下次重试时间：`[ ]`
- 审计回执位置（不含正文）：`[ ]`

## 设计边界

- 该 manifest 不替代数据分类、授权、组织保留要求或存储 API 的实际验证。
- `valid_until` 表示事实失效时间；`retention_until` 表示副本应处置的时间，两者不可互换。
- “逻辑遗忘/从索引移除”用于先阻止命中；只有存储层验证完成后才能报告物理处置完成。
- NIST 的 [Privacy Framework 1.1](https://www.nist.gov/privacy-framework/using-privacy-framework-11) 与 [SP 800-88 Rev. 2](https://csrc.nist.gov/pubs/sp/800/88/r2/final) 提供治理和介质处置参考，不规定本项目应采用的统一天数或 API。
