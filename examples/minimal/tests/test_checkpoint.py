"""TDD specs for checkpoint resume gate (05-checkpoint/checkpoint-protocol.md)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from memory_kit.checkpoint import (  # noqa: E402
    ActionCheck,
    Checkpoint,
    SourceCheck,
    Verification,
    decide_resume,
)


def checkpoint_with(action=None):
    return Checkpoint(
        target="migrate-db",
        status="in_progress",
        sources={"schema": "rev-7"},
        pending_actions=[action] if action else [],
    )


class ResumeGateSpec(unittest.TestCase):
    def test_stale_source_requires_revalidate(self):
        cp = checkpoint_with()
        ver = Verification(source_checks=[SourceCheck("schema", "stale")])
        self.assertEqual(decide_resume(cp, ver, current_target="migrate-db").action, "revalidate")

    def test_unknown_source_requires_revalidate(self):
        cp = checkpoint_with()
        ver = Verification(source_checks=[SourceCheck("schema", "unknown")])
        self.assertEqual(decide_resume(cp, ver, current_target="migrate-db").action, "revalidate")

    def test_unknown_non_idempotent_side_effect_blocks_resume(self):
        cp = checkpoint_with(ActionCheck("call-webhook", None, "unknown"))
        ver = Verification(
            source_checks=[SourceCheck("schema", "current")],
            action_checks=[ActionCheck("call-webhook", None, "unknown")],
        )
        decision = decide_resume(cp, ver, current_target="migrate-db")
        self.assertEqual(decision.action, "stop")
        self.assertTrue(any("non-idempotent" in r for r in decision.reasons))

    def test_succeeded_remote_action_is_not_replayed(self):
        cp = checkpoint_with(ActionCheck("call-webhook", "idem-1", "unknown"))
        ver = Verification(
            source_checks=[SourceCheck("schema", "current")],
            action_checks=[ActionCheck("call-webhook", "idem-1", "succeeded")],
        )
        decision = decide_resume(cp, ver, current_target="migrate-db")
        self.assertEqual(decision.action, "continue")
        self.assertTrue(any("not replayed" in r for r in decision.reasons))

    def test_not_applied_idempotent_action_may_replay(self):
        cp = checkpoint_with(ActionCheck("call-webhook", "idem-1", "unknown"))
        ver = Verification(
            source_checks=[SourceCheck("schema", "current")],
            action_checks=[ActionCheck("call-webhook", "idem-1", "not_applied")],
        )
        self.assertEqual(decide_resume(cp, ver, current_target="migrate-db").action, "replay")

    def test_mismatched_target_or_done_stops(self):
        cp = Checkpoint(
            target="migrate-db", status="done", sources={"schema": "rev-7"}
        )
        ver = Verification(source_checks=[SourceCheck("schema", "current")])
        self.assertEqual(decide_resume(cp, ver, current_target="migrate-db").action, "stop")

        cp2 = Checkpoint(
            target="migrate-db", status="in_progress", sources={"schema": "rev-7"}
        )
        self.assertEqual(decide_resume(cp2, ver, current_target="other-task").action, "stop")

    def test_missing_source_verification_defaults_to_revalidate(self):
        cp = checkpoint_with()
        ver = Verification(source_checks=[])
        self.assertEqual(decide_resume(cp, ver, current_target="migrate-db").action, "revalidate")


if __name__ == "__main__":
    unittest.main()
