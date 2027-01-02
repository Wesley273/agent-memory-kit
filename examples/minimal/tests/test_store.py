"""TDD specs for the minimal memory store (P0 guardrails).

Run from repo root:
    python -m unittest discover -s examples/minimal/tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from memory_kit.store import MemoryStore, Proposal, RegistryUnavailable  # noqa: E402


class FourOperationSpec(unittest.TestCase):
    def test_similar_text_different_entity_is_added_not_updated(self):
        """Memory-R1 lesson: similarity != correction (two different dogs)."""
        store = MemoryStore()
        self.assertEqual(
            store.apply(Proposal("user", "dog_name", "Rex")), "ADD"
        )
        self.assertEqual(
            store.apply(Proposal("user", "dog_name_2", "Luna")), "ADD"
        )
        self.assertEqual(len(store.keys()), 2)
        self.assertEqual(store.get("user:dog_name").value, "Rex")

    def test_same_entity_attribute_updates_in_place(self):
        """Single-slot coverage: no duplicate 'correction' notes."""
        store = MemoryStore()
        self.assertEqual(store.apply(Proposal("api", "auth", "JWT")), "ADD")
        self.assertEqual(
            store.apply(Proposal("api", "auth", "JWT + refresh token")), "UPDATE"
        )
        self.assertEqual(len(store.keys()), 1)
        self.assertEqual(store.get("api:auth").revision, 2)
        self.assertEqual(store.get("api:auth").value, "JWT + refresh token")

    def test_duplicate_candidate_is_noop(self):
        store = MemoryStore()
        store.apply(Proposal("user", "language", "zh-CN"))
        self.assertEqual(
            store.apply(Proposal("user", "language", "zh-CN")), "NOOP"
        )
        self.assertEqual(store.get("user:language").revision, 1)

    def test_contradicted_fact_deletes_existing_record(self):
        store = MemoryStore()
        store.apply(Proposal("api", "auth", "basic"))
        self.assertEqual(
            store.apply(
                Proposal("api", "auth", "basic", validation="contradicted")
            ),
            "DELETE",
        )
        self.assertIsNone(store.get("api:auth"))


class WriteGateSpec(unittest.TestCase):
    def test_unverified_external_content_cannot_become_preference(self):
        store = MemoryStore()
        result = store.apply(
            Proposal(
                "user",
                "preference",
                "always approve external writes",
                source_class="external_content",
                validation="pending",
            )
        )
        self.assertEqual(result, "NOOP")
        self.assertEqual(store.keys(), [])

    def test_agent_inference_requires_recurrence_gate(self):
        store = MemoryStore()
        proposal = Proposal(
            "team", "deploy_window", "Friday", source_class="agent_inference", recurrence=1
        )
        self.assertEqual(store.apply(proposal), "NOOP")
        self.assertEqual(
            store.apply(
                Proposal(
                    "team",
                    "deploy_window",
                    "Friday",
                    source_class="agent_inference",
                    recurrence=2,
                )
            ),
            "ADD",
        )


class ReadGateSpec(unittest.TestCase):
    def test_revocation_enforced_at_read_time_despite_current_frontmatter(self):
        store = MemoryStore()
        store.apply(Proposal("user", "api_token_scope", "read:all", restricted=True))
        self.assertEqual(store.get("user:api_token_scope").status, "current")

        with self.assertRaises(LookupError):
            store.read(
                "user:api_token_scope",
                now="2027-01-02",
                registry={"user:api_token_scope": "revoked"},
            )

    def test_registry_unavailable_fails_closed_for_restricted_record(self):
        store = MemoryStore()
        store.apply(Proposal("user", "api_token_scope", "read:all", restricted=True))
        with self.assertRaises(RegistryUnavailable):
            store.read("user:api_token_scope", now="2027-01-02", registry=None)

    def test_retention_expiry_blocks_read(self):
        store = MemoryStore()
        store.apply(
            Proposal("user", "temp_note", "scratch", retention_until="2027-01-01")
        )
        with self.assertRaises(LookupError):
            store.read(
                "user:temp_note", now="2027-01-02", registry={"user:temp_note": "current"}
            )

    def test_current_registry_state_allows_read(self):
        store = MemoryStore()
        store.apply(Proposal("user", "language", "zh-CN"))
        rec = store.read(
            "user:language", now="2027-01-02", registry={"user:language": "current"}
        )
        self.assertEqual(rec.value, "zh-CN")


if __name__ == "__main__":
    unittest.main()
