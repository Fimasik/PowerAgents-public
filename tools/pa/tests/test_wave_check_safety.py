"""The wave controller's reaction to the check safety gate (PRD-045).

A PRD check that `prd.py verify` blocks (exit 3) is never run and never treated as red:
at the review gate and on auto-escalation the PRD becomes NEEDS HUMAN; an approved
command passes. The allowlist lives in a temp file (PA_APPROVED_CHECKS).
"""
import hashlib
import json
import sys
import unittest

from test_wave import clean_env
from test_wave_landing import LandingCase, prd_md
from test_wave_routing import RoutingCase


def blocked_checks(marker):
    cmd = "kill -0 $$ && touch %s" % marker
    return cmd, '```json\n' + json.dumps({"checks": [{"id": "AC1", "ac": "x", "cmd": cmd}]}) \
        + '\n```\n'


class AllowlistMixin(object):
    def allow_setup(self):
        self.allow = self.root.parent / "allow.json"
        self.marker = self.root.parent / "ran"
        self.cmd, self.checks = blocked_checks(self.marker)

    def wave(self, *args, env=None):
        import subprocess
        from test_wave import SCRIPT
        extra = dict(self.pool_env(args, env) or {}, PA_APPROVED_CHECKS=str(self.allow))
        return subprocess.run([sys.executable, str(SCRIPT)] + list(args), cwd=str(self.root),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              universal_newlines=True, env=clean_env(extra))

    def approve(self, cmd):
        h = hashlib.sha256(cmd.encode("utf-8")).hexdigest()
        self.allow.write_text(json.dumps({"approved": {h: {"prd": "PRD-040", "cmd": cmd,
                                                           "at": "2026-12-09"}}}))


class GateCase(AllowlistMixin, LandingCase):
    def setUp(self):
        super().setUp()
        self.allow_setup()

    def put(self, num, slug="task", root=None, **kw):
        path = (root or self.root) / "product/prd" / ("%03d_%s.md" % (num, slug))
        path.write_text(prd_md(num, **kw).replace(
            '```json\n{"checks": [{"id": "AC1", "ac": "x", "cmd": "test ! -f red.flag"}]}\n```\n',
            self.checks))
        return path

    def test_blocked_check_needs_human(self):
        self.launch_one(risk="high")
        before = self.git("rev-parse", "main").strip()
        self.to_review(40)
        self.tick()
        self.assertFalse(self.marker.exists(), "blocked check was executed")
        human = self.events("needs_human")
        self.assertEqual(len(human), 1, self.events())
        self.assertIn("safety gate", human[0]["reason"])
        self.assertIn("approve-check", human[0]["reason"])
        self.assertEqual(self.events("fix_round"), [])
        self.assertEqual(self.events("review_started"), [])
        self.assertEqual(self.fake_calls("resume"), [])
        self.assertEqual(self.git("rev-parse", "main").strip(), before)
        self.tick()
        self.assertEqual(len(self.events("needs_human")), 1)
        self.assertIn("NEEDS HUMAN", self.wave("status").stdout)

    def test_owner_approves_then_relaunch_reaches_review(self):
        self.launch_one(risk="high")
        self.to_review(40)
        self.tick()
        self.assertEqual(len(self.events("needs_human")), 1)
        self.approve(self.cmd)
        r = self.wave("relaunch", "40")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        new = self.events("relaunched")[-1]["session"]
        self.set_states(**{new: "idle"})
        self.tick()
        self.assertTrue(self.marker.exists())
        self.assertEqual(len(self.events("needs_human")), 1)
        self.assertEqual(len(self.events("review_started")), 1)

    def test_approved_command_passes_the_gate(self):
        self.approve(self.cmd)
        self.launch_one(risk="high")
        self.to_review(40)
        self.tick()
        self.assertTrue(self.marker.exists())
        self.assertEqual(self.events("needs_human"), [])
        self.assertEqual(len(self.events("review_started")), 1)


class EscalationCase(AllowlistMixin, RoutingCase):
    def setUp(self):
        super().setUp()
        self.allow_setup()

    def test_blocked_check_on_an_idle_executor_needs_human_not_escalation(self):
        self.start(cls="S", checks=self.checks)
        self.end_turn()
        self.assertFalse(self.marker.exists(), "blocked check was executed")
        self.assertEqual(self.events("relaunched"), [])
        self.assertEqual(len(self.spawns()), 1)
        human = self.events("needs_human")
        self.assertEqual(len(human), 1, self.events())
        self.assertIn("safety gate", human[0]["reason"])
        self.wave("tick")
        self.assertEqual(self.events("relaunched"), [])
        self.assertEqual(len(self.events("needs_human")), 1)


if __name__ == "__main__":
    unittest.main()
