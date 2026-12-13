#!/usr/bin/env python3
"""Export the public part of this repo to a separate git repo (PRD-041).

    python3 scripts/publish.py --target DIR [--manifest PATH] [--dry-run]

The source is the repo this script lives in, read from HEAD only (never the working
tree). `scripts/public-manifest.json` (read from HEAD unless --manifest is given) is
the allowlist: `include` paths, `exclude` prefixes dropped from it, empty `skeleton` files, the generated `.gitignore`
lines and the leak `scan` settings. Every exported file is scanned, its path name and
its bytes; a leak, a non-text file, a path the source's own `.gitignore` files
ignore, or a file also kept in the checkout's untracked `private/` (same relative path,
or same name and bytes) refuses the export before the target is touched. The target gets one commit
per run with changes, made with the target's configured git identity; a failure after
the target was written restores it. The script only commits: publishing the target
to a remote is the owner's step.

Exit codes: 0 ok, 1 refusal or scan failure, 2 usage.
"""
import argparse
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

SOURCE_DIR = Path(__file__).resolve().parent

# (pattern, label); the patterns run over every exported path name and file content.
LEAK_PATTERNS = [
    (re.compile(rb"/Users/"), "absolute home path"),
    # not after a host or path-segment character: '/home/' in a URL route or an
    # app path (example.com/home/..., app/home/page.tsx) is not a home directory.
    (re.compile(rb"(?<![A-Za-z0-9._~%-])/home/[A-Za-z0-9._-]+"), "absolute home path"),
    (re.compile(rb"-Users-[A-Za-z0-9._]+-"), "home path slug"),
    (re.compile(rb"side(?:[ _-]|%20)projects", re.IGNORECASE), "private folder name"),
    (re.compile(rb"(?<![A-Za-z])NDA(?![A-Za-z])"), "restricted word"),
    # the owner's product name, built from two fragments because this file is exported
    # and the export must not carry the literal (PRD-047); plain substring, any case.
    (re.compile(b"gif" + b"ter", re.IGNORECASE), "private product name"),
]
EMAIL = re.compile(rb"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
STRICT_IDENTITY = ["-c", "user.useConfigOnly=true"]


class Refusal(Exception):
    pass


_LOCAL_VARS = None


def git_env():
    """The environment without repository-local git variables (hooks set GIT_DIR)."""
    global _LOCAL_VARS
    if _LOCAL_VARS is None:
        r = subprocess.run(["git", "rev-parse", "--local-env-vars"],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           universal_newlines=True)
        _LOCAL_VARS = set(r.stdout.split())
    return {k: v for k, v in os.environ.items() if k not in _LOCAL_VARS}


def git(cwd, *args, check=True, binary=False, input=None, literal=True):
    # check-ignore takes path names and refuses --literal-pathspecs.
    prefix = ["git", "--literal-pathspecs"] if literal else ["git"]
    r = subprocess.run(prefix + list(args), cwd=str(cwd),
                       env=git_env(), input=input, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE)
    if check and r.returncode != 0:
        raise Refusal("git %s failed: %s" % (" ".join(args),
                                             r.stderr.decode("utf-8", "replace").strip()))
    if binary:
        return r
    r.stdout = r.stdout.decode("utf-8", "replace")
    r.stderr = r.stderr.decode("utf-8", "replace")
    return r


def nul_list(paths):
    return "".join(p + "\0" for p in paths).encode("utf-8", "surrogateescape")


def real(path):
    return Path(os.path.realpath(str(path)))


def inside(child, parent):
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def safe_rel(path):
    """A relative posix path with no '..' segment, or a Refusal."""
    if not path or path.startswith("/") or "\\" in path:
        raise Refusal("unsafe path in export: %r" % path)
    parts = path.split("/")
    if any(p in ("", ".", "..") for p in parts) or posixpath.normpath(path) != path:
        raise Refusal("unsafe path in export: %r" % path)
    return path


def under(root, rel):
    """root/rel, refusing a result that resolves outside root."""
    dest = root / safe_rel(rel)
    if not inside(real(dest.parent), real(root)):
        raise Refusal("path %r resolves outside %s" % (rel, root))
    return dest


# source

def source_root():
    r = git(SOURCE_DIR, "rev-parse", "--show-toplevel")
    return real(r.stdout.strip())


def common_dir(repo):
    r = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return real(r.stdout.strip())


def load_manifest(src, manifest_path):
    if manifest_path:
        try:
            text = Path(manifest_path).read_text(encoding="utf-8")
        except OSError as e:
            raise Refusal("cannot read manifest %s: %s" % (manifest_path, e))
    else:
        r = git(src, "show", "HEAD:scripts/public-manifest.json", check=False)
        if r.returncode != 0:
            raise Refusal("scripts/public-manifest.json is not in HEAD")
        text = r.stdout
    try:
        m = json.loads(text)
    except ValueError as e:
        raise Refusal("manifest is not valid JSON: %s" % e)
    for key in ("include", "skeleton", "public_gitignore", "scan"):
        if key not in m:
            raise Refusal("manifest has no %r key" % key)
    for p in m.get("include", []) + m["skeleton"]:
        if p.rstrip("/") == "private" or p.startswith("private/"):
            raise Refusal("manifest entry %r is in private/, which is never exported" % p)
    for p in m["skeleton"]:
        safe_rel(p)
        if not p.startswith("product/"):
            raise Refusal("skeleton entry outside product/: %s" % p)
    return m


def included(path, include):
    for p in include:
        if p.endswith("/"):
            if path.startswith(p):
                return True
        elif path == p:
            return True
    return False


def head_entries(src):
    """(mode, sha, path) of every blob in HEAD."""
    out = git(src, "ls-tree", "-r", "-z", "--full-tree", "HEAD", binary=True).stdout
    entries = []
    for rec in out.split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        mode, kind, sha = meta.decode().split()
        if kind == "blob":
            entries.append((mode, sha, path.decode("utf-8", "surrogateescape")))
    return entries


def read_blobs(src, entries):
    """Contents of the blobs, in one `git cat-file --batch` call."""
    if not entries:
        return {}
    request = "".join(sha + "\n" for _, sha, _ in entries).encode()
    out = git(src, "cat-file", "--batch", binary=True, input=request).stdout
    blobs, pos = {}, 0
    for _, sha, _ in entries:
        nl = out.index(b"\n", pos)
        size = int(out[pos:nl].split()[2])
        blobs[sha] = out[nl + 1:nl + 1 + size]
        pos = nl + 1 + size + 1
    return blobs


def ignored_by_source(src, entries, paths):
    """The paths the source's own HEAD `.gitignore` files ignore."""
    if not paths:
        return []
    rules = [(sha, path) for mode, sha, path in entries
             if posixpath.basename(path) == ".gitignore"]
    blobs = read_blobs(src, [("100644", sha, path) for sha, path in rules])
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp)
        git(probe, "init", "-q")
        for sha, path in rules:
            dest = under(probe, path)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(blobs[sha])
        r = git(probe, "-c", "core.excludesFile=" + os.devnull, "check-ignore",
                "--no-index", "--stdin", "-z", input=nul_list(paths), check=False,
                binary=True, literal=False)
        if r.returncode not in (0, 1):
            raise Refusal("git check-ignore failed: %s" % r.stderr.decode("utf-8", "replace"))
        return sorted(p.decode("utf-8", "surrogateescape")
                      for p in r.stdout.split(b"\0") if p)


