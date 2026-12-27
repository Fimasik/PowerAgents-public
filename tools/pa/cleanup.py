#!/usr/bin/env python3
"""Conditional cleanup: a worktree's build output, kept artifacts, Xcode DerivedData.

Config: `cleanup` of .poweragents/config.json in the worktree (the main checkout's when the
worktree has none), with .poweragents/config.local.json of the main checkout on top - the
same layering as wave.py.

    cleanup.py builds [--worktree DIR]   remove the entries of `cleanup.build_paths`
    cleanup.py derived-data --repo R     remove DerivedData of worktrees that are gone
    cleanup.py keep --worktree W --main M [--branch B]
                                         copy W's untracked keep_dirs files into M
    cleanup.py names --prd N [--worktree DIR]
                                         list keep_dirs files not named for PRD N

`builds` validates every entry before it removes anything: an absolute or empty entry, a
`..` part, the worktree root, `.git` or anything under it, or a match that resolves outside
the worktree (a symlink) is refused - exit 2, nothing removed. It prints one line per
removed path; nothing to remove is silent.

`derived-data` runs only with `cleanup.xcode_derived_data: true`. A folder of
~/Library/Developer/Xcode/DerivedData (env PA_DERIVED_DATA) goes only when its info.plist
names a WorkspacePath inside R's worktree dir (`worktree.dir`) under a worktree folder that
no longer exists. wave.py imports this module for the controller's clean_up.

`keep` never overwrites. With --branch, a file that differs from main's file of the same
name is saved next to it as `<stem>.<tag><ext>` (`-2`, `-3`, ... when that name holds a
different file); the tag is `PRD-NNN` for a `prd/` or `AI/prd-` branch, else the branch
with `/` turned into `-`. `names` exits 1 with one line per untracked keep_dirs file whose
first path part below the keep dir does not start with `YYYY-MM-DD_PRD-NNN_` and that
differs from main's file at the same path.
"""
import argparse
import datetime
import filecmp
import glob
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
from itertools import dropwhile
from pathlib import Path

CONFIG_PATH = ".poweragents/config.json"
LOCAL_CONFIG = ".poweragents/config.local.json"
KEEP_DIRS = ["product/review", "product/sessions", "product/runbooks", "product/plans",
             "product/think", "product/UAT", "product/ai_tasks"]
DEFAULTS = {"build_paths": [], "keep_dirs": KEEP_DIRS, "xcode_derived_data": False}
WORKTREE_DIR = ".claude/worktrees"
DERIVED_DATA = "~/Library/Developer/Xcode/DerivedData"


class Refused(Exception):
    pass


def _git(cwd, *args):
    proc = subprocess.run(["git"] + list(args), cwd=str(cwd), stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, universal_newlines=True)
    return proc.returncode, proc.stdout


def toplevel(cwd):
    rc, out = _git(cwd, "rev-parse", "--show-toplevel")
    return Path(out.strip()) if rc == 0 and out.strip() else Path(cwd)


def main_checkout(cwd):
    rc, out = _git(cwd, "worktree", "list", "--porcelain")
    for line in out.splitlines() if rc == 0 else []:
        if line.startswith("worktree "):
            return Path(line[len("worktree "):])
    return Path(cwd)


def _read(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Refused("%s: unreadable (%s)" % (path, exc))
    return data if isinstance(data, dict) else {}


def _merge(base, over):
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) \
            else v
    return out


def load_config(directory):
    """The whole config of a worktree or checkout: its own file, the main's local on top."""
    directory = Path(directory)
    main = main_checkout(directory)
    cfg = {}
    for path in (directory / CONFIG_PATH, main / CONFIG_PATH):
        if path.is_file():
            cfg = _read(path)
            break
    local = main / LOCAL_CONFIG
    if local.is_file():
        cfg = _merge(cfg, _read(local))
    return cfg


def settings(cfg):
    """`cleanup` of a config with the defaults filled in."""
    return _merge(DEFAULTS, cfg.get("cleanup") or {})


def keep_dirs_of(opts):
    """`cleanup.keep_dirs`: null or absent is the default list; any other non-list is refused."""
    dirs = opts.get("keep_dirs")
    if dirs is None:
        return list(KEEP_DIRS)
    if not isinstance(dirs, list) or not all(isinstance(d, str) for d in dirs):
        raise Refused("cleanup.keep_dirs must be a list of relative paths")
    for d in dirs:
        _check_entry(d)
        if any(c in d for c in "*?[") or d.strip().startswith(":"):
            raise Refused("%s: glob characters or pathspec magic" % d)
    return dirs


