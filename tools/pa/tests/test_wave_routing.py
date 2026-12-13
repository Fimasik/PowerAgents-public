"""Routing contract of tools/pa/wave.py (PRD-029): tiers, sources, relaunch, escalation."""
import json
import unittest

from test_wave import WaveCase

RED = '```json\n{"checks": [{"id": "AC1", "ac": "x", "cmd": "false"}]}\n```\n'
GREEN = RED.replace('"false"', '"true"')


class RoutingCase(WaveCase):
    def prd(self, num=30, cls="M", type_="tooling", risk="low", checks=GREEN, **extra):
        lines = ["---", "id: PRD-%03d" % num, "status: ready", "class: %s" % cls,
                 "type: %s" % type_, "risk: %s" % risk, "needs: []", "fixes: []",
                 "touch: [p%d/]" % num]
        lines += ["%s: %s" % kv for kv in sorted(extra.items())]
        lines += ["created: 2026-12-08", "---", "", "# PRD %d" % num, "", "## Checks", checks]
        (self.root / "product/prd" / ("%03d_task.md" % num)).write_text("\n".join(lines))

    def route(self, num=30):
        r = self.wave("route", str(num))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.splitlines()

    def tier(self, num=30):
        return tuple(self.route(num)[0].split()[:2])

    def start(self, **kw):
        """One PRD, committed and launched; returns its session."""
        self.prd(**kw)
        self.commit()
        r = self.wave("tick")
        self.assertEqual(r.returncode, 0, r.stderr)
        return self.session()

    def session(self):
        return self.spawns()[-1]["session"]

    def end_turn(self, state="idle"):
        self.set_fake_state({self.session(): state})
        r = self.wave("tick")
        self.assertEqual(r.returncode, 0, r.stderr)

    def archived(self):
        path = self.state / "fake.jsonl"
        calls = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
        return [c["session"] for c in calls if c["op"] == "archive"]


class Table(RoutingCase):
    def test_class_s_is_sonnet_low(self):
        self.prd(cls="S")
        self.commit()
        self.assertEqual(self.route()[0].split(), ["sonnet", "low", "minimal", "checks"])

    def test_class_l_is_opus_medium(self):
        self.prd(cls="L", risk="high")
        self.commit()
        self.assertEqual(self.route()[0].split(), ["opus", "medium", "lean", "evaluator"])

    def test_type_research_overrides_class(self):
        self.prd(cls="S", type_="research")
        self.commit()
        self.assertEqual(self.tier(), ("opus", "high"))

    def test_type_fix_raises_low_to_medium(self):
        self.prd(30, cls="S", type_="fix")
        self.prd(31, cls="X", type_="fix")
        self.commit()
        self.assertEqual(self.tier(30), ("sonnet", "medium"))
        self.assertEqual(self.tier(31), ("opus", "high"))

    def test_type_docs_is_sonnet_low_only_below_l(self):
        self.prd(30, cls="M", type_="docs")
        self.prd(31, cls="L", type_="docs")
        self.commit()
        self.assertEqual(self.tier(30), ("sonnet", "low"))
        self.assertEqual(self.tier(31), ("opus", "medium"))

    def test_frontmatter_model_and_effort_win(self):
        self.prd(cls="S", type_="research", model="sonnet", effort="medium")
        self.commit()
        self.assertEqual(self.tier(), ("sonnet", "medium"))

    def test_xhigh_in_frontmatter_passes_through_unchanged(self):
        self.start(effort="xhigh")
        self.assertEqual(self.spawns()[0]["effort"], "xhigh")
        self.assertEqual(self.events("launched")[0]["effort"], "xhigh")

    def test_project_config_overrides_one_class_and_leaves_the_others(self):
        self.config["routing"] = {"implement": {"S": {"effort": "high"}}}
        self.write_config()
        self.prd(30, cls="S")
        self.prd(31, cls="L")
        self.commit()
        self.assertEqual(self.tier(30), ("sonnet", "high"))
        self.assertEqual(self.tier(31), ("opus", "medium"))

    def test_entry_below_sonnet_is_rejected_at_load(self):
        for routing in ({"implement": {"S": {"model": "haiku"}}},
                        {"type_overrides": {"docs": {"model": "claude-haiku-5-5"}}},
                        {"ladder": ["haiku/low", "sonnet/low"]}):
            self.config["routing"] = routing
            self.write_config()
            self.prd()
            self.commit()
            r = self.wave("tick")
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn("below Sonnet", r.stderr)
            self.assertEqual(self.spawns(), [])

    def test_route_names_the_deciding_source(self):
        self.config["routing"] = {"profile": {"M": "full"}}
        self.write_config()
        self.prd(model="opus", risk="medium")
        self.commit()
        out = "\n".join(self.route()[1:])
        self.assertIn("model: frontmatter", out)
        self.assertIn("effort: routing.json implement.M", out)
        self.assertIn("profile: config profile.M", out)
        self.assertIn("verify: routing.json verify.medium", out)

    def test_launched_event_records_class_type_risk_and_tier(self):
        self.start(cls="L", type_="refactor", risk="medium")
        ev = self.events("launched")[0]
        self.assertEqual([ev[k] for k in ("class", "type", "risk", "model", "effort")],
                         ["L", "refactor", "medium", "opus", "medium"])


