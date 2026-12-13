#!/usr/bin/env python3
"""Trace modes and the local PRD-to-commit journal: the one place for the mode facts.

Settings (.poweragents/config.json; a linked worktree without one reads the main checkout's):
  trace   local | visible    absent = visible. local: no framework file is tracked, every
                             framework path is in <git common dir>/info/exclude
  public  true | false       absent = false. true: no commit subject or PR title names a PRD

Journal: <git common dir>/pa-trace/journal.jsonl, append-only, never inside a work tree.
  One row per commit: {"prd": N, "sha": <full>, "subject": ..., "src": SRC, "at": <iso>},
  SRC = executor | controller | ship | promote | pr. wave, promote and replay find a PRD's
  commits by the `(PRD-N)` tag or, failing that, by this journal.

Commands (run anywhere inside the repository):
  info                          JSON: trace, public, main checkout, PRD dir
  tag N                         " (PRD-NNN)" for a commit subject, or nothing when public
  record --prd N --range A..B [--src SRC] [--landed]
                                journal the commits of A..B (already journalled: skipped).
                                Refused (exit 2) when a commit is already on the landing
                                target (local or origin/): rebase-then-record uses the base
                                the rebase used; --landed records a landing (before..after)
                                and marks superseded, one row per recorded commit, the PRD's
                                lost rows of the same patch or subject; the rest stay lost
  commits N [--ref REF]         the journalled commits of PRD N reachable from REF (HEAD)
  which REV [--base B]          PRD ids of REV's commit, or of B..REV: tag first, then journal
  audit                         PRDs with journal rows no local branch reaches and no row of
                                the same patch succeeds (a rebase or an amend not journalled
                                again): repair with `rejournal`, `record` or `supersede`
  rejournal --range A..B        journal the unjournalled commits of A..B whose patch equals a
                                journalled commit's (after a rebase or a cherry-pick), or whose
                                subject equals the lost rows of exactly one PRD (an amend);
                                only the rows they match, one per commit, are marked
                                superseded (<git common dir>/pa-trace/superseded.jsonl). A
                                subject that lost rows of two or more PRDs hold is not
                                assigned: exit 1, name it with `record`
  supersede --prd N --sha S     the owner's acknowledgement that the work of one lost row of
                                PRD N (S: its sha or a unique prefix) is gone or replaced

Repair in public mode, where the journal is the only link: `record --prd N --range A..B`
names a PRD's commits by hand; `rejournal --range <to>..<target>` after `git rebase <to>`.

Exit codes: 0 ok, 1 rejournal left an ambiguous subject unassigned, 2 bad input (a value
outside the enum, no repository, a bad range, no such journal row).
Stdlib only, Python >= 3.9. Imports nothing from the other tools (they import this file).
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

CONFIG = ".poweragents/config.json"
DEFAULT_PRD_DIR = "product/prd"
TRACES = ("local", "visible")
SOURCES = ("executor", "controller", "ship", "promote", "pr")
JOURNAL = Path("pa-trace") / "journal.jsonl"
SUPERSEDED = Path("pa-trace") / "superseded.jsonl"  # rows a landing or a re-record replaced
LOCAL_CONFIG = ".poweragents/config.local.json"
TAG = re.compile(r"\(PRD-([0-9]+)\)(?:\s*\(#[0-9]+\))?\s*$")


class TraceError(Exception):
    def __init__(self, message, code=2):
        Exception.__init__(self, message)
        self.code = code


def _git(cwd, *args):
    try:
        proc = subprocess.run(["git"] + list(args), cwd=str(cwd), stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, universal_newlines=True)
    except OSError:
        return None
    return proc.stdout.strip() if proc.returncode == 0 else None


def git_common(root):
    out = _git(root, "rev-parse", "--git-common-dir")
    if out is None:
        raise TraceError("not inside a git repository: %s" % root)
    path = Path(out)
    return (path if path.is_absolute() else Path(root) / path).resolve()


def main_checkout(root):
    """The first entry of `git worktree list`; `root` itself outside git."""
    out = _git(root, "worktree", "list", "--porcelain") or ""
    for line in out.splitlines():
        if line.startswith("worktree "):
            return Path(line[len("worktree "):])
    return Path(root)


def config_file(root):
    """root's config, else the main checkout's (a linked worktree of a local project)."""
    own = Path(root) / CONFIG
    if own.is_file():
        return own
    main = main_checkout(root) / CONFIG
    return main if main.is_file() else None


def read_config(root):
    path = config_file(root)
    if path is None:
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise TraceError("%s: %s" % (path, exc))
    if not isinstance(data, dict):
        raise TraceError("%s: not a JSON object" % path)
    return data


def check(data, where=CONFIG):
    """(trace, public) of a config dict; TraceError for a value outside the enum."""
    trace = data.get("trace", "visible")
    public = data.get("public", False)
    if trace not in TRACES:
        raise TraceError("%s: trace must be \"local\" or \"visible\", not %r" % (where, trace))
    if not isinstance(public, bool):
        raise TraceError("%s: public must be true or false, not %r" % (where, public))
    return trace, public


def settings(root):
    """(trace, public); absent keys mean ("visible", False)."""
    return check(read_config(root), str(config_file(root) or CONFIG))


def prd_dir(root):
    """Absolute PRD directory: the main checkout's in local mode (a worktree has none)."""
    data = read_config(root)
    trace, _ = check(data)
    rel = data.get("prd_dir") if isinstance(data.get("prd_dir"), str) else DEFAULT_PRD_DIR
    rel = rel.strip().rstrip("/") or DEFAULT_PRD_DIR
    while rel.startswith("./"):
        rel = rel[2:]
    if Path(rel).is_absolute():
        return Path(rel)
    base = main_checkout(root) if trace == "local" else Path(root)
    return base / rel