def _inside(path, root):
    return path != root and root in path.parents


def _check_entry(entry):
    if not isinstance(entry, str) or not entry.strip():
        raise Refused("empty entry")
    if os.path.isabs(entry):
        raise Refused("%s: absolute path" % entry)
    parts = [p for p in Path(entry).parts if p != "."]
    if ".." in parts:
        raise Refused("%s: has a .. part" % entry)
    if not parts:
        raise Refused("%s: the worktree root" % entry)
    if parts[0].lower() == ".git":  # .GIT is .git on a case-insensitive volume
        raise Refused("%s: .git" % entry)


def _same(a, b):
    try:
        return os.path.samefile(str(a), str(b))
    except OSError:
        return False


def _under_git(path, root, git_dir):
    """True when path is .git or under it, compared by file identity (case, links)."""
    if not os.path.lexists(str(git_dir)):
        return False
    p = path
    while p != root and root in p.parents:
        if _same(p, git_dir):
            return True
        p = p.parent
    return False


def _chain(path, root):
    """path and its ancestors below root."""
    out = []
    while path != root and root in path.parents:
        out.append(path)
        path = path.parent
    return out


def _overlaps(a, b, root):
    """True when a is b, holds it or lies in it - by name and by file identity, so case
    and links on a case-insensitive volume do not tell them apart."""
    if a == b or b in a.parents or a in b.parents:
        return True
    return any(_same(x, b) for x in _chain(a, root)) \
        or any(_same(a, y) for y in _chain(b, root))


def plan_builds(worktree, entries, keep_dirs=()):
    """Every path to remove, or Refused before anything is removed. A path that is, holds
    or lies in a keep dir is refused: its artifacts would go before they are copied."""
    root = Path(worktree).resolve()
    keeps = [root / d for d in keep_dirs]
    git_dir = root / ".git"
    targets = []
    for entry in entries:
        _check_entry(entry)
        for match in sorted(glob.glob(os.path.join(glob.escape(str(root)), entry))):
            path = Path(match)
            parent = path.parent.resolve()  # the match itself may be a link inside
            for p in (parent / path.name, path.resolve()):
                if not _inside(p, root) or _same(p, root):
                    raise Refused("%s: %s is not inside the worktree" % (entry, match))
                if _under_git(p, root, git_dir):
                    raise Refused("%s: %s is under .git" % (entry, match))
            lexical = parent / path.name
            for k in keeps:
                if _overlaps(lexical, k, root):
                    raise Refused("%s: %s overlaps the keep dir %s" % (entry, match, k.name))
            if path not in targets:
                targets.append(path)
    return targets


def remove(path):
    if path.is_symlink() or not path.is_dir():
        path.unlink()
    else:
        shutil.rmtree(str(path))  # rmtree never follows the links it meets


def builds(worktree, cfg=None, out=print, keep_dirs=None):
    """Remove `cleanup.build_paths` of a worktree; returns the removed paths. Nothing may
    overlap a keep dir of the worktree's config, of the main checkout's config (what the
    controller copies) or of `keep_dirs` (the caller's own list)."""
    worktree = Path(worktree)
    opts = settings(load_config(worktree) if cfg is None else cfg)
    entries = opts["build_paths"] or []
    if not isinstance(entries, list):
        raise Refused("cleanup.build_paths must be a list")
    keeps = keep_dirs_of(opts) + keep_dirs_of(settings(load_config(main_checkout(worktree))))
    if keep_dirs is not None:
        keeps += keep_dirs_of({"keep_dirs": keep_dirs})
    removed = []
    for path in plan_builds(worktree, entries, keeps):
        if os.path.lexists(str(path)):
            remove(path)
            removed.append(path)
            out("removed %s" % path)
    return removed


class Kept(tuple):
    """(copied, skipped) of keep_artifacts, with the `saved` (rel, saved rel) pairs as an
    attribute."""

    def __new__(cls, copied, skipped, saved):
        obj = tuple.__new__(cls, (copied, skipped))
        obj.saved = saved
        return obj


def tag_of(branch):
    """`PRD-NNN` for a PRD session branch, else the branch with `/` turned into `-`."""
    m = re.match(r"^(prd/|AI/prd-)0*([0-9]+)", branch)
    return "PRD-%03d" % int(m.group(2)) if m else branch.replace("/", "-")


