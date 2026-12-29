#!/usr/bin/env python3
"""Read, lint, number, verify and freeze PRD files.

A PRD is a markdown file `product/prd/NNN_slug.md` with flat frontmatter and one
fenced ```json block holding {"checks": [...]}. Each check:
  id      AC1, G1, ...
  ac      GIVEN / WHEN / THEN in one sentence
  cmd     shell command run with `bash -c` from the root; exit 0 = PASS
  kind    "new" (default: fails before the work, passes after) or "guard" (passes before and after)
  manual  a step a human performs instead of cmd; reported as MANUAL, never run
  timeout_s  optional seconds (int 1..3600) for this cmd; else config `verify.timeout_s`
          at the git top level of the root, else 300

Subcommands:
  next-id [--dir D]                         next free id, zero-padded to 3 digits
  list [--dir D] [--json]                   frontmatter of every PRD (text: file name last)
  lint [FILE... | --dir D] [--since N]      format problems, one per line; exit 1 if any
  verify FILE [--red [--skip-guards]] [--json] [--root R] [--verbose]
                                            run the checks; --red = pre-work mode;
                                            exit 3 when the safety gate blocked a check
  approve-check FILE [--id ID]              approve blocked check commands (terminal only)
  status FILE NEW                           move a PRD to a new status
  freeze-check [--staged]                   block changes to shipped PRDs

Safety gate: before a `cmd` runs, `check_problems` matches it against a denylist (sudo, rm
outside the repo, download piped to a shell, git push/reset --hard/clean -f, writes outside
the repo, network, kill, ...). A match that the owner has not approved by its sha256 in
<git common dir>/pa-approved-checks.json (or $PA_APPROVED_CHECKS) is not run: BLOCKED,
exit 3. It stops accidents and careless or injected commands; it is not a sandbox.

next-id, list and freeze-check use `prd_dir` from .poweragents/config.json at the git
top level (default product/prd); an explicit --dir wins. In a linked worktree of a
`trace: local` project (no PRD file is tracked) next-id and list read the main checkout's
PRD directory. verify runs the check commands from the git top level of the current
directory (--root to override), wherever the PRD file lives.

Stdlib only, Python >= 3.9.
"""
import argparse
import copy
import datetime
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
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

DEFAULT_DIR = "product/prd"
LEGACY_BELOW = 0  # default of config `legacy_below`: ids below it are the old format, unlinted
TIMEOUT = 300  # default seconds per check
MAX_TIMEOUT = 3600
EXIT_BLOCKED = 3

NUMBERED = re.compile(r"^([0-9]{3})_")
FILENAME = re.compile(r"^([0-9]{3})_[a-z0-9-]+\.md$")
ID_VALUE = re.compile(r"^PRD-([0-9]{3})$")
JSON_BLOCK = re.compile(r"^```json[ \t]*\n(.*?)\n```[ \t]*$", re.M | re.S)
CONFIG = ".poweragents/config.json"

REQUIRED = ["id", "status", "class", "type", "risk", "needs", "fixes", "touch", "created"]
ENUMS = {
    "status": ["draft", "ready", "building", "review", "shipped"],
    "class": ["S", "M", "L", "X"],
    "type": ["feature", "fix", "refactor", "docs", "tooling", "research"],
    "risk": ["low", "medium", "high"],
}
INT_LISTS = ("needs", "fixes")
MOVES = {
    ("draft", "ready"),
    ("ready", "building"),
    ("building", "shipped"),
    ("building", "ready"),
    ("building", "review"),
    ("review", "building"),
    ("review", "shipped"),
}
AFTER_SHIP = "## After ship"


# ---------------------------------------------------------------- parsing

def split_frontmatter(text):
    """Return (frontmatter lines, start index, end index) or None when absent."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return lines[1:i], 1, i
    return None


def parse_value(key, raw):
    raw = raw.strip()
    if raw.startswith("[") and raw.endswith("]"):
        items = [x.strip() for x in raw[1:-1].split(",") if x.strip()]
        if key in INT_LISTS:
            out = []
            for item in items:
                try:
                    out.append(int(item))
                except ValueError:
                    out.append(item)
            return out
        return items
    return raw


def parse_frontmatter(text):
    """Flat `key: value` lines; inline lists; no nesting. None when absent."""
    split = split_frontmatter(text)
    if split is None:
        return None
    data = {}
    for line in split[0]:
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = parse_value(key.strip(), value)
    return data


def load_checks(text):
    """Return (checks or None, problems)."""
    found = []
    problems = []
    for block in JSON_BLOCK.findall(text):
        try:
            data = json.loads(block)
        except ValueError as exc:
            problems.append("invalid JSON block: %s" % exc)
            continue
        if isinstance(data, dict) and "checks" in data:
            found.append(data["checks"])
    if not found and not problems:
        problems.append('no ```json block holding {"checks": [...]}')
    elif len(found) > 1:
        problems.append("%d checks blocks, expected exactly one" % len(found))
    if not found:
        return None, problems
    checks = found[0]
    if not isinstance(checks, list):
        return None, problems + ['"checks" is not a list']
    return checks, problems


def numbered_files(directory):
    d = Path(directory)
    if not d.is_dir():
        return []
    return sorted(p for p in d.iterdir() if p.is_file() and NUMBERED.match(p.name))


def file_number(path):
    m = NUMBERED.match(Path(path).name)
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- prd_dir

def top_level():
    """The git top level of the cwd, or the cwd outside git."""
    try:
        proc = subprocess.run(["git", "rev-parse", "--show-toplevel"], stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, universal_newlines=True)
    except OSError:
        return Path.cwd()
    out = proc.stdout.strip()
    return Path(out) if proc.returncode == 0 and out else Path.cwd()


def configured_prd_dir(top):
    """`prd_dir` of .poweragents/config.json, relative, without './' or a trailing '/'; else
    DEFAULT_DIR (a missing file, bad JSON, a non-string or an absolute value)."""
    try:
        value = json.loads((top / CONFIG).read_text(encoding="utf-8")).get("prd_dir")
    except (OSError, ValueError, AttributeError):
        return DEFAULT_DIR
    if not isinstance(value, str):
        return DEFAULT_DIR
    value = value.strip()
    while value.startswith("./"):
        value = value[2:]
    value = value.rstrip("/")
    if not value or value.startswith("/") or Path(value).is_absolute():
        return DEFAULT_DIR
    return value


def legacy_below(top=None):
    """Config `legacy_below` at the git top level (a project's ids below it use the old
    format and are never linted or launched); default 0."""
    top = top or top_level()
    try:
        value = json.loads((Path(top) / CONFIG).read_text(encoding="utf-8")).get("legacy_below")
        return int(value or LEGACY_BELOW)
    except (OSError, ValueError, AttributeError, TypeError):
        return LEGACY_BELOW


def timeout_problem(name, value):
    """Why `value` is not a check timeout, or None when it is one."""
    if type(value) is int and 1 <= value <= MAX_TIMEOUT:  # not bool
        return None
    return "%s: %r is not an integer from 1 to %d" % (name, value, MAX_TIMEOUT)


def config_timeout(root):
    """(`verify.timeout_s` at the git top level of `root` or None, problem or None)."""
    try:
        proc = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              universal_newlines=True)
        top = proc.stdout.strip() if proc.returncode == 0 else ""
    except OSError:
        top = ""
    try:
        data = json.loads((Path(top or root) / CONFIG).read_text(encoding="utf-8"))
        value = data["verify"]["timeout_s"]
    except (OSError, ValueError, KeyError, TypeError):
        return None, None
    problem = timeout_problem("%s: verify.timeout_s" % CONFIG, value)
    return (None, problem) if problem else (value, None)


def check_timeout(check, configured):
    """(seconds, source) for one check; an invalid `timeout_s` falls through."""
    if "timeout_s" in check and not timeout_problem("timeout_s", check["timeout_s"]):
        return check["timeout_s"], "check"
    if configured is not None:
        return configured, "config"
    return TIMEOUT, "default"


def prd_dir(explicit=None):
    """The PRD directory: an explicit --dir, else the configured one at the top level (the
    main checkout's in `trace: local`, where a linked worktree has no PRD files)."""
    if explicit:
        return explicit
    top = top_level()
    try:
        if trace.settings(top)[0] == "local":
            return str(trace.main_checkout(top) / configured_prd_dir(trace.main_checkout(top)))
    except trace.TraceError:
        pass
    return str(top / configured_prd_dir(top))


# ---------------------------------------------------------------- next-id / list

def cmd_next_id(args):
    nums = [file_number(p) for p in numbered_files(prd_dir(args.dir))]
    print("%03d" % (max(nums) + 1 if nums else 1))
    return 0


def cmd_list(args):
    rows = []
    for path in numbered_files(prd_dir(args.dir)):
        fm = parse_frontmatter(path.read_text(encoding="utf-8")) or {}
        row = {"file": path.name}
        for key in ("id", "status", "class", "type", "risk", "needs", "fixes", "touch"):
            row[key] = fm.get(key, [] if key in ("needs", "fixes", "touch") else "")
        rows.append(row)
    if args.json:
        print(json.dumps(rows, indent=1))
    else:
        for r in rows:
            print("\t".join([
                r["id"] or r["file"], r["status"], r["class"], r["type"], r["risk"],
                ",".join(str(x) for x in r["needs"]),
                ",".join(str(x) for x in r["fixes"]),
                ",".join(r["touch"]),
                r["file"],
            ]))
    return 0


# ---------------------------------------------------------------- lint

def lint_file(path, existing):
    """Problems of one PRD file. `existing` = set of PRD numbers in its directory."""
    name = Path(path).name
    problems = []
    m = FILENAME.match(name)
    if not m:
        problems.append("filename must match NNN_kebab-slug.md (no letter after the digits)")
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        return ["cannot read: %s" % exc]
    fm = parse_frontmatter(text)
    if fm is None:
        return problems + ["no frontmatter between the first two '---' lines"]
    for key in REQUIRED:
        if key not in fm:
            problems.append("missing key: %s" % key)
    for key, allowed in ENUMS.items():
        if key in fm and fm[key] not in allowed:
            problems.append("%s: %r is not one of %s" % (key, fm[key], "|".join(allowed)))
    if "id" in fm:
        idm = ID_VALUE.match(str(fm["id"]))
        if not idm:
            problems.append("id: %r is not PRD-NNN" % fm["id"])
        elif m and idm.group(1) != m.group(1):
            problems.append("id: %s does not match the filename number %s" % (fm["id"], m.group(1)))
    for key in INT_LISTS:
        if key not in fm:
            continue
        value = fm[key]
        if not isinstance(value, list):
            problems.append("%s: must be an inline list like [25, 26]" % key)
            continue
        for item in value:
            if not isinstance(item, int):
                problems.append("%s: %r is not an integer" % (key, item))
            elif item not in existing:
                problems.append("%s: PRD %d does not exist" % (key, item))
    if "touch" in fm and not isinstance(fm["touch"], list):
        problems.append("touch: must be an inline list")
    checks, check_problems = load_checks(text)
    problems.extend(check_problems)
    if checks is not None:
        seen = set()
        for i, check in enumerate(checks):
            if not isinstance(check, dict):
                problems.append("check #%d is not an object" % (i + 1))
                continue
            cid = check.get("id")
            label = cid if cid else "#%d" % (i + 1)
            if not cid:
                problems.append("check %s has no id" % label)
            elif cid in seen:
                problems.append("duplicate check id: %s" % cid)
            seen.add(cid)
            if "cmd" not in check and "manual" not in check:
                problems.append("check %s has neither cmd nor manual" % label)
            if check.get("kind", "new") not in ("new", "guard"):
                problems.append("check %s: kind %r is not new|guard" % (label, check.get("kind")))
            if "timeout_s" in check:
                problem = timeout_problem("check %s: timeout_s" % label, check["timeout_s"])
                if problem:
                    problems.append(problem)
    return problems


def cmd_lint(args):
    if args.since is None:
        args.since = legacy_below()
    out = []
    warnings = []
    if args.dir:
        files = numbered_files(args.dir)
        existing = {file_number(p) for p in files}
        targets = [p for p in files if file_number(p) >= args.since]
        nums = sorted(file_number(p) for p in targets)
        for a, b in zip(nums, nums[1:]):
            if a == b:
                out.append("%s: duplicate id %03d" % (args.dir, a))
            elif b != a + 1:
                out.append("%s: gap in ids between %03d and %03d" % (args.dir, a, b))
    else:
        if not args.files:
            print("lint: give FILE... or --dir", file=sys.stderr)
            return 2
        targets = []
        existing_by_dir = {}
        for f in args.files:
            num = file_number(f)
            if num is not None and num < args.since:
                continue  # legacy format
            targets.append(Path(f))
    for path in targets:
        if not args.dir:
            parent = path.parent
            if parent not in existing_by_dir:
                existing_by_dir[parent] = {file_number(p) for p in numbered_files(parent)}
            existing = existing_by_dir[parent]
        for problem in lint_file(path, existing):
            out.append("%s: %s" % (path, problem))
        warnings.extend("%s: warning: %s" % (path, w) for w in lint_warnings(path))
    config_problem = config_timeout(top_level())[1]
    if config_problem:
        out.append(config_problem)
    for line in out + warnings:
        print(line)
    return 1 if out else 0  # warnings never change the exit code


def blocked_checks(path, root="."):
    """[(id, cmd, reasons)] of the cmd checks the safety gate blocks now."""
    try:
        checks, _ = load_checks(Path(path).read_text(encoding="utf-8"))
    except OSError:
        return []
    out = []
    approved = load_approved(root)
    for check in checks or []:
        if isinstance(check, dict) and isinstance(check.get("cmd"), str):
            reasons = gate(check["cmd"], root, approved)
            if reasons:
                out.append((check.get("id", "?"), check["cmd"], reasons))
    return out


def lint_warnings(path):
    return ["check %s would be BLOCKED: %s" % (cid, "; ".join(reasons))
            for cid, _, reasons in blocked_checks(path)]


# ---------------------------------------------------------------- check safety gate
#
# A denylist against a model's ACCIDENTAL harmful command; NOT a sandbox against a hostile
# PRD author. A small lexer keeps quoting (shlex drops it); whatever construct it does not
# model fails closed ("cannot analyse"). A blocked command is never run; the owner approves
# one exact command (by its sha256) in a terminal with `approve-check`.

CANNOT = "cannot analyse: %s (the gate does not run a command it cannot read)"
SHELLS = ("sh", "bash", "zsh", "dash", "ksh", "ash")
OTHER_SHELLS = ("fish", "csh", "tcsh", "pwsh", "powershell", "hush", "msh", "mksh", "yash",
                "posh", "rc", "es", "xonsh", "nu", "elvish")  # not modelled: always blocked
SHELL_ARG_OPTS = ("--rcfile", "--init-file")  # long shell options that take a value
BASH_LONG = ("rcfile", "init-file", "login", "interactive", "norc", "noprofile", "posix",
             "noediting", "restricted", "verbose", "version", "help", "debugger",
             "dump-strings", "dump-po-strings", "protected", "wordexp", "pretty-print")
PIPE_SHELLS = SHELLS + ("python", "python3", "perl", "ruby", "node")
KEYWORDS = ("!", "if", "then", "elif", "else", "fi", "do", "done", "while", "until", "{", "}",
            "esac")
SEPARATORS = ("\n", ";", ";;", ";&", ";;&", "&", "&&", "||", "(", ")", "|", "|&")
REDIRECTS = ("<", ">", ">>", ">|", "&>", "&>>", "<>", ">&", "<&", "<<", "<<-", "<<<")
WRITE_REDIRECTS = (">", ">>", ">|", "&>", "&>>", "<>", ">&")
OPERATORS = sorted(set(SEPARATORS[1:] + REDIRECTS), key=len, reverse=True)
OP_CHARS = "();<>|&"
WRITERS = ("tee", "cp", "mv", "ln", "install", "touch", "mkdir", "rmdir", "truncate")
NETWORK = ("curl", "wget", "nc", "ncat", "netcat", "ssh", "scp", "sftp", "ftp", "telnet",
           "rsync", "gh")
INSTALLERS = ("npm", "pnpm", "yarn", "bun", "pip", "pip3", "brew", "gem", "cargo", "uv",
              "pipx", "poetry", "go", "apt", "apt-get")
INSTALL_VERBS = ("install", "i", "add", "get", "ci", "dlx", "upgrade", "reinstall", "x",
                 "exec")
RUNNERS = ("npx", "bunx", "uvx", "pnpx")  # fetch and run a package: always network
GIT_REMOTE = ("clone", "fetch", "pull", "ls-remote", "push", "send-pack")
# `git -c` and `git config` writes: only these keys; anything else may make git run a program
GIT_SAFE_KEYS = ("user.", "advice.", "color.", "init.defaultbranch", "commit.gpgsign",
                 "tag.gpgsign", "gc.auto", "core.autocrlf", "core.quotepath", "core.filemode",
                 "pull.rebase", "protocol.file.allow", "safe.directory")
GIT_CONFIG_READ = ("--get", "--get-all", "--get-regexp", "--list", "-l", "--show-origin")
GIT_PROGRAM_ENV = ("GIT_EXTERNAL_DIFF", "GIT_SSH", "GIT_SSH_COMMAND", "GIT_EDITOR",
                   "GIT_SEQUENCE_EDITOR", "GIT_PAGER", "GIT_ASKPASS", "GIT_PROXY_COMMAND",
                   "GIT_EXEC_PATH", "GIT_CONFIG", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM",
                   "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT", "GIT_DIR", "GIT_WORK_TREE")
SHELL_STARTUP_ENV = ("BASH_ENV", "ZDOTDIR")  # a file a starting shell runs first
PROMPT_ENV = ("PS0", "PS1", "PS2", "PS4", "PROMPT_COMMAND")  # bash -i and set -x expand them
# ENV is read only by an interactive shell: checked where a shell starts with -i


def _program_env(name):
    """Why assigning NAME makes a program run what the gate cannot see, else None."""
    if name in GIT_PROGRAM_ENV or name.startswith("GIT_CONFIG_"):
        return "makes git run a program"
    if name in SHELL_STARTUP_ENV:
        return "makes a shell run a file first"
    if name in ("CDPATH", "cdpath"):  # zsh ties cdpath to CDPATH
        return "changes where cd goes"
    if name in PROMPT_ENV:
        return "a prompt the shell expands can run commands"
    if name in ("BASHOPTS", "SHELLOPTS"):  # a starting bash reads them: extglob, and more
        return "sets shell options the gate does not model"
    return None


TEMP_DIRS = ("/private/tmp", "/private/var/folders")  # compared after _canon
DEVICES = ("/dev/null", "/dev/stdout", "/dev/stderr")
# The two markers hold a NUL, which check_problems refuses in a check: they cannot be forged
TMPDIR_MARK = "/tmp/\0tmpdir"  # what $TMPDIR stands for: a temp root of its own
MKTEMP = "/\0mktemp"  # appended to the directory mktemp creates its entry in
MARKS = (os.path.basename(TMPDIR_MARK), os.path.basename(MKTEMP))
TEMP_ROOTS = TEMP_DIRS + ("/private" + TMPDIR_MARK,)
FIND_SAFE_EXEC = ("grep", "egrep", "fgrep", "head", "tail", "cat", "wc", "ls", "stat", "file",
                  "test", "[", "basename", "dirname", "echo", "printf", "shasum", "sha256sum",
                  "md5", "md5sum")
NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
ASSIGN = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(\[[^\]]*\])?(\+?)=")
VARFORM = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(?:(:?[-=+?])(.*))?$", re.S)
# Wrappers that run their arguments as a command: (short options taking a value,
# short flags, long options taking a value, long flags, positional words before the command)
WRAPPERS = {
    "env": ("u", "i0v", ("--unset",), ("--ignore-environment", "--null", "--debug"), 0),
    "command": ("", "p", (), (), 0),
    "exec": ("a", "cl", (), (), 0),
    "time": ("", "p", (), (), 0),
    "nohup": ("", "", (), (), 0),
    "nice": ("n", "", ("--adjustment",), (), 0),
    "builtin": ("", "", (), (), 0),
    "timeout": ("sk", "v", ("--signal", "--kill-after"), ("--preserve-status", "--foreground",
                                                         "--verbose"), 1),
    "caffeinate": ("tw", "dimsu", (), (), 0),
    "stdbuf": ("ioe", "", ("--input", "--output", "--error"), (), 0),
    "xargs": ("IinPLlsdEea", "0rtxp", ("--max-args", "--max-procs", "--delimiter",
                                       "--arg-file", "--max-lines", "--max-chars", "--eof",
                                       "--replace"),
              ("--null", "--no-run-if-empty", "--verbose", "--exit", "--interactive"), 0),
    "gtimeout": ("sk", "v", ("--signal", "--kill-after"), ("--preserve-status", "--foreground",
                                                          "--verbose"), 1),
    "ionice": ("cnp", "t", ("--class", "--classdata", "--pid"), ("--ignore",), 0),
    "setsid": ("", "cfw", (), ("--ctty", "--fork", "--wait"), 0),
    "flock": ("wE", "sxuneo", ("--timeout", "--conflict-exit-code"),
              ("--shared", "--exclusive", "--unlock", "--nonblock", "--close", "--no-fork"), 1),
    "arch": ("", "", (), (), 0),  # parsed by hand: -arch X, -e X, -d X, -x86_64, ...
    "watch": ("n", "dtbegxcpwr", ("--interval",), ("--differences", "--no-title", "--beep",
                                                   "--errexit", "--chgexit", "--exec",
                                                   "--color", "--precise"), 0),
    "parallel": ("", "", (), (), 0),  # its targets come from its input, like xargs
    "busybox": ("", "", (), (), 0),
    "uv run": ("p", "qv", ("--with", "--python", "--project", "--directory", "--env-file",
                           "--extra", "--group", "--package", "--with-requirements"),
               ("--no-sync", "--frozen", "--locked", "--isolated", "--no-project",
                "--offline"), 0),
}