def name_key(name):
    """A name as compared with private/: macOS ignores case and Unicode form."""
    return unicodedata.normalize("NFC", name).casefold()


def private_files(src):
    """(relative paths, {basename: [file, ...]}) of private/ on disk; names only."""
    root = src / "private"
    paths, by_name = set(), {}

    def unreadable(e):
        raise Refusal("cannot list %s, so the export cannot be checked against it: %s"
                      % (e.filename, e.strerror))

    if not os.path.lexists(str(root)):
        return paths, by_name
    for folder, _, names in os.walk(str(root), onerror=unreadable):
        for name in names:
            path = Path(folder) / name
            paths.add(name_key(path.relative_to(root).as_posix()))
            by_name.setdefault(name_key(name), []).append(path)
    return paths, by_name


def same_bytes(path, data):
    """Whether the private file (or the target of a private symlink) holds `data`."""
    try:
        if path.is_symlink() and os.fsencode(os.readlink(str(path))) == data:
            return True
        if not path.is_file() or path.stat().st_size != len(data):
            return False
        return path.read_bytes() == data
    except OSError as e:
        raise Refusal("cannot read %s to compare it with the export: %s" % (path, e.strerror))


def kept_in_private(src, chosen, blobs):
    """The chosen paths that private/ also holds: same path, or same name and bytes."""
    paths, by_name = private_files(src)
    return [path for _, sha, path in chosen
            if name_key(path) in paths
            or any(same_bytes(p, blobs[sha])
                   for p in by_name.get(name_key(posixpath.basename(path)), []))]