def tag(num, root):
    """" (PRD-NNN)" for a commit subject or PR title; "" when the project is public."""
    return "" if settings(root)[1] else " (PRD-%03d)" % int(num)


# ---------------------------------------------------------------- journal

def journal_path(common):
    return Path(common) / JOURNAL


def rows(common):
    path = journal_path(common)
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue  # a torn last line of a crashed writer
        if isinstance(row, dict) and row.get("sha") and isinstance(row.get("prd"), int):
            out.append(row)
    return out


def superseded(common):
    """Shas whose journal row was replaced: in-flight rows a landing left behind, or rows a
    re-record (`record --landed`, `rejournal`) replaced; they never count as lost."""
    path = Path(common) / SUPERSEDED
    if not path.is_file():
        return set()
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("sha"):
            out.add(row["sha"])
    return out


def mark_superseded(common, prd, shas, why):
    """Append a superseded row per sha not marked yet; the number marked."""
    done = superseded(common)
    shas = [s for s in dict.fromkeys(shas) if s not in done]
    if shas:
        path = Path(common) / SUPERSEDED
        path.parent.mkdir(parents=True, exist_ok=True)
        at = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        with open(str(path), "a", encoding="utf-8") as fh:
            for sha in shas:
                fh.write(json.dumps({"prd": int(prd), "sha": sha, "why": why, "at": at}) + "\n")
    return len(shas)


def supersede_lost(root, prd, refs=None, why="landed"):
    """Mark the rows of `prd` that no ref in `refs` (default: the landing target) reaches as
    superseded; the number marked. Callers first make sure no lost row is left unmatched
    (`unmatched_lost`): this marks every row off the refs."""
    common = git_common(root)
    refs = target_refs(root) if refs is None else refs
    shas = [r["sha"] for r in rows(common) if r["prd"] == int(prd)
            and not any(reachable(root, r["sha"], f) for f in refs)]
    return mark_superseded(common, prd, shas, why)


def supersede_row(root, prd, sha):
    """The owner's acknowledgement of one journal row of `prd` (full sha or a unique
    prefix): its work is gone or replaced. The full sha."""
    common = git_common(root)
    sha = (sha or "").strip().lower()
    found = sorted(set(r["sha"] for r in rows(common)
                       if r["prd"] == int(prd) and len(sha) >= 7 and r["sha"].startswith(sha)))
    if len(found) != 1:
        raise TraceError("%s journal row of PRD-%03d matches %r (give the full sha)"
                         % ("no" if not found else "more than one", int(prd), sha))
    mark_superseded(common, prd, found, "owner")
    return found[0]