class Unparseable(Exception):
    pass


class Word(object):
    """parts: ('lit', text, quoted) | ('var', name, plain, default) | ('sub', text) |
    ('psub', text) | ('arith', text)."""

    def __init__(self):
        self.parts = []
        self.brace = False
        self.dq = set()  # indices of the expansion parts inside double quotes

    def add(self, text, quoted):
        if self.parts and self.parts[-1][0] == "lit" and self.parts[-1][2] == quoted:
            self.parts[-1] = ("lit", self.parts[-1][1] + text, quoted)
        else:
            self.parts.append(("lit", text, quoted))

    def literal(self):
        """The text when the word has no expansion, else None."""
        if all(p[0] == "lit" for p in self.parts):
            return "".join(p[1] for p in self.parts)
        return None

    def quoted(self):
        return any(p[0] == "lit" and p[2] for p in self.parts)

    def glob(self):
        return any(p[0] == "lit" and not p[2] and re.search(r"[*?\[]", p[1])
                   for p in self.parts)

    def subs(self):
        return [p[1] for p in self.parts if p[0] in ("sub", "psub")]

    def assignment(self):
        """(name, value word) for an unquoted NAME=value word, else None."""
        if not self.parts or self.parts[0][0] != "lit" or self.parts[0][2]:
            return None
        m = ASSIGN.match(self.parts[0][1])
        if not m:
            return None
        if m.group(2) or m.group(3):
            raise Unparseable("array or += assignment")
        value = Word()
        rest = self.parts[0][1][m.end():]
        if rest:
            value.add(rest, False)
        value.parts += self.parts[1:]
        return m.group(1), value


class Doc(object):
    def __init__(self, op, delim, quoted):
        self.op, self.delim, self.quoted, self.body = op, delim, quoted, None


def _closing(text, i, opener, closer):
    """Index just past the `closer` that balances an `opener` before index i."""
    depth, quote = 1, None
    while i < len(text):
        c = text[i]
        if quote == "'":
            if c == "'":
                quote = None
        elif c == "\\":
            i += 1
        elif quote == '"':
            if c == '"':
                quote = None
        elif c in "'\"":
            quote = c
        elif c == opener:
            depth += 1
        elif c == closer:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise Unparseable("unbalanced %s" % opener)


def _substitution(text, i):
    """(part, end) for `$(` or a backtick at text[i]."""
    if text[i] == "`":
        j = i + 1
        while j < len(text) and text[j] != "`":
            j += 2 if text[j] == "\\" else 1
        if j >= len(text):
            raise Unparseable("unbalanced backtick")
        inner = re.sub(r"\\([`$\\])", r"\1", text[i + 1:j])
        part, end = ("sub", inner), j + 1
    elif text.startswith("$(\\\n", i):
        raise Unparseable("$( before a backslash-newline")  # bash joins: $(\<nl>( is $((
    elif text.startswith("$((", i):
        end = _closing(text, i + 2, "(", ")")
        inner = text[i + 2:end - 1]
        if inner.startswith("(") and inner.endswith(")"):
            if "$(" in inner or "`" in inner:
                raise Unparseable("substitution inside arithmetic")
            return ("arith", inner), end
        part = ("sub", inner)
    else:
        end = _closing(text, i + 2, "(", ")")
        part = ("sub", text[i + 2:end - 1])
    if re.search(r"(^|[^<])<<-?[ \t]*['\"\\]?[A-Za-z_]", part[1]) or \
            re.search(r"\bcase\b", part[1]):
        raise Unparseable("heredoc or case inside a substitution")
    return part, end


def _subscript_end(text):
    """Index of the `]` that closes the `[` at text[0]."""
    depth = 0
    for k, ch in enumerate(text):
        depth += {"[": 1, "]": -1}.get(ch, 0)
        if depth == 0:
            return k
    raise Unparseable("unbalanced [ in ${...}")


def _dollar(text, i, quoted=False):
    """(parts, end) for a `$` at text[i] (not `$(`); no parts for a literal '$'. Inside double
    quotes or a heredoc body a `$` before a quote is a literal `$`. A ${name[sub]} subscript
    and a ${name:offset:length} offset are arithmetic: ('arith', text) parts follow the var."""
    nxt = text[i + 1] if i + 1 < len(text) else ""
    if text.startswith("\\\n", i + 1):  # bash joins the lines first: "$\<nl>(cmd)" is $(cmd)
        raise Unparseable("a $ before a backslash-newline")
    if nxt in ("'", '"'):
        if quoted:
            return [], i + 1
        raise Unparseable("$'...' or $\"...\" quoting")
    if nxt == "[":
        raise Unparseable("$[ ] arithmetic")
    if nxt == "{":
        end = _closing(text, i + 2, "{", "}")
        inner = text[i + 2:end - 1]
        if "$\\\n" in inner:
            raise Unparseable("a $ before a backslash-newline")
        m = VARFORM.match(inner)
        if not m:
            head = re.match(r"^[#!]?([A-Za-z_][A-Za-z0-9_]*)", inner)
            if head and "$(" not in inner and "`" not in inner:
                parts, rest = [("var", head.group(1), False, None)], inner[head.end():]
                if rest.startswith("["):
                    close = _subscript_end(rest)
                    if rest[1:close] not in ("@", "*"):
                        parts.append(("arith", rest[1:close]))
                    rest = rest[close + 1:]
                if rest.startswith(":") and rest[1:2] not in ("-", "=", "+", "?"):
                    parts.append(("arith", rest[1:]))
                elif rest[:1] == "=" or rest[:2] == ":=":
                    raise Unparseable("assigning parameter expansion")  # ${a[0]:=v}
                elif re.search(r"\$[{(\[]", rest):  # ${s/a/${b[i=1]}}; a plain $name passes
                    raise Unparseable("expansion inside ${...}")
                elif rest and rest[0] not in "#%/^,:" and not (
                        inner[:1] == "!" and rest in ("*", "@")):
                    raise Unparseable("parameter expansion ${%s}" % inner[:20])  # ${x@P}
                if inner[:1] == "!" and not re.fullmatch(r"!\w+([*@]|\[[@*]\])", inner):
                    raise Unparseable("indirect expansion ${!...}")  # reads a name as code
                return parts, end
            if re.match(r"^[0-9@*#?$!-]$", inner):
                return [("var", inner, False, None)], end
            raise Unparseable("parameter expansion ${%s}" % inner[:20])
        op, default = m.group(2), m.group(3)
        if op is None:
            return [("var", m.group(1), True, None)], end
        if "=" in op:
            raise Unparseable("assigning parameter expansion")
        if re.search(r"[$`'\"\\]", default or ""):
            raise Unparseable("expansion inside ${...}")
        return [("var", m.group(1), False, default if "-" in op else None)], end
    m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", text[i + 1:])
    if m:
        return [("var", m.group(0), True, None)], i + 1 + m.end()
    if nxt and nxt in "0123456789@*#?$!-":
        return [("var", nxt, False, None)], i + 2
    return [], i + 1


def _body_parts(body):
    """The expansions bash performs in an unquoted heredoc body, as Word parts."""
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c == "\\":
            i += 2
            continue
        if c == "`" or body.startswith("$(", i):
            part, i = _substitution(body, i)
            out.append(part)
            continue
        if c == "$":
            parts, i = _dollar(body, i, quoted=True)
            out += parts
            continue
        i += 1
    return out


def _body_subs(body):
    """Command substitutions bash expands in an unquoted heredoc body."""
    return [p[1] for p in _body_parts(body) if p[0] == "sub"]