def _identical(a, b):
    """a holds what b holds: the same link target for two links, the same bytes for two
    regular files."""
    if a.is_symlink() or b.is_symlink():
        return a.is_symlink() and b.is_symlink() and os.readlink(str(a)) == os.readlink(str(b))
    return a.is_file() and b.is_file() and filecmp.cmp(str(b), str(a), shallow=False)


def _save_name(dst, tag):
    """The names a differing version of dst may take, in order: `<stem>.<tag><ext>`, then
    `<stem>.<tag>-2<ext>`, `-3`, ... The caller takes the first free one, or stops at one
    that already holds the same bytes."""
    stem, ext = Path(dst.name).stem, Path(dst.name).suffix
    n = 1
    while True:
        name = "%s.%s%s%s" % (stem, tag, "" if n == 1 else "-%d" % n, ext)
        yield dst.parent / name
        n += 1


def _untracked(worktree, keep_dirs):
    """Untracked files under keep_dirs, each relative path once (duplicates, nesting and
    `./` spellings of the keep dirs collapse), sorted."""
    rels = set()
    for d in keep_dirs:
        rc, out = _git(worktree, "ls-files", "--others", "-z", "--", d)
        if rc != 0:
            raise OSError("git ls-files failed in %s" % worktree)
        rels.update(x for x in out.split("\0") if x)
    return sorted(rels)


def _link_leaves(rel, *roots):
    """True when the link at rel, read as text, may lead out of a root or into its .git once
    it is followed: an absolute target, a `..` after a plain part (an earlier part may be a
    link, even one copied in the same run), or a target that resolves - in the first root,
    where it is, and in each other root, where its copy goes - outside it or under .git."""
    target = os.readlink(str(Path(roots[0]) / rel))
    if os.path.isabs(target):
        return True
    parts = Path(target).parts
    ups = len(parts) - len(list(dropwhile(lambda p: p == "..", parts)))
    if ".." in parts[ups:]:
        return True
    lexical = Path(os.path.normpath(os.path.join(os.path.dirname(rel), target))).parts
    if not lexical or lexical[0] in ("..", ".") or lexical[0].lower() == ".git":
        return True
    for root in roots:
        base = Path(os.path.realpath(str(root)))
        real = Path(os.path.realpath(os.path.join(os.path.dirname(str(Path(root) / rel)),
                                                  target)))
        if not _inside(real, base) or _under_git(real, base, base / ".git"):
            return True
    return False


def _same_checkout(a, b):
    return _same(a, b) or Path(a).resolve() == Path(b).resolve()


def keep_artifacts(worktree, main, keep_dirs, tag=None):
    """Copy untracked files under keep_dirs into the main checkout, never overwriting, and
    take each copied (or identical) source out of the worktree, so it does not block
    `git worktree remove`. keep_dirs None is the default list. With `tag`, a file that
    differs from main's is saved next to it as `<stem>.<tag><ext>` (see _save_name) and
    leaves the worktree too; without it, it stays. A symlink is saved as a link (never
    followed).

    Returns Kept (copied, skipped) with .saved. Refused, before anything is copied, when
    the worktree is the main checkout (its files are the only copies) or when an entry is
    neither a file nor a link (a nested repository): the worktree must stay, and the
    message names the entries."""
    worktree, main = Path(worktree), Path(main)
    if _same_checkout(worktree, main):
        raise Refused("%s is the main checkout" % worktree)
    if tag is not None and not re.match(r"^[A-Za-z0-9_][A-Za-z0-9_.-]*\Z", tag):
        raise Refused("tag %r: not a plain name" % (tag,))
    wt_root, main_root = worktree.resolve(), main.resolve()
    keep_dirs = keep_dirs_of({"keep_dirs": keep_dirs})
    rels = _untracked(worktree, keep_dirs)
    odd = [r for r in rels if not ((worktree / r).is_symlink() or (worktree / r).is_file())]
    if odd:
        raise Refused("not a file or a link (a nested repository?), kept in the worktree: %s"
                      % ", ".join(odd))
    out = [r for r in rels
           if (worktree / r).is_symlink() and _link_leaves(r, worktree, main)]
    if out:
        raise Refused("a link that points outside the checkout or into .git, kept in the "
                      "worktree: %s" % ", ".join(out))
    copied, skipped, saved, done = [], [], [], []
    for rel in rels:
        src, dst = worktree / rel, main / rel
        for base, path in ((wt_root, src), (main_root, dst)):
            parent = path.parent.resolve()  # a linked folder on either side: refused
            if not (parent == base or base in parent.parents) \
                    or _under_git(parent, base, base / ".git") \
                    or parent != base / Path(rel).parent:
                raise Refused("%s leaves %s" % (rel, base))
        if os.path.lexists(str(dst)):
            if _identical(dst, src):
                done.append(src)
            elif tag is None:
                skipped.append(rel)
            else:
                for target in _save_name(dst, tag):
                    if not os.path.lexists(str(target)):
                        _copy(src, target, rel, main)
                        saved.append((rel, str(Path(rel).parent / target.name)))
                        break
                    if _identical(target, src):
                        break
                done.append(src)
            continue
        _copy(src, dst, rel, main)
        copied.append(rel)
        done.append(src)
    for src in done:  # every copy verified: the sources may go
        src.unlink()
    return Kept(copied, skipped, saved)


