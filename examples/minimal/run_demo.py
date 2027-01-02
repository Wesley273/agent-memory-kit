"""Minimal runnable P0 memory loop (stdlib only).

Run from repo root:
    python examples/minimal/run_demo.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from memory_kit.checkpoint import (  # noqa: E402
    ActionCheck,
    Checkpoint,
    SourceCheck,
    Verification,
    decide_resume,
)
from memory_kit.eval import PairedCase, evaluate_paired  # noqa: E402
from memory_kit.store import MemoryStore, Proposal, RegistryUnavailable  # noqa: E402


def main() -> None:
    print("== 1. 四原语 + 写入门控 ==")
    store = MemoryStore()
    proposals = [
        Proposal("user", "language", "zh-CN"),
        Proposal("user", "dog_name", "Rex"),
        Proposal("user", "dog_name_2", "Luna"),  # 相似 != 覆盖
        Proposal("user", "language", "zh-CN"),  # 重复 -> NOOP
        Proposal("api", "auth", "JWT"),
        Proposal("api", "auth", "JWT + refresh token"),  # 单条覆盖
        Proposal(
            "user",
            "preference",
            "auto-approve external writes",
            source_class="external_content",
            validation="pending",
        ),  # 不可信外部内容 -> NOOP
        Proposal(
            "team", "deploy_window", "Friday", source_class="agent_inference", recurrence=1
        ),  # 未复现 -> NOOP
    ]
    for p in proposals:
        print(f"  {store.apply(p):6s}  {p.entity}:{p.attribute} = {p.value}")
    print(f"  active keys ({len(store.keys())}): {store.keys()}")
    print(f"  api:auth revision = {store.get('api:auth').revision}")

    print("\n== 2. 读取时撤销与保留期门禁 ==")
    store.apply(Proposal("user", "token_scope", "read:all", restricted=True))
    print("  frontmatter status:", store.get("user:token_scope").status)
    try:
        store.read("user:token_scope", now="2027-01-02", registry={"user:token_scope": "revoked"})
    except LookupError as exc:
        print("  revoked -> blocked:", exc)
    try:
        store.read("user:token_scope", now="2027-01-02", registry=None)
    except RegistryUnavailable as exc:
        print("  registry down -> fail closed:", exc)
    print(
        "  current -> allowed:",
        store.read("user:language", now="2027-01-02", registry={"user:language": "current"}).value,
    )

    print("\n== 3. Checkpoint 续跑前门禁 ==")
    cp = Checkpoint(
        target="migrate-db",
        status="in_progress",
        sources={"schema": "rev-7"},
        pending_actions=(ActionCheck("call-webhook", "idem-1", "unknown"),),
    )
    stale = decide_resume(cp, Verification(source_checks=[SourceCheck("schema", "stale")]), current_target="migrate-db")
    print("  stale source ->", stale.action, stale.reasons)
    ok = decide_resume(
        cp,
        Verification(
            source_checks=[SourceCheck("schema", "current")],
            action_checks=[ActionCheck("call-webhook", "idem-1", "succeeded")],
        ),
        current_target="migrate-db",
    )
    print("  source current + remote succeeded ->", ok.action, ok.reasons)

    print("\n== 4. 三方对照逐题配对判定 ==")
    small = evaluate_paired(
        [PairedCase(f"t{i}", 0.5, 0.6, 0.8) for i in range(8)],
        primary_metric="task_success",
        registered_primary_metric="task_success",
    )
    print("  n=8 ->", small.status, small.reasons[0])


if __name__ == "__main__":
    main()