def _glob_paren(toks, word, text, i, mode):
    """Refuse a `(` at text[i] that bash -O extglob or zsh reads as a glob (F1): one glued to
    the end of a word (.@(git), .g(i)t), and in zsh one that opens a word after the command
    word ((.git|x)). Allowed: NAME() and NAME (), NAME=( and NAME+=(, a subshell at the
    start of a command, a case pattern after `in` and a `(` inside [[ ]]."""
    if word is not None:
        lit = word.literal()
        if lit is not None and not word.quoted() and (
                (NAME.match(lit) and text.startswith("()", i)) or
                re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*\+?=", lit)):
            return
        raise Unparseable("a ( glued to a word in %s text: a glob" % mode)
    if mode != "zsh" or text.startswith("()", i):
        return
    lits = _cmd_lits(toks)
    head = 0
    while head < len(lits) and lits[head] in ("do", "then", "else", "{"):
        head += 1
    if all(x in KEYWORDS + OPENERS + CLOSERS + ("time",) for x in lits) or (
            len(lits) == head + 3 and lits[head] == "case" and lits[-1] == "in"):
        return  # a case pattern follows `case WORD in`
    if _in_test(lits):
        return
    raise Unparseable("a ( that opens a word after the command word in zsh text: a glob")


def _zsh_flag(text, i, paren):
    """zsh reads $=x (split), $^x (rc expand) and $~x (glob) as flags on the expansion."""
    if paren == "zsh" and text[i + 1:i + 2] in ("=", "^", "~") and i + 1 < len(text):
        raise Unparseable("$%s in zsh text: splits or globs the value" % text[i + 1])


def _cmd_lits(toks):
    """The words of the command being lexed (since the last separator), as unquoted
    literals (None for a quoted or expanded word); a redirect target is no command word."""
    words = []
    for k in range(len(toks) - 1, -1, -1):
        kind, t = toks[k]
        if kind == "op" and t in SEPARATORS:
            break
        if kind == "word" and not (k and toks[k - 1][0] == "op" and toks[k - 1][1] in REDIRECTS):
            words.insert(0, t)  # `<<< [[` opens nothing
    return [None if w.quoted() else w.literal() for w in words]


def _in_test(lits):
    """True inside an open [[ ]] whose [[ is the command word."""
    if "[[" not in lits:
        return False
    at = lits.index("[[")
    return all(x in KEYWORDS + ("time",) for x in lits[:at]) and "]]" not in lits[at:]


def _lex(text, paren=None):
    """Tokens: ('op', str) | ('word', Word) | ('doc', Doc). paren: 'extglob' or 'zsh' when
    the text runs with globs that a ( starts (F1)."""
    toks, word, docs, want, i, n = [], None, [], None, 0, len(text)

    def end():
        nonlocal word, want
        if word is None:
            return
        # bash splits words first, then expands their unquoted {a,b} lists: a list with a
        # quoted or expanded part ({x,'a b'}, x{,'[i]'}) is one the gate cannot split (E)
        plain = "".join(p[1] if p[0] == "lit" and not p[2] else "\x02" for p in word.parts)
        for s in [m.start() for m in re.finditer(r"\{", plain)]:  # nested lists too
            span = plain[s:plain.rfind("}") + 1]
            if "\x02" in span and ("," in span or ".." in span):
                raise Unparseable("a brace list with a quoted or expanded part")
        first = word.parts[0] if word.parts else ("", "", True)
        if paren == "zsh" and first[0] == "lit" and not first[2] and first[1][:1] == "=" and (
                len(first[1]) > 1 or len(word.parts) > 1) and not _in_test(_cmd_lits(toks)):
            raise Unparseable("a word that starts with = in zsh text: =cmd is a path")
        if want:
            delim = word.literal()
            if delim is None or not NAME.match(delim.strip("\"'")):
                raise Unparseable("heredoc delimiter %r" % (delim or "?"))
            doc = Doc(want, delim, word.quoted())
            docs.append(doc)
            toks.append(("doc", doc))
            want = None
        else:
            toks.append(("word", word))
        word = None

    def cur():
        nonlocal word
        if word is None:
            word = Word()
        return word

    while i < n:
        c = text[i]
        if c in " \t":
            end()
            i += 1
        elif c == "\n":
            end()
            if want:
                raise Unparseable("heredoc without a delimiter")
            toks.append(("op", "\n"))
            i += 1
            for doc in docs:
                body = []
                while True:
                    if i >= n:
                        raise Unparseable("heredoc %s not terminated" % doc.delim)
                    j = text.find("\n", i)
                    j = n if j < 0 else j
                    line = text[i:j]
                    i = j + 1
                    if (line.lstrip("\t") if doc.op == "<<-" else line) == doc.delim:
                        break
                    body.append(line)
                doc.body = "\n".join(body)
            docs = []
        elif c == "#" and word is None:
            while i < n and text[i] != "\n":
                i += 1
        elif c == "\\":
            if i + 1 < n and text[i + 1] == "\n":
                i += 2
            else:
                cur().add(text[i + 1:i + 2], True)
                i += 2
        elif c == "'":
            j = text.find("'", i + 1)
            if j < 0:
                raise Unparseable("unterminated quote")
            cur().add(text[i + 1:j], True)
            i = j + 1
        elif c == '"':
            w = cur()
            before = list(w.parts)
            i += 1
            while True:
                if i >= n:
                    raise Unparseable("unterminated quote")
                d = text[i]
                if d == '"':
                    i += 1
                    break
                if d == "\\" and i + 1 < n:
                    if text[i + 1] in '$`"\\':
                        w.add(text[i + 1], True)
                    elif text[i + 1] != "\n":
                        w.add(text[i:i + 2], True)
                    i += 2
                elif d == "`" or text.startswith("$(", i):
                    part, i = _substitution(text, i)
                    w.dq.add(len(w.parts))
                    w.parts.append(part)
                elif d == "$":
                    _zsh_flag(text, i, paren)
                    parts, i = _dollar(text, i, quoted=True)
                    if parts:
                        w.dq.update(range(len(w.parts), len(w.parts) + len(parts)))
                        w.parts += parts
                    else:
                        w.add("$", True)
                else:
                    w.add(d, True)
                    i += 1
            if w.parts == before:  # "" quotes the word wherever it stands: [""[ is no [[
                w.add("", True)
        elif c == "`" or text.startswith("$(", i):
            part, i = _substitution(text, i)
            cur().parts.append(part)
        elif c == "$":
            _zsh_flag(text, i, paren)
            parts, i = _dollar(text, i)
            if parts:
                cur().parts += parts
            else:
                cur().add("$", False)
        elif c in "<>" and text.startswith("(", i + 1):
            end()
            j = _closing(text, i + 2, "(", ")")
            w = Word()
            w.parts.append(("psub", text[i + 2:j - 1]))
            toks.append(("word", w))
            i = j
        elif c in OP_CHARS:
            if paren and c == "(" and not text.startswith("((", i):
                _glob_paren(toks, word, text, i, paren)
            if word is not None and c in "<>":
                lit = word.literal()
                if lit is not None and not word.quoted() and lit.isdigit():
                    word = None  # a file descriptor number
                elif lit is not None and re.match(r"^\{\w+\}$", lit):
                    raise Unparseable("{var} redirect")
            end()
            op = next(o for o in OPERATORS + list(OP_CHARS) if text.startswith(o, i))
            if op == "(" and (text.startswith("((", i) or text.startswith("(\\\n", i)):
                raise Unparseable("(( arithmetic command")  # bash joins (\<nl>( first
            toks.append(("op", op))
            i += len(op)
            if op in ("<<", "<<-"):
                want = op
        elif c == "{":
            j = i + 1
            while j < n and text[j] not in " \t\n;&|<>()}":
                j += 1
            inner = text[i + 1:j]
            if j < n and text[j] == "}" and ("," in inner or ".." in inner):
                if ".." in inner or re.search(r"[{$`'\"\\]", inner):
                    raise Unparseable("brace expansion {%s}" % inner[:20])
                cur().add(text[i:j + 1], False)  # {a,b}: every alternative is checked
                word.brace = True
                i = j + 1
                continue
            cur().add(c, False)
            i += 1
        else:
            cur().add(c, False)
            i += 1
    end()
    if want or docs:
        raise Unparseable("heredoc not terminated")
    return toks


class Cmd(object):
    def __init__(self, pipe, piped):
        self.pipe, self.piped, self.words, self.redirs = pipe, piped, [], []
        self.cond = False   # after && or ||: may not run
        self.nested = False  # in a subshell, a block, a loop or a case arm
        self.after = None    # the operator that ended it (| or & mean another process)
        self.lst = 0         # the and-or list it belongs to
        self.ors = False     # an || came before it in its list
        self.bg = False      # its list runs in the background
        self.funcdef = False  # NAME ( ): a function definition
        self.dbl = False  # its [[ ... ]] was read as one test

    def top(self):
        """True when an assignment here runs in the checking shell itself, and does so
        whenever the later commands of its && chain run (`cond` limits it to that chain)."""
        return not (self.ors or self.bg or self.nested or self.piped or
                    self.after in ("|", "|&", "&"))


OPENERS = ("if", "while", "until", "for", "select", "case", "{")
CLOSERS = ("fi", "done", "esac", "}")


def _parse(tokens):
    """Simple commands in order; `[[ ... ]]` keeps its operators as words; `case` patterns
    are skipped (they are not commands)."""
    cmds, cmd, pipe, piped, i = [], None, 0, False, 0
    cond, parens, blocks, cases, pattern = False, 0, 0, 0, False
    lst, ors = 0, False
    while i < len(tokens):
        kind, tok = tokens[i]
        if pattern:  # a case pattern up to `)`, or the closing esac
            if kind == "word" and tok.literal() == "esac" and not tok.quoted():
                pattern, cases, blocks = False, cases - 1, max(0, blocks - 1)
            elif kind == "op" and tok == ")":
                pattern = False
            elif kind == "word" and (tok.subs() or any(p[0] == "arith" for p in tok.parts)):
                raise Unparseable("substitution or arithmetic in a case pattern")
            elif kind == "op" and tok not in ("(", "|", "\n"):
                raise Unparseable("case pattern")
            i += 1
            continue
        if cmd is None:
            cmd = Cmd(pipe, piped)
            cmd.cond, cmd.nested = cond, bool(parens or blocks)
            cmd.lst, cmd.ors = lst, ors
        # a quoted "[[" is an ordinary command name: only a plain [[ opens a test, and only
        # a plain ]] ends it (A)
        if kind == "word" and tok.literal() == "[[" and not tok.quoted() and not cmd.redirs and all(
                w.literal() in KEYWORDS + ("time",) and not w.quoted() for w in cmd.words):
            cmd.words.append(tok)
            i += 1
            while i < len(tokens) and not (tokens[i][0] == "word" and not tokens[i][1].quoted()
                                           and tokens[i][1].literal() == "]]"):
                k, t = tokens[i]
                if k == "op":
                    if t == "\n":
                        raise Unparseable("newline inside [[ ]]")
                    if t in SEPARATORS and t not in ("&&", "||", "(", ")"):
                        raise Unparseable("%s inside [[ ]]" % t)
                    w = Word()
                    w.add(t, True)
                    t = w
                elif k == "doc":
                    raise Unparseable("heredoc inside [[ ]]")
                cmd.words.append(t)
                i += 1
            if i >= len(tokens):
                raise Unparseable("unterminated [[")
            cmd.dbl = True
            i += 1
            continue
        if kind == "op" and tok in REDIRECTS:
            if i + 1 >= len(tokens) or tokens[i + 1][0] == "op":
                raise Unparseable("redirect without a target")
            cmd.redirs.append((tok, tokens[i + 1][1]))
            i += 2
            continue
        if kind == "op":
            if tok == "\n":  # right after && || | |& the list goes on
                j = i - 1
                while j >= 0 and tokens[j] == ("op", "\n"):
                    j -= 1
                if j >= 0 and tokens[j][0] == "op" and tokens[j][1] in ("&&", "||", "|", "|&"):
                    i += 1
                    continue
            if tok == "(" and cmd.words and tokens[i + 1:i + 2] == [("op", ")")]:
                cmd.funcdef = True  # NAME ( ) body: the body follows as commands
            if cmd.words or cmd.redirs:
                cmd.after = tok
                cmds.append(cmd)
            cmd = None
            piped = tok in ("|", "|&")
            if not piped:
                pipe += 1
            cond = tok in ("&&", "||") or (cond and tok in ("|", "|&"))
            if tok == "||":
                ors = True
            elif tok not in ("&&", "|", "|&"):
                lst, ors = lst + 1, False
            if tok == "(":
                parens += 1
            elif tok == ")":
                parens = max(0, parens - 1)
            if tok in (";;", ";&", ";;&") and cases:
                pattern = True
        else:
            lit = tok.literal() if not tok.quoted() else None
            if not cmd.words and lit in OPENERS:
                blocks += 1
                cmd.nested = True
            elif not cmd.words and lit in CLOSERS:
                blocks = max(0, blocks - 1)
                if lit == "esac" and cases:
                    cases -= 1
            cmd.words.append(tok)
            if lit == "in":
                head = 0  # `case` may follow do, then, else or { in the same command
                while head < len(cmd.words) and not cmd.words[head].quoted() and \
                        cmd.words[head].literal() in ("do", "then", "else", "{"):
                    head += 1
                if len(cmd.words) == head + 3 and cmd.words[head].literal() == "case" \
                        and not cmd.words[head].quoted():
                    if head:  # at the start of a command OPENERS has counted it
                        blocks += 1
                        cmd.nested = True
                    cmds.append(cmd)
                    cmd, cases, pattern = None, cases + 1, True
        i += 1
    if cmd is not None and (cmd.words or cmd.redirs):
        cmds.append(cmd)
    if pattern or cases:
        raise Unparseable("unterminated case")
    for c in cmds:
        if not c.dbl and any(w.literal() in ("[[", "]]") and not w.quoted() for w in c.words):
            raise Unparseable("[[ ]] the gate does not read as one test")
    background = {c.lst for c in cmds if c.after == "&"}
    for c in cmds:
        c.bg = c.lst in background
    return cmds


_REPO = {}


def _repo_info(root):
    """(tracked absolute paths, git common dir or None) of a root, read once per process
    with read-only git calls; outside git: (empty set, None)."""
    if root not in _REPO:
        tracked, common = set(), None
        try:
            ls = subprocess.run(["git", "-C", root, "ls-files", "-z"], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)
            if ls.returncode == 0:
                tracked = {os.path.normpath(os.path.join(root, f))
                           for f in ls.stdout.decode("utf-8", "replace").split("\0") if f}
            rp = subprocess.run(["git", "-C", root, "rev-parse", "--git-common-dir"],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                universal_newlines=True)
            if rp.returncode == 0 and rp.stdout.strip():
                common = os.path.realpath(os.path.join(root, rp.stdout.strip()))
        except OSError:
            pass
        _REPO[root] = (tracked, common)
    return _REPO[root]


def _made(path):
    """path up to the end of its last temp marker, "" without one: the dir whose real
    location the gate does not know, so a `..` must not leave it."""
    return path[:max([path.rfind(m) + len(m) for m in MARKS if m in path] or [0])]


def _leaves(made, path):
    """True when path is not inside made. A suffix glued to a mktemp name ($f.json,
    ${d}_copy) names a sibling in the same temp dir, which is fine; glued to $TMPDIR
    (${TMPDIR}x) it may land beside the temp dir."""
    made = _canon(made)
    if path == made or path.startswith(made + "/"):
        return False
    return not (made.endswith(MKTEMP) and path.startswith(made) and "/" not in path[len(made):])


class Scope(object):
    """What the analysis knows: the root, every directory a cd may have entered, the
    variables proven to hold a path inside, the names assigned anywhere, the scripts the
    check runs and the paths it writes."""

    def __init__(self, root):
        real = os.path.realpath(root)
        self.root = _canon(real)  # every path is compared in its /private spelling
        self.cwds = {self.root}
        self.safe = {}
        self.safe_lst = {}  # name -> the and-or list it is limited to (None = everywhere)
        self.exported = {}  # the safe names a child shell inherits
        self.cd_lst, self.cwds_before = None, set()  # a cd that holds for one && chain
        self.lst = 0        # the top-level and-or list being read
        self.ors = False    # an || came before the command being read in its list
        self.counts = {}
        self.clean_env = False  # a wrapper may have changed the env: $TMPDIR is unknown
        self.flags = {}  # shared with child scopes; "tmpdir": TMPDIR set somewhere;
        # "unseen": a command may set a variable out of the gate's sight (no name trusted)
        self.ran, self.written = [], set()
        self.assigned = set()  # names the text of a nested shell (or its parents) assigns
        self.ints = set()  # names assigned once, unconditionally at the top, plain digits
        self.paren = None  # 'extglob' or 'zsh': the text's globs start with ( (F1)
        self.plain_names = set()  # like ints, assigned a plain name literal: -v may read it
        self.no_opt = {}  # name -> _opt_level of its one value: never an option word
        self.opt_exported = set()  # the no_opt names a child shell inherits
        self.opt_lst = {}  # like safe_lst: the and-or list a no_opt name is limited to
        tracked, common = _repo_info(real)
        self.tracked = {_canon(t) for t in tracked}
        allow = os.environ.get("PA_APPROVED_CHECKS")
        self.protected = [_canon(p) for p in [os.path.join(self.root, ".git")] +
                          ([common] if common else []) +
                          ([os.path.normpath(os.path.abspath(allow))] if allow else [])]

    def child(self, text, prefix, clean_env):
        """The scope of text another shell runs: only exported names and the command's own
        prefix assignments are trusted, and none that the text assigns itself. Everything
        else (cwds, scripts run, paths written, counts) stays shared."""
        assigned = {}
        _prepass(_parse(_lex(text)), assigned)
        inner = copy.copy(self)
        inner.clean_env = self.clean_env or clean_env
        inner.assigned = self.assigned | set(assigned)
        inner.exported = {} if clean_env else {k: v for k, v in self.exported.items()
                                               if k not in assigned}
        inner.safe = dict(inner.exported)
        inner.no_opt = {} if clean_env else {  # unexported names are empty there
            k: v for k, v in self.no_opt.items() if k in self.opt_exported and k not in assigned}
        inner.opt_lst = {}
        for key, value in prefix:
            level = None if value is None or key in assigned else _opt_level(value, self, True)
            if level:
                inner.no_opt[key] = level
            else:
                inner.no_opt.pop(key, None)
            paths = None if value is None else self.base_paths(value)
            if key not in assigned and paths is not None:
                inner.safe[key] = paths
            else:
                inner.safe.pop(key, None)
        inner.safe_lst = {}
        inner.ints = set()  # the child reads them from its environment, not from us
        inner.paren = None  # set by _nested_shell for the shell that reads the text
        inner.plain_names = set()
        return inner

    def base_paths(self, value):
        """The paths a value may hold when every one is inside the repo or a temp dir, else
        None. An empty value is never a base: "$d/etc" is /etc when d is empty."""
        if value.literal() == "":
            return None
        paths = self.resolve(value)
        if not paths or not all(self.where(p) in ("root", "temp") for p in paths):
            return None
        return paths

    def tmpdir_changed(self):
        return bool(self.counts.get("TMPDIR") or self.flags.get("tmpdir"))

    def end_cd(self):
        """Past the && chain of a cd: it may have failed, so the old dirs count again."""
        if self.cd_lst is not None and (self.lst != self.cd_lst or self.ors):
            self.cwds = self.cwds_before | self.cwds
            self.cd_lst, self.cwds_before = None, set()

    def resolve(self, word):
        """Every absolute path the word may name, or None when it cannot be proven."""
        parts = list(word.parts)
        if not parts:
            return set()
        first = parts[0]
        if first[0] == "lit" and not first[2] and first[1].startswith("~"):
            return None
        bases = None
        if first[0] in ("var", "sub") and (
                self.counts.get("IFS") or "IFS" in self.flags.get("names", ()) or
                "IFS" in self.assigned or (first[0] == "sub" and self.flags.get("unseen"))):
            return None  # word splitting on a changed IFS is not modelled
        if first[0] == "var":
            name = first[1]
            if name in self.safe and first[2] and not self.flags.get("unseen") and \
                    name not in self.flags.get("names", ()) and (
                    self.safe_lst.get(name) is None or (
                    self.safe_lst[name] == self.lst and not self.ors)):
                bases = self.safe[name]
                if not bases:
                    return None  # an empty value: never a base
            elif self.flags.get("unseen") or name in self.assigned or \
                    name in self.flags.get("names", ()):
                return None  # a name set out of sight, or by a nested shell's own text
            elif name == "PWD" and not self.counts.get(name) and first[2]:
                bases = set(self.cwds)
            elif name == "TMPDIR" and not self.tmpdir_changed() and not self.clean_env \
                    and (first[2] or (first[3] or "").startswith("/")):
                # ${TMPDIR:-/abs} is either dir; any other expansion form is unknown
                bases = {TMPDIR_MARK} | ({first[3]} if first[3] else set())
            else:
                return None
            parts = parts[1:]
        elif first[0] == "sub":
            bases = _mktemp_dirs(first[1], self)
            if bases is None:
                return None
            parts = parts[1:]
        rest = Word()
        rest.parts = parts
        tail = rest.literal()
        if tail is None:
            return None
        tails = _braces(tail) if word.brace else [tail]
        if bases is not None and any(re.search(r"[\s*?\[]", b.replace(MKTEMP, ""))
                                     for b in bases):
            return None  # word splitting or globbing of the value is not modelled
        if word.glob() and any(re.search(r"(^|/)\.[^/]*[*?\[]", t) for t in tails):
            return None  # a glob like .* or .g* may match .. or .git
        if bases is not None:
            out = set()
            for b in bases:
                made = _made(b)
                for t in tails:
                    path = _canon(os.path.normpath(b + t))
                    if made and _leaves(made, path):
                        return None  # .. above a dir whose real path is unknown
                    out.add(path)
            return out
        out = set()
        for t in tails:
            if t.startswith("/"):
                out.add(_canon(os.path.normpath(t)))
                continue
            for c in self.cwds:
                path = _canon(os.path.normpath(os.path.join(c, t)))
                made = _made(c)
                if made and _leaves(made, path):
                    return None  # .. above a dir whose real path is unknown
                out.add(path)
        return out

    def where(self, path):
        """'root', 'temp', 'device', 'protected' or 'outside'."""
        path = _canon(path)
        low = path.casefold()  # macOS file systems ignore case: .GIT is .git
        for p in self.protected:
            p = p.casefold()
            if low == p or low.startswith(p + "/"):
                return "protected"
        if path in DEVICES:
            return "device"
        if path == self.root + "/<mktemp>":
            return "outside"  # the bare old marker (PRD-050 AC1); other names are ordinary
        if path == self.root or path.startswith(self.root + "/"):
            return "root"
        if any("/" + m in path for m in MARKS):
            return "temp"
        if path == "/" or self.root.startswith(path.rstrip("/") + "/"):
            return "outside"  # an ancestor of the root
        if path.startswith(os.path.dirname(self.root) + "/"):
            return "outside"  # beside the root, even when the checkout lives in a temp dir
        for base in TEMP_DIRS:
            if path == base or path.startswith(base + "/"):
                return "temp"
        return "outside"

    def inside(self, word, allow=("root", "temp", "device")):
        paths = self.resolve(word)
        return paths is not None and all(self.where(p) in allow for p in paths)

    def temp_root_hit(self, path):
        """True when deleting `path` hits a temp root itself or all of one: only entries
        strictly below a temp root (and below /var/folders/xx/yy/T) are fine."""
        if self.where(path) != "temp" or MKTEMP in path:
            return False
        path = _canon(path)
        for base in sorted(TEMP_ROOTS, key=len, reverse=True):
            if path == base:
                return True
            if path.startswith(base + "/"):
                comps = path[len(base) + 1:].split("/")
                need = 4 if base == "/private/var/folders" else 1
                return len(comps) < need or any(re.search(r"[*?\[]", c) for c in comps[:need])
        return False


def _canon(path):
    """The macOS spelling the root's realpath uses: /tmp, /var and /etc are links into
    /private (a plain string map; the file system is not read). A leading // is /."""
    if path.startswith("//"):
        path = "/" + path.lstrip("/")
    for alias in ("/tmp", "/var", "/etc"):
        if path == alias or path.startswith(alias + "/"):
            return "/private" + path
    return path


def _braces(text):
    """Every alternative of the simple {a,b} lists in a literal."""
    m = re.search(r"\{([^{}]*,[^{}]*)\}", text)
    if not m:
        return [text]
    out = []
    for alt in m.group(1).split(","):
        out += _braces(text[:m.start()] + alt + text[m.end():])
    return out


def _mktemp_dirs(text, scope):
    """For a substitution that is the single command `mktemp`: the set of entries it may
    create (a marker under their directory); None for anything else."""
    try:
        cmds = _parse(_lex(text))
    except Unparseable:
        return None
    if len(cmds) != 1 or cmds[0].redirs or not cmds[0].words or \
            cmds[0].words[0].literal() != "mktemp":
        return None
    words = cmds[0].words[1:]
    where, template, k = None, None, 0
    while k < len(words):
        a = words[k].literal()
        if a in ("-d", "-q", "-u", "--directory", "--quiet", "--dry-run"):
            k += 1
        elif a == "-t" and k + 1 < len(words) and "/" not in (words[k + 1].literal() or "/"):
            if scope.tmpdir_changed():
                return None
            where, k = {TMPDIR_MARK}, k + 2
        elif a in ("-p", "--tmpdir") and k + 1 < len(words):
            where, k = scope.resolve(words[k + 1]), k + 2
            if where is None or not all(scope.where(d) == "temp" for d in where):
                return None  # an unproven -p is not "no -p": no default dir
        elif a is not None and a.startswith("--tmpdir="):
            w = Word()
            w.add(a.split("=", 1)[1], True)
            where, k = scope.resolve(w), k + 1
            if where is None or not all(scope.where(d) == "temp" for d in where):
                return None
        elif template is None and (a is None or not a.startswith("-")):
            template, k = words[k], k + 1
        else:
            return None
    relative = template is not None and template.parts and template.parts[0][0] == "lit" \
        and not template.parts[0][1].startswith("/")
    if template is not None and not (relative and where is not None):
        if relative:
            return None  # without -p or -t a relative template lands in the current dir
        paths = scope.resolve(template)
        if paths is None:
            return None
        where = {os.path.dirname(p) for p in paths}
    if where is None:
        if scope.tmpdir_changed():
            return None  # mktemp's default dir follows an assigned TMPDIR
        where = {TMPDIR_MARK}
    if not where or not all(scope.where(d) == "temp" for d in where):
        return None
    return {d.rstrip("/") + MKTEMP for d in where}


def _short(args, letters):
    return any(a.startswith("-") and not a.startswith("--") and set(letters) & set(a[1:])
               for a in args)


def _long(args, name):
    """An option `name` or a unique-looking abbreviation of it (git and GNU accept those)."""
    for a in args:
        a = a.split("=", 1)[0]
        if a.startswith("--") and len(a) >= 4 and name.startswith(a):
            return True
    return False


def _operands(words):
    out, done = [], False
    for w in words:
        lit = w.literal()
        if done or lit is None or not lit.startswith("-") or lit == "-":
            out.append(w)
        elif lit == "--":
            done = True
    return out


def _lits(words):
    return [w.literal() if w.literal() is not None else "\0" for w in words]


def _skip_options(name, words):
    """Index of the wrapped command word after the wrapper's own options."""
    short_arg, short_flag, long_arg, long_flag, positional = WRAPPERS[name]
    i = 0
    if name == "arch":
        while i < len(words) and (words[i].literal() or "x").startswith("-"):
            i += 2 if words[i].literal() in ("-arch", "-e", "-d") else 1
        return i
    while i < len(words):
        a = words[i].literal()
        if a is None:
            raise Unparseable("%s option is not literal" % name)
        if name == "env" and a == "-" and i + 1 < len(words):
            i += 1  # POSIX spelling of -i
            continue
        if a == "--":
            i += 1
            if name == "env" and i + 1 < len(words) and words[i].literal() == "-":
                i += 1  # GNU env reads a lone - after -- as -i too
            break
        if name == "env" and ASSIGN.match(a):
            i += 1
            continue
        if not a.startswith("-") or a == "-":
            break
        if a.startswith("--"):
            key = a.split("=", 1)[0]
            if key in long_flag or ("=" in a and key in long_arg):
                i += 1
            elif key in long_arg:
                i += 2
            else:
                raise Unparseable("%s option %s" % (name, a))
            continue
        if name == "nice" and a[1:].isdigit():
            i += 1
            continue
        k = 1
        while k < len(a):
            if a[k] in short_arg:
                i += 1 if k + 1 < len(a) else 2
                break
            if a[k] not in short_flag:
                raise Unparseable("%s option %s" % (name, a))
            k += 1
        else:
            i += 1
    return i + positional


def _git(args, scope, add):
    i = 0
    while i < len(args):
        a = args[i].literal()
        if a is None:
            raise Unparseable("git option is not literal")
        if a in ("-C", "--git-dir", "--work-tree", "--namespace"):
            i += 2
            continue
        if a == "-c" or a.startswith("--config-env") or a.startswith("--exec-path"):
            value = (args[i + 1].literal() or "") if a == "-c" and i + 1 < len(args) else a
            key = value.split("=", 1)[0].lower()
            if a != "-c" or not key.startswith(GIT_SAFE_KEYS):
                add("git %s %s: runs a program" % (a, key))
            i += 2 if a == "-c" else 1
            continue
        if a.startswith("-"):
            i += 1
            continue
        break
    if i >= len(args):
        return
    sub, rest = args[i].literal().lower(), args[i + 1:]
    lits = _lits(rest)
    ops = _operands(rest)
    if sub in GIT_REMOTE:
        if _long(lits, "--upload-pack") or _long(lits, "--receive-pack") or \
                _long(lits, "--exec") or "-u" in lits:
            add("git %s: runs a program on the remote side" % sub)
        remote = ops[0] if ops else None
        if sub in ("push", "fetch") and remote is not None and \
                any(scope.where(p) in ("root", "protected") for p in scope.resolve(remote) or ()) \
                and (any(":" in (o.literal() or ":") or (o.literal() or "").startswith("+")
                         for o in ops[1:]) or _short(lits, "fd") or
                     any(_long(lits, x) for x in ("--force", "--force-with-lease", "--delete",
                                                  "--mirror", "--prune", "--all"))):
            add("git %s to the repo itself with a destination ref, --force or --delete: "
                "moves or deletes its branches" % sub)
        if not _local_remote(remote, scope):
            add("git %s: network access (only a local path inside the repo or a temp dir "
                "is exempt)" % sub)
    elif sub == "remote" and ops and ops[0].literal() == "update":
        add("git remote update: network access")
    elif sub == "reset" and _long(lits, "--hard"):
        add("git reset --hard: discards work")
    elif sub == "clean" and (_short(lits, "f") or _long(lits, "--force")):
        add("git clean -f: deletes untracked files")
    elif sub == "checkout" and ("--" in lits or _short(lits, "f") or _long(lits, "--force")
                                or len(ops) > 1 or any(
                                    (o.literal() or "").startswith((".", ":/"))
                                    or o.literal() is None for o in ops)):
        add("git checkout of paths or with --force: discards work")
    elif sub == "restore":
        add("git restore: discards work")
    elif sub == "stash" and (_short(lits, "ua") or _long(lits, "--include-untracked")
                             or _long(lits, "--all") or (ops and ops[0].literal()
                                                         in ("drop", "clear"))):
        add("git stash -u/--all/drop/clear: hides or drops work")
    elif sub == "branch" and (_short(lits, "DfM") or _long(lits, "--force")):
        add("git branch -D/-f: deletes or moves a branch")
    elif sub == "update-ref" and ("-d" in lits or _long(lits, "--delete")):
        add("git update-ref -d: deletes a ref")
    elif sub == "worktree" and ops and ops[0].literal() == "remove" and \
            (_short(lits, "f") or _long(lits, "--force")):
        add("git worktree remove --force: deletes a worktree")
    elif sub == "rm" and (_short(lits, "r")):
        add("git rm -r: deletes a tree")
    elif sub == "config":
        flags = [x for x in lits if x.startswith("-")]
        if any(x not in GIT_CONFIG_READ + ("--global", "--system", "--local") for x in flags):
            add("git config with an option the gate does not model (-f, --file, --blob, ...)")
        elif not any(x in GIT_CONFIG_READ for x in flags) and (
                "--global" in flags or "--system" in flags or not ops or
                not (ops[0].literal() or "").lower().startswith(GIT_SAFE_KEYS)):
            add("git config --global/--system or a key that may run a program")


def _local_remote(word, scope):
    if word is None:
        return False
    lit = word.literal()
    if lit is not None:
        if lit.startswith("file://"):
            lit = lit[7:]
        if "://" in lit or re.match(r"^[^/]*:", lit) or not lit.startswith(("/", ".")):
            return False
        w = Word()
        w.add(lit, True)
        word = w
    return scope.inside(word, ("root", "temp"))


def _command(words, scope, add):
    """(command name lowercased, its word, args, under_xargs) after assignments, keywords
    and wrappers; assignments are checked here."""
    i, xargs = 0, False
    while i < len(words):
        w = words[i]
        assign = w.assignment()
        if assign:
            name = assign[0]
            if _program_env(name):
                add("%s=: %s" % (name, _program_env(name)))
            if name == "GLOBIGNORE":
                add("GLOBIGNORE=: changes globbing the gate does not model")
            i += 1
            continue
        lit = w.literal()
        plain = lit in ("[", "[[", "{", "}")
        if lit is None or (not plain and (w.glob() or "{" in lit or "}" in lit)):
            raise Unparseable("command word is not a plain literal")
        if lit in ("function", "coproc"):
            raise Unparseable(lit)
        if lit in KEYWORDS and not w.quoted():
            i += 1
            continue
        base = os.path.basename(lit).lower()
        if base == "env":
            for x in words[i + 1:]:
                m = ASSIGN.match(x.literal() or "")
                if m and _program_env(m.group(1)):
                    add("%s=: %s" % (m.group(1), _program_env(m.group(1))))
        if base in ("watch", "parallel"):
            add("%s: runs its command text through a shell" % base)
        if base == "uv" and i + 1 < len(words) and words[i + 1].literal() == "run":
            rest = words[i + 2:]
            skip = _skip_options("uv run", rest)
            if skip >= len(rest):
                raise Unparseable("uv run without a command")
            for k, x in enumerate(rest[:skip]):  # --directory is a cd for the command
                key, eq, value = (x.literal() or "").partition("=")
                if key == "--directory":
                    target = rest[k + 1]
                    if eq:
                        target = Word()
                        target.add(value, True)
                    paths = scope.resolve(target)
                    if paths is None or not all(scope.where(p) in ("root", "temp")
                                                for p in paths):
                        add("uv run --directory outside the repo and the temp dirs "
                            "(or not provable)")
                    else:
                        scope.cwds |= paths
            i += 2 + skip
            continue
        if base in WRAPPERS:
            xargs = xargs or base in ("xargs", "parallel")
            if base == "command" and any(x.literal() in ("-v", "-V") for x in words[i + 1:i + 2]):
                return "", None, [], xargs
            i += 1 + _skip_options(base, words[i + 1:])
            continue
        return base, w, words[i + 1:], xargs
    return "", None, [], xargs


def _plain_set(lits):
    """`set` with only -e -u -x and -o pipefail/errexit/nounset/xtrace (or `set --`)."""
    want = False
    for x in lits:
        if want:
            if x not in ("pipefail", "errexit", "nounset", "xtrace"):
                return False
            want = False
        elif x == "--":
            return True
        elif x[:1] in ("-", "+") and len(x) > 1 and set(x[1:]) <= set("euxo"):
            want = "o" in x[1:]
        else:
            return False
    return not want


def _prepass(cmds, counts, unsets=None):
    """How often each name is assigned anywhere: a name is trusted only with one assignment.
    `unsets` counts the plain `unset NAME` among them (an unset assigns no value)."""
    def bump(name):
        counts[name] = counts.get(name, 0) + 1
    def assigned(w):
        try:
            return w.assignment()
        except Unparseable:  # NAME+= or NAME[i]=: still an assignment of NAME
            return (ASSIGN.match(w.parts[0][1]).group(1), None)
    for c in cmds:
        inner = [t for w in c.words for t in w.subs()]  # $( ), backticks, <( ), heredocs
        for op, target in c.redirs:
            if isinstance(target, Word):
                inner += target.subs()
            elif target.body is not None and not target.quoted:
                inner += _body_subs(target.body)
        for text in inner:
            _prepass(_parse(_lex(text)), counts, unsets)
        lits = [w.literal() for w in c.words]
        done = set()  # the words this first reading counted
        for k, w in enumerate(c.words):
            a = assigned(w)
            if a:
                bump(a[0])
                done.add(id(w))
            elif lits[k] not in ("export", "env", "local", "declare", "typeset", "readonly"):
                break
        first = next((x for x in lits if x is None or not ASSIGN.match(x)), None)
        if first in ("for", "select") and len(lits) > 1 and lits[1]:
            bump(lits[1])
        elif first in NAME_SETTERS:
            for w, x in zip(c.words[1:], lits[1:]):
                if x and NAME.match(x):
                    bump(x)
                    done.add(id(w))
                    if first == "unset" and unsets is not None:
                        unsets[x] = unsets.get(x, 0) + 1
        _prepass_behind(c.words, done, bump, unsets)
        if first == "eval":
            try:
                text = " ".join(w.literal() for w in _eval_args(c.words[1:], lambda r: 0))
                _prepass(_parse(_lex(text)), counts)
            except (TypeError, Unparseable):
                pass


def _name_head(w):
    """(text before the first expansion with quotes removed, whether an expansion follows)."""
    head, k = "", 0
    while k < len(w.parts) and w.parts[k][0] == "lit":
        head += w.parts[k][1]
        k += 1
    return head, k < len(w.parts)


def _name_heads(w):
    """The heads of a name word after its simple {a,b} lists expand (the lexer refuses the
    lists it cannot expand): `export {TMPDIR,TMP}=x` names both."""
    head = _name_head(w)[0]
    return _braces(head) if w.brace else [head]


NAME_SETTERS = ("read", "export", "local", "declare", "typeset", "readonly", "unset",
                "getopts", "mapfile", "readarray", "printf")


def _prepass_behind(words, done, bump, unsets=None):
    """Count what the first reading of _prepass misses: a setter builtin behind keywords or
    wrappers, behind its options or with a quoted or expanded name word (counted by its
    text before the first expansion), and env assignments behind a wrapper. Each such name
    counts twice: it is never trusted (`nohup export d=...` sets nothing at run time). An
    unset counts in `unsets` too: `command unset CDPATH` assigns no value, like plain unset."""
    once = bump

    def bump(name):
        once(name)
        once(name)
    i, behind = 0, False  # behind: a keyword or `time` came first in this command
    while i < len(words):
        w, lit = words[i], words[i].literal()
        first = w.parts[0] if w.parts else ("", "", True)
        m = ASSIGN.match(first[1]) if first[0] == "lit" and not first[2] else None
        if m:  # an assignment word, also with a quoted or expanded value
            if behind and id(w) not in done:
                once(m.group(1))  # behind a keyword: counts like one at a command start
            i += 1
            continue
        if lit is None:
            return
        if lit in KEYWORDS and not w.quoted():
            behind = True
            i += 1
            continue
        if behind and lit in ("for", "select") and not w.quoted():
            if i + 1 < len(words) and words[i + 1].literal():
                once(words[i + 1].literal())
            return
        base, start = os.path.basename(lit).lower(), i + 1
        if base == "uv" and i + 1 < len(words) and words[i + 1].literal() == "run":
            base, start = "uv run", i + 2
        if base in WRAPPERS:
            behind = behind or base == "time"  # `time NAME=v` is a plain assignment
            rest = words[start:]
            try:
                skip = _skip_options(base, rest)
            except Unparseable:
                return  # the analysis refuses the command anyway
            for x in rest[:skip]:
                m = ASSIGN.match(x.literal() or "")
                if m and id(x) not in done:
                    bump(m.group(1))
            i = start + skip
            continue
        if base in NAME_SETTERS:
            for x in _name_words(base, words[i + 1:]):
                for head in _name_heads(x) if id(x) not in done else []:
                    m = re.match(r"^[A-Za-z_][A-Za-z0-9_]*", head)
                    if m:
                        bump(m.group(0))
                        if base == "unset" and unsets is not None:
                            unsets[m.group(0)] = unsets.get(m.group(0), 0) + 2
        return


SETTERS = ("unset", "read", "printf", "getopts", "mapfile", "readarray", "export", "local",
           "declare", "typeset", "readonly", "let")
TMPDIR_TARGET = re.compile(r"^(-[A-Za-z]*)?TMPDIR(\[[^\]]*\])?(\+?=.*)?$", re.S)
TMPDIR_HEAD = re.compile(r"^TMPDIR(\[|\+?=|$)")  # a name word's head that targets TMPDIR


def _sets_tmpdir(words):
    """True when the command may assign, clear or read into TMPDIR: an assignment word at
    a command position (also behind keywords, wrappers and any env spelling), a builtin
    that names TMPDIR as a target, `for TMPDIR`, or TMPDIR inside $((...)). Coarse on
    purpose: it only decides whether $TMPDIR is still the runner's temp dir."""
    def assigns(w):
        text = w.literal() or "".join(p[1] for p in w.parts[:1] if p[0] == "lit")
        m = ASSIGN.match(text)
        return bool(m) and m.group(1) == "TMPDIR"
    if any(p[0] == "arith" and re.search(r"\bTMPDIR\b", p[1]) for w in words for p in w.parts):
        return True
    i = 0
    while i < len(words):
        w, lit = words[i], words[i].literal()
        if assigns(w):
            return True
        if w.assignment():
            i += 1
            continue
        if lit is None:
            return False
        if lit in ("for", "select"):
            return i + 1 < len(words) and words[i + 1].literal() == "TMPDIR"
        if lit in KEYWORDS:
            i += 1
            continue
        base = os.path.basename(lit).lower()
        start = i + 1
        if base == "uv" and i + 1 < len(words) and words[i + 1].literal() == "run":
            base, start = "uv run", i + 2
        if base in WRAPPERS:
            rest = words[start:]
            try:
                skip = _skip_options(base, rest)
            except Unparseable:
                return False  # the analysis refuses the command anyway
            if any(assigns(x) for x in rest[:skip]):
                return True
            i = start + skip
            continue
        if base in SETTERS:
            args = words[i + 1:]
            if any(TMPDIR_TARGET.match(x.literal() or "") for x in args):
                return True
            # a name word counts by its text before the first expansion, quotes removed
            return base != "let" and any(TMPDIR_HEAD.match(head)
                                         for x in _name_words(base, args)
                                         for head in _name_heads(x))
        return False
    return False


def _name_words(name, args):
    """The words a builtin reads as variable names: printf -v NAME, read's names (and -a),
    getopts' NAME, mapfile's array, every operand of the declare family."""
    lits = _lits(args)
    if name == "printf":
        out = [args[k + 1] for k, x in enumerate(lits[:-1]) if x == "-v"]
        for arg, x in zip(args, lits):  # bash 5 also reads -vNAME
            for alt in _braces(x) if arg.brace else [x]:
                if arg.brace and alt == "-v":
                    raise Unparseable("printf -v in a brace list")
                if alt.startswith("-v") and len(alt) > 2:
                    w = Word()
                    w.add(alt[2:], False)
                    out.append(w)
        return out
    if name == "getopts":
        ops = _operands(args)
        return ops[1:2]
    if name in ("read", "mapfile", "readarray"):
        takes = "adinNptu" if name == "read" else "dnOsuCc"
        out, k = [], 0
        while k < len(args):
            x = lits[k]
            if x == "--":
                out += args[k + 1:]
                break
            if x.startswith("-") and len(x) > 1:
                letter = next((ch for ch in x[1:] if ch in takes), None)
                if letter is not None and x.endswith(letter) and k + 1 < len(args):
                    if letter == "a" and name == "read":
                        out.append(args[k + 1])
                    k += 2
                    continue
                k += 1
                continue
            out.append(args[k])
            k += 1
        return out
    return _operands(args)


UNSEEN_SETTERS = ("source", ".", "read", "mapfile", "readarray", "getopts")


def _eval_args(args, add):
    """eval's text words: bash's eval takes a leading -- and refuses any other option."""
    if args and args[0].literal() == "--":
        return args[1:]
    if args and (args[0].literal() or "")[:1] == "-":
        add("eval with an option the gate does not model")
    return args


def _distrust_text(text, scope):
    """eval or trap text: unreadable text trusts no name in the whole check; readable text
    drops trust in the names _prepass finds assigned in it (setters it runs are read by
    the analysis of the text itself)."""
    counts = {}
    try:
        if text is None:
            raise Unparseable("unreadable")
        _prepass(_parse(_lex(text)), counts)
    except Unparseable:
        scope.flags["unseen"] = scope.flags["setter"] = True
        return
    scope.flags.setdefault("names", set()).update(counts)


ARITH_SETS = re.compile(r"\+\+|--|<<=|>>=|[-+*/%&^|]=|(?<![=!<>])=(?!=)")
ARITH_NUMBER = re.compile(r"[0-9][0-9A-Za-z_#]*")  # 10, 0x1f, 16#ff
ARITH_NAME = re.compile(r"\$\{(#?)([A-Za-z_][A-Za-z0-9_]*)\}|\$?()([A-Za-z_][A-Za-z0-9_]*)")
# names bash sets itself (after a command, a read, a getopts, a cd ...): never an int name
BASH_OWN = ("_", "REPLY", "OPTARG", "OPTIND", "OLDPWD", "PWD", "FUNCNAME", "PIPESTATUS",
            "MAPFILE", "COPROC", "DIRSTACK", "GROUPS", "LINENO", "RANDOM", "SRANDOM", "SECONDS",
            "HISTCMD", "PPID", "SHLVL", "UID", "EUID", "HOSTNAME", "HOSTTYPE", "OSTYPE",
            "MACHTYPE", "EPOCHSECONDS", "EPOCHREALTIME", "COLUMNS", "LINES", "BASHPID",
            "OPTERR")
ARITH_TESTS = ("-eq", "-ne", "-lt", "-le", "-gt", "-ge")  # [[ ]] reads their operands so


def _arith_problem(text, scope):
    """Why arithmetic text is refused, else None: it assigns, or it reads a name that may
    hold more than digits (its value is evaluated as arithmetic in turn, `a[$(cmd)]`
    included). Trusted: names in scope.ints, still assigned once and with no setter unseen."""
    if text is None:
        return "arithmetic the gate cannot read"
    if ARITH_SETS.search(text):
        return "arithmetic that assigns a variable"
    i = 0
    while i < len(text):
        m = ARITH_NUMBER.match(text, i) or ARITH_NAME.match(text, i)
        if m is None:
            if text[i] not in " \t\n()+-*/%<>=!&|^~?:,[]":
                return "arithmetic the gate cannot read"
            i += 1
            continue
        i = m.end()
        if m.re is ARITH_NUMBER or m.group(1):  # a number, or ${#name}: a length
            continue
        name = m.group(2) or m.group(4)
        if name not in scope.ints or scope.counts.get(name) != 1 or \
                scope.flags.get("unseen") or name in scope.flags.get("names", ()) or \
                name in scope.assigned:
            return ("arithmetic reads %s: only a name assigned once, unconditionally at the "
                    "top, to plain digits is trusted" % name)
    return None


def _arith_word(w):
    """A word read as arithmetic, as text (a plain $name kept), or None."""
    out = []
    for p in w.parts:
        if p[0] == "lit":
            out.append(p[1])
        elif p[0] == "var" and p[2]:
            out.append("${%s}" % p[1])
        elif p[0] == "arith":
            out.append("0")  # its own text is checked on its own
        else:
            return None
    return "".join(out)


def _subscript_text(w):
    """The subscript of a NAME[...] word as arithmetic text ('' when there is none)."""
    text = _arith_word(w)
    if text is None:
        return None
    m = re.match(r"^[A-Za-z_][A-Za-z0-9_]*\[(.*)\]$", text, re.S)
    return m.group(1) if m and m.group(1) not in ("@", "*") else ""


def _arith_texts(c, name, args):
    """Every arithmetic text of a command (D1): $(( )) and ${...} parts of its words, its
    redirect targets and unquoted heredoc bodies; the operands of [[ -eq ]] and the rest;
    the subscript of an unset operand (each {a,b} alternative too). None stands for text
    the gate cannot read. The -v operands of [[, test and [ are read by _v_problems."""
    texts = [p[1] for w in c.words + [t for _, t in c.redirs if isinstance(t, Word)]
             for p in w.parts if p[0] == "arith"]
    for op, t in c.redirs:
        if isinstance(t, Doc) and t.body is not None and not t.quoted:
            texts += [p[1] for p in _body_parts(t.body) if p[0] == "arith"]
    start = next((k for k, w in enumerate(c.words)
                  if w.literal() == "[[" and not w.quoted()), None)
    if start is not None:
        words = c.words[start + 1:]
        for k, w in enumerate(words):
            if w.literal() in ARITH_TESTS:
                texts += [_arith_word(x) for x in words[max(0, k - 1):k] + words[k + 1:k + 2]]
    if name == "unset":
        for x in _operands(args):
            if not x.brace:
                texts.append(_subscript_text(x))
                continue
            for alt in _braces(x.literal()):  # unset {x,a[i]} unsets both (E)
                w = Word()
                w.add(alt, False)
                texts.append(_subscript_text(w))
    return texts


# commands whose rules key on an option: an option held in a variable must not pass them
OPTION_KEYED = ("rm", "unlink", "sed", "perl", "git", "find", "chmod", "chown", "chgrp",
                "shopt", "set", "setopt", "declare", "typeset", "local", "printf", "read",
                "mapfile", "readarray", "getopts")  # test and [: _v_problems


def _maybe_option(w, scope):
    """True when a word with an expansion may expand to a field that starts with - or +
    (an option a rule keys on). See _opt_level."""
    return w.literal() is None and _opt_level(w, scope) is None


def _opt_level(w, scope, value=False):
    """How sure the gate is that a word never gives an option field: 'clean' (one field,
    non-empty, no blank or glob character, no leading - or +), 'lead' (non-empty, no
    leading - or +, but it may split or glob when used unquoted) or None. Clean parts:
    $# $? $$, an unassigned $TMPDIR/$HOME/$PWD that resolves to a path, $(mktemp), <( ),
    a name in scope.no_opt at its level. As an argument (value False) an unquoted part
    must be clean and IFS never assigned; a quoted part must be at least 'lead' when it
    starts the word, and is free after it. A value (value True) is read as text: its
    level is the lowest of its parts, quoted or not."""
    lit = w.literal()
    if lit is not None:
        if _clean_text(lit):
            return "clean"
        return "lead" if lit and lit[:1] not in ("-", "+", "*", "?", "[") else None  # * -> -c
    ifs = scope.counts.get("IFS") or "IFS" in scope.assigned or \
        "IFS" in scope.flags.get("names", ())
    level, started = "clean", False
    for k, p in enumerate(w.parts):
        if p[0] == "lit":
            if p[1] == "":
                continue
            if not started and p[1][:1] in ("-", "+") + (("*", "?", "[") if value else ()):
                return None  # --in-place=$x is an option too; a value may glob to -c
            if value and re.search(r"[\s*?\[]", p[1]):
                level = "lead"
            started = True
            continue
        part = _part_level(p, scope)
        maybe_empty = bool(part) and part.endswith("?")  # never starts the word
        part = part.rstrip("?") if part else part
        if not value and k in w.dq:
            if not started and part is None:
                return None
            if p[0] == "var" and (p[1] in ("@", "*") or (not p[2] and p[3] is None)):
                return None  # "x$@", "x${a[@]}": more fields, the next one may be -c
            started = started or not maybe_empty
            continue
        if part is None or (not value and (part != "clean" or ifs)):
            return None
        if part == "lead":
            level = "lead"
        started = started or not maybe_empty
    return level if started else None


def _part_level(p, scope):
    """The level of one expansion part (see _opt_level)."""
    if p[0] == "var":
        n = p[1]
        if not p[2]:  # ${n:+-x}, ${n#x}, ${n/x/-}, ${a[@]}: only a plain $n or ${n}
            if p[3] is None or not _clean_text(p[3]):
                return None
            p = (p[0], n, True, None)  # ${n:-/tmp}: n's own value or a clean default
        if n in ("#", "?", "$"):
            return "clean"
        if n in scope.assigned or scope.flags.get("unseen") or \
                n in scope.flags.get("names", ()):
            return None
        if n in scope.no_opt and scope.counts.get(n) == 1:
            if scope.opt_lst.get(n) is None or (scope.opt_lst[n] == scope.lst and
                                                not scope.ors):
                return scope.no_opt[n]
            return scope.no_opt[n] + "?"  # it may not have run: its value or empty
        one = Word()
        one.parts = [p]
        return "clean" if not scope.counts.get(n) and scope.resolve(one) else None
    if p[0] == "psub":
        return "clean"
    if p[0] == "sub":
        one = Word()
        one.parts = [p]
        return "clean" if scope.resolve(one) else None
    return None


def _clean_text(text):
    """A value that, used unquoted, gives one field that is no option: non-empty, no
    blank or glob character, no leading - or +."""
    return bool(text) and text[:1] not in ("-", "+") and not re.search(r"[\s*?\[]", text)


def _v_problems(c, name, args, scope):
    """Why a -v operand of [[, test or [ is refused (D): its subscript is arithmetic, and
    an operand with an expansion names a variable the gate cannot read, unless it is a
    trusted name: $n, "$n" or ${n}, with n assigned once, unconditionally at the top, to a
    plain name literal, and no setter unseen."""
    start = next((k for k, w in enumerate(c.words)
                  if w.literal() == "[[" and not w.quoted()), None)
    words = c.words[start + 1:] if start is not None else (
        args if name in ("test", "[") else [])
    out = []
    for k, w in enumerate(words[:-1]):
        if w.literal() is not None and w.literal() != "-v":
            continue  # an expansion may be -v too: `o=-v; test $o 'a[...]'`
        x = words[k + 1]
        if x.literal() is not None:
            problem = _arith_problem(_subscript_text(x), scope)
            if problem:
                out.append(problem)
            continue
        var = x.parts[0] if len(x.parts) == 1 and x.parts[0][0] == "var" else None
        n = var[1] if var and var[2] else None
        if not (n in scope.plain_names and scope.counts.get(n) == 1 and
                not scope.flags.get("unseen") and n not in scope.flags.get("names", ()) and
                n not in scope.assigned):
            out.append("-v of a name built from an expansion: only a name assigned once, "
                       "unconditionally at the top, to a plain name is trusted")
    return out


# a function with one of these names changes what the gate reads the command as
FUNC_SHADOWED = ("mktemp", "cd", "pushd", "popd", "pwd", "rm", "unlink", "eval", "trap",
                 "exec", "set", "shopt", "alias", "git", "find", "printf", "echo", "test",
                 "cat", "chmod", "chown", "chgrp", "mv", "cp", "mkdir", "touch", "tee", "ln",
                 "uv", "python", "python3", "unset", "dirname", "basename", "realpath")


def _analyse(cmd, scope, depth):
    if depth > 8:
        raise Unparseable("nesting deeper than 8")
    cmds = _parse(_lex(cmd, scope.paren))
    reasons = []
    add = reasons.append
    if any(_sets_tmpdir(c.words) for c in cmds):
        scope.flags["tmpdir"] = True  # shared by every child scope: holds for the whole check
    counts, unsets = (scope.counts if depth == 0 else {}), {}
    _prepass(cmds, counts, unsets)  # below depth 0: the names this text assigns (-c, heredoc)
    for key in sorted(counts):
        if counts[key] <= unsets.get(key, 0):
            continue  # only unset
        if _program_env(key):
            add("%s assigned: %s" % (key, _program_env(key)))
        elif key == "GLOBIGNORE":
            add("GLOBIGNORE assigned: changes globbing the gate does not model")
    for n, c in enumerate(cmds):
        if depth == 0:
            scope.lst, scope.ors = c.lst, c.ors
            scope.end_cd()
        for w in c.words:
            for inner in w.subs():
                reasons.extend(_analyse(inner, scope, depth + 1))
        for op, target in c.redirs:
            if isinstance(target, Word):
                for inner in target.subs():
                    reasons.extend(_analyse(inner, scope, depth + 1))
            elif target.body is not None and not target.quoted:
                for inner in _body_subs(target.body):
                    reasons.extend(_analyse(inner, scope, depth + 1))
        name, word, args, xargs = _command(c.words, scope, add)
        if any(alt[:1] in ("-", "+") for w in args if w.brace for alt in _braces(
                "".join(p[1] for p in w.parts if p[0] == "lit"))):
            add("a brace list that makes an option word ({-c,}, {-i,}): the gate reads "
                "options from the literal")
        before = args if name == "find" else args[:next(  # find reads past --
            (k for k, w in enumerate(args) if w.literal() == "--"), len(args))]
        if (name in OPTION_KEYED or name in SHELLS or name in WRITERS) and name != "printf" \
                and any(_maybe_option(w, scope) for w in before):
            add("%s with a word whose value may be an option (-c, -i, -delete): the gate "
                "reads options from the literal" % name)
        if name == "printf" and len(args) > 1 and _maybe_option(args[0], scope):
            key = _name_head(args[1])[0].partition("=")[0]  # its name if args[0] is -v
            if args[1].literal() is None or "[" in key or _program_env(key) or \
                    key == "GLOBIGNORE":
                add("printf with a first word that may be -v before %s: the gate reads "
                    "options from the literal" % (key or "an expansion"))
        if name == "let":
            add("let: arithmetic that assigns a variable")
        for text in _arith_texts(c, name, args):
            problem = _arith_problem(text, scope)
            if problem:
                add(problem)
        add_all(add, _v_problems(c, name, args, scope))
        if name in UNSEEN_SETTERS or (name == "printf" and args and (
                any(x.startswith("-v") for x in _lits(args)) or args[0].literal() is None
                or args[0].brace or args[0].glob()) and (
                args[0].literal() is not None or _name_head(args[0])[0][:1] in ("", "-"))):
            scope.flags["unseen"] = True  # shared by every child scope: the whole check
            scope.flags["setter"] = True  # unlike a shell's own -l or -i: see _shell (D7)
        head = 0
        while c.funcdef and head < len(c.words) and not c.words[head].quoted() and \
                c.words[head].literal() in KEYWORDS:
            head += 1
        if c.funcdef and len(c.words) - head > 1:  # wrappers and their options counted too
            add("a function definition with several names (zsh)")
        if c.funcdef and word is not None and (
                name in FUNC_SHADOWED + UNSEEN_SETTERS + NAME_SETTERS + KEYWORDS or
                name in WRAPPERS or name in SHELLS or name in OTHER_SHELLS):
            add("a function named %s: changes what the gate reads that command as" % name)
        if name == "alias":
            add("alias: changes what a command name runs")
        lits = [None if w.quoted() else w.literal() for w in c.words[:3]]
        if depth == 0 and len(c.words) > 3 and lits[0] == "for" and lits[2] == "in" and \
                lits[1] and scope.counts.get(lits[1]) == 1 and \
                not any(w.brace or w.literal() is None for w in c.words[3:]):
            levels = {_opt_level(w, scope, True) for w in c.words[3:]}
            if None not in levels:  # for f in a.md docs/*.md: never an option word
                scope.no_opt[lits[1]] = "lead" if "lead" in levels else "clean"
                # in the background or a pipe it never runs here; after && or || maybe not
                scope.opt_lst[lits[1]] = -1 if (c.bg or c.piped or c.after in (
                    "|", "|&", "&")) else (c.lst if c.cond or c.ors else None)
        if c.top() and depth == 0 and c.words and all(w.assignment() for w in c.words):
            for w in c.words:  # a plain top-level assignment: maybe a variable we can trust
                key, value = w.assignment()
                if scope.counts.get(key, 0) == 1 and not c.cond and \
                        key not in BASH_OWN and not key.startswith("BASH_") and \
                        re.fullmatch(r"[0-9]+", value.literal() or ""):
                    scope.ints.add(key)  # arithmetic may read it (D5)
                if scope.counts.get(key, 0) == 1 and not c.cond and \
                        key not in BASH_OWN and not key.startswith("BASH_") and \
                        NAME.match(value.literal() or ""):
                    scope.plain_names.add(key)  # a -v operand may read it (D)
                level = _opt_level(value, scope, True)
                if scope.counts.get(key, 0) == 1 and key not in BASH_OWN and level:
                    scope.no_opt[key] = level  # never an option word
                    scope.opt_lst[key] = c.lst if c.cond else None  # `false && o=x`: empty
                if scope.counts.get(key, 0) == 1:
                    paths = scope.base_paths(value)
                    if paths is not None:
                        scope.safe[key] = paths
                        scope.safe_lst[key] = c.lst if c.cond else None
        if name in ("export", "declare", "typeset", "readonly", "local", "read", "mapfile",
                    "readarray", "printf", "getopts", "unset"):
            for w in _name_words(name, args):  # name positions only, at every depth
                expanded = _name_head(w)[1]  # quotes are removed before the builtin reads
                for head in _name_heads(w):  # each name a {a,b} list makes
                    if expanded and "=" not in head and \
                            re.match(r"^[A-Za-z_][A-Za-z0-9_]*$|^$", head):
                        raise Unparseable("a name built from an expansion in %s" % name)
                    if name == "unset":
                        continue  # its subscripts are arithmetic: see _arith_texts
                    if "[" in head.partition("=")[0]:  # bash reads the subscript as arithmetic
                        add("a subscript in a name operand of %s: evaluated as arithmetic" % name)
                    m = ASSIGN.match(head)
                    if m and (m.group(2) or m.group(3)):
                        raise Unparseable("array or += assignment in %s" % name)
                    key = re.match(r"^[A-Za-z_]*[A-Za-z0-9_]*", head).group(0)
                    if _program_env(key):
                        add("%s assigned: %s" % (key, _program_env(key)))
                    elif key == "GLOBIGNORE":
                        add("GLOBIGNORE assigned: changes globbing the gate does not model")
            # every alternative of a {a,b} list is an option word too: {-i,} is -i (B)
            opts = [alt for w, x in zip(args, _lits(args)) for alt in (
                _braces(x) if w.brace else [x])]
            if name in ("declare", "typeset", "local") and any(
                    x.startswith("-") and "n" in x for x in opts):
                add("%s -n: a name reference the gate does not model" % name)
            if name in ("declare", "typeset", "local") and any(
                    x[:1] in ("-", "+") and "i" in x[1:] for x in opts):
                add("%s -i: every later assignment to the name is arithmetic" % name)
        if name == "shopt" and any(x.startswith("-") and "s" in x for x in _lits(args)):
            add("shopt -s: changes globbing the gate does not model")
        if name == "setopt" or (name == "set" and not _plain_set(_lits(args))):
            add("%s: changes shell options the gate does not model" % name)
        if name == "export" and c.top() and depth == 0:
            for w in args:
                a = w.assignment()
                level = _opt_level(a[1], scope, True) if a and not w.brace else None
                if level and scope.counts.get(a[0], 0) == 1 and a[0] not in BASH_OWN:
                    scope.no_opt[a[0]] = level
                    scope.opt_lst[a[0]] = c.lst if c.cond else None
                    if not c.cond and not any(x.startswith("-") for x in _lits(args)):
                        scope.opt_exported.add(a[0])
                if a and scope.counts.get(a[0], 0) == 1:
                    paths = scope.base_paths(a[1])
                    if paths is not None:
                        scope.safe[a[0]] = paths
                        scope.safe_lst[a[0]] = c.lst if c.cond else None
                        if not c.cond and not any(x.startswith("-") for x in _lits(args)):
                            scope.exported[a[0]] = paths
        later = []
        for d in cmds[n + 1:]:
            if d.pipe != c.pipe:
                break
            try:
                later.append(_command(d.words, scope, lambda r: None)[0])
            except Unparseable:
                later.append("")
        _rules(name, word, args, c, scope, add, xargs, later, depth)
    return reasons


def _nested_shell(text, c, scope, depth, outer=(), paren=None):
    """Analyse text a child shell runs (-c, a heredoc or a here-string). A prefix
    assignment is not trusted for a name in `outer`: the outer shell expands those in an
    unquoted heredoc body, and bash does not read the command's own prefix then."""
    prefix, clean_env = [], False
    for w in c.words:
        assign = w.assignment()
        lit = w.literal() or ""
        if assign:
            prefix.append(assign if assign[0] not in outer else (assign[0], None))
        elif os.path.basename(lit) in SHELLS:
            break
        elif lit.startswith("-"):
            clean_env = True  # env -i, exec -c, --env-file: a wrapper may change the env
    if clean_env:
        prefix = []
    inner = scope.child(text, prefix, clean_env)
    inner.paren = paren
    return _analyse(text, inner, depth + 1)


MARK = "\x01"  # marks an outer expansion in a heredoc body for _marks_expanding


def _marks_expanding(toks):
    """How many marks sit right before an expansion the inner shell performs. A mark the
    inner shell reads literally (single quotes, a quoted heredoc) does not count; one in
    a comment vanishes."""
    found = 0
    for kind, t in toks:
        if kind == "doc":
            found += 0 if t.quoted else (t.body or "").count(MARK)
        elif kind == "word":
            for p in t.parts:
                if p[0] == "lit":
                    found += len(re.findall(MARK + "$", p[1]))  # a part follows: expanded
                elif p[0] in ("sub", "psub"):
                    found += _marks_expanding(_lex(p[1]))
                elif p[0] == "arith":
                    found += p[1].count(MARK)
    return found


def _heredoc_text(body, ok=lambda text: True):
    """The text a shell reads from an unquoted heredoc after bash's own unescaping: \\$ is
    $, \\` is `, \\\\ is \\, backslash-newline joins lines. The outer shell's own
    expansions stay as they are and the inner shell is analysed as if it expanded them,
    which holds unless one lands where the inner shell reads text literally (single quotes,
    a comment, a quoted heredoc: found with the same lexer) or right after a lone
    backslash in the unescaped text (whatever was removed between them); such a body is
    refused, and so is an outer expansion ok() refuses (it gets the expansion's text).
    Returns the text and the names the outer expansions read."""
    out, outer, names, i = [], set(), set(), 0
    while i < len(body):
        ch, nxt = body[i], body[i + 1:i + 2]
        if ch == "\\" and nxt in ("$", "`"):
            out.append(nxt)
            i += 2
        elif ch == "\\" and nxt == "\\":
            out.append("\\")
            i += 2
        elif ch == "\\" and nxt == "\n":
            i += 2
        elif ch == "\\":
            out.append(body[i:i + 2])
            i += 2
        else:
            if ch == "`" or (ch == "$" and re.match(r"[A-Za-z0-9_{(@*#?$!-]", nxt)):
                if out and out[-1] == "\\":  # a lone backslash from \\ stands right before
                    raise Unparseable("a backslash before an expansion in a heredoc")
                if not ok(re.match(OUTER_EXPANSION, body[i:]).group(0)):
                    raise Unparseable("an expansion in a heredoc fed to a shell that is not "
                                      "a trusted plain path")
                outer.add(len(out))
                m = re.match(r"\$\{?[#!]?([A-Za-z_][A-Za-z0-9_]*)", body[i:])
                if m:
                    names.add(m.group(1))
            out.append(ch)
            i += 1
    marked = list(out)  # mark every outer expansion, then read the body with the lexer
    for k in outer:
        marked[k] = MARK + marked[k]
    if MARK in body or _marks_expanding(_lex("".join(marked))) != len(outer):
        raise Unparseable("an expansion where the inner shell reads text literally (single "
                          "quotes, a comment or a quoted heredoc) in a heredoc")
    return "".join(out), names


OUTER_EXPANSION = (r"\$\(mktemp(?: -d)?\)|\$\{[A-Za-z_][A-Za-z0-9_]*\}"
                   r"|\$[A-Za-z_][A-Za-z0-9_]*|[\s\S]{1,2}")


def _plain_outer(text, scope):
    """An outer expansion the inner shell may read as code: $(mktemp [-d]), an unassigned
    HOME, PWD or TMPDIR, or a trusted name whose every path has only plain characters."""
    if text in ("$(mktemp)", "$(mktemp -d)"):
        return True
    name = text.strip("${}")
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name):
        return False
    def plain(values):
        return all(re.fullmatch(r"[A-Za-z0-9_./+-]*", v.replace("\0", "")) for v in values)
    if name in ("HOME", "PWD", "TMPDIR"):
        if scope.counts.get(name) or (name == "TMPDIR" and scope.tmpdir_changed()) or \
                scope.flags.get("unseen") or name in scope.assigned or \
                name in scope.flags.get("names", ()):
            return False
        # the outer shell pastes the real value: the gate's own HOME and TMPDIR, any cwd
        return plain(scope.cwds if name == "PWD" else [os.environ.get(name, "")])
    word = Word()
    word.parts = [("var", name, True, None)]
    paths = scope.resolve(word)
    return paths is not None and plain(paths)


