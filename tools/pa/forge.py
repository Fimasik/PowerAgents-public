#!/usr/bin/env python3
"""Pull requests on the code forge, for landing mode `pr` and `wave.py promote`.

Interface (one adapter per forge, chosen by config `forge`: "gh" | "fake"):
  open_pr(branch, base, title, body) -> {number, url}
  find_pr(branch)                    -> {number, state, url, labels, head, base} of the newest pull
                                        request from this repository (never a fork) with that
                                        head branch, or None
  checks(number)                     -> "pass" | "fail" | "pending" | "none" (no CI)
  merge(number, head)                -> None; refused (ForgeError) unless the pull request's
                                        head is still `head`
  label(number, name)                -> None

Adapters:
  gh    GitHub CLI. Absent `gh` fails with one line.
  fake  records every call and keeps pull requests in <git common dir>/pa-waves/forge.json
        (tests edit `checks` and `state` there).

CLI (the executor opens its pull request with the first one):
  forge.py open-pr [--prd PATH] [--base BRANCH] [--branch BRANCH] [--title T] [--body-file F]
      default branch: the current one; base: landing.target of the main checkout's config
      (config.local.json included); title: the PRD's H1 + " (PRD-NNN)"; body: its Closure
      (`public: true` in the config: the H1 alone and an empty body)
  forge.py find-pr BRANCH | checks N | merge N HEAD_SHA | label N NAME

Stdlib only, Python >= 3.9.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


def _load_trace():
    """tools/pa/trace.py by its path: the stdlib has a `trace` module too."""
    import importlib.util
    path = Path(__file__).resolve().parent / "trace.py"
    spec = importlib.util.spec_from_file_location("pa_trace", str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


trace = _load_trace()

CONFIG = ".poweragents/config.json"
LOCAL = ".poweragents/config.local.json"


class ForgeError(Exception):
    pass


def run(cmd, cwd, stdin=None):
    try:
        proc = subprocess.run(cmd, cwd=str(cwd), input=stdin, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True)
    except OSError as exc:
        return 127, "", str(exc)
    return proc.returncode, proc.stdout, proc.stderr


def one_line(text):
    lines = [l for l in str(text).strip().splitlines() if l.strip()]
    return lines[-1][:200] if lines else "no output"


# ---------------------------------------------------------------- adapters

class GhForge(object):
    """GitHub through the `gh` CLI, run in the repository `root`."""

    def __init__(self, root):
        self.root = root
        self.gh = shutil.which("gh")

    def call(self, *args, stdin=None):
        if not self.gh:
            raise ForgeError("gh (GitHub CLI) is not on PATH; install it or set forge: fake")
        rc, out, err = run([self.gh] + list(args), self.root, stdin)
        return rc, out, err

    def ok(self, *args, stdin=None):
        rc, out, err = self.call(*args, stdin=stdin)
        if rc != 0:
            raise ForgeError("gh %s: %s" % (" ".join(args[:2]), one_line(err or out)))
        return out

    def open_pr(self, branch, base, title, body):
        out = self.ok("pr", "create", "--head", branch, "--base", base, "--title", title,
                      "--body-file", "-", stdin=body)
        m = re.search(r"/pull/([0-9]+)", out)
        if not m:
            raise ForgeError("gh pr create: no pull request URL in its output")
        return {"number": int(m.group(1)), "url": out.strip().splitlines()[-1]}

    def find_pr(self, branch):
        out = self.ok("pr", "list", "--head", branch, "--state", "all", "--limit", "20",
                      "--json", "number,state,url,labels,headRefOid,isCrossRepository,baseRefName,"
                      "mergeCommit")
        try:
            rows = json.loads(out or "[]")
        except ValueError:
            raise ForgeError("gh pr list: output is not JSON")
        # a fork can open a pull request from a branch of the same name: never ours
        rows = [r for r in rows if isinstance(r, dict) and r.get("isCrossRepository") is False]
        if not rows:
            return None
        row = max(rows, key=lambda r: r.get("number", 0))
        row["labels"] = [l.get("name") for l in row.get("labels") or [] if isinstance(l, dict)]
        row["head"] = row.get("headRefOid")
        row["base"] = row.get("baseRefName")
        merge = row.get("mergeCommit")  # a squash merge: the only commit that reaches the base
        row["merge_commit"] = merge.get("oid") if isinstance(merge, dict) else None
        return row

    def checks(self, number):
        rc, out, err = self.call("pr", "checks", str(number), "--json", "bucket")
        try:
            rows = json.loads(out) if out.strip() else None  # exit 8 = pending, JSON still out
        except ValueError:
            rows = None
        if rows is None:
            if "no checks" in (err + out).lower():
                return "none"
            raise ForgeError("gh pr checks: %s" % one_line(err or out))
        buckets = [r.get("bucket") for r in rows if isinstance(r, dict)]
        if not buckets:
            return "none"
        if any(b in ("fail", "cancel") for b in buckets):
            return "fail"
        if any(b == "pending" for b in buckets):
            return "pending"
        return "pass"

    def merge(self, number, head, subject=None):
        extra = ["--subject", subject] if subject else []  # default subject names the branch
        self.ok("pr", "merge", str(number), "--merge", "--match-head-commit", head, *extra)

    def label(self, number, name):
        self.ok("pr", "edit", str(number), "--add-label", name)


class FakeForge(object):
    """Test forge: pull requests and calls in one JSON file."""

    def __init__(self, path):
        self.path = Path(path)

    def load(self):
        if not self.path.exists():
            return {"prs": [], "calls": []}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, db):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(db, indent=1), encoding="utf-8")

    def record(self, op, **fields):
        db = self.load()
        db["calls"].append(dict(fields, op=op))
        self.save(db)
        return db

    def pr(self, db, number):
        for row in db["prs"]:
            if row["number"] == number:
                return row
        raise ForgeError("fake: no pull request #%d" % number)

    def open_pr(self, branch, base, title, body):
        db = self.record("open_pr", branch=branch, base=base, title=title)
        row = {"number": len(db["prs"]) + 1, "branch": branch, "base": base, "title": title,
               "body": body, "state": "OPEN", "checks": db.get("default_checks", "none"),
               "labels": []}
        row["url"] = "fake://pr/%d" % row["number"]
        db["prs"].append(row)
        self.save(db)
        return {"number": row["number"], "url": row["url"]}

    def find_pr(self, branch):
        db = self.record("find_pr", branch=branch)
        rows = [r for r in db["prs"] if r["branch"] == branch]
        return dict(rows[-1]) if rows else None

    def checks(self, number):
        db = self.record("checks", number=number)
        return self.pr(db, number).get("checks", "none")

    def merge(self, number, head, subject=None):
        db = self.record("merge", number=number, head=head, subject=subject)
        row = self.pr(db, number)
        if row.get("head") and row["head"] != head:
            raise ForgeError("fake: #%d head is %s, not %s" % (number, row["head"], head))
        row["state"] = "MERGED"
        self.save(db)

    def label(self, number, name):
        db = self.record("label", number=number, name=name)
        row = self.pr(db, number)
        row["labels"] = sorted(set(row.get("labels", []) + [name]))
        self.save(db)


# ---------------------------------------------------------------- selection

def find_root(start):
    """The nearest directory holding the config, walking up (no git needed)."""
    here = Path(start).resolve()
    for d in [here] + list(here.parents):
        if (d / CONFIG).is_file():
            return d
    return None


def git_common(root):
    rc, out, _ = run(["git", "rev-parse", "--git-common-dir"], root)
    if rc != 0:
        raise ForgeError("not inside a git repository")
    path = Path(out.strip())
    return path if path.is_absolute() else (Path(root) / path).resolve()


def load_config(root):
    cfg = {}
    for name in (CONFIG, LOCAL):
        path = Path(root) / name
        if path.is_file():
            try:
                cfg.update(json.loads(path.read_text(encoding="utf-8")))
            except ValueError as exc:
                raise ForgeError("%s is not valid JSON: %s" % (name, exc))
    return cfg


def main_checkout(cwd):
    """The main checkout (first `git worktree list` entry): where the local config lives."""
    rc, out, _ = run(["git", "worktree", "list", "--porcelain"], cwd)
    for line in out.splitlines() if rc == 0 else []:
        if line.startswith("worktree "):
            return Path(line[len("worktree "):])
    return None


def get(kind, root, state_dir=None):
    """The adapter named `kind` for the repository at `root`."""
    if kind == "gh":
        return GhForge(root)
    if kind == "fake":
        state = Path(state_dir) if state_dir else git_common(root) / "pa-waves"
        return FakeForge(state / "forge.json")
    raise ForgeError("unknown forge %r (gh | fake)" % kind)


def from_config(cwd):
    root = find_root(cwd)
    if root is None:
        raise ForgeError("no %s here or above" % CONFIG)
    return get(load_config(root).get("forge", "gh"), root), root


# ---------------------------------------------------------------- PR text

def section(text, heading):
    out, found = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            if found:
                break
            found = line.strip() == heading
            continue
        if found:
            out.append(line)
    return "\n".join(out).strip("\n") if found else None


def pr_text(prd_path, public=False):
    """(title, body) of a PRD's pull request: H1 + ' (PRD-NNN)', its Closure block; `public`:
    the H1 alone and an empty body (a Closure can name internal files)."""
    text = Path(prd_path).read_text(encoding="utf-8")
    m = re.search(r"(?m)^id:\s*PRD-([0-9]+)", text)
    if not m:
        raise ForgeError("%s has no `id: PRD-NNN`" % prd_path)
    head = next((l[2:].strip() for l in text.splitlines() if l.startswith("# ")), "PRD")
    if public:
        return head[:200], ""
    title = "%s (PRD-%s)" % (head[:200], m.group(1))
    return title, section(text, "## Closure") or "(no ## Closure section)"


# ---------------------------------------------------------------- CLI

def cmd_open_pr(args):
    forge, root = from_config(Path.cwd())
    branch = args.branch
    if not branch:
        rc, out, err = run(["git", "branch", "--show-current"], Path.cwd())
        branch = out.strip()
        if rc != 0 or not branch:
            raise ForgeError("no current branch; pass --branch")
    # a day branch is in the main checkout's config.local.json, which no worktree has
    main = main_checkout(Path.cwd()) or root
    base = args.base or (load_config(main).get("landing") or {}).get("target") or "main"
    try:
        public = trace.settings(Path.cwd())[1]
    except trace.TraceError as exc:
        raise ForgeError(str(exc))
    title, body = pr_text(args.prd, public) if args.prd else (args.title, "")
    if args.title:
        title = args.title
    if args.body_file:
        body = Path(args.body_file).read_text(encoding="utf-8")
    if not title:
        raise ForgeError("a title is needed: --prd or --title")
    found = forge.find_pr(branch)
    if found and str(found.get("state", "")).upper() == "OPEN":
        print(json.dumps({"number": found["number"], "url": found.get("url"), "existing": True}))
        return 0
    print(json.dumps(forge.open_pr(branch, base, title, body)))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="forge.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command")
    sub.required = True
    p = sub.add_parser("open-pr")
    for flag in ("--prd", "--base", "--branch", "--title", "--body-file"):
        p.add_argument(flag)
    p = sub.add_parser("find-pr")
    p.add_argument("branch")
    p = sub.add_parser("checks")
    p.add_argument("number", type=int)
    p = sub.add_parser("merge")
    p.add_argument("number", type=int)
    p.add_argument("head")
    p = sub.add_parser("label")
    p.add_argument("number", type=int)
    p.add_argument("name")
    args = parser.parse_args(argv)
    try:
        if args.command == "open-pr":
            return cmd_open_pr(args)
        forge, _ = from_config(Path.cwd())
        if args.command == "find-pr":
            print(json.dumps(forge.find_pr(args.branch)))
        elif args.command == "checks":
            print(forge.checks(args.number))
        elif args.command == "merge":
            forge.merge(args.number, args.head)
        else:
            forge.label(args.number, args.name)
        return 0
    except ForgeError as exc:
        print("forge: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