class Relaunch(RoutingCase):
    def test_escalate_moves_one_ladder_step_and_records_both_tiers(self):
        old = self.start(cls="S")
        self.end_turn("failed")
        r = self.wave("relaunch", "30", "--escalate")
        self.assertEqual(r.returncode, 0, r.stderr)
        ev = self.events("relaunched")[0]
        self.assertEqual((ev["from"], ev["to"]), ("sonnet/low", "sonnet/medium"))
        self.assertEqual([ev[k] for k in ("class", "type", "risk", "model", "effort")],
                         ["S", "tooling", "low", "sonnet", "medium"])
        self.assertEqual(self.spawns()[1]["effort"], "medium")
        self.assertEqual(self.spawns()[1]["worktree"], self.spawns()[0]["worktree"])
        self.assertEqual(self.archived(), [old])
        self.assertTrue((self.root / ".claude/worktrees/030").exists())
        self.assertIn("running", self.wave("status").stdout)

    def test_plain_relaunch_keeps_the_tier_and_asks_to_continue(self):
        self.start(cls="L")
        self.end_turn("gone")
        r = self.wave("relaunch", "30")
        self.assertEqual(r.returncode, 0, r.stderr)
        ev = self.events("relaunched")[0]
        self.assertEqual((ev["from"], ev["to"]), ("opus/medium", "opus/medium"))
        prompt = (self.state / "prompts/030.md").read_text()
        self.assertIn("continue from the state of the branch and the PRD's Progress block",
                      prompt)

    def test_running_session_is_not_relaunched(self):
        self.start()
        r = self.wave("relaunch", "30", "--escalate")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(len(self.spawns()), 1)

    def test_relaunch_under_a_held_lock_is_not_a_success(self):
        self.start()
        self.end_turn("failed")
        (self.state / "lock").mkdir()
        self.assertEqual(self.wave("relaunch", "30").returncode, 1)
        self.assertEqual(len(self.spawns()), 1)

    def test_landed_prd_is_not_relaunched(self):
        old = self.start()
        self.land(30)
        self.set_fake_state({old: "idle"})
        r = self.wave("relaunch", "30")
        self.assertEqual(r.returncode, 2)
        self.assertIn("landed", r.stderr)
        self.assertEqual(len(self.spawns()), 1)

    def test_relaunched_prd_lands_and_is_cleaned_up(self):
        self.start()
        self.end_turn("failed")
        self.wave("relaunch", "30")
        self.land(30)
        self.end_turn("idle")
        self.assertEqual([e["prd"] for e in self.events("landed")], [30])
        self.assertIn(self.session(), self.archived())
        self.assertFalse((self.root / ".claude/worktrees/030").exists())


class AutoEscalation(RoutingCase):
    def test_idle_with_red_checks_escalates_once_not_twice(self):
        self.start(cls="S", checks=RED)
        self.end_turn()
        self.assertEqual([(e["from"], e["to"]) for e in self.events("relaunched")],
                         [("sonnet/low", "sonnet/medium")])
        self.end_turn()
        self.wave("tick")
        self.assertEqual(len(self.events("relaunched")), 1)
        self.assertEqual(len(self.spawns()), 2)
        self.assertIn("STALLED", self.wave("status").stdout)

    def test_checks_come_from_the_target_not_the_worktree_copy(self):
        self.start(checks=RED)
        copy = self.root / ".claude/worktrees/030/product/prd/030_task.md"
        marker = self.root.parent / "ran-from-worktree"
        copy.write_text(copy.read_text().replace('"false"', '"touch %s"' % marker))
        self.end_turn()
        self.assertFalse(marker.exists())
        self.assertEqual(len(self.events("relaunched")), 1)

    def test_idle_with_green_checks_is_not_escalated(self):
        self.start(checks=GREEN)
        self.end_turn()
        self.assertEqual(self.events("relaunched"), [])
        self.assertIn("STALLED", self.wave("status").stdout)

    def test_failed_or_gone_session_is_not_escalated(self):
        for num, state in ((30, "failed"), (31, "gone")):
            self.prd(num, checks=RED)
            self.commit()
            self.wave("tick")
            self.end_turn(state)
        self.assertEqual(self.events("relaunched"), [])
        self.assertEqual(len(self.spawns()), 2)

    def test_no_escalation_from_the_top_of_the_ladder(self):
        self.start(cls="X", checks=RED)
        self.end_turn()
        self.assertEqual(self.events("relaunched"), [])
        r = self.wave("relaunch", "30", "--escalate")
        self.assertEqual(r.returncode, 2)
        self.assertIn("top of the ladder", r.stderr)
        self.assertEqual(len(self.spawns()), 1)
        self.assertEqual(self.archived(), [])

    def test_hand_picked_tier_off_the_ladder_is_not_escalated_by_tick(self):
        self.start(effort="xhigh", checks=RED)
        self.end_turn()
        self.assertEqual(self.events("relaunched"), [])
        self.assertEqual(self.wave("relaunch", "30", "--escalate").returncode, 0)
        self.assertEqual(self.events("relaunched")[0]["to"], "opus/medium")

    def test_held_prd_is_not_escalated(self):
        self.start(checks=RED)
        self.wave("hold", "30")
        self.end_turn()
        self.assertEqual(self.events("relaunched"), [])


if __name__ == "__main__":
    unittest.main()