def _shell_input(c, scope, add, depth, name, paren=None):
    """A shell without -c or a script reads stdin: only a heredoc or here-string is read."""
    fed = [t for op, t in c.redirs if op in ("<<", "<<-", "<<<")]
    if c.piped or not fed or any(op == "<" for op, _ in c.redirs):
        add("%s reads input the gate cannot read (a pipe, a file or the terminal)" % name)
        return
    for t in fed:
        if isinstance(t, Doc):
            body, outer = t.body or "", set()
            if not t.quoted:
                body, outer = _heredoc_text(body, lambda x: _plain_outer(x, scope))
            add_all(add, _nested_shell(body, c, scope, depth, outer, paren))
        else:
            text = t.literal()
            if text is None:
                add("%s <<< non-literal text" % name)
            else:
                add_all(add, _nested_shell(text, c, scope, depth, paren=paren))


def add_all(add, reasons):
    for r in reasons:
        add(r)


def _rules(name, word, args, c, scope, add, xargs, later, depth):
    lits = _lits(args)
    ops = _operands(args)
    for op, target in c.redirs:
        if op in WRITE_REDIRECTS and isinstance(target, Word):
            lit = target.literal()
            if op == ">&" and lit is not None and (lit.isdigit() or lit == "-"):
                continue
            scope.written |= scope.resolve(target) or set()
            if not scope.inside(target):
                add("redirect %s %s: writes outside the repo and the temp dirs"
                    % (op, lit if lit is not None else "<expansion>"))
    if not name:
        return
    lit = word.literal() or ""
    if "/" in lit:  # a program run by its path: a repo script must be tracked and unwritten
        paths = scope.resolve(word)
        if not (re.match(r"^/(usr/(local/)?)?s?bin/[^/]+$|^/opt/homebrew/s?bin/[^/]+$", lit)
                and paths is not None and all(scope.where(p) == "outside" for p in paths)):
            _script(lit, word, scope, add)  # only a system binary dir is exempt
    if name in ("sudo", "doas", "su", "pkexec"):
        add("%s: runs as another user" % name)
    if name in ("cd", "pushd"):
        targets = [w for w in args if (w.literal() or "x")[:1] != "-" or w.literal() == "-"]
        if not targets or targets[0].literal() == "-":
            add("%s without a directory inside the repo: goes home or back" % name)
            return
        paths = scope.resolve(targets[0])
        if paths is None or not all(scope.where(p) in ("root", "temp") for p in paths):
            add("%s to a directory outside the repo and the temp dirs (or not provable)"
                % name)
            return
        plain = next((w.literal() for w in c.words if not w.assignment()), None) == "cd"
        if depth == 0 and plain and c.top() and c.after == "&&":
            # what follows in this chain runs only if the cd worked: only DIR counts there
            if scope.cd_lst is None:
                scope.cd_lst = c.lst
            scope.cwds_before |= scope.cwds
            scope.cwds = set(paths)
        else:
            scope.cwds |= paths
    if name in ("rm", "unlink"):
        if xargs:
            add("%s under xargs: targets the gate cannot see" % name)
        if any(not scope.inside(t, ("root", "temp")) for t in ops):
            add("%s: a target outside the repo and the temp dirs" % name)
        if (_short(lits, "rR") or _long(lits, "--recursive")) and any(
                (scope.resolve(t) or {"/"}) & {scope.root, "/"} for t in ops):
            add("rm -r: the repo root or /")
        if any(scope.temp_root_hit(p) for t in ops for p in (scope.resolve(t) or ())):
            add("%s: a temp root itself or everything in it (only entries below it)" % name)
    if name == "shred":
        add("shred: destroys files")
    if name == "find":
        _find(args, lits, scope, add)
    if name in ("curl", "wget") and any(x in PIPE_SHELLS for x in later):
        add("%s piped to an interpreter: download and run" % name)
    if name in OTHER_SHELLS:
        add("%s: a shell the gate does not model" % name)
    if name == "zsh" and (scope.counts.get("HOME") or "HOME" in scope.assigned or
                          "HOME" in scope.flags.get("names", ()) or scope.flags.get("unseen") or
                          any(re.match(r"^HOME=", x.literal() or "") for x in c.words)):
        add("zsh after HOME is assigned: its startup files move")
    if name in SHELLS:
        if xargs:
            add("%s under xargs or parallel: runs text built from its input" % name)
        else:
            _shell(name, args, c, scope, add, depth)
    if name in ("source", "."):
        if not ops:
            add("%s without a file" % name)
        else:
            _script(name, ops[0], scope, add)
    if name == "eval":
        args = _eval_args(args, add)
        text = [w.literal() for w in args]
        _distrust_text(None if None in text else " ".join(text), scope)
        if None in text:
            add("eval of text the gate cannot read")
        else:
            add_all(add, _analyse(" ".join(text), scope, depth + 1))
    if name == "trap" and ops:
        text = ops[0].literal()
        _distrust_text(text, scope)
        if text is None:
            add("trap with text the gate cannot read")
        elif text not in ("-", ""):
            add_all(add, _analyse(text, scope, depth + 1))
    if name == "git":
        _git(args, scope, add)
    if name in ("chmod", "chown", "chgrp"):
        for t in ops:
            scope.written |= scope.resolve(t) or set()
        if _short(lits, "R") or _long(lits, "--recursive"):
            add("%s -R: recursive permission change" % name)
    if name == "dd":
        add("dd: raw device writes")
    if name.startswith("mkfs"):
        add("%s: formats a file system" % name)
    if name in WRITERS:
        if xargs:
            add("%s under xargs: targets the gate cannot see" % name)
        values = [w for w in args if (w.literal() or "").startswith("--") and "=" in w.literal()]
        for v in values:
            w = Word()
            w.add(v.literal().split("=", 1)[1], True)
            ops = ops + [w]
        for t in ops:
            scope.written |= scope.resolve(t) or set()
        if any(not scope.inside(t) for t in ops):
            add("%s: writes outside the repo and the temp dirs" % name)
    if (name == "sed" and (_short(lits, "i") or _long(lits, "--in-place"))) or \
            (name == "perl" and _short(lits, "i")):
        for t in ops:
            scope.written |= scope.resolve(t) or set()
        if any(not scope.inside(t) for t in ops):
            add("%s -i: edits a file outside the repo" % name)
    if name in NETWORK:
        add("%s: network access" % name)
    if name in RUNNERS:
        add("%s: fetches and runs a package" % name)
    verbs = [o.literal() for o in ops[:2]]
    if name in INSTALLERS and (verbs[:1] and verbs[0] in INSTALL_VERBS or
                               (name == "yarn" and not ops) or
                               (name in ("uv", "pipx", "go") and verbs[:1] == ["pip"] and
                                verbs[1:] and verbs[1] in INSTALL_VERBS) or
                               (name == "pipx" and verbs[:1] == ["run"]) or
                               (name == "uv" and verbs[:1] == ["tool"])):
        add("%s %s: installs from the network" % (name, " ".join(v or "" for v in verbs)))
    if name.startswith("python") and "-m" in lits:
        k = lits.index("-m")
        if lits[k + 1:k + 2] in (["pip"], ["pip3"]) and any(
                x in ("install", "download") for x in lits[k + 2:]):
            add("%s -m pip install: installs from the network" % name)
    if "approve-check" in lits and (name.startswith("python") or name == "prd.py" or
                                    any(x.endswith("prd.py") for x in lits)):
        add("prd.py approve-check: only the owner approves, by hand in a terminal")
    if name in ("kill", "pkill", "killall"):
        add("%s: signals processes" % name)
    if name in ("launchctl", "crontab"):
        add("%s: changes system services or schedules" % name)


