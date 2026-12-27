"""Contract of tools/pa/cleanup.py and the controller's clean_up (PRD-057).

`builds` removes a worktree's listed build output and refuses any entry that could reach
outside it; `derived-data` removes Xcode DerivedData of worktrees that no longer exist;
wave.py clean_up copies kept artifacts out, removes the worktree and deletes only a merged
branch. Temporary repositories; DerivedData is a temporary folder (PA_DERIVED_DATA).
"""
import importlib.util
import json
import os
import plistlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from test_wave import WaveCase, clean_env

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "cleanup.py"

_spec = importlib.util.spec_from_file_location("pa_wave_c", str(HERE.parent / "wave.py"))
pa_wave = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pa_wave)


def git(cwd, *args):
    return subprocess.run(["git"] + list(args), cwd=str(cwd), stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, universal_newlines=True,
                          env=clean_env(), check=True).stdout


class Builds(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        self.w = self.t / "wt"
        (self.w / ".poweragents").mkdir(parents=True)
        git(self.t, "init", "-q", str(self.w))
        (self.w / "build/out").mkdir(parents=True)
        (self.w / "build/out/x.o").write_text("x")
        (self.w / "src").mkdir()
        (self.w / "src/keep.py").write_text("k")
        self.outside = self.t / "outside"
        self.outside.mkdir()
        (self.outside / "f").write_text("f")

    def tearDown(self):
        self.tmp.cleanup()

    def cfg(self, paths):
        (self.w / ".poweragents/config.json").write_text(
            json.dumps({"cleanup": {"build_paths": paths}}))

    def run_builds(self):
        return subprocess.run([sys.executable, str(SCRIPT), "builds", "--worktree", str(self.w)],
                              capture_output=True, text=True, env=clean_env())

    def intact(self):
        return ((self.outside / "f").exists() and (self.w / "src/keep.py").exists()
                and (self.w / ".git").exists() and (self.w / "build/out/x.o").exists())

    def test_listed_paths_are_removed_and_nothing_else(self):
        (self.w / "dist").mkdir()
        (self.w / "dist/a.js").write_text("a")
        self.cfg(["build/out", "dist", "absent"])
        r = self.run_builds()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.w / "build/out").exists())
        self.assertFalse((self.w / "dist").exists())
        self.assertTrue((self.w / "src/keep.py").exists())
        self.assertEqual(len(r.stdout.strip().splitlines()), 2, r.stdout)

    def test_a_glob_removes_its_matches(self):
        (self.w / "a.pyc").write_text("a")
        (self.w / "b.pyc").write_text("b")
        self.cfg(["*.pyc"])
        r = self.run_builds()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(p.name for p in self.w.glob("*.pyc")), [])
        self.assertTrue((self.w / "src/keep.py").exists())

    def test_each_refused_entry_kind_exits_2_and_removes_nothing(self):
        for entry in ("/opt/pa-x", "", "../outside", "src/..", ".", "./", ".git",
                      ".git/hooks", "*/../outside", ".GIT", ".GIT/hooks", ".gi?"):
            self.cfg(["build/out", entry])
            r = self.run_builds()
            self.assertEqual(r.returncode, 2, (entry, r.stdout, r.stderr))
            self.assertTrue(self.intact(), entry)
            self.assertIn("refused", r.stderr)

    def test_a_build_path_overlapping_a_keep_dir_is_refused(self):
        (self.w / "product/review").mkdir(parents=True)
        (self.w / "product/review/r.md").write_text("r")
        for entry in ("product", "product/review", "product/review/*.md", "Product/Review"):
            self.cfg(["build/out", entry])
            r = self.run_builds()
            self.assertEqual(r.returncode, 2, (entry, r.stdout, r.stderr))
            self.assertTrue((self.w / "product/review/r.md").exists(), entry)
            self.assertTrue(self.intact(), entry)

    def test_a_keep_dir_of_the_main_checkout_or_the_caller_is_protected_too(self):
        (self.w / "notes").mkdir()
        (self.w / "notes/n.md").write_text("n")
        (self.w / "extra").mkdir()
        self.cfg(["notes"])
        (self.w / ".poweragents/config.local.json").write_text(
            json.dumps({"cleanup": {"keep_dirs": ["notes"], "build_paths": ["notes"]}}))
        self.assertEqual(self.run_builds().returncode, 2)
        self.assertTrue((self.w / "notes/n.md").exists())
        cleanup = pa_wave.cleanup
        with self.assertRaises(cleanup.Refused):
            cleanup.builds(self.w, cfg={"cleanup": {"build_paths": ["extra"]}},
                           out=lambda line: None, keep_dirs=["extra"])
        self.assertTrue((self.w / "extra").exists())

    def test_a_symlink_out_of_the_worktree_is_refused(self):
        os.symlink(str(self.outside), str(self.w / "link"))
        for entry in ("link", "link/*", "link/f"):
            self.cfg(["build/out", entry])
            r = self.run_builds()
            self.assertEqual(r.returncode, 2, (entry, r.stdout, r.stderr))
            self.assertTrue(self.intact(), entry)

    def test_a_symlink_inside_is_removed_as_a_link(self):
        os.symlink(str(self.w / "src"), str(self.w / "srclink"))
        self.cfg(["srclink"])
        r = self.run_builds()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(os.path.lexists(str(self.w / "srclink")))
        self.assertTrue((self.w / "src/keep.py").exists())

    def test_nothing_to_remove_is_silent(self):
        self.cfg(["build/out"])
        self.run_builds()
        r = self.run_builds()
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
        self.cfg([])
        r = self.run_builds()
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_local_config_of_the_main_checkout_is_on_top(self):
        self.cfg(["dist"])
        (self.w / ".poweragents/config.local.json").write_text(
            json.dumps({"cleanup": {"build_paths": ["build/out"]}}))
        r = self.run_builds()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.w / "build/out").exists())


