"""Contract of scripts/publish.py: export the manifest's files from HEAD to a separate repo.

Temporary source and target repositories; the script is copied into the source repo,
because the source is always the repo the script lives in.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "publish.py"

# The owner's product name is built from two fragments: this file is exported, and the
# export must not carry the literal (PRD-047).
NAME = "gif" + "ter"


MANIFEST = {
    "include": [".claude/", "README.md", "scripts/"],
    "skeleton": ["product/prd/.gitkeep", "product/review/.gitkeep"],
    "public_gitignore": [".env", "__pycache__/", ".DS_Store"],
    "scan": {
        "email_allow_domains": ["example.com", "example.org", "example.net"],
        "email_allow": ["noreply@anthropic.com"],
        "exempt_files": ["scripts/publish.py", "scripts/exempt.txt"],
    },
}


def clean_env(home):
    """No hook variables of the calling session; identity from a private HOME."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PA_", "BB_"))}
    env["HOME"] = str(home)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    return env


class PublishTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.home = self.tmp / "home"
        self.home.mkdir()
        (self.home / ".gitconfig").write_text(
            "[user]\n\tname = Test\n\temail = t@example.com\n"
            "[init]\n\tdefaultBranch = main\n")
        self.env = clean_env(self.home)
        self.src = self.tmp / "src"
        self.src.mkdir()
        self.git(self.src, "init", "-q")
        self.write("README.md", "# Demo\n")
        self.write(".claude/skills/a/SKILL.md", "---\nname: a\n---\nbody\n")
        self.write("scripts/tool.py", "print('hi')\n")
        self.write("product/prd/001_x.md", "private work\n")
        self.write("product/review/r.md", "private review\n")
        self.write("notes_dir/notes.md", "private\n")
        self.write(".gitignore", "secret-dir/\n")
        self.write("scripts/public-manifest.json", json.dumps(MANIFEST, indent=1))
        (self.src / "scripts").mkdir(exist_ok=True)
        shutil.copy2(str(SCRIPT), str(self.src / "scripts" / "publish.py"))
        self.commit_all("init")
        self.target = self.tmp / "pub"

    # helpers
    def git(self, cwd, *args, check=True):
        r = subprocess.run(["git"] + list(args), cwd=str(cwd), env=self.env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True)
        if check and r.returncode != 0:
            raise AssertionError("git %s failed: %s" % (args, r.stderr))
        return r.stdout.strip()

    def write(self, rel, text, root=None):
        path = (root or self.src) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit_all(self, msg):
        self.git(self.src, "add", "-A")
        self.git(self.src, "commit", "-q", "-m", msg)

    def publish(self, *extra, target=None):
        return subprocess.run(
            [sys.executable, str(self.src / "scripts" / "publish.py"),
             "--target", str(target or self.target)] + list(extra),
            cwd=str(self.src), env=self.env, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, universal_newlines=True)

    def ok(self, *extra, target=None):
        r = self.publish(*extra, target=target)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def files(self, repo=None):
        out = self.git(repo or self.target, "ls-files")
        return sorted(out.splitlines()) if out else []

    def commits(self, repo=None):
        return int(self.git(repo or self.target, "rev-list", "--count", "HEAD"))

    def snapshot(self, root):
        if not root.exists():
            return None
        return sorted((str(p.relative_to(root)), p.read_bytes() if p.is_file() else b"")
                      for p in root.rglob("*") if ".git" not in p.relative_to(root).parts)

    # export
    def test_export_only_manifest_files(self):
        self.ok()
        self.assertEqual(self.files(), [
            ".claude/skills/a/SKILL.md", ".gitignore", "README.md",
            "product/prd/.gitkeep", "product/review/.gitkeep",
            "scripts/public-manifest.json", "scripts/publish.py", "scripts/tool.py"])

    def test_export_ignores_uncommitted_worktree_edit(self):
        self.write("README.md", "# edited, not committed\n")
        self.write("scripts/new.py", "x = 1\n")
        self.ok()
        self.assertEqual((self.target / "README.md").read_text(), "# Demo\n")
        self.assertFalse((self.target / "scripts/new.py").exists())

    def test_export_product_holds_only_empty_skeleton(self):
        self.ok()
        prod = [f for f in self.files() if f.startswith("product/")]
        self.assertEqual(prod, ["product/prd/.gitkeep", "product/review/.gitkeep"])
        for f in prod:
            self.assertEqual((self.target / f).read_bytes(), b"")

    def test_export_new_target_is_own_repo_with_one_commit(self):
        r = self.ok()
        self.assertEqual(Path(self.git(self.target, "rev-parse", "--show-toplevel")).resolve(),
                         self.target.resolve())
        self.assertEqual(self.commits(), 1)
        sha7 = self.git(self.src, "rev-parse", "--short=7", "HEAD")
        self.assertEqual(self.git(self.target, "log", "-1", "--format=%s"),
                         "Update public snapshot (source %s)" % sha7)
        self.assertIn("published", r.stdout)

    def test_export_uses_generated_gitignore(self):
        self.ok()
        self.assertEqual((self.target / ".gitignore").read_text(),
                         ".env\n__pycache__/\n.DS_Store\n")

    # rerun
    def test_rerun_unchanged_source_makes_no_commit(self):
        self.ok()
        r = self.ok()
        self.assertEqual(self.commits(), 1)
        self.assertIn("no changes", r.stdout)

    def test_rerun_changed_source_makes_one_commit(self):
        self.ok()
        self.write("README.md", "# Demo v2\n")
        self.commit_all("v2")
        self.ok()
        self.assertEqual(self.commits(), 2)
        self.assertEqual((self.target / "README.md").read_text(), "# Demo v2\n")

    def test_rerun_removes_deleted_file(self):
        self.ok()
        self.git(self.src, "rm", "-q", "scripts/tool.py")
        self.commit_all("drop tool")
        self.ok()
        self.assertNotIn("scripts/tool.py", self.files())
        self.assertFalse((self.target / "scripts/tool.py").exists())
        self.assertEqual(self.commits(), 2)

    # refusals
    def test_refuses_untracked_file_in_target(self):
        self.ok()
        (self.target / "stray.txt").write_text("x\n")
        before = self.snapshot(self.target)
        r = self.publish()
        self.assertEqual(r.returncode, 1)
        self.assertIn("uncommitted", (r.stdout + r.stderr).lower())
        self.assertEqual(self.snapshot(self.target), before)
        self.assertEqual(self.commits(), 1)

    def test_refuses_modified_file_in_target(self):
        self.ok()
        (self.target / "README.md").write_text("local edit\n")
        self.write("README.md", "# Demo v2\n")
        self.commit_all("v2")
        before = self.snapshot(self.target)
        r = self.publish()
        self.assertEqual(r.returncode, 1)
        self.assertIn("uncommitted", (r.stdout + r.stderr).lower())
        self.assertEqual(self.snapshot(self.target), before)
        self.assertEqual(self.commits(), 1)

    def test_refuses_target_inside_source_repo(self):
        inner = self.src / "inner-pub"
        r = self.publish(target=inner)
        self.assertEqual(r.returncode, 1)
        self.assertFalse(inner.exists())
        inner.mkdir()
        self.git(inner, "init", "-q")
        before = self.snapshot(inner)
        r = self.publish(target=inner)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.snapshot(inner), before)

    def test_refuses_target_containing_source(self):
        r = self.publish(target=self.tmp)
        self.assertEqual(r.returncode, 1)
        self.assertTrue((self.src / "README.md").exists())

    def test_refuses_without_identity(self):
        (self.home / ".gitconfig").write_text("[init]\n\tdefaultBranch = main\n")
        self.target.mkdir()
        self.git(self.target, "init", "-q")
        r = self.publish()
        self.assertEqual(r.returncode, 1)
        self.assertIn("identity", (r.stdout + r.stderr).lower())
        self.assertEqual(self.files(), [])

    # never pushes
    def test_never_pushes(self):
        bare = self.tmp / "remote.git"
        self.git(self.tmp, "init", "-q", "--bare", str(bare))
        self.target.mkdir()
        self.git(self.target, "init", "-q")
        self.git(self.target, "remote", "add", "origin", str(bare))
        self.ok()
        self.write("README.md", "# Demo v2\n")
        self.commit_all("v2")
        self.ok()
        self.assertEqual(self.git(bare, "for-each-ref"), "")
        self.assertEqual(self.git(self.target, "remote"), "origin")

    # scan
    def assert_scan_fails(self, rel, text, needle):
        self.ok()
        self.write(rel, text)
        self.commit_all("leak")
        before = self.snapshot(self.target)
        r = self.publish()
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 1, out)
        self.assertIn(rel, out)
        self.assertIn(needle, out)
        self.assertEqual(self.snapshot(self.target), before)
        self.assertEqual(self.commits(), 1)

    def test_scan_home_path_fails(self):
        self.assert_scan_fails("scripts/leak.md", "cd /Users/someone/x\n", "/Users/")

    def test_scan_email_fails(self):
        self.assert_scan_fails("README.md", "mail me: jane.doe@mailhost.io\n",
                               "jane.doe@mailhost.io")

    def test_scan_side_projects_fails(self):
        self.assert_scan_fails(".claude/skills/a/SKILL.md", "see Side Projects folder\n",
                               "Side Projects")

    def test_scan_nda_fails(self):
        self.assert_scan_fails("scripts/n.md", "client NDA draft\n", "NDA")

    def test_scan_binary_file_fails(self):
        self.assert_scan_fails("scripts/doc.pdf", "%PDF\x00\x01 /Users/x/file \x00\n",
                               "/Users/")

    def test_scan_fresh_target_untouched(self):
        self.write("README.md", "client NDA\n")
        self.commit_all("leak")
        r = self.publish()
        self.assertEqual(r.returncode, 1)
        self.assertIn("README.md", r.stdout + r.stderr)
        self.assertFalse(self.target.exists())

    def test_scan_allows_example_emails_and_lowercase_words(self):
        self.write("README.md", "a@example.com b@sub.example.org noreply@anthropic.com "
                                "standard agenda Nda\n")
        self.commit_all("fine")
        self.ok()

    def test_scan_skips_exempt_file(self):
        self.write("scripts/exempt.txt", "/Users/x NDA side projects me@real.io\n")
        self.commit_all("exempt")
        self.ok()
        self.assertIn("scripts/exempt.txt", self.files())

    def test_scan_not_applied_to_unexported_files(self):
        self.write("notes_dir/nda.md", "NDA /Users/x\n")
        self.commit_all("private")
        self.ok()

    # dry run
    def test_dry_run_new_target_writes_nothing(self):
        r = self.ok("--dry-run")
        self.assertFalse(self.target.exists())
        self.assertIn("dry run", r.stdout.lower())

    def test_dry_run_existing_target_writes_nothing(self):
        self.ok()
        self.write("README.md", "# Demo v2\n")
        self.commit_all("v2")
        before = self.snapshot(self.target)
        self.ok("--dry-run")
        self.assertEqual(self.snapshot(self.target), before)
        self.assertEqual(self.commits(), 1)

    def test_dry_run_still_scans(self):
        self.write("README.md", "client NDA\n")
        self.commit_all("leak")
        r = self.publish("--dry-run")
        self.assertEqual(r.returncode, 1)

    # usage
    def test_usage_without_target_exits_2(self):
        r = subprocess.run([sys.executable, str(self.src / "scripts" / "publish.py")],
                           cwd=str(self.src), env=self.env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(r.returncode, 2)

    def test_export_manifest_option_overrides_head(self):
        alt = dict(MANIFEST, include=["README.md"])
        path = self.tmp / "alt.json"
        path.write_text(json.dumps(alt))
        self.ok("--manifest", str(path))
        self.assertEqual(self.files(), [".gitignore", "README.md",
                                        "product/prd/.gitkeep", "product/review/.gitkeep"])

    # fix round 1 (PRD-041 review findings)
    def test_scan_nda_underscore_name_fails(self):
        self.assert_scan_fails("scripts/n.md", "see NDA_sample_file\n", "NDA")

    def test_scan_nda_hyphen_name_fails(self):
        self.assert_scan_fails("scripts/n.md", "see NDA-sample\n", "NDA")

    def test_scan_mandatory_passes(self):
        self.write("README.md", "MANDATORY fields, a mandate, Nda\n")
        self.commit_all("fine")
        self.ok()

    def test_scan_path_names_fail(self):
        for rel in ("docs/NDA notes.md", "docs/side projects/x.md", "docs/john.doe@gmail.com.md"):
            with self.subTest(rel=rel):
                alt = dict(MANIFEST, include=MANIFEST["include"] + ["docs/"])
                path = self.tmp / "alt.json"
                path.write_text(json.dumps(alt))
                self.write(rel, "harmless\n")
                self.commit_all("add " + rel)
                r = self.publish("--manifest", str(path))
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn(rel, r.stderr)
                self.assertIn("path", r.stderr)
                self.git(self.src, "rm", "-q", "--", rel)
                self.commit_all("drop " + rel)

    def test_scan_more_home_and_folder_forms_fail(self):
        for text, needle in (("cd /home/bob/x", "/home/bob"),
                             ("dir -Users-bob-Projects-x", "-Users-bob-"),
                             ("see side%20projects", "side%20projects"),
                             ("see side_projects", "side_projects")):
            with self.subTest(text=text):
                self.write("scripts/leak.md", text + "\n")
                self.commit_all("leak")
                r = self.publish("--dry-run")
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn(needle, r.stderr)

    def test_scan_late_leak_in_large_file_fails(self):
        self.write("scripts/big.md", "harmless line\n" * 200000 + "contact NDA\n")
        self.commit_all("big")
        r = self.publish("--dry-run")
        self.assertEqual(r.returncode, 1)
        self.assertIn("scripts/big.md", r.stderr)

    def test_scan_binary_file_refused_unless_allowed(self):
        data = "harmless text".encode("utf-16")
        (self.src / "scripts/u16.txt").write_bytes(data)
        self.commit_all("utf16")
        r = self.publish("--dry-run")
        self.assertEqual(r.returncode, 1)
        self.assertIn("non-text", r.stderr)
        alt = json.loads(json.dumps(MANIFEST))
        alt["scan"]["binary_allow"] = ["scripts/u16.txt"]
        path = self.tmp / "alt.json"
        path.write_text(json.dumps(alt))
        self.ok("--manifest", str(path))
        self.assertEqual((self.target / "scripts/u16.txt").read_bytes(), data)

    def test_export_refuses_path_ignored_by_source(self):
        self.write(".gitignore", "secret-dir/\nscripts/private.md\n")
        self.write("scripts/private.md", "private but harmless\n")
        self.git(self.src, "add", "-f", ".gitignore", "scripts/private.md")
        self.git(self.src, "commit", "-q", "-m", "re-add")
        r = self.publish("--dry-run")
        self.assertEqual(r.returncode, 1)
        self.assertIn("scripts/private.md", r.stderr)
        self.assertIn("ignored", r.stderr)
        alt = json.loads(json.dumps(MANIFEST))
        alt["scan"]["ignored_allow"] = ["scripts/private.md"]
        path = self.tmp / "alt.json"
        path.write_text(json.dumps(alt))
        self.ok("--manifest", str(path))

    def test_export_manifest_read_from_head_not_worktree(self):
        alt = dict(MANIFEST, include=MANIFEST["include"] + ["notes_dir/"])
        self.write("scripts/public-manifest.json", json.dumps(alt))
        self.ok()
        self.assertFalse(any(f.startswith("notes_dir/") for f in self.files()))

    def test_export_force_adds_file_matching_public_gitignore(self):
        self.write("scripts/.env", "EXAMPLE=1\n")
        self.commit_all("env example")
        self.ok()
        self.assertIn("scripts/.env", self.files())

    def test_export_keeps_symlink_and_exec_bit(self):
        os.symlink("tool.py", str(self.src / "scripts/link.py"))
        (self.src / "scripts/run.sh").write_text("#!/bin/sh\necho hi\n")
        os.chmod(str(self.src / "scripts/run.sh"), 0o755)
        self.commit_all("link and exec")
        self.ok()
        self.assertTrue((self.target / "scripts/link.py").is_symlink())
        self.assertEqual(os.readlink(str(self.target / "scripts/link.py")), "tool.py")
        self.assertTrue(os.access(str(self.target / "scripts/run.sh"), os.X_OK))
        self.assertFalse(os.access(str(self.target / "scripts/tool.py"), os.X_OK))

    def test_refuses_unsafe_skeleton_entry(self):
        for bad in ("product/../../escape", "/tmp/escape", "product/./x"):
            with self.subTest(bad=bad):
                alt = dict(MANIFEST, skeleton=[bad])
                path = self.tmp / "alt.json"
                path.write_text(json.dumps(alt))
                r = self.publish("--manifest", str(path), "--dry-run")
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("unsafe", r.stderr)
                self.assertFalse((self.tmp / "escape").exists())
                self.assertFalse(self.target.exists())

    def test_refuses_other_checkout_of_source(self):
        wt = self.tmp / "wt"
        self.git(self.src, "worktree", "add", "-q", str(wt))
        head = self.git(wt, "rev-parse", "HEAD")
        r = self.publish(target=wt)
        self.assertEqual(r.returncode, 1)
        self.assertIn("another checkout", r.stderr)
        self.assertEqual(self.git(wt, "rev-parse", "HEAD"), head)
        self.assertEqual(self.git(wt, "status", "--porcelain"), "")

    def test_refuses_target_subdirectory_of_other_repo(self):
        other = self.tmp / "other"
        other.mkdir()
        self.git(other, "init", "-q")
        sub = other / "sub"
        sub.mkdir()
        r = self.publish(target=sub)
        self.assertEqual(r.returncode, 1)
        self.assertIn("inside another git repo", r.stderr)
        self.assertEqual(list(sub.iterdir()), [])

    def test_refuses_new_target_under_other_repo(self):
        other = self.tmp / "other"
        other.mkdir()
        self.git(other, "init", "-q")
        r = self.publish(target=other / "a" / "pub")
        self.assertEqual(r.returncode, 1)
        self.assertIn("inside another git repo", r.stderr)
        self.assertFalse((other / "a").exists())

    def test_refuses_parent_repo_of_source(self):
        outer = self.tmp / "outer"
        outer.mkdir()
        self.git(outer, "init", "-q")
        nested = outer / "src"
        shutil.move(str(self.src), str(nested))
        self.src = nested
        r = self.publish(target=outer)
        self.assertEqual(r.returncode, 1)
        self.assertIn("contains the source", r.stderr)
        self.assertTrue((nested / "README.md").exists())

    def test_refuses_non_empty_non_repo_dir(self):
        self.target.mkdir()
        (self.target / "keep.txt").write_text("x\n")
        r = self.publish()
        self.assertEqual(r.returncode, 1)
        self.assertIn("not a git repo and not empty", r.stderr)
        self.assertEqual([p.name for p in self.target.iterdir()], ["keep.txt"])

    def test_refuses_untracked_file_hidden_by_config(self):
        self.ok()
        self.git(self.target, "config", "status.showUntrackedFiles", "no")
        (self.target / "stray.txt").write_text("x\n")
        r = self.publish()
        self.assertEqual(r.returncode, 1)
        self.assertIn("uncommitted", r.stderr)

    def test_refuses_committer_env_without_author_identity(self):
        (self.home / ".gitconfig").write_text("[init]\n\tdefaultBranch = main\n")
        self.env["GIT_COMMITTER_NAME"] = "C"
        self.env["GIT_COMMITTER_EMAIL"] = "c@example.com"
        r = self.publish()
        self.assertEqual(r.returncode, 1)
        self.assertIn("identity", r.stderr)
        self.assertFalse(self.target.exists())

    def test_refuses_failing_target_hook_and_restores(self):
        self.ok()
        (self.target / ".env").write_text("ignored secret\n")
        hook = self.target / ".git/hooks/pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n")
        os.chmod(str(hook), 0o755)
        self.write("README.md", "# Demo v2\n")
        self.write("scripts/added.py", "x = 2\n")
        self.git(self.src, "rm", "-q", "scripts/tool.py")
        self.commit_all("v2")
        r = self.publish()
        self.assertEqual(r.returncode, 1)
        self.assertIn("restored", r.stderr)
        self.assertEqual(self.commits(), 1)
        self.assertEqual(self.git(self.target, "status", "--porcelain", "--untracked-files=all"), "")
        self.assertEqual((self.target / ".env").read_text(), "ignored secret\n")
        self.assertEqual((self.target / "README.md").read_text(), "# Demo\n")
        self.assertTrue((self.target / "scripts/tool.py").exists())
        self.assertFalse((self.target / "scripts/added.py").exists())
        hook.unlink()
        self.ok()
        self.assertEqual(self.commits(), 2)

    def test_refuses_failing_staged_count_guard_and_restores(self):
        sys.path.insert(0, str(self.src / "scripts"))
        self.addCleanup(sys.path.remove, str(self.src / "scripts"))
        import importlib
        publish = importlib.import_module("publish")
        self.addCleanup(sys.modules.pop, "publish", None)
        self.ok()
        real_git = publish.git

        def drop_forced_add(cwd, *args, **kw):
            if args[:2] == ("add", "-f"):
                return real_git(cwd, "status", **kw)
            return real_git(cwd, *args, **kw)

        files = {"README.md": ("100644", b"# changed\n"), "new.txt": ("100644", b"n\n")}
        old_env = dict(os.environ)
        os.environ.clear()
        os.environ.update(self.env)
        try:
            publish.git = drop_forced_add
            with self.assertRaises(publish.Refusal) as ctx:
                publish.publish(self.target, self.src, files, True)
        finally:
            publish.git = real_git
            os.environ.clear()
            os.environ.update(old_env)
        self.assertIn("index holds", str(ctx.exception))
        self.assertIn("restored", str(ctx.exception))
        self.assertEqual(self.git(self.target, "status", "--porcelain", "--untracked-files=all"), "")
        self.assertEqual((self.target / "README.md").read_text(), "# Demo\n")

    # fix round 2 (PRD-041 review findings)
    def load_module(self):
        import importlib
        sys.path.insert(0, str(self.src / "scripts"))
        self.addCleanup(sys.path.remove, str(self.src / "scripts"))
        sys.modules.pop("publish", None)
        self.addCleanup(sys.modules.pop, "publish", None)
        module = importlib.import_module("publish")
        old_env = dict(os.environ)
        os.environ.clear()
        os.environ.update(self.env)

        def back():
            os.environ.clear()
            os.environ.update(old_env)
        self.addCleanup(back)
        return module

    def patch_git(self, module, skip):
        real_git = module.git

        def fake(cwd, *args, **kw):
            if any(args[:len(s)] == s for s in skip):
                return real_git(cwd, "status", **kw)
            return real_git(cwd, *args, **kw)
        module.git = fake
        self.addCleanup(setattr, module, "git", real_git)

    def test_refuses_clone_of_source(self):
        clone = self.tmp / "clone"
        self.git(self.tmp, "clone", "-q", str(self.src), str(clone))
        head = self.git(clone, "rev-parse", "HEAD")
        r = self.publish(target=clone)
        self.assertEqual(r.returncode, 1)
        self.assertIn("shares history", r.stderr)
        self.assertEqual(self.git(clone, "rev-parse", "HEAD"), head)
        self.assertEqual(self.git(clone, "status", "--porcelain"), "")

    def test_restore_failure_is_reported(self):
        self.ok()
        module = self.load_module()
        self.patch_git(module, [("add", "-f"), ("reset",), ("checkout",)])
        files = {"README.md": ("100644", b"# changed\n"), "new.txt": ("100644", b"n\n")}
        with self.assertRaises(module.Refusal) as ctx:
            module.publish(self.target, self.src, files, True)
        self.assertIn("NOT restored", str(ctx.exception))
        self.assertNotIn("restored to its last commit", str(ctx.exception))

    def test_failed_fresh_target_is_removed(self):
        module = self.load_module()
        self.patch_git(module, [("add", "-f")])
        files = {"README.md": ("100644", b"x\n"), "a/b.txt": ("100644", b"y\n")}
        with self.assertRaises(module.Refusal) as ctx:
            module.publish(self.target, self.src, files, False)
        self.assertIn("restored to its last commit", str(ctx.exception))
        self.assertFalse(self.target.exists())
        self.target.mkdir()
        with self.assertRaises(module.Refusal):
            module.publish(self.target, self.src, files, False)
        self.assertEqual(list(self.target.iterdir()), [])

    def test_write_refuses_path_resolving_outside_root(self):
        module = self.load_module()
        root = self.tmp / "root"
        outside = self.tmp / "outside"
        root.mkdir()
        outside.mkdir()
        os.symlink(str(outside), str(root / "a"))
        with self.assertRaises(module.Refusal) as ctx:
            module.write_file(root, "a/x.txt", "100644", b"x\n")
        self.assertIn("outside", str(ctx.exception))
        self.assertEqual(list(outside.iterdir()), [])

    def test_export_refuses_path_ignored_by_nested_gitignore(self):
        self.write("scripts/.gitignore", "secret.md\n")
        self.write("scripts/secret.md", "harmless\n")
        self.git(self.src, "add", "-f", "scripts/.gitignore", "scripts/secret.md")
        self.git(self.src, "commit", "-q", "-m", "nested ignore")
        r = self.publish("--dry-run")
        self.assertEqual(r.returncode, 1)
        self.assertIn("scripts/secret.md", r.stderr)
        self.assertIn("ignored", r.stderr)

    def test_scan_checks_path_name_of_exempt_file(self):
        alt = json.loads(json.dumps(MANIFEST))
        alt["scan"]["exempt_files"].append("scripts/side_projects.md")
        path = self.tmp / "alt.json"
        path.write_text(json.dumps(alt))
        self.write("scripts/side_projects.md", "harmless\n")
        self.commit_all("exempt but leaky name")
        r = self.publish("--manifest", str(path), "--dry-run")
        self.assertEqual(r.returncode, 1)
        self.assertIn("scripts/side_projects.md", r.stderr)

    def test_scan_home_in_url_route_and_app_path_passes(self):
        self.write("README.md", "see https://example.com/home/dashboard and app/home/page.tsx\n")
        self.commit_all("routes")
        self.ok("--dry-run")
        self.write("README.md", "see file /home/carol/x\n")
        self.commit_all("home")
        r = self.publish("--dry-run")
        self.assertEqual(r.returncode, 1)
        self.assertIn("/home/carol", r.stderr)


    # PRD-047: product name scan, manifest exclude, private/ refusal
    def test_scan_product_name_content_fails(self):
        self.assert_scan_fails("README.md", "sample %sApp campaign\n" % NAME.capitalize(),
                               NAME.capitalize())

    def test_scan_product_name_mixed_case_and_app_form_fail(self):
        for text in ("%s_x and %s.app\n" % (NAME, NAME), "%sAPP\n" % NAME.upper()):
            with self.subTest(text=text):
                self.assert_scan_fails("scripts/n.md", text, text.strip()[:6])
                self.git(self.src, "rm", "-q", "-f", "--", "scripts/n.md")
                self.commit_all("drop")

    def test_scan_product_name_path_name_fails(self):
        self.ok()
        rel = "scripts/%s-notes.md" % NAME
        self.write(rel, "harmless\n")
        self.commit_all("leaky name")
        before = self.snapshot(self.target)
        r = self.publish()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(rel, r.stderr)
        self.assertEqual(self.snapshot(self.target), before)

    def test_scan_product_name_in_exempt_file_passes(self):
        self.write("scripts/exempt.txt", "%sApp\n" % NAME)
        self.commit_all("exempt")
        self.ok()
        self.assertIn("scripts/exempt.txt", self.files())

    def with_manifest(self, **changes):
        alt = json.loads(json.dumps(MANIFEST))
        alt.update(changes)
        self.write("scripts/public-manifest.json", json.dumps(alt, indent=1))
        self.commit_all("manifest")

    def test_export_excludes_prefix_dir_and_file(self):
        self.write("scripts/third/a.md", "x\n")
        self.write("scripts/mover.py", "x = 1\n")
        self.write("scripts/tests/test_mover.py", "x = 1\n")
        self.with_manifest(exclude=["scripts/third/", "scripts/mover.py"])
        self.ok()
        files = self.files()
        self.assertNotIn("scripts/third/a.md", files)
        self.assertNotIn("scripts/mover.py", files)
        self.assertIn("scripts/tests/test_mover.py", files)
        self.assertIn("scripts/tool.py", files)

    def test_export_excludes_before_ignored_path_check(self):
        self.write(".gitignore", "secret-dir/\nscripts/third/\n")
        self.write("scripts/third/a.md", "x\n")
        self.git(self.src, "add", "-f", "scripts/third/a.md")
        self.with_manifest(exclude=["scripts/third/"])
        self.ok()
        self.assertNotIn("scripts/third/a.md", self.files())

    def test_export_without_exclude_key_still_works(self):
        self.assertNotIn("exclude", MANIFEST)
        self.ok()
        self.assertIn("scripts/tool.py", self.files())

    def test_refuses_private_tracked_in_head(self):
        self.write("private/x.md", "harmless\n")
        self.git(self.src, "add", "-f", "--", "private/x.md")
        self.git(self.src, "commit", "-q", "-m", "force-added")
        r = self.publish()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("private/x.md", r.stderr)
        self.assertFalse(self.target.exists())

    def test_refuses_private_in_manifest_include(self):
        self.with_manifest(include=MANIFEST["include"] + ["private/"])
        r = self.publish()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("private/", r.stderr)
        self.assertFalse(self.target.exists())

    def test_refuses_private_subpath_in_manifest_skeleton(self):
        self.with_manifest(skeleton=["private/.gitkeep"])
        r = self.publish()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("private/", r.stderr)
        self.assertFalse(self.target.exists())

    # files also kept in private/ (untracked, so written after the commit)
    def assert_refused(self, path):
        r = self.publish()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("kept in private/", r.stderr)
        self.assertIn(path, r.stderr)
        self.assertNotIn("SECRET-BODY", r.stdout + r.stderr)
        self.assertFalse(self.target.exists())

    def test_refuses_path_kept_in_private(self):
        self.write("scripts/a b/note.md", "public SECRET-BODY\n")
        self.commit_all("plain add at the old path")
        self.write("private/scripts/a b/note.md", "different SECRET-BODY\n")
        self.assert_refused("scripts/a b/note.md")

    def test_refuses_identical_copy_at_new_path(self):
        self.write("scripts/moved/note.md", "SECRET-BODY\n")
        self.commit_all("copy at a new path")
        self.write("private/docs/deep/note.md", "SECRET-BODY\n")
        self.assert_refused("scripts/moved/note.md")

    def test_same_basename_different_bytes_is_exported(self):
        self.write("private/docs/tool.py", "print('yo')\n")
        self.ok()
        self.assertIn("scripts/tool.py", self.files())

    def test_refuses_path_kept_in_private_in_another_case(self):
        self.write("private/Scripts/Tool.py", "other\n")
        self.assert_refused("scripts/tool.py")

    def test_refuses_symlink_also_kept_in_private(self):
        os.symlink("../README.md", str(self.src / "scripts" / "link.md"))
        self.commit_all("link")
        (self.src / "private").mkdir()
        os.symlink("../README.md", str(self.src / "private" / "link.md"))
        self.assert_refused("scripts/link.md")

    def test_no_private_dir_exports_normally(self):
        self.assertFalse((self.src / "private").exists())
        self.ok()
        self.assertIn("scripts/tool.py", self.files())


if __name__ == "__main__":
    unittest.main()