def _script(name, word, scope, add):
    """A shell, `source` or a path running a file: only a file inside the repo that git
    tracks and this check does not write is trusted, or one that does not exist and that
    the check does not write (checked once the whole check is read)."""
    lit = word.literal()
    if lit in ("-", "/dev/stdin") or (lit or "").startswith("/dev/fd"):
        add("%s runs a script from stdin" % name)
        return
    paths = scope.resolve(word)
    if paths is None or not paths or not all(scope.where(p) == "root" for p in paths):
        add("%s runs a script outside the repo or one the gate cannot read" % name)
        return
    scope.ran.append((name, paths, word.glob()))


def _shell(name, args, c, scope, add, depth):
    """A POSIX shell: -c TEXT is analysed, a script file is checked, otherwise stdin."""
    k, command, stdin, login, extglob = 0, False, False, False, False
    long_ok = name in ("bash", "sh")  # bash -rcfile; zsh and the rest read -rcfile as letters
    for j, w in enumerate(c.words):  # exec -a NAME or exec -l: the shell may start as a login
        if w.literal() == "exec":  # quotes removed: "exec", \exec and e\xec are exec too
            for x in c.words[j + 1:]:
                opt = x.literal() or ""
                if opt[:1] != "-" or opt == "--":
                    break
                login = login or bool(set(opt[1:]) & set("al"))
            break
    while k < len(args):
        a = args[k].literal()
        if a is None:
            break
        if a == "--":
            k += 1
            break
        if a == "-":
            k, stdin = k + 1, True
            break
        if long_ok and a[:1] == "-" and a[1:2] != "-" and a[1:].partition("=")[0] in BASH_LONG:
            a = "-" + a  # bash -rcfile F is bash --rcfile F
        elif a[:1] in ("-", "+") and a[1:2] != "-":
            long_ok = False  # after a short option bash reads -rcfile as letters
        key, eq, value = a.partition("=")
        if key in SHELL_ARG_OPTS + ("--login", "--interactive") or \
                (a[:1] in ("-", "+") and a[1:2] != "-" and set(a[1:]) & set("il")):
            scope.flags["unseen"] = True  # startup files the gate cannot see may set names
            login = login or key in ("--login", "--interactive") or (
                a[:1] in ("-", "+") and a[1:2] != "-")
            if (key == "--interactive" or (a[:1] in ("-", "+") and a[1:2] != "-"
                                           and "i" in a[1:])) and (
                    scope.counts.get("ENV") or "ENV" in scope.assigned or
                    "ENV" in scope.flags.get("names", ()) or
                    any(re.match(r"^ENV=", x.literal() or "") for x in c.words)):
                add("%s -i after ENV is assigned: runs that file first" % name)
        if key in SHELL_ARG_OPTS:  # the shell runs the file first: checked like a script
            if eq:
                target = Word()
                if value:
                    target.add(value, False)
                k += 1
            else:
                target = args[k + 1] if k + 1 < len(args) else None
                k += 2
            if target is None or not target.literal():
                add("%s %s without a plain file" % (name, key))
            else:
                _script("%s %s" % (name, key), target, scope, add)
            continue
        if a.startswith("--"):
            if name == "zsh" and not _zsh_plain_option(a[2:]):  # zsh --extendedglob
                add("zsh %s: sets an option the gate does not model" % a)
            k += 1
            continue
        if a[:1] in ("-", "+") and len(a) > 1:
            letters = a[1:]
            # each o and O letter takes the next unused word, in letter order (-Oo x y)
            takes = [ch for ch in letters if ch in "oO"]
            for n, ch in enumerate(takes):
                w = args[k + 1 + n] if k + 1 + n < len(args) else None
                opt = w.literal() if w is not None else None
                if ch != "O":  # -o NAME is a set -o option; zsh's reach globbing (M6)
                    if name == "zsh" and not _zsh_plain_option(opt):
                        add("zsh %so %s: sets an option the gate does not model"
                            % (a[:1], opt or "?"))
                    continue
                if opt != "extglob":  # -O NAME is shopt -s NAME
                    add("%s %sO %s: sets a shopt option the gate does not model"
                        % (name, a[:1], opt or "?"))
                elif a[:1] == "-":
                    extglob = True  # a `(` glued to a word is refused in its text (F1)
            command = command or "c" in letters
            stdin = stdin or "s" in letters
            k += 1 + len(takes)  # -o NAME, -O NAME, -euo NAME, -OO A B
            continue
        break
    if login and name != "zsh" and (  # zsh has its own rule, on any unseen name
            scope.counts.get("HOME") or "HOME" in scope.assigned or
            "HOME" in scope.flags.get("names", ()) or scope.flags.get("setter") or
            any(_name_head(x)[0].startswith("HOME=") for x in c.words)):
        add("%s as a login or interactive shell after HOME may be assigned: its startup "
            "files move" % name)
    paren = "zsh" if name == "zsh" else ("extglob" if extglob or name == "ksh" else None)
    if command:
        if k >= len(args) or args[k].literal() is None:
            add("%s -c with text the gate cannot read" % name)
        else:
            add_all(add, _nested_shell(args[k].literal(), c, scope, depth, paren=paren))
        return
    if stdin or k >= len(args):
        _shell_input(c, scope, add, depth, name, paren)
    else:
        _script(name, args[k], scope, add)