def _copy(src, dst, rel, main):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_symlink():
        os.symlink(os.readlink(str(src)), str(dst))
    else:
        shutil.copy2(str(src), str(dst))
    if not _identical(dst, src):
        raise OSError("%s: the copy in %s differs" % (rel, main))


def _dated(match):
    """A prefix match whose date exists."""
    if not match:
        return False
    try:
        datetime.date.fromisoformat(match.group(1))
    except ValueError:
        return False
    return True


def misnamed(worktree, num):
    """Untracked keep_dirs files of a PRD worktree not named for PRD num and not
    byte-identical to main's file at the same path (the main checkout's keep_dirs)."""
    worktree = Path(worktree)
    main = main_checkout(worktree)
    dirs = keep_dirs_of(settings(load_config(main)))
    prefix = re.compile(r"^(\d{4}-\d{2}-\d{2})_PRD-%03d_" % num)
    keeps = [[p for p in Path(d).parts if p != "."] for d in dirs]
    out = []
    for rel in _untracked(worktree, dirs):
        parts = list(Path(rel).parts)
        named = any(parts[:len(k)] == k and len(parts) > len(k)
                    and _dated(prefix.match(parts[len(k)])) for k in keeps)
        if named:
            continue
        mine, theirs = worktree / rel, main / rel
        if not _same_checkout(worktree, main) and mine.is_file() and not mine.is_symlink() \
                and _identical(theirs, mine):
            continue
        out.append(rel)
    return out


def journal_pending(main, worktree="", branch=""):
    """True when the wave journal has this worktree or branch launched and not cleaned:
    the controller owns its cleanup (and knows whether its session still runs)."""
    rc, out = _git(main, "rev-parse", "--git-common-dir")
    if rc != 0:
        return False
    path = (Path(main) / out.strip()).resolve() / "pa-waves" / "events.jsonl"
    if not path.is_file():
        return False
    wt = os.path.realpath(str(worktree)) if worktree else None
    open_ = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        num, kind = ev.get("prd"), ev.get("event")
        if kind in ("launched", "relaunched"):
            mine = (wt and ev.get("worktree")
                    and os.path.realpath(str(ev["worktree"])) == wt) \
                or (branch and ev.get("branch") == branch)
            if mine:
                open_[num] = True
            elif num in open_:
                open_[num] = False  # relaunched elsewhere
        elif kind == "cleaned" and num in open_:
            open_[num] = False
    return any(open_.values())


def own_commit(main, branch):
    """True when the branch's reflog shows a commit made on it (not only created, moved
    or renamed)."""
    rc, out = _git(main, "reflog", "show", "--format=%gs", "refs/heads/%s" % branch, "--")
    return rc == 0 and any(l.startswith("commit") for l in out.splitlines())


def live_process(worktree):
    """True when a process has its working directory in the worktree, or when that cannot
    be told (no lsof): a session may still run there."""
    try:
        proc = subprocess.run(["lsof", "-d", "cwd", "-F", "n"], stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, universal_newlines=True)
    except OSError:
        return True
    names = [l[1:] for l in proc.stdout.splitlines() if l.startswith("n/")]
    if not names:
        return True
    root = os.path.realpath(str(worktree))
    return any(n == root or n.startswith(root + os.sep)
               or os.path.realpath(n) == root or os.path.realpath(n).startswith(root + os.sep)
               for n in names)


