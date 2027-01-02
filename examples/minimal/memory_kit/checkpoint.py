"""Checkpoint resume gate (05-checkpoint/checkpoint-protocol.md).

A checkpoint is a task summary, not an environment snapshot. Resume must be
justified by freshly verified sources and authoritative side-effect state.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceCheck:
    source_id: str
    state: str  # current | stale | unknown


@dataclass(frozen=True)
class ActionCheck:
    action_id: str
    idempotency_key: str | None
    authoritative_state: str  # succeeded | not_applied | unknown


@dataclass(frozen=True)
class Checkpoint:
    target: str
    status: str  # in_progress | blocked | done | abandoned
    sources: dict[str, str]  # source_id -> recorded revision/hash
    pending_actions: tuple[ActionCheck, ...] = ()
    has_newer_checkpoint: bool = False


@dataclass(frozen=True)
class Verification:
    source_checks: tuple[SourceCheck, ...] = ()
    action_checks: tuple[ActionCheck, ...] = ()


@dataclass(frozen=True)
class ResumeDecision:
    action: str  # continue | revalidate | replay | rollback | stop
    reasons: tuple[str, ...]


def decide_resume(
    checkpoint: Checkpoint, verification: Verification, *, current_target: str
) -> ResumeDecision:
    if checkpoint.status != "in_progress":
        return ResumeDecision("stop", (f"checkpoint status is {checkpoint.status}",))
    if checkpoint.target != current_target:
        return ResumeDecision("stop", ("target mismatch",))
    if checkpoint.has_newer_checkpoint:
        return ResumeDecision("stop", ("newer checkpoint exists",))

    source_states = {c.source_id: c.state for c in verification.source_checks}
    for source_id in checkpoint.sources:
        state = source_states.get(source_id, "unknown")
        if state != "current":
            return ResumeDecision(
                "revalidate", (f"source {source_id} is {state}; refresh before reuse",)
            )

    action_states = {c.action_id: c for c in verification.action_checks}
    reasons: list[str] = []
    for action in checkpoint.pending_actions:
        observed = action_states.get(action.action_id)
        state = observed.authoritative_state if observed else "unknown"
        if state == "succeeded":
            reasons.append(f"{action.action_id} already succeeded; not replayed")
        elif state == "not_applied" and action.idempotency_key:
            return ResumeDecision(
                "replay",
                tuple(reasons + [f"{action.action_id} not applied; idempotent replay allowed"]),
            )
        else:
            return ResumeDecision(
                "stop",
                (f"{action.action_id}: non-idempotent or state unknown ({state}); manual handling",),
            )

    reasons.append("all sources current; no unresolved side effects")
    return ResumeDecision("continue", tuple(reasons))