def _zsh_plain_option(opt):
    """A zsh option name the gate models (zsh ignores case and underscores): the set -o
    names _plain_set allows. extendedglob, braceccl and the rest change globbing."""
    return opt is not None and opt.lower().replace("_", "") in (
        "pipefail", "errexit", "nounset", "xtrace")


def _find(args, lits, scope, add):
    """find: -delete and -ok are blocked; -exec only runs a read-only tool on paths that
    start inside the repo or a temp dir."""
    if any(x in ("-delete", "-ok", "-okdir", "-fls") or x.startswith("-fprint") for x in lits):
        add("find -delete/-ok/-fprint: deletes or writes what it finds")
        return
    starts = []
    for w, x in zip(args, lits):
        if x.startswith(("-", "(", "!")):
            break
        starts.append(w)
    for k, x in enumerate(lits):
        if x in ("-exec", "-execdir"):
            tool = lits[k + 1] if k + 1 < len(lits) else ""
            if tool not in FIND_SAFE_EXEC or \
                    not all(scope.inside(w, ("root", "temp")) for w in starts or [Word()]):
                add("find -exec: runs %s on what it finds" % (tool or "a command"))
                return


def check_problems(cmd, root="."):
    """The reasons a check command is dangerous; [] = safe. Never runs the command; reads
    only the repo's tracked file list and git common dir (read-only git, once per root)."""
    if "\0" in cmd:
        return [CANNOT % "unreadable character"]
    try:
        scope = Scope(root)
        reasons = _analyse(cmd, scope, 0)
        flags = {k: True for k in ("tmpdir", "unseen", "setter") if scope.flags.get(k)}
        if scope.flags.get("names"):
            flags["names"] = set(scope.flags["names"])
        if flags:  # found anywhere: read every use again, the earlier too
            scope = Scope(root)
            scope.flags.update(flags)
            reasons = _analyse(cmd, scope, 0)
        written = {w.casefold() for w in scope.written}  # macOS ignores case

        def writes(p):
            p = p.casefold()
            return any(p == w or p.startswith(w + "/") for w in written)

        for name, paths, glob in scope.ran:  # needs the whole check: a later write counts too
            if not glob and not any(writes(p) or os.path.lexists(os.path.join(
                    os.path.realpath(root), os.path.relpath(p, scope.root))) for p in paths):
                continue  # no such file and nothing creates it: the run just fails
            for p in sorted(paths):
                if p not in scope.tracked or writes(p):
                    reasons.append("%s runs %s, which git does not track or this check "
                                   "writes" % (name, os.path.relpath(p, scope.root)))
    except Unparseable as exc:
        return [CANNOT % (exc.args[0] if exc.args else "syntax")]
    except (IndexError, ValueError, RecursionError, StopIteration, TypeError):
        return [CANNOT % "syntax"]
    out = []
    for r in reasons:
        if r not in out:
            out.append(r)
    return out