def record(common, prd, shas, src="executor"):
    """Append one row per sha not journalled yet; the number of rows written."""
    if src not in SOURCES:
        raise TraceError("src must be one of %s" % ", ".join(SOURCES))
    known = set(r["sha"] for r in rows(common))
    new = []
    for sha in shas:
        if sha in known:
            continue
        known.add(sha)
        subject = _git(common, "--git-dir", str(common), "log", "-1", "--format=%s", sha)
        new.append({"prd": int(prd), "sha": sha, "subject": subject or "", "src": src,
                    "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")})
    if new:
        path = journal_path(common)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(str(path), "a", encoding="utf-8") as fh:
            for row in new:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return len(new)


def owner_map(common):
    """{sha: prd}; the first row of a sha wins."""
    out = {}
    for row in rows(common):
        out.setdefault(row["sha"], row["prd"])
    return out


def reachable(cwd, sha, ref):
    try:
        return subprocess.run(["git", "merge-base", "--is-ancestor", sha, ref], cwd=str(cwd),
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                              ).returncode == 0
    except OSError:
        return False


def commits(common, prd, ref, cwd=None):
    """Journalled shas of `prd` reachable from `ref`, in journal order."""
    where = cwd or Path(common).parent
    out = []
    for row in rows(common):
        if row["prd"] == int(prd) and row["sha"] not in out and \
                reachable(where, row["sha"], ref):
            out.append(row["sha"])
    return out


def range_shas(cwd, spec):
    """Full shas of `A..B`, oldest first."""
    if ".." not in spec:
        raise TraceError("--range must be A..B, not %r" % spec)
    out = _git(cwd, "rev-list", "--reverse", spec)
    if out is None:
        raise TraceError("git rev-list %s failed" % spec)
    return out.split()


def target_refs(root):
    """Refs of the landing target: refs/heads/T and refs/remotes/origin/T that exist."""
    data = read_config(root)
    local = main_checkout(root) / LOCAL_CONFIG
    if local.is_file():
        try:
            over = json.loads(local.read_text(encoding="utf-8"))
            if isinstance(over, dict) and isinstance(over.get("landing"), dict):
                data = dict(data, landing=dict(data.get("landing") or {}, **over["landing"]))
        except (OSError, ValueError):
            pass
    name = (data.get("landing") or {}).get("target") or "main"
    refs = ["refs/heads/%s" % name, "refs/remotes/origin/%s" % name]
    return [r for r in refs if _git(root, "rev-parse", "-q", "--verify", r) is not None]


def on_target(root, shas):
    """The shas already reachable from the landing target."""
    refs = target_refs(root)
    return [s for s in shas if any(reachable(root, s, r) for r in refs)]


def which(root, rev, base=None):
    """Sorted PRD ids of `rev`'s commit (or of base..rev): the tag, else the journal."""
    spec = ["%s..%s" % (base, rev)] if base else ["-1", rev]
    out = _git(root, "log", "--format=%H%x1f%s", *spec)
    if out is None:
        raise TraceError("git log %s failed" % " ".join(spec))
    owners, ids = owner_map(git_common(root)), set()
    for line in out.splitlines():
        sha, _, subject = line.partition("\x1f")
        m = TAG.search(subject)
        num = int(m.group(1)) if m else owners.get(sha)
        if num is not None:
            ids.add(num)
    return sorted(ids)


def lost_rows(root, prd, refs, journal=None):
    """Rows of `prd` that no ref in `refs` reaches and no reachable row of `prd` succeeds:
    one with the same patch-id (the same subject when a patch-id is unknown, e.g. a
    collected object), or a later merge row (src pr, a squash). Rewritten work that was
    not journalled again shows here; `rejournal` repairs it."""
    gone = superseded(git_common(root))
    mine = [r for r in (journal if journal is not None else rows(git_common(root)))
            if r["prd"] == int(prd) and r["sha"] not in gone]
    live = [(i, r) for i, r in enumerate(mine) if any(reachable(root, r["sha"], f) for f in refs)]
    if len(live) == len(mine):
        return []
    live_ids = set(id(r) for _, r in live)
    pids = {}

    def pid(sha):
        if sha not in pids:
            pids[sha] = patch_id(root, sha)
        return pids[sha]

    out = []
    for i, row in enumerate(mine):
        if id(row) in live_ids:
            continue
        mark = pid(row["sha"])
        if any(j > i and r.get("src") == "pr" for j, r in live):
            continue
        if mark and any(pid(r["sha"]) == mark for _, r in live):
            continue
        if not mark and any(r.get("subject") == row.get("subject") for _, r in live):
            continue
        out.append(row)
    return out