def hook_take(main, branch, worktree=""):
    """Why the push hook must leave a PRD session's worktree or branch, or "" to take it."""
    if journal_pending(main, worktree, branch):
        return "the wave controller cleans it up"
    if not own_commit(main, branch):
        return "no commit made on the branch"
    if worktree and live_process(worktree):
        return "a process runs in it"
    return ""


def derived_data(repo, cfg=None, out=print):
    """Remove DerivedData folders of worktrees of `repo` that no longer exist."""
    repo = Path(repo)
    cfg = load_config(repo) if cfg is None else cfg
    if settings(cfg)["xcode_derived_data"] is not True:
        return []
    wt_rel = (cfg.get("worktree") or {}).get("dir") or WORKTREE_DIR
    if not isinstance(wt_rel, str) or os.path.isabs(wt_rel) or ".." in Path(wt_rel).parts:
        raise Refused("worktree.dir %r: must be a path inside the repo" % (wt_rel,))
    wt_dir = Path(os.path.realpath(str(repo / wt_rel)))
    root = Path(os.path.expanduser(os.environ.get("PA_DERIVED_DATA") or DERIVED_DATA))
    if not root.is_dir():
        return []
    removed = []
    for folder in sorted(root.iterdir()):
        if folder.is_symlink() or not folder.is_dir():
            continue
        plist = folder / "info.plist"
        try:
            with open(str(plist), "rb") as fh:
                ws = plistlib.load(fh).get("WorkspacePath")
        except Exception:  # no plist or not one: never touched
            continue
        if not isinstance(ws, str) or not os.path.isabs(ws):
            continue
        ws_path = Path(os.path.realpath(ws))
        if wt_dir not in ws_path.parents:
            continue
        rel = ws_path.relative_to(wt_dir).parts
        if len(rel) < 2:  # the worktree dir itself or the worktree folder: no workspace in it
            continue
        if os.path.lexists(str(wt_dir / rel[0])):
            continue
        shutil.rmtree(str(folder))
        removed.append(folder)
        out("removed %s" % folder)
    return removed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    b = sub.add_parser("builds", help="remove a worktree's build_paths")
    b.add_argument("--worktree", help="default: the current directory's git top level")
    d = sub.add_parser("derived-data", help="remove DerivedData of worktrees that are gone")
    d.add_argument("--repo", required=True)
    k = sub.add_parser("keep", help="copy a worktree's keep_dirs into the main checkout")
    k.add_argument("--worktree", required=True)
    k.add_argument("--main", required=True)
    k.add_argument("--branch", help="save a differing artifact under this branch's tag")
    n = sub.add_parser("names", help="list keep_dirs files not named for a PRD")
    n.add_argument("--prd", type=int, required=True)
    n.add_argument("--worktree", help="default: the current directory's git top level")
    h = sub.add_parser("hook-take", help="exit 0 when the push hook may take a PRD branch")
    h.add_argument("--main", required=True)
    h.add_argument("--branch", required=True)
    h.add_argument("--worktree", default="")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "builds":
            builds(Path(args.worktree) if args.worktree else toplevel(os.getcwd()))
        elif args.cmd == "derived-data":
            derived_data(Path(args.repo))
        elif args.cmd == "keep":  # the controller's rule: the main checkout's config
            dirs = keep_dirs_of(settings(load_config(Path(args.main))))
            kept = keep_artifacts(Path(args.worktree), Path(args.main), dirs,
                                  tag=tag_of(args.branch) if args.branch else None)
            copied, skipped = kept
            for rel in copied:
                print("copied %s" % rel)
            for rel, as_ in kept.saved:
                print("saved %s as %s" % (rel, as_))
            if skipped:
                print("cleanup: differs from main, kept in the worktree: %s"
                      % ", ".join(skipped), file=sys.stderr)
        elif args.cmd == "names":
            bad = misnamed(Path(args.worktree) if args.worktree else toplevel(os.getcwd()),
                           args.prd)
            for rel in bad:
                print(rel)
            if bad:
                return 1
        elif args.cmd == "hook-take":
            why = hook_take(Path(args.main), args.branch, args.worktree)
            if why:
                print(why)
                return 1
        else:
            ap.print_help(sys.stderr)
            return 2
    except Refused as exc:
        print("cleanup: refused, nothing removed: %s" % exc, file=sys.stderr)
        return 2
    except OSError as exc:
        print("cleanup: %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