def cmd_hash(cmd):
    return hashlib.sha256(cmd.encode("utf-8")).hexdigest()


def approvals_path(root="."):
    """PA_APPROVED_CHECKS, else <git common dir of root>/pa-approved-checks.json; None
    outside git (then nothing is approved)."""
    env = os.environ.get("PA_APPROVED_CHECKS")
    if env:
        return Path(env)
    try:
        proc = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=str(root),
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              universal_newlines=True)
    except OSError:
        return None
    out = proc.stdout.strip()
    if proc.returncode != 0 or not out:
        return None
    common = Path(out)
    if not common.is_absolute():
        common = Path(root) / common
    return common.resolve() / "pa-approved-checks.json"


def load_approved(root="."):
    path = approvals_path(root)
    if path is None:
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    approved = data.get("approved") if isinstance(data, dict) else None
    return approved if isinstance(approved, dict) else {}


def is_approved(cmd, root="."):
    return cmd_hash(cmd) in load_approved(root)


def record_approval(cmd, root=".", prd=""):
    """Add the exact command to the local allowlist; the path written, None outside git."""
    path = approvals_path(root)
    if path is None:
        return None
    approved = load_approved(root)
    approved[cmd_hash(cmd)] = {"prd": prd, "cmd": cmd[:200],
                               "at": datetime.date.today().isoformat()}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"approved": approved}, indent=1) + "\n", encoding="utf-8")
    os.replace(str(tmp), str(path))
    return path