def audit(root):
    """{prd: (lost rows, rows)}: rows no local branch reaches and no reachable row of the
    PRD succeeds (`lost_rows`)."""
    heads = (_git(root, "for-each-ref", "--format=%(refname)", "refs/heads") or "").split()
    journal = rows(git_common(root))
    out = {}
    for num in sorted(set(r["prd"] for r in journal)):
        lost = lost_rows(root, num, heads, journal)
        if lost:
            out[num] = (len(lost), len([r for r in journal if r["prd"] == num]))
    return out


def local_heads(root):
    return (_git(root, "for-each-ref", "--format=%(refname)", "refs/heads") or "").split()


def lost_subjects(root, refs, journal=None):
    """{subject: {PRD ids}} of every PRD's lost rows against `refs` (`lost_rows`)."""
    journal = rows(git_common(root)) if journal is None else journal
    out = {}
    for num in sorted(set(r["prd"] for r in journal)):
        for row in lost_rows(root, num, refs, journal):
            out.setdefault(row.get("subject"), set()).add(num)
    return out


def unmatched_lost(root, prd, refs, subject_refs=None):
    """Lost rows of `prd` against `refs` (`lost_rows`: no reachable row of the same patch)
    that no reachable row of `prd` with the same subject replaces either. A subject counts
    only when no other PRD's lost rows (against `subject_refs`, default `refs`) hold it."""
    journal = rows(git_common(root))
    lost = lost_rows(root, prd, refs, journal)
    if not lost:
        return []
    gone = superseded(git_common(root))
    live = set(r.get("subject") for r in journal if r["prd"] == int(prd)
               and r["sha"] not in gone and any(reachable(root, r["sha"], f) for f in refs))
    if not any(r.get("subject") in live for r in lost):
        return lost
    owners = lost_subjects(root, subject_refs or refs, journal)
    return [r for r in lost if r.get("subject") not in live
            or owners.get(r.get("subject"), set()) - {int(prd)}]


def pair_rows(root, candidates, shas):
    """One-to-one: each of `shas` replaces at most one candidate row, the first of the same
    patch-id, else the first of the same subject. The rows replaced."""
    free, out = list(candidates), []
    pids = {}
    for row in free:
        pids[row["sha"]] = patch_id(root, row["sha"])
    for sha in shas:
        pid = patch_id(root, sha)
        subject = _git(root, "log", "-1", "--format=%s", sha)
        hit = next((r for r in free if pid and pids[r["sha"]] == pid), None) or \
            next((r for r in free if r.get("subject") == subject), None)
        if hit is not None:
            free.remove(hit)
            out.append(hit)
    return out