def build_export(src, manifest):
    """{path: (mode, bytes)} of the export; refuses private, ignored or unsafe paths."""
    entries = head_entries(src)
    tracked_private = [e[2] for e in entries if e[2].startswith("private/")]
    if tracked_private:
        raise Refusal("HEAD tracks %d path(s) under private/ (force-added?); nothing "
                      "exported:\n  %s" % (len(tracked_private), "\n  ".join(tracked_private)))
    exclude = manifest.get("exclude", [])
    chosen = [e for e in entries if included(e[2], manifest["include"])
              and not included(e[2], exclude)]
    for _, _, path in chosen:
        safe_rel(path)
    allow = set(manifest["scan"].get("ignored_allow", []))
    ignored = [p for p in ignored_by_source(src, entries, [e[2] for e in chosen])
               if p not in allow]
    if ignored:
        raise Refusal("%d exported path(s) are ignored by this repo's .gitignore "
                      "(private material re-added?); nothing exported:\n  %s"
                      % (len(ignored), "\n  ".join(ignored)))
    blobs = read_blobs(src, chosen)
    private = kept_in_private(src, chosen, blobs)
    if private:
        raise Refusal("%d exported path(s) are also kept in private/ (same path, or same "
                      "name and content); nothing exported:\n  %s"
                      % (len(private), "\n  ".join(private)))
    files = {path: (mode, blobs[sha]) for mode, sha, path in chosen}
    for p in manifest["skeleton"]:
        files[p] = ("100644", b"")
    files[".gitignore"] = ("100644",
                           "".join(line + "\n" for line in manifest["public_gitignore"]).encode())
    return files


def write_file(root, rel, mode, data):
    dest = under(root, rel)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest = under(root, rel)  # re-check once the parent exists
    if dest.is_symlink() or dest.exists():
        dest.unlink()
    if mode == "120000":
        os.symlink(data.decode("utf-8", "surrogateescape"), str(dest))
        return
    dest.write_bytes(data)
    os.chmod(str(dest), 0o755 if mode == "100755" else 0o644)


# scan