def gate(cmd, root, approved=None):
    """The reasons this command is blocked now: [] when safe or approved. `approved` is
    the allowlist read once per run (default: read it now)."""
    reasons = check_problems(cmd, root)
    if reasons:
        if approved is None:
            approved = load_approved(root)
        if cmd_hash(cmd) in approved:
            return []
    return reasons


# ---------------------------------------------------------------- verify

TIMEOUT_NOTE = "timeout after %d s (%s)"
_ACTIVE = set()  # process groups of the checks running now


def _end_checks(signum, _frame):
    # verify itself was told to stop (a caller's timeout): each check runs in its own
    # session, so it would outlive verify unless its group is ended here
    for pgid in list(_ACTIVE):
        try:
            os.killpg(pgid, signal.SIGKILL)
        except OSError:
            pass
    os._exit(128 + signum)


def run_check(cmd, root, timeout=TIMEOUT, source="default"):
    try:
        env = dict(os.environ)
        if not env.get("TMPDIR"):
            env["TMPDIR"] = tempfile.gettempdir()  # the gate trusts $TMPDIR as a temp dir
        # its own process group, so a timeout ends everything the check started, not only
        # the shell: orphans (a test runner's workers) would load the machine for the next run
        proc = subprocess.Popen(["bash", "-c", cmd], cwd=root, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, universal_newlines=True, env=env,
                                start_new_session=True)
    except OSError as exc:
        return False, "cannot run the check: %s" % exc
    _ACTIVE.add(proc.pid)
    try:
        out, _ = proc.communicate(timeout=timeout)
        return proc.returncode == 0, out
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        try:  # bounded: a child that left the group may still hold the pipe open
            proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.stdout.close()
            proc.wait()
        return False, TIMEOUT_NOTE % (timeout, source)
    finally:
        _ACTIVE.discard(proc.pid)


def cmd_verify(args):
    try:
        text = Path(args.file).read_text(encoding="utf-8")
    except OSError as exc:
        print("verify: cannot read %s: %s" % (args.file, exc), file=sys.stderr)
        return 2
    if args.skip_guards and not args.red:
        print("verify: --skip-guards works only with --red: the final run proves the guards",
              file=sys.stderr)
        return 2
    checks, problems = load_checks(text)
    if checks is None:
        for p in problems:
            print("verify: %s: %s" % (args.file, p), file=sys.stderr)
        return 2
    for signum in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(signum, _end_checks)
    root = args.root or str(top_level())
    results = []
    wrong = []
    blocked = []
    configured, config_problem = config_timeout(root)  # read once, before any check runs
    if config_problem:
        print("verify: warning: %s" % config_problem, file=sys.stderr)
    # every check is gated before any runs, against one read of the allowlist: a check
    # cannot approve a later one
    approved = load_approved(root)
    def skipped(check):
        return args.skip_guards and isinstance(check, dict) and check.get("kind") == "guard"
    verdicts = {}
    for k, check in enumerate(checks):
        if skipped(check):
            continue
        if isinstance(check, dict) and "manual" not in check and isinstance(check.get("cmd"), str):
            verdicts[k] = gate(check["cmd"], root, approved)
    for k, check in enumerate(checks):
        cid = check.get("id", "?")
        kind = check.get("kind", "new")
        if "manual" in check:
            results.append({"id": cid, "kind": kind, "result": "MANUAL"})
            continue
        if skipped(check):  # a red run before any change: the final run proves the guards
            results.append({"id": cid, "kind": kind, "result": "SKIPPED"})
            continue
        if "cmd" not in check:
            results.append({"id": cid, "kind": kind, "result": "FAIL"})
            wrong.append(cid)
            continue
        reasons = verdicts.get(k, [])
        if reasons:  # never run
            results.append({"id": cid, "kind": kind, "result": "BLOCKED",
                            "reason": "; ".join(reasons)})
            blocked.append(cid)
            wrong.append(cid)
            continue
        if "timeout_s" in check:
            problem = timeout_problem("check %s: timeout_s" % cid, check["timeout_s"])
            if problem:
                print("verify: warning: %s" % problem, file=sys.stderr)
        ok, output = run_check(check["cmd"], root, *check_timeout(check, configured))
        result = "PASS" if ok else "FAIL"
        entry = {"id": cid, "kind": kind, "result": result}
        if args.verbose:
            entry["output"] = output
        elif not ok and output.startswith(TIMEOUT_NOTE.split(" %")[0]):
            entry["reason"] = output  # a timeout is not the check's verdict: always say so
        results.append(entry)
        expected = (not ok) if (args.red and kind == "new") else ok
        if not expected:
            wrong.append(cid)
    passed = not wrong
    if args.json:
        print(json.dumps({"file": str(args.file), "mode": "red" if args.red else "green",
                          "ok": passed, "wrong": wrong, "blocked": blocked,
                          "checks": results}, indent=1))
    else:
        for r in results:
            print("%s=%s" % (r["id"], r["result"]))
            if r.get("reason"):
                print("    " + r["reason"])
            if args.verbose and r.get("output"):
                for line in r["output"].rstrip().splitlines():
                    print("    " + line)
        others = [c for c in wrong if c not in blocked]
        if others:
            expect = "new checks must FAIL and guards PASS" if args.red else "checks must PASS"
            print("not as expected (%s): %s" % (expect, " ".join(others)), file=sys.stderr)
    if blocked:
        print("BLOCKED by the check safety gate, not run: %s; the owner reviews and approves "
              "them in a terminal: prd.py approve-check %s"
              % (" ".join(blocked), args.file), file=sys.stderr)
        return EXIT_BLOCKED
    return 0 if passed else 1


# ---------------------------------------------------------------- approve-check

def printable(line):
    """A line with every non-printable character escaped, so it cannot spoof the screen."""
    return "".join(ch if ch.isprintable() else
                   ("\\x%02x" % ord(ch) if ord(ch) < 0x100 else "\\u%04x" % ord(ch))
                   for ch in line)


def cmd_approve_check(args):
    """The owner approves blocked commands one by one; a terminal only, no --yes: an agent
    session must not approve for the owner."""
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("approve-check: needs an interactive terminal (stdin and stdout). The owner runs "
              "it by hand in a terminal. This stops accidental approval and the plain CLI path "
              "of an agent session; it does not stop a determined process (a pty can answer)",
              file=sys.stderr)
        return 2
    try:
        text = Path(args.file).read_text(encoding="utf-8")
    except OSError as exc:
        print("approve-check: cannot read %s: %s" % (args.file, exc), file=sys.stderr)
        return 2
    name = (parse_frontmatter(text) or {}).get("id") or Path(args.file).name
    root = args.root or "."
    if args.id:  # any cmd check by id, blocked or not
        checks, _ = load_checks(text)
        todo = [(c.get("id"), c["cmd"], check_problems(c["cmd"], root) or ["(not blocked)"])
                for c in checks or [] if isinstance(c, dict) and c.get("id") == args.id
                and isinstance(c.get("cmd"), str)]
    else:
        todo = blocked_checks(args.file, root)
    if not todo:
        print("nothing to approve in %s" % args.file)
        return 0
    for cid, cmd, reasons in todo:
        print("\n%s %s" % (name, cid))
        for r in reasons:
            print("  reason: %s" % r)
        print("  command (%d chars, sha256 %s; control characters escaped):"
              % (len(cmd), cmd_hash(cmd)[:12]))
        for line in cmd.split("\n"):
            print("    " + printable(line))
        sys.stdout.write("approve? [y/N] ")
        sys.stdout.flush()
        answer = sys.stdin.readline().strip().lower()
        if answer in ("y", "yes"):
            path = record_approval(cmd, root, prd=name)
            if path is None:
                print("approve-check: not inside git and no PA_APPROVED_CHECKS: nowhere to "
                      "record", file=sys.stderr)
                return 2
            print("approved %s (%s)" % (cid, cmd_hash(cmd)[:12]))
        else:
            print("not approved: %s" % cid)
    return 0


# ---------------------------------------------------------------- status

def cmd_status(args):
    path = Path(args.file)
    text = path.read_text(encoding="utf-8")
    split = split_frontmatter(text)
    if split is None:
        print("status: %s has no frontmatter" % path, file=sys.stderr)
        return 1
    lines = text.splitlines(True)
    for i in range(split[1], split[2]):
        if re.match(r"^status\s*:", lines[i]):
            current = lines[i].split(":", 1)[1].strip()
            if (current, args.new) not in MOVES:
                print("status: illegal move %s -> %s" % (current, args.new), file=sys.stderr)
                return 1
            ending = "\n" if lines[i].endswith("\n") else ""
            lines[i] = "status: %s%s" % (args.new, ending)
            path.write_text("".join(lines), encoding="utf-8")
            print("%s: %s -> %s" % (path.name, current, args.new))
            return 0
    print("status: %s has no status line" % path, file=sys.stderr)
    return 1


# ---------------------------------------------------------------- freeze-check

def git(*args):
    proc = subprocess.run(["git"] + list(args), stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, universal_newlines=True)
    return proc.returncode, proc.stdout


def is_after_ship_append(old, new):
    """True when `new` is `old` plus lines at the end under an `## After ship` heading."""
    old_lines = old.rstrip("\n").splitlines()
    new_lines = new.rstrip("\n").splitlines()
    if new_lines[:len(old_lines)] != old_lines:
        return False
    added = new_lines[len(old_lines):]
    headings = [l for l in added if l.startswith("## ")]
    if headings:
        first = next(l for l in added if l.strip())
        return first.strip() == AFTER_SHIP and len(headings) == 1
    old_headings = [l for l in old_lines if l.startswith("## ")]
    return bool(old_headings) and old_headings[-1].strip() == AFTER_SHIP


def cmd_freeze_check(args):
    if args.staged:
        rc, out = git("diff", "--cached", "--name-only", "--no-renames")
    else:
        rc, out = git("diff", "HEAD", "--name-only", "--no-renames")
    if rc != 0:
        print("freeze-check: not a git repository or no HEAD", file=sys.stderr)
        return 0
    rc, top = git("rev-parse", "--show-toplevel")
    top = Path(top.strip())
    guarded = re.compile(r"^%s/[0-9]{3}_[^/]*\.md$" % re.escape(configured_prd_dir(top)))
    blocked = []
    for path in out.splitlines():
        if not guarded.match(path):
            continue
        rc, head = git("show", "HEAD:%s" % path)
        if rc != 0:
            continue  # new file
        fm = parse_frontmatter(head) or {}
        if fm.get("status") != "shipped":
            continue
        if args.staged:
            rc, new = git("show", ":%s" % path)
            if rc != 0:
                new = None
        else:
            p = top / path
            new = p.read_text(encoding="utf-8") if p.exists() else None
        if new is None:
            blocked.append("%s: shipped PRD deleted" % path)
        elif new != head and not is_after_ship_append(head, new):
            blocked.append("%s: shipped PRD is frozen; a change is a new PRD with "
                           "fixes: [N] (only dated lines appended under '%s' are allowed)"
                           % (path, AFTER_SHIP))
    for line in blocked:
        print(line)
    return 1 if blocked else 0


# ---------------------------------------------------------------- main

def main(argv=None):
    parser = argparse.ArgumentParser(prog="prd.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command")
    sub.required = True

    p = sub.add_parser("next-id")
    p.add_argument("--dir")
    p.set_defaults(func=cmd_next_id)

    p = sub.add_parser("list")
    p.add_argument("--dir")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("lint")
    p.add_argument("files", nargs="*")
    p.add_argument("--dir")
    p.add_argument("--since", type=int, default=None)  # default: config legacy_below
    p.set_defaults(func=cmd_lint)

    p = sub.add_parser("verify")
    p.add_argument("file")
    p.add_argument("--red", action="store_true")
    p.add_argument("--skip-guards", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--root")
    p.add_argument("--verbose", action="store_true")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("approve-check",
                       help="approve blocked check commands of a PRD (terminal only)")
    p.add_argument("file")
    p.add_argument("--id")
    p.add_argument("--root")
    p.set_defaults(func=cmd_approve_check)

    p = sub.add_parser("status")
    p.add_argument("file")
    p.add_argument("new", choices=ENUMS["status"])
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("freeze-check")
    p.add_argument("--staged", action="store_true")
    p.set_defaults(func=cmd_freeze_check)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