class KeepArtifacts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.main, self.outside = t / "main", t / "outside"
        self.outside.mkdir()
        git(t, "init", "-q", str(self.main))
        (self.main / "product/review").mkdir(parents=True)
        (self.main / "product/review/new.md").write_text("x")
        self.cleanup = pa_wave.cleanup

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_linked_folder_in_the_main_checkout_is_refused(self):
        wt = Path(self.tmp.name) / "wt"
        git(self.main, "commit", "-q", "--allow-empty", "-m", "c")
        git(self.main, "worktree", "add", "-q", str(wt))
        (wt / "product/sessions").mkdir(parents=True)
        (wt / "product/sessions/s.md").write_text("s")
        os.symlink(str(self.outside), str(self.main / "product/sessions"))
        with self.assertRaises(self.cleanup.Refused):
            self.cleanup.keep_artifacts(wt, self.main, ["product/sessions"])
        self.assertEqual(list(self.outside.iterdir()), [])


class KeepRules(unittest.TestCase):
    """PRD-059: keep never deletes the only copy, copies each file once, saves a differing
    artifact under the PRD tag, refuses glob keep dirs and names the links it leaves."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()
        self.main, self.wt = self.t / "main", self.t / "wt"
        git(self.t, "init", "-q", "-b", "main", str(self.main))
        (self.main / "a.txt").write_text("a")
        git(self.main, "add", "a.txt")
        git(self.main, "-c", "user.name=t", "-c", "user.email=t@example.com",
            "commit", "-qm", "base")
        git(self.main, "worktree", "add", "-q", "-b", "prd/059-x", str(self.wt))
        self.cleanup = pa_wave.cleanup

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, root, rel, text="x"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)

    def cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT)] + list(args),
                              capture_output=True, text=True, env=clean_env())

    def test_keep_refuses_a_worktree_that_is_the_main_checkout(self):
        self.write(self.main, "product/review/only.md", "the only copy")
        os.symlink(str(self.main), str(self.t / "alias"))
        for wt, main in ((self.main, self.main), (self.t / "alias", self.main),
                         (self.main, self.t / "alias")):
            with self.assertRaises(self.cleanup.Refused):
                self.cleanup.keep_artifacts(wt, main, ["product/review"])
            r = self.cli("keep", "--worktree", str(wt), "--main", str(main))
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertEqual((self.main / "product/review/only.md").read_text(), "the only copy")

    def test_nested_or_duplicate_keep_dirs_copy_each_file_once(self):
        for dirs in (["product/review", "product/review"], ["product", "product/review"],
                     ["product/review", "product/review/sub", "product/./review"]):
            self.write(self.wt, "product/review/r.md", "report")
            self.write(self.wt, "product/review/sub/s.md", "sub")
            copied, skipped = self.cleanup.keep_artifacts(self.wt, self.main, dirs)
            self.assertEqual(sorted(copied), ["product/review/r.md", "product/review/sub/s.md"],
                             dirs)
            self.assertEqual(skipped, [])
            self.assertEqual((self.main / "product/review/r.md").read_text(), "report")
            self.assertEqual((self.main / "product/review/sub/s.md").read_text(), "sub")
            self.assertFalse((self.wt / "product/review/r.md").exists())
            for rel in ("product/review/r.md", "product/review/sub/s.md"):
                (self.main / rel).unlink()

    def test_a_differing_artifact_is_saved_with_the_prd_tag(self):
        files = {"product/review/same.md": ("main copy", "from worktree"),
                 "product/plans/plan.md": ("main plan", "worktree plan"),
                 "product/review/notes": ("main notes", "worktree notes"),
                 "product/review/twice.md": ("main twice", "worktree twice"),
                 "product/review/again.md": ("main again", "saved before")}
        for rel, (main, mine) in files.items():
            self.write(self.main, rel, main)
            self.write(self.wt, rel, mine)
        self.write(self.main, "product/review/twice.PRD-030.md", "an older save")
        self.write(self.main, "product/review/again.PRD-030.md", "saved before")
        kept = self.cleanup.keep_artifacts(self.wt, self.main, None, tag="PRD-030")
        for rel, (main, _) in files.items():
            self.assertEqual((self.main / rel).read_text(), main, rel)
            self.assertFalse((self.wt / rel).exists(), rel)
        saved = {"product/review/same.PRD-030.md": "from worktree",
                 "product/plans/plan.PRD-030.md": "worktree plan",
                 "product/review/notes.PRD-030": "worktree notes",
                 "product/review/twice.PRD-030.md": "an older save",
                 "product/review/twice.PRD-030-2.md": "worktree twice",
                 "product/review/again.PRD-030.md": "saved before"}
        for rel, text in saved.items():
            self.assertEqual((self.main / rel).read_text(), text, rel)
        self.assertFalse((self.main / "product/review/again.PRD-030-2.md").exists())
        self.assertEqual(kept[1], [])
        self.assertIn(("product/review/twice.md", "product/review/twice.PRD-030-2.md"),
                      kept.saved)
        # without a tag a differing file stays in the worktree, as before
        self.write(self.wt, "product/review/same.md", "from worktree again")
        _, skipped = self.cleanup.keep_artifacts(self.wt, self.main, None)
        self.assertEqual(skipped, ["product/review/same.md"])
        self.assertTrue((self.wt / "product/review/same.md").exists())
        # the CLI derives the tag from the branch
        r = self.cli("keep", "--worktree", str(self.wt), "--main", str(self.main),
                     "--branch", "ship/y")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.main / "product/review/same.ship-y.md").read_text(),
                         "from worktree again")
        for branch, tag in (("prd/030-x", "PRD-030"), ("AI/prd-59-y", "PRD-059"),
                            ("wave/ab12", "wave-ab12"), ("ship/y", "ship-y")):
            self.assertEqual(self.cleanup.tag_of(branch), tag)

    def test_a_link_under_a_keep_dir_is_saved_as_a_link(self):
        """Review round 1 (2026-12-27): a link is saved in main, never followed, so it alone
        does not strand a landed worktree (was: named and left behind)."""
        (self.wt / "product/review").mkdir(parents=True)
        os.symlink("../../a.txt", str(self.wt / "product/review/link.md"))
        r = self.cli("keep", "--worktree", str(self.wt), "--main", str(self.main))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("product/review/link.md", r.stdout)
        self.assertEqual(os.readlink(str(self.main / "product/review/link.md")), "../../a.txt")
        self.assertFalse(os.path.lexists(str(self.wt / "product/review/link.md")))

    def test_a_link_out_of_the_checkout_is_refused_and_named(self):
        (self.wt / "product/review").mkdir(parents=True)
        self.write(self.wt, "product/review/r.md", "r")
        os.symlink("../../tools", str(self.wt / "product/review/up"))  # inside: allowed alone
        for target in ("/etc/passwd", "../../../outside", "../../.git/config",
                       "up/../.git/config", "up/../../outside"):
            link = self.wt / "product/review/link.md"
            if os.path.lexists(str(link)):
                link.unlink()
            os.symlink(target, str(link))
            with self.assertRaises(self.cleanup.Refused) as cm:
                self.cleanup.keep_artifacts(self.wt, self.main, None, tag="PRD-059")
            self.assertIn("product/review/link.md", str(cm.exception))
            self.assertFalse(os.path.lexists(str(self.main / "product/review/link.md")))
            self.assertTrue((self.wt / "product/review/r.md").exists())

    def test_a_nested_repository_under_a_keep_dir_is_refused_and_named(self):
        (self.wt / "product/review/sub").mkdir(parents=True)
        git(self.wt / "product/review/sub", "init", "-q")
        (self.wt / "product/review/sub/report.md").write_text("only here")
        self.write(self.wt, "product/review/r.md", "r")
        with self.assertRaises(self.cleanup.Refused) as cm:
            self.cleanup.keep_artifacts(self.wt, self.main, None, tag="PRD-059")
        self.assertIn("product/review/sub", str(cm.exception))
        self.assertTrue((self.wt / "product/review/r.md").exists())  # nothing moved
        self.assertFalse((self.main / "product/review/r.md").exists())

    def test_a_tag_that_is_not_a_plain_name_is_refused(self):
        self.write(self.main, "product/review/same.md", "main")
        self.write(self.wt, "product/review/same.md", "mine")
        for tag in ("../../x", "a/b", ".hidden", "", "a\nb", "a b", "-x", "a\\b"):
            with self.assertRaises(self.cleanup.Refused):
                self.cleanup.keep_artifacts(self.wt, self.main, None, tag=tag)
        self.assertEqual(sorted(os.listdir(str(self.main / "product/review"))), ["same.md"])

    def test_keep_dirs_with_glob_or_pathspec_magic_are_refused(self):
        for d in ("product/*", "product/rev?ew", "product/[r]eview", ":(top)product/review",
                  ":!product"):
            with self.assertRaises(self.cleanup.Refused):
                self.cleanup.keep_dirs_of({"keep_dirs": [d]})
        (self.main / ".poweragents").mkdir()
        (self.main / ".poweragents/config.json").write_text(
            json.dumps({"cleanup": {"keep_dirs": ["product/*"]}}))
        self.write(self.wt, "product/review/r.md", "r")
        r = self.cli("keep", "--worktree", str(self.wt), "--main", str(self.main))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertTrue((self.wt / "product/review/r.md").exists())
        self.assertEqual(self.cleanup.keep_dirs_of({"keep_dirs": ["product/review"]}),
                         ["product/review"])

    def test_names_lists_artifacts_without_the_prd_id(self):
        good = ["product/review/2026-12-27_PRD-059_review.md",
                "product/sessions/2026-12-27_PRD-059_uat/shot.png",
                "product/plans/same-as-main.md"]
        for rel in good:
            self.write(self.wt, rel)
        self.write(self.main, "product/plans/same-as-main.md")
        r = self.cli("names", "--prd", "59", "--worktree", str(self.wt))
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
        bad = ["product/review/report.md", "product/review/2026-12-27_PRD-058_other.md",
               "product/plans/PRD-059_nodate.md", "product/review/sub/2026-12-27_PRD-059_deep.md",
               "product/review/2026-12-27_PRD-59_short.md",
               "product/review/2026-13-45_PRD-059_bad-date.md"]
        for rel in bad:
            self.write(self.wt, rel)
        r = self.cli("names", "--prd", "59", "--worktree", str(self.wt))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(sorted(r.stdout.splitlines()), sorted(bad))
        (self.main / ".poweragents").mkdir()
        (self.main / ".poweragents/config.json").write_text(
            json.dumps({"cleanup": {"keep_dirs": ["product/?"]}}))
        self.assertEqual(self.cli("names", "--prd", "59", "--worktree", str(self.wt)).returncode, 2)


class DerivedData(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.repo, self.dd = t / "repo", t / "dd"
        (self.repo / ".poweragents").mkdir(parents=True)
        self.dd.mkdir()
        git(t, "init", "-q", str(self.repo))
        (self.repo / ".claude/worktrees/031").mkdir(parents=True)
        wt = self.repo / ".claude/worktrees"
        self.gone = self.folder("App-gone", str(wt / "030/App.xcodeproj"))
        self.live = self.folder("App-live", str(wt / "031/App.xcodeproj"))
        self.main = self.folder("App-main", str(self.repo / "App.xcodeproj"))
        self.other = self.folder("Other", "/opt/elsewhere/Other.xcodeproj")
        self.noplist = self.folder("NoPlist", None)
        self.bare = self.folder("Bare", str(wt))  # the worktree dir itself: no worktree named

    def tearDown(self):
        self.tmp.cleanup()

    def folder(self, name, ws):
        d = self.dd / name
        d.mkdir()
        if ws is not None:
            (d / "info.plist").write_bytes(plistlib.dumps({"WorkspacePath": ws}))
        return d

    def run_dd(self, on):
        (self.repo / ".poweragents/config.json").write_text(json.dumps(
            {"worktree": {"dir": ".claude/worktrees"}, "cleanup": {"xcode_derived_data": on}}))
        env = clean_env({"PA_DERIVED_DATA": str(self.dd)})
        return subprocess.run([sys.executable, str(SCRIPT), "derived-data", "--repo",
                               str(self.repo)], capture_output=True, text=True, env=env)

    def test_option_off_removes_nothing(self):
        r = self.run_dd(False)
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
        self.assertTrue(self.gone.exists())

    def test_only_the_orphan_of_a_gone_worktree_is_removed(self):
        r = self.run_dd(True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.gone.exists())
        for d in (self.live, self.main, self.other, self.noplist, self.bare):
            self.assertTrue(d.exists(), d.name)
        self.assertEqual(len(r.stdout.strip().splitlines()), 1, r.stdout)

    def test_a_worktree_dir_outside_the_repo_is_refused(self):
        for wt_dir in ("..", "/opt/shared", "a/../.."):
            (self.repo / ".poweragents/config.json").write_text(json.dumps(
                {"worktree": {"dir": wt_dir}, "cleanup": {"xcode_derived_data": True}}))
            r = subprocess.run([sys.executable, str(SCRIPT), "derived-data", "--repo",
                                str(self.repo)], capture_output=True, text=True,
                               env=clean_env({"PA_DERIVED_DATA": str(self.dd)}))
            self.assertEqual(r.returncode, 2, (wt_dir, r.stderr))
            self.assertTrue(self.gone.exists())

    def test_a_missing_derived_data_root_is_silent(self):
        self.tmp2 = self.dd.parent / "none"
        (self.repo / ".poweragents/config.json").write_text(
            json.dumps({"cleanup": {"xcode_derived_data": True}}))
        r = subprocess.run([sys.executable, str(SCRIPT), "derived-data", "--repo",
                            str(self.repo)], capture_output=True, text=True,
                           env=clean_env({"PA_DERIVED_DATA": str(self.tmp2)}))
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)


class ControllerCleanUp(WaveCase):
    """wave.py clean_up after a landing, and no cleanup without one."""

    def setUp(self):
        super().setUp()
        (self.root / ".gitignore").write_text(
            ".claude/worktrees/\nlocal.env\nbuild/\nproduct/review/\n")
        self.config["cleanup"] = {"commands": [], "build_paths": ["build"]}
        self.write_config()
        self.add_prd(30)
        self.commit()
        self.wave("tick", env={"PA_SCHEDULE_ADAPTER": "fake"})
        self.wt = self.root / ".claude/worktrees/030"
        self.assertTrue(self.wt.exists())
        (self.wt / "build").mkdir()
        (self.wt / "build/a.o").write_text("o")
        (self.wt / "product/review").mkdir(parents=True)
        (self.wt / "product/review/new.md").write_text("from worktree")
        (self.wt / "product/review/same.md").write_text("from worktree")
        (self.root / "product/review").mkdir(parents=True)
        (self.root / "product/review/same.md").write_text("main copy")

    def test_a_landed_prd_keeps_its_artifacts_without_overwriting(self):
        self.land(30)
        self.set_fake_state({self.events("launched")[0]["session"]: "idle"})
        r = self.wave("tick", env={"PA_SCHEDULE_ADAPTER": "fake"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(self.wt.exists())
        self.assertEqual(self.git("branch", "--list", "prd/030-task").strip(), "")
        self.assertEqual((self.root / "product/review/new.md").read_text(), "from worktree")
        self.assertEqual((self.root / "product/review/same.md").read_text(), "main copy")
        reason = self.events("cleaned")[0].get("reason", "")
        self.assertIn("same.md", reason)

    def test_a_prd_that_did_not_land_is_not_cleaned(self):
        self.set_fake_state({self.events("launched")[0]["session"]: "idle"})
        self.wave("tick", env={"PA_SCHEDULE_ADAPTER": "fake"})
        self.assertTrue((self.wt / "build/a.o").exists())
        self.assertTrue((self.wt / "product/review/new.md").exists())
        self.assertFalse((self.root / "product/review/new.md").exists())
        self.assertNotEqual(self.git("branch", "--list", "prd/030-task").strip(), "")
        self.assertEqual(self.events("cleaned"), [])

    def test_a_failed_artifact_copy_keeps_the_worktree(self):
        self.config["cleanup"]["keep_dirs"] = ["../escape"]
        self.write_config()  # the controller reads the main checkout's config
        self.land(30)
        self.set_fake_state({self.events("launched")[0]["session"]: "idle"})
        self.wave("tick", env={"PA_SCHEDULE_ADAPTER": "fake"})
        self.assertTrue((self.wt / "product/review/new.md").exists())
        self.assertIn("artifacts not copied", self.events("cleaned")[0].get("reason", ""))

    def landed_tick(self):
        self.land(30)
        self.set_fake_state({self.events("launched")[0]["session"]: "idle"})
        r = self.wave("tick", env={"PA_SCHEDULE_ADAPTER": "fake"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_null_keep_dirs_means_the_default_list(self):
        self.config["cleanup"]["keep_dirs"] = None
        self.write_config()
        self.landed_tick()
        self.assertFalse(self.wt.exists())
        self.assertEqual((self.root / "product/review/new.md").read_text(), "from worktree")

    def test_a_non_list_keep_dirs_keeps_the_worktree_and_tells_the_owner(self):
        self.config["cleanup"]["keep_dirs"] = 5
        self.write_config()
        self.landed_tick()
        self.assertTrue((self.wt / "product/review/new.md").exists())
        self.assertEqual(len(self.events("cleaned")), 1)
        self.assertIn("needs the owner", self.events("cleaned")[0]["reason"])
        self.assertIn("NEEDS THE OWNER", (self.state / "inbox/030.md").read_text())

    def test_a_keep_dir_that_is_not_ignored_does_not_block_the_removal(self):
        self.config["cleanup"]["keep_dirs"] = ["notes"]
        self.write_config()
        (self.wt / "notes").mkdir()
        (self.wt / "notes/n.md").write_text("note")
        self.landed_tick()
        self.assertFalse(self.wt.exists(), self.events("cleaned"))
        self.assertEqual((self.root / "notes/n.md").read_text(), "note")

    def test_an_unexpected_error_still_ends_in_cleaned_with_a_note(self):
        class Runner(object):
            def archive(self, session):
                pass

        ctx = pa_wave.Ctx(self.root)
        with mock.patch.object(pa_wave.cleanup, "builds", side_effect=RuntimeError("boom")):
            notes = pa_wave.clean_up(ctx, Runner(), 30, {"worktree": str(self.wt),
                                                         "branch": "prd/030-task"})
        self.assertTrue(any("RuntimeError: boom" in n for n in notes), notes)
        self.assertTrue(self.wt.exists())
        self.assertTrue(any("needs the owner" in n for n in notes), notes)

    def test_a_nested_repository_keeps_the_worktree_with_a_note_naming_it(self):
        sub = self.wt / "product/review/sub"
        sub.mkdir(parents=True)
        git(sub, "init", "-q")
        (sub / "report.md").write_text("only here")
        self.landed_tick()
        self.assertEqual((sub / "report.md").read_text(), "only here")
        self.assertIn("product/review/sub", (self.state / "inbox/030.md").read_text())
        self.assertFalse((self.root / "product/review/new.md").exists())  # nothing moved

    def test_a_link_in_a_keep_dir_that_is_not_ignored_does_not_strand_the_worktree(self):
        self.config["cleanup"]["keep_dirs"] = ["notes"]
        self.write_config()
        (self.wt / "notes").mkdir()
        os.symlink("../a.txt", str(self.wt / "notes/link"))
        self.landed_tick()
        self.assertFalse(self.wt.exists(), self.events("cleaned"))
        self.assertEqual(os.readlink(str(self.root / "notes/link")), "../a.txt")

    def test_a_worktree_with_modified_tracked_files_moves_nothing(self):
        tracked = [l.split()[-1] for l in self.git("ls-files", cwd=self.wt).splitlines()][0]
        (self.wt / tracked).write_text("changed")
        self.landed_tick()
        self.assertTrue((self.wt / "product/review/new.md").exists())
        self.assertFalse((self.root / "product/review/new.md").exists())
        self.assertIn("modified tracked files", (self.state / "inbox/030.md").read_text())

    def test_an_unmerged_branch_is_kept_with_a_note(self):
        self.git("branch", "side", "prd/030-task")
        side = Path(self.tmp.name) / "side"
        self.git("worktree", "add", "-q", str(side), "side")
        (side / "x.txt").write_text("x")
        self.git("add", "x.txt", cwd=side)
        self.git("commit", "-q", "-m", "unmerged", cwd=side)

        class Runner(object):
            def archive(self, session):
                pass

        ctx = pa_wave.Ctx(self.root)
        notes = pa_wave.clean_up(ctx, Runner(), 30, {"worktree": str(side), "branch": "side"})
        self.assertFalse(side.exists())
        self.assertNotEqual(self.git("branch", "--list", "side").strip(), "")
        self.assertTrue(any("side kept" in n and "not merged" in n for n in notes), notes)


if __name__ == "__main__":
    unittest.main()