def patch_id(root, sha):
    try:
        diff = subprocess.run(["git", "show", "--format=", sha], cwd=str(root),
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
        out = subprocess.run(["git", "patch-id", "--stable"], cwd=str(root), input=diff,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout
    except OSError:
        return None
    text = out.decode("utf-8", "replace").split()
    return text[0] if text else None


def rejournal(root, spec):
    """Journal the commits of `spec` that have no row but the patch of a journalled one, or
    the subject of exactly one PRD's lost rows; mark superseded only the lost rows they
    match. ({sha: PRD id} added, [(sha, subject, PRD ids)] left unassigned)."""
    common = git_common(root)
    owners = owner_map(common)
    by_patch = {}
    for sha, num in owners.items():
        pid = patch_id(root, sha)
        if pid:
            by_patch.setdefault(pid, num)
    refs = target_refs(root) + [spec.split("..", 1)[1] or "HEAD"]
    journal = rows(common)
    lost = {}  # PRD id -> its lost rows: what a rewritten commit may replace
    for num in sorted(set(r["prd"] for r in journal)):
        lost[num] = lost_rows(root, num, refs, journal)
    by_subject = {}
    for num, found in lost.items():
        for row in found:
            by_subject.setdefault(row.get("subject"), set()).add(num)
    added, ambiguous, replaced = {}, [], {}
    for sha in range_shas(root, spec):
        if sha in owners:
            continue
        pid = patch_id(root, sha)
        num = by_patch.get(pid)
        subject = _git(root, "log", "-1", "--format=%s", sha)
        if num is None:
            prds = by_subject.get(subject) or set()
            if len(prds) > 1:
                ambiguous.append((sha, subject, sorted(prds)))
                continue
            num = next(iter(prds)) if prds else None
        if num is None:
            continue
        added[sha] = num
        for row in pair_rows(root, lost.get(num, []), [sha]):  # one row per commit
            lost[num].remove(row)
            replaced.setdefault(num, []).append(row["sha"])
    for sha, num in added.items():
        record(common, num, [sha], "controller")
    for num, shas in replaced.items():  # the replacement is recorded: the rows it matched go
        mark_superseded(common, num, shas, "rejournal")
    return added, ambiguous


# ---------------------------------------------------------------- CLI

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("info")
    p = sub.add_parser("tag")
    p.add_argument("num", type=int)
    p = sub.add_parser("record")
    p.add_argument("--prd", type=int, required=True)
    p.add_argument("--range", required=True, dest="spec")
    p.add_argument("--src", default="executor", choices=SOURCES)
    p.add_argument("--landed", action="store_true")
    p = sub.add_parser("commits")
    p.add_argument("num", type=int)
    p.add_argument("--ref", default="HEAD")
    p = sub.add_parser("which")
    p.add_argument("rev")
    p.add_argument("--base")
    sub.add_parser("audit")
    p = sub.add_parser("rejournal")
    p.add_argument("--range", required=True, dest="spec")
    p = sub.add_parser("supersede")
    p.add_argument("--prd", type=int, required=True)
    p.add_argument("--sha", required=True)
    args = parser.parse_args(argv)
    if not args.cmd:
        parser.print_help()
        return 2
    root = Path(_git(Path.cwd(), "rev-parse", "--show-toplevel") or Path.cwd())
    try:
        if args.cmd == "info":
            trace, public = settings(root)
            print(json.dumps({"trace": trace, "public": public,
                              "main": str(main_checkout(root)), "prd_dir": str(prd_dir(root))},
                             indent=1))
        elif args.cmd == "tag":
            text = tag(args.num, root).strip()
            if text:
                print(text)
        elif args.cmd == "record":
            shas = range_shas(root, args.spec)
            landed = [] if args.landed else on_target(root, shas)
            if landed:
                raise TraceError("%d commit(s) of %s are already on the landing target (%s): "
                                 "record from the base the rebase used (pr: origin/<target>), "
                                 "or pass --landed for a landing" % (
                                     len(landed), args.spec, ", ".join(s[:10] for s in landed[:3])))
            common = git_common(root)
            n = record(common, args.prd, shas, args.src)
            print("journal: %d new row(s) for PRD-%03d" % (n, args.prd))
            if args.landed and n:  # a landing's replacement range: the lost rows it matches
                lost = lost_rows(root, args.prd, target_refs(root))
                gone = mark_superseded(common, args.prd, [r["sha"] for r in pair_rows(
                    root, lost, shas)], "record --landed")
                if gone:
                    print("journal: %d lost row(s) the range replaces marked superseded" % gone)
        elif args.cmd == "which":
            for num in which(root, args.rev, args.base):
                print(num)
        elif args.cmd == "audit":
            found = audit(root)
            for num, (lost, total) in sorted(found.items()):
                print("PRD-%03d: %d of %d journal row(s) on no local branch and not journalled "
                      "again" % (num, lost, total))
            if found:
                print("repair: trace.py rejournal --range <base>..<branch> (after a rebase), "
                      "trace.py record --prd N --range A..B --landed, or, when a row's work is "
                      "gone, trace.py supersede --prd N --sha S")
        elif args.cmd == "rejournal":
            added, ambiguous = rejournal(root, args.spec)
            for sha, num in added.items():
                print("PRD-%03d %s" % (num, sha[:10]))
            for sha, subject, prds in ambiguous:
                print("ambiguous: %s %r is the subject of lost rows of %s; not assigned. Name "
                      "its PRD: python3 tools/pa/trace.py record --prd N --range %s^..%s --landed"
                      % (sha[:10], subject, ", ".join("PRD-%03d" % n for n in prds), sha, sha))
            if ambiguous:
                return 1
        elif args.cmd == "supersede":
            sha = supersede_row(root, args.prd, args.sha)
            print("journal: row %s of PRD-%03d superseded" % (sha[:10], args.prd))
        elif args.cmd == "commits":
            for sha in commits(git_common(root), args.num, args.ref, cwd=root):
                print(sha)
        return 0
    except TraceError as exc:
        print("trace: %s" % exc, file=sys.stderr)
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