def is_text(data):
    if b"\0" in data:
        return False
    try:
        data.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def scan(files, settings):
    domains = [d.lower() for d in settings.get("email_allow_domains", [])]
    allowed = {e.lower() for e in settings.get("email_allow", [])}
    exempt = set(settings.get("exempt_files", []))
    binary_ok = set(settings.get("binary_allow", []))
    problems = []

    def check(path, where, data):
        for rx, label in LEAK_PATTERNS:
            m = rx.search(data)
            if m:
                problems.append((path, "%s in %s" % (label, where), m.group(0)))
        for m in EMAIL.finditer(data):
            email = m.group(0).decode("ascii", "replace").lower()
            domain = email.rsplit("@", 1)[1]
            if email in allowed or any(domain == d or domain.endswith("." + d)
                                       for d in domains):
                continue
            problems.append((path, "email in %s" % where, m.group(0)))
            break

    for path in sorted(files):
        check(path, "path", path.encode("utf-8", "surrogateescape"))
        if path in exempt:
            continue
        mode, data = files[path]
        if mode != "120000" and not is_text(data) and path not in binary_ok:
            problems.append((path, "non-text file (not in scan.binary_allow)", b""))
        check(path, "content", data)
    return problems


# target

def has_identity(cwd):
    """Author and committer identity from config or explicit env, never guessed."""
    for var in ("GIT_AUTHOR_IDENT", "GIT_COMMITTER_IDENT"):
        if git(cwd, *(STRICT_IDENTITY + ["var", var]), check=False).returncode != 0:
            return False
    return True


def nearest_existing(path):
    while not path.exists() and path.parent != path:
        path = path.parent
    return path


def shared_roots(target, src):
    """Root commits of the target that also exist in the source's object store."""
    r = git(target, "rev-list", "--max-parents=0", "--all", check=False)
    roots = r.stdout.split() if r.returncode == 0 else []
    return [c for c in roots
            if git(src, "cat-file", "-e", c + "^{commit}", check=False).returncode == 0]


def check_target(target, src):
    """Refuse an unsafe target; return True when it is already a git repo."""
    if inside(target, src):
        raise Refusal("target %s is inside the source repo %s" % (target, src))
    if inside(src, target):
        raise Refusal("target %s contains the source repo %s" % (target, src))
    if target.exists() and not target.is_dir():
        raise Refusal("target %s is not a directory" % target)
    probe = target if target.is_dir() else nearest_existing(target.parent)
    r = git(probe, "rev-parse", "--show-toplevel", check=False)
    is_repo = False
    if r.returncode == 0:
        top = real(r.stdout.strip())
        if top != target:
            raise Refusal("target %s is inside another git repo (%s)" % (target, top))
        is_repo = True
        if common_dir(target) == common_dir(src):
            raise Refusal("target %s is another checkout of the source repository"
                          % target)
        shared = shared_roots(target, src)
        if shared:
            raise Refusal("target %s shares history with the source (root commit %s is "
                          "in the source repository): a clone, not a public copy"
                          % (target, shared[0]))
    elif target.is_dir() and any(target.iterdir()):
        raise Refusal("target %s is not a git repo and not empty" % target)
    if is_repo:
        status = git(target, "status", "--porcelain", "--untracked-files=all").stdout
        if status.strip():
            raise Refusal("target %s has uncommitted changes:\n%s" % (target, status.rstrip()))
    if not has_identity(target if is_repo else Path(tempfile.gettempdir())):
        raise Refusal("no git identity for the target: set user.name and user.email "
                      "in the target repo (git -C %s config user.email ...) or globally"
                      % target)
    return is_repo


def apply_export(target, files):
    tracked = [p.decode("utf-8", "surrogateescape")
               for p in git(target, "ls-files", "-z", binary=True).stdout.split(b"\0") if p]
    gone = [p for p in tracked if p not in files]
    for rel in gone:
        path = target / rel
        if path.is_symlink() or path.exists():
            path.unlink()
        parent = path.parent
        while parent != target and parent.is_dir() and not any(parent.iterdir()):
            parent.rmdir()
            parent = parent.parent
    for rel, (mode, data) in files.items():
        write_file(target, rel, mode, data)
    if gone:
        git(target, "rm", "-q", "--cached", "--ignore-unmatch",
            "--pathspec-from-file=-", "--pathspec-file-nul", input=nul_list(gone))
    git(target, "add", "-f", "--pathspec-from-file=-", "--pathspec-file-nul",
        input=nul_list(sorted(files)))
    staged = [p for p in git(target, "ls-files", "-z", binary=True).stdout.split(b"\0") if p]
    if len(staged) != len(files):
        raise Refusal("target index holds %d files, export has %d" % (len(staged), len(files)))


