"""Four-operation memory primitives + write/read guardrails.

Guardrails encoded here (see repo docs for the full rationale):
- 02-auto-memory/auto-memory-rules.md: single-slot coverage, no duplicate notes
- 03-knowledge-base/frontmatter-schema.md: frontmatter status is a hint, not authorization
- 12-lifecycle-and-evaluation/MEMORY-LIFECYCLE.md: {ADD, UPDATE, DELETE, NOOP}; similarity != correction
- 13-memory-homeostasis/HOMEOSTASIS-POLICY.md: write gate via recurrence, not forced extraction
- 09-implementation/ROLLOUT-PLAN.md: revocation enforced at read time, fail closed
"""

from __future__ import annotations

from dataclasses import dataclass, replace


class RegistryUnavailable(RuntimeError):
    """Raised when a restricted record cannot be authorized at read time."""


@dataclass(frozen=True)
class Proposal:
    entity: str
    attribute: str
    value: str
    source_class: str = "user_confirmed"  # user_confirmed | trusted_record | external_content | agent_inference
    validation: str = "confirmed"  # confirmed | pending | contradicted
    recurrence: int = 1
    restricted: bool = False
    retention_until: str | None = None  # ISO date, exclusive upper bound


@dataclass(frozen=True)
class MemoryRecord:
    key: str
    entity: str
    attribute: str
    value: str
    source_class: str
    validation: str
    restricted: bool
    revision: int
    recurrence: int
    status: str = "current"  # frontmatter hint only; never a read gate
    retention_until: str | None = None


class MemoryStore:
    """In-memory reference implementation; swap persistence without changing the gates."""

    def __init__(self) -> None:
        self._records: dict[str, MemoryRecord] = {}

    @staticmethod
    def key_of(entity: str, attribute: str) -> str:
        return f"{entity}:{attribute}"

    def apply(self, proposal: Proposal) -> str:
        """Apply one candidate change using the four-operation primitive set."""
        key = self.key_of(proposal.entity, proposal.attribute)
        existing = self._records.get(key)

        if proposal.validation == "contradicted":
            if existing is None:
                return "NOOP"
            del self._records[key]
            return "DELETE"

        # Write gate: untrusted/unverified content never becomes a durable preference.
        if proposal.source_class == "external_content" and proposal.validation != "confirmed":
            return "NOOP"
        if proposal.source_class == "agent_inference" and proposal.recurrence < 2:
            return "NOOP"

        if existing is None:
            self._records[key] = MemoryRecord(
                key=key,
                entity=proposal.entity,
                attribute=proposal.attribute,
                value=proposal.value,
                source_class=proposal.source_class,
                validation=proposal.validation,
                restricted=proposal.restricted,
                revision=1,
                recurrence=proposal.recurrence,
                retention_until=proposal.retention_until,
            )
            return "ADD"

        if existing.value == proposal.value:
            return "NOOP"

        # UPDATE only on same entity+attribute with confirmed, authoritative evidence.
        if (
            proposal.source_class in ("user_confirmed", "trusted_record")
            and proposal.validation == "confirmed"
        ):
            self._records[key] = replace(
                existing,
                value=proposal.value,
                source_class=proposal.source_class,
                validation=proposal.validation,
                restricted=proposal.restricted,
                recurrence=proposal.recurrence,
                retention_until=proposal.retention_until,
                revision=existing.revision + 1,
            )
            return "UPDATE"

        return "NOOP"

    def get(self, key: str) -> MemoryRecord | None:
        """Direct lookup without read gate; for maintenance/inspection only."""
        return self._records.get(key)

    def keys(self) -> list[str]:
        return sorted(self._records)

    def read(self, key: str, *, now: str, registry: dict[str, str] | None) -> MemoryRecord:
        """Authorized read: retention + registry state checked at read time."""
        rec = self._records.get(key)
        if rec is None:
            raise LookupError(f"unknown memory key: {key}")
        if rec.retention_until and now >= rec.retention_until:
            raise LookupError(f"retention expired: {key}")

        if registry is None:
            if rec.restricted:
                raise RegistryUnavailable(
                    f"registry unavailable for restricted key: {key}"
                )
            state = "current"
        else:
            state = registry.get(key, "unknown")

        if state != "current":
            raise LookupError(f"read gate denied ({state}): {key}")
        return rec
