"""Paired three-way evaluation guardrails (12-lifecycle-and-evaluation/).

A/B/C = no memory / raw trajectory search / distilled memory.
Scores are diagnostic signals, never a single-run auto-rollback threshold.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PairedCase:
    task_id: str
    score_a: float
    score_b: float
    score_c: float
    tool_errors: int = 0


@dataclass(frozen=True)
class Verdict:
    status: str  # inconclusive | review | positive_signal
    c_minus_a: float
    c_minus_b: float
    n: int
    per_case_deltas: tuple[float, ...]
    reasons: tuple[str, ...]


def evaluate_paired(
    cases: list[PairedCase],
    *,
    primary_metric: str,
    registered_primary_metric: str,
    min_n: int = 30,
) -> Verdict:
    if primary_metric != registered_primary_metric:
        raise ValueError(
            f"primary metric '{primary_metric}' differs from pre-registered "
            f"'{registered_primary_metric}'"
        )

    n = len(cases)
    deltas = tuple(round(c.score_c - c.score_a, 6) for c in cases)
    c_minus_a = sum(deltas) / n if n else 0.0
    c_minus_b = (
        sum(round(c.score_c - c.score_b, 6) for c in cases) / n if n else 0.0
    )

    if n < min_n:
        return Verdict(
            "inconclusive",
            c_minus_a,
            c_minus_b,
            n,
            deltas,
            (f"n={n}<{min_n}: report paired per-case deltas; no auto-rollback or scale-up",),
        )

    if c_minus_a <= 0 or c_minus_b <= 0:
        return Verdict(
            "review",
            c_minus_a,
            c_minus_b,
            n,
            deltas,
            (
                "non-positive C-A or C-B: review failing cases and repeat on fresh "
                "tasks before tightening write gates or rolling back",
            ),
        )

    return Verdict(
        "positive_signal",
        c_minus_a,
        c_minus_b,
        n,
        deltas,
        ("positive C-A and C-B on the registered primary metric under this config",),
    )