def commit(target, src):
    if git(target, "rev-parse", "--verify", "-q", "HEAD", check=False).returncode == 0:
        if git(target, "diff", "--cached", "--quiet", check=False).returncode == 0:
            return None
    sha7 = git(src, "rev-parse", "--short=7", "HEAD").stdout.strip()
    git(target, *(STRICT_IDENTITY + ["commit", "-q", "-m",
                                     "Update public snapshot (source %s)" % sha7]))
    return git(target, "rev-parse", "HEAD").stdout.strip()


def restore(target, is_repo, existed, head, files):
    """Undo a failed apply: back to the target's last commit, ignored files untouched.

    Returns True only when the target is verifiably back where it was."""
    try:
        if not is_repo:
            shutil.rmtree(str(target), ignore_errors=True)
            if existed:
                target.mkdir()
                return not any(target.iterdir())
            return not target.exists()
        git(target, "reset", "-q", check=False)
        git(target, "checkout", "-q", "HEAD", "--", ".", check=False)
        for rel in git(target, "ls-files", "-z", "--others", binary=True).stdout.split(b"\0"):
            rel = rel.decode("utf-8", "surrogateescape")
            if rel and rel in files:
                (target / rel).unlink()
        now = git(target, "rev-parse", "-q", "--verify", "HEAD", check=False).stdout.strip()
        status = git(target, "status", "--porcelain", "--untracked-files=all", check=False)
        return now == head and status.returncode == 0 and not status.stdout.strip()
    except (OSError, Refusal):
        return False


def publish(target, src, files, is_repo):
    existed = target.exists()
    head = ""
    if is_repo:
        head = git(target, "rev-parse", "-q", "--verify", "HEAD", check=False).stdout.strip()
    try:
        if not is_repo:
            target.mkdir(parents=True, exist_ok=True)
            git(target, "init", "-q")
        apply_export(target, files)
        return commit(target, src)
    except BaseException as e:
        if restore(target, is_repo, existed, head, files):
            note = "target restored to its last commit"
        else:
            note = ("target NOT restored: it may hold a partial export; recover it by hand "
                    "(README, 'Publishing the public copy': the reset and checkout step)")
        if isinstance(e, Refusal):
            raise Refusal("%s\n%s" % (e, note))
        print("publish: %s" % note, file=sys.stderr)
        raise


def main(argv=None):
    ap = argparse.ArgumentParser(description="Export the public part of this repo.")
    ap.add_argument("--target", required=True, help="the public repo directory")
    ap.add_argument("--manifest", help="manifest file (default: scripts/public-manifest.json at HEAD)")
    ap.add_argument("--dry-run", action="store_true", help="check everything, write nothing")
    args = ap.parse_args(argv)
    try:
        src = source_root()
        target = real(args.target)
        manifest = load_manifest(src, args.manifest)
        files = build_export(src, manifest)
        problems = scan(files, manifest["scan"])
        if problems:
            lines = ["%s: %s %r" % (p, label, m.decode("utf-8", "replace"))
                     for p, label, m in problems]
            raise Refusal("scan found %d problem(s); nothing exported:\n  %s"
                          % (len(problems), "\n  ".join(lines)))
        is_repo = check_target(target, src)
        if args.dry_run:
            print("dry run: %d files would be published to %s" % (len(files), target))
            return 0
        sha = publish(target, src, files, is_repo)
    except Refusal as e:
        print("publish: %s" % e, file=sys.stderr)
        return 1
    if sha is None:
        print("no changes")
    else:
        print("published %d files, commit %s" % (len(files), sha))
    return 0


if __name__ == "__main__":
    sys.exit(main())
