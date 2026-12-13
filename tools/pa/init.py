#!/usr/bin/env python3
"""Prepare a repository for PowerAgents: the deterministic half of /pa-init.

Commands (each takes --root, default: the git top level of the current directory):
  detect                 JSON: stack, proposed checks, PRD directory and ids, old formats,
                         a home-made wave tool, CI, CLAUDE.md size, project skills
  apply [--answers F]    merge .poweragents/config.json (existing keys win), copy tools/pa/
                         with a VERSION stamp, ignore the local files, create the PRD
                         directory, write skill_roots to .poweragents/config.local.json,
                         write the skill inventory
  skills                 write .poweragents/skills.json
  check                  exit 0 when nothing would change, 1 with the drift listed
  refresh                re-copy the tools, re-write the inventory, then check
  trace [--mode local|visible] [--public true|false]
                         switch an existing project's trace mode: rewrite the keys and the
                         exclude block; for local, print (never run) the untrack commands
  migrate-local [--public true|false] [--apply]
                         move a visible project to local: rewrite the keys, back up the
                         tracked framework files (.poweragents/, tools/pa/, tools/pa-project/,
                         the PRD dir) to <git common dir>/pa-migrate-backup/<stamp>/, drop
                         the .gitignore block, move the `## PowerAgents` section out of
                         CLAUDE.md, write the exclude block; prints the untrack commands
                         (runs them only with --apply), the commit and the restore steps

Trace modes (tools/pa/trace.py): `trace: local` keeps every framework path out of git through
a marked block in <git common dir>/info/exclude and never touches .gitignore; `visible` (the
value of a config without the key) writes the .gitignore block. A new project defaults to
local, an existing config without the key gets visible.

Framework source (tools/pa is copied from it): --source PATH, then $CLAUDE_PLUGIN_ROOT,
then the enabled entries of ~/.claude/.sources.json.
Exit codes: 0 ok, 1 drift (check), 2 no framework source or bad input,
3 the execution rules skill resolves nowhere. Nothing is ever deleted or renamed.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
import importlib.util


def _load_trace():
    """tools/pa/trace.py by its path: the stdlib has a `trace` module too."""
    path = Path(__file__).resolve().parent / "trace.py"
    spec = importlib.util.spec_from_file_location("pa_trace", str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


trace = _load_trace()

CONFIG = ".poweragents/config.json"
LOCAL = ".poweragents/config.local.json"
INVENTORY = ".poweragents/skills.json"
IGNORED = (".poweragents/config.local.json", ".claude/settings.local.json")
SETTINGS = ".claude/settings.local.json"
RULES = "prd-execution"
TOOLS = "tools/pa"
SKIP = ("tests", "__pycache__", "VERSION", "replay.py")  # replay.py: framework-only
WORKTREE_DIR = ".claude/worktrees"  # wave.py DEFAULTS worktree.dir
PRD_DIRS = ("product/prd", "docs/prd", "docs/prds", "prd", "prds")
NUMBERED = re.compile(r"^(\d+)([a-z]?)[_-].*\.md$")
CHECKS_BLOCK = re.compile(r"^## Checks\s*$", re.M)
TRIGGER = re.compile(r"^(use|invoke|trigger|run|load)\b", re.I)
OWN_TOOLS = ("tools/wave.sh", "tools/wave.py", "scripts/wave.sh", "scripts/wave.py",
             "wave.sh", "bin/wave")
QUEUE = re.compile(r"queue", re.I)
CI = (".github/workflows", ".gitlab-ci.yml", ".circleci", "bitrise.yml", "Jenkinsfile",
      ".buildkite", "azure-pipelines.yml", ".woodpecker.yml")
CLAUDE_MD_MAX = 200
LOCKS = (("bun.lockb", "bun"), ("bun.lock", "bun"), ("pnpm-lock.yaml", "pnpm"),
         ("yarn.lock", "yarn"), ("package-lock.json", "npm"))
KINDS = ("build", "test", "lint")
TRACE_BEGIN = "# PowerAgents trace=local begin"
TRACE_END = "# PowerAgents trace=local end"
LOCAL_PATHS = (".poweragents/", "tools/pa/", "tools/pa-project/", None, "product/",
               "CLAUDE.local.md", ".claude/settings.local.json", None,  # None: PRD dir, worktrees
               ".claude/rules/poweragents.md")
GITIGNORE_HEAD = "# PowerAgents: machine-local files"
SECTION = re.compile(r"^(##)\s+PowerAgents\s*$")  # the heading /pa-init writes, exactly
RULES_FILE = ".claude/rules/poweragents.md"


class InitError(Exception):
    def __init__(self, code, message):
        Exception.__init__(self, message)
        self.code = code


# ---------------------------------------------------------------- helpers

def run_git(root, *args):
    try:
        res = subprocess.run(["git"] + list(args), cwd=str(root), stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, universal_newlines=True)
    except OSError:
        return None
    return res.stdout.strip() if res.returncode == 0 else None


def find_root(arg):
    if arg:
        return Path(arg).resolve()
    top = run_git(Path.cwd(), "rev-parse", "--show-toplevel")
    return Path(top) if top else Path.cwd()


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def read_json(path, what):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InitError(2, "%s: %s" % (what, exc))
    if not isinstance(data, dict):
        raise InitError(2, "%s: not a JSON object" % what)
    return data


def dump(data):
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def write_if_changed(path, text, written):
    """Write only a real change, so a second run leaves every file as it was."""
    path = Path(path)
    if path.is_file() and read_text(path) == text:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    written.append(str(path))


def frontmatter(text):
    """(flat key/value dict, body line count); handles `key: |` and `>` blocks."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, len(lines)
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return {}, len(lines)
    data, key = {}, None
    for line in lines[1:end]:
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m:
            key, value = m.group(1), m.group(2).strip()
            data[key] = "" if value in ("|", ">", "|-", ">-") else value.strip("\"'")
        elif key and line.startswith((" ", "\t")):
            data[key] = (data[key] + " " + line.strip()).strip()
    return data, len(lines) - end - 1


# ---------------------------------------------------------------- detect

def node_checks(root, checks, stack):
    pkg = root / "package.json"
    if not pkg.is_file():
        return
    stack.append("node")
    try:
        scripts = json.loads(read_text(pkg)).get("scripts") or {}
    except ValueError:
        scripts = {}
    pm = next((name for lock, name in LOCKS if (root / lock).is_file()), "npm")
    for kind in KINDS:
        if kind in scripts:
            checks.setdefault(kind, {"cmd": "%s run %s" % (pm, kind), "from": "package.json"})


def swift_checks(root, checks, stack):
    if (root / "Package.swift").is_file():
        stack.append("swift")
        checks.setdefault("build", {"cmd": "swift build", "from": "Package.swift"})
        checks.setdefault("test", {"cmd": "swift test", "from": "Package.swift"})
    projects = sorted(p.name for p in root.glob("*.xcodeproj"))
    if projects:
        stack.append("xcode")
        scheme = projects[0][:-len(".xcodeproj")]
        base = "xcodebuild -project %s -scheme %s" % (projects[0], scheme)
        checks.setdefault("build", {"cmd": base + " build", "from": projects[0],
                                    "needs_wrapper": True})
        checks.setdefault("test", {"cmd": base + " test", "from": projects[0],
                                   "needs_wrapper": True})


def python_checks(root, checks, stack):
    pyproject = root / "pyproject.toml"
    if not (pyproject.is_file() or (root / "setup.py").is_file()):
        return
    stack.append("python")
    text = read_text(pyproject)
    source = "pyproject.toml" if pyproject.is_file() else "setup.py"
    if "[tool.pytest" in text or re.search(r"[\"']pytest\b", text) or \
            (root / "pytest.ini").is_file():
        checks.setdefault("test", {"cmd": "python3 -m pytest", "from": source})
    else:
        checks.setdefault("test", {"cmd": "python3 -m unittest discover", "from": source})
    if "[tool.ruff" in text:
        checks.setdefault("lint", {"cmd": "ruff check .", "from": source})


def cargo_go_checks(root, checks, stack):
    if (root / "Cargo.toml").is_file():
        stack.append("rust")
        for kind, cmd in (("build", "cargo build"), ("test", "cargo test"),
                          ("lint", "cargo clippy")):
            checks.setdefault(kind, {"cmd": cmd, "from": "Cargo.toml"})
    if (root / "go.mod").is_file():
        stack.append("go")
        for kind, cmd in (("build", "go build ./..."), ("test", "go test ./..."),
                          ("lint", "go vet ./...")):
            checks.setdefault(kind, {"cmd": cmd, "from": "go.mod"})


def make_checks(root, checks, stack):
    text = read_text(root / "Makefile")
    if not text:
        return
    stack.append("make")
    targets = set(re.findall(r"^([A-Za-z0-9_.-]+)\s*:(?!=)", text, re.M))
    for kind in KINDS:
        if kind in targets:
            checks.setdefault(kind, {"cmd": "make %s" % kind, "from": "Makefile"})


def prd_info(root):
    try:
        configured = json.loads(read_text(root / CONFIG) or "{}").get("prd_dir")
    except (ValueError, AttributeError):
        configured = None
    dirs = ([configured] if isinstance(configured, str) else []) + list(PRD_DIRS)
    found = next((d for d in dirs if (root / d).is_dir()), None)
    info = {"dir": found, "max_id": None, "next_id": 1, "old_format": 0, "old_files": []}
    if not found:
        return info
    ids = []
    for path in sorted((root / found).iterdir()):
        m = NUMBERED.match(path.name)
        if not (m and path.is_file()):
            continue
        ids.append(int(m.group(1)))
        if m.group(2) or not CHECKS_BLOCK.search(read_text(path)):
            info["old_files"].append(path.name)
    info["old_format"] = len(info["old_files"])
    if ids:
        info["max_id"] = max(ids)
        info["next_id"] = max(ids) + 1
    return info


def own_wave_tool(root):
    found = [p for p in OWN_TOOLS if (root / p).is_file()]
    for base in ("", "tools", "scripts", "product", ".poweragents"):
        d = root / base
        if d.is_dir():
            found += sorted(str(p.relative_to(root)) for p in d.iterdir()
                            if p.is_file() and QUEUE.search(p.name))
    return found


def project_skills(root):
    out = []
    for skill in sorted((root / ".claude/skills").glob("*/SKILL.md")):
        meta, body = frontmatter(read_text(skill))
        description = meta.get("description", "")
        out.append({"name": meta.get("name") or skill.parent.name,
                    "description": description,
                    "path": str(skill.relative_to(root)),
                    "trigger_first": bool(TRIGGER.match(description)),
                    "body_lines": body})
    return out


def default_branch(root):
    head = run_git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if head:
        return head.split("/", 1)[-1]
    for name in ("main", "master"):
        if run_git(root, "rev-parse", "--verify", "--quiet", "refs/heads/" + name):
            return name
    return run_git(root, "symbolic-ref", "--short", "HEAD")


def migration_steps(prd, tools):
    steps = []
    if prd["old_format"]:
        steps.append("%d PRD(s) in %s use the old format (letter suffix or no ## Checks); "
                     "they stay as they are - new PRDs start at %d; rewrite one only when "
                     "it is executed again" % (prd["old_format"], prd["dir"], prd["next_id"]))
    for tool in tools:
        steps.append("%s is a home-made queue or wave tool: finish its running items, move "
                     "its open items to PRDs, then retire it yourself (init never touches "
                     "it)" % tool)
    return steps


def detect(root):
    checks, stack = {}, []
    node_checks(root, checks, stack)
    swift_checks(root, checks, stack)
    python_checks(root, checks, stack)
    cargo_go_checks(root, checks, stack)
    make_checks(root, checks, stack)
    claude = root / "CLAUDE.md"
    text = read_text(claude) if claude.is_file() else None
    prd = prd_info(root)
    tools = own_wave_tool(root)
    remotes = run_git(root, "remote")
    return {
        "root": str(root),
        "stack": stack,
        "checks": checks,
        "needs_wrapper": sorted(k for k, v in checks.items() if v.get("needs_wrapper")),
        "default_branch": default_branch(root),
        "remotes": remotes.split() if remotes else [],
        "prd": prd,
        "own_wave_tool": tools,
        "migration": migration_steps(prd, tools),
        "ci": [p for p in CI if (root / p).exists()],
        "claude_md": None if text is None else {
            "lines": len(text.splitlines()), "tokens": (len(text) + 3) // 4},
        "skills": project_skills(root),
        "config_exists": (root / CONFIG).is_file(),
        "agents_md": (root / "AGENTS.md").is_file(),
        "claude_section_file": section_file(root),
        "tools_installed": (root / TOOLS / "VERSION").is_file(),
    }


def section_file(root, mode=None):
    """Where the PowerAgents section goes: CLAUDE.md (visible); CLAUDE.local.md (local); in a
    local project that relies on AGENTS.md alone the excluded rules file, so no CLAUDE file
    appears next to AGENTS.md."""
    if (mode or project_trace(root)) != "local":
        return "CLAUDE.md"
    if (root / "AGENTS.md").is_file() and not (root / "CLAUDE.md").is_file():
        return RULES_FILE
    return "CLAUDE.local.md"


def project_trace(root):
    """The project's mode: its config's (absent key: visible); no config yet: local."""
    path = root / CONFIG
    if not path.is_file():
        return "local"
    try:
        return trace.check(read_json(path, CONFIG))[0]
    except trace.TraceError:
        return "visible"


# ---------------------------------------------------------------- framework source

def valid_source(path):
    if not path:
        return None
    path = Path(os.path.expanduser(str(path)))
    for cand in (path, path.parent):  # a sources entry may name the .claude directory
        if (cand / TOOLS / "wave.py").is_file():
            return cand.resolve()
    return None


def sources_file_paths():
    path = Path(os.path.expanduser("~/.claude/.sources.json"))
    if not path.is_file():
        return []
    try:
        data = json.loads(read_text(path))
    except ValueError:
        return []
    entries = [s for s in data.get("sources") or [] if isinstance(s, dict)
               and s.get("enabled", True) and s.get("path")]
    entries.sort(key=lambda s: s.get("priority", 99))
    return [s["path"] for s in entries]


def find_source(arg):
    if arg:
        found = valid_source(arg)
        if not found:
            raise InitError(2, "init: %s holds no %s/wave.py" % (arg, TOOLS))
        return found
    for cand in [os.environ.get("CLAUDE_PLUGIN_ROOT")] + sources_file_paths():
        found = valid_source(cand)
        if found:
            return found
    return None


def need_source(arg):
    found = find_source(arg)
    if not found:
        raise InitError(2, "init: no framework source ($CLAUDE_PLUGIN_ROOT, "
                           "~/.claude/.sources.json, --source PATH); nothing written")
    return found


def tool_files(base):
    """Relative paths of the copyable files under base/tools/pa."""
    top = base / TOOLS
    out = []
    for path in sorted(top.rglob("*")):
        rel = path.relative_to(top)
        if path.is_file() and not any(part in SKIP for part in rel.parts) \
                and path.suffix != ".pyc":
            out.append(rel)
    return out


def tools_drift(root, source):
    """Files that differ from or are missing next to the framework source."""
    out = []
    for rel in tool_files(source):
        mine = root / TOOLS / rel
        if not mine.is_file() or mine.read_bytes() != (source / TOOLS / rel).read_bytes():
            out.append(str(rel))
    return out


def install_tools(root, source, written):
    if (root / TOOLS).resolve() == (source / TOOLS).resolve():
        return  # the framework itself
    changed = tools_drift(root, source)
    for rel in changed:
        dest = root / TOOLS / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(source / TOOLS / rel), str(dest))
        written.append(str(dest))
    stamp = root / TOOLS / "VERSION"
    commit = run_git(source, "rev-parse", "HEAD") or "unknown"
    old = read_text(stamp)
    if changed or not old or ("commit %s\n" % commit) not in old:
        write_if_changed(stamp, "commit %s\ndate %s\n"
                         % (commit, datetime.date.today().isoformat()), written)


# ---------------------------------------------------------------- skills and rules

def skill_root_candidates(source):
    home = Path(os.path.expanduser("~/.claude/skills"))
    dirs = [source / ".claude/skills"] if source else []
    plugin = os.environ.get("CLAUDE_PLUGIN_ROOT")
    if plugin:
        dirs += [Path(plugin) / ".claude/skills", Path(plugin) / "skills"]
    if home.is_dir():
        dirs += [home] + sorted(d for d in home.iterdir() if d.is_dir())
    out = []
    for d in dirs:
        if d.is_dir() and str(d.resolve()) not in out:
            out.append(str(d.resolve()))
    return out


def resolve_rules(root, ref, roots):
    """Path of the execution rules (a skill name or a file path), or None."""
    ref = str(ref or RULES)
    if "/" in ref or ref.endswith(".md"):
        path = Path(os.path.expanduser(ref))
        path = path if path.is_absolute() else root / path
        return str(path) if path.is_file() else None
    for d in [str(root / ".claude/skills")] + list(roots):
        cand = Path(d) / ref / "SKILL.md"
        if cand.is_file():
            return str(cand)
    return None


def local_roots(root):
    path = root / LOCAL
    data = read_json(path, LOCAL) if path.is_file() else {}
    roots = data.get("skill_roots") or []
    return [str(Path(os.path.expanduser(r)) if os.path.isabs(os.path.expanduser(r))
                else root / r) for r in roots]


def write_inventory(root, written):
    skills = project_skills(root)
    write_if_changed(root / INVENTORY, dump({"skills": skills}), written)
    return skills


# ---------------------------------------------------------------- apply

def generated_config(found, answers):
    checks = {k: (found["checks"].get(k) or {}).get("cmd", "") for k in KINDS}
    checks.update({k: v for k, v in (answers.get("checks") or {}).items()})
    landing = {"mode": "ff", "target": found["default_branch"] or "main"}
    landing.update(answers.get("landing") or {})
    out = {
        "prd_dir": found["prd"]["dir"] or "product/prd",
        "checks": checks,
        "landing": landing,
        "launcher": answers.get("launcher") or "bb",
        "executor_rules": answers.get("executor_rules") or RULES,
        "profile_extra": {"deny": [], "env": {}},
        "legacy_below": 0,
    }
    if answers.get("schedule"):
        out["schedule"] = answers["schedule"]
    return out


def merge_missing(existing, new):
    """Add what is missing, at any depth; an existing value always wins."""
    out = dict(existing)
    for key, value in new.items():
        if key not in out:
            out[key] = value
        elif isinstance(out[key], dict) and isinstance(value, dict):
            out[key] = merge_missing(out[key], value)
    return out


def bool_answer(value, what):
    if isinstance(value, bool):
        return value
    if str(value).lower() in ("true", "yes", "1"):
        return True
    if str(value).lower() in ("false", "no", "0"):
        return False
    raise InitError(2, "%s must be true or false, not %r" % (what, value))


def trace_keys(existing, answers, is_new, switch=False):
    """(trace, public). apply: the config's value wins over an answer (an existing key is
    never overwritten; `init.py trace` switches); else the answer; else local for a new
    project and visible for an existing config (never silently local). `switch`: the
    answer wins."""
    first, second = (answers, existing) if switch else (existing, answers)
    value = first.get("trace") or second.get("trace") or ("local" if is_new else "visible")
    public = first["public"] if "public" in first else second.get("public", False)
    try:
        return trace.check({"trace": value, "public": bool_answer(public, "public")})
    except trace.TraceError as exc:
        raise InitError(2, "init: %s" % exc)


def merged_config(root, found, answers):
    path = root / CONFIG
    existing = read_json(path, CONFIG) if path.is_file() else {}
    gen = generated_config(found, answers)
    merged = merge_missing(existing, gen)
    wrote = [k for k in gen if k not in existing]
    merged["trace"], merged["public"] = trace_keys(existing, answers, not path.is_file())
    merged["_generated"] = sorted(set(existing.get("_generated") or []) | set(wrote))
    return merged


def worktree_entry(config):
    """`<worktree.dir>/` for .gitignore; None for an absolute dir or one outside the repo."""
    value = (config.get("worktree") or {}).get("dir") or WORKTREE_DIR
    if not isinstance(value, str):
        value = WORKTREE_DIR
    value = value.strip()
    while value.startswith("./"):
        value = value[2:]
    value = value.rstrip("/")
    if not value or value.startswith("/") or ".." in Path(value).parts:
        return None
    return value + "/"


def gitignore_text(root, config=None):
    path = root / ".gitignore"
    text = read_text(path)
    have = set(line.strip() for line in text.splitlines())
    entries = list(IGNORED)
    wt = worktree_entry(config or {})
    if wt and not have & {wt.rstrip("/"), "/" + wt, "/" + wt.rstrip("/")}:
        entries.append(wt)
    missing = [entry for entry in entries if entry not in have]
    if not missing:
        return text
    if text and not text.endswith("\n"):
        text += "\n"
    return text + "# PowerAgents: machine-local files\n" + "\n".join(missing) + "\n"


def exclude_file(root):
    return trace.git_common(root) / "info" / "exclude"


def tracked_under(root, entry):
    """Tracked files under a `/path` exclude entry (an exclude rule cannot hide them)."""
    out = run_git(root, "ls-files", "--", entry.lstrip("/").rstrip("/") or ".")
    return out.splitlines() if out else []


def local_entries(root, config):
    """([`/path` entries to exclude], [kept tracked paths]) for trace: local."""
    prd_dir = str(config.get("prd_dir") or "product/prd").strip().strip("/")
    wt = worktree_entry(config) or WORKTREE_DIR + "/"
    wanted = [item or "" for item in LOCAL_PATHS]
    wanted[3], wanted[7] = prd_dir + "/", wt
    entries, kept = [], []
    for rel in dict.fromkeys(wanted):
        if tracked_under(root, "/" + rel):
            kept.append(rel)
        else:
            entries.append("/" + rel)
    return entries, outermost(kept)


def outermost(paths):
    """Sorted paths without those inside another one (product/prd/ inside product/)."""
    out = []
    for rel in sorted(set(paths)):
        if not any(rel != o and o.endswith("/") and rel.startswith(o) for o in paths):
            out.append(rel)
    return out


def gitignore_without_block(text, config=None):
    """.gitignore text without the block apply writes: its header and the entries under it
    that apply writes (IGNORED, the worktree dir); other lines stay."""
    ours = set(IGNORED) | {WORKTREE_DIR + "/", worktree_entry(config or {}) or ""}
    out, inside = [], False
    for line in text.splitlines():
        if line.strip() == GITIGNORE_HEAD:
            inside = True
            continue
        if inside and line.strip() in ours:
            continue
        inside = False
        out.append(line)
    return "\n".join(out) + ("\n" if out else "")


def section_span(text):
    """(start, end) line indexes of the PowerAgents section of a CLAUDE.md, or None."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = SECTION.match(line)
        if m:
            level = len(m.group(1))
            end = next((j for j in range(i + 1, len(lines))
                        if re.match(r"^#{1,%d}\s" % level, lines[j])), len(lines))
            return i, end
    return None


def strip_block(text):
    """`text` without the trace=local block (other lines untouched)."""
    lines = text.splitlines()
    if TRACE_BEGIN not in lines:
        return text
    start = lines.index(TRACE_BEGIN)
    end = lines.index(TRACE_END) if TRACE_END in lines[start:] else len(lines) - 1
    rest = lines[:start] + lines[end + 1:]
    return "\n".join(rest) + ("\n" if rest else "")


def exclude_text(root, entries):
    text = strip_block(read_text(exclude_file(root)))
    if entries is None:
        return text
    if text and not text.endswith("\n"):
        text += "\n"
    return text + "\n".join([TRACE_BEGIN] + entries + [TRACE_END]) + "\n"


def write_exclude(root, entries, written):
    """The trace=local block with `entries` (None: no block); other lines stay."""
    path = exclude_file(root)
    text = exclude_text(root, entries)
    if text == read_text(path) or (not text and not path.exists()):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    written.append(str(path))


def cmd_apply(root, args):
    answers = read_json(args.answers, "--answers") if args.answers else {}
    source = need_source(args.source)
    found = detect(root)
    config = merged_config(root, found, answers)
    rules = config.get("executor_rules") or RULES
    framework = [str(Path(p).resolve()) for p in (source, os.environ.get("CLAUDE_PLUGIN_ROOT"))
                 if p]
    roots = [d for d in skill_root_candidates(source)  # the framework's, and where rules live
             if any(d.startswith(f + os.sep) for f in framework)
             or (Path(d) / rules / "SKILL.md").is_file()]
    path = root / LOCAL
    local = read_json(path, LOCAL) if path.is_file() else {}
    roots = list(dict.fromkeys((local.get("skill_roots") or []) + roots))
    if not resolve_rules(root, rules, roots):
        raise InitError(3, "init: execution rules %s resolve nowhere (repo .claude/skills, "
                           "framework source, ~/.claude/skills, plugin root); not ready"
                        % rules)
    written = []
    local["skill_roots"] = roots
    write_if_changed(root / CONFIG, dump(config), written)
    write_if_changed(path, dump(local), written)
    install_tools(root, source, written)
    kept = []
    if config["trace"] == "local":
        entries, kept = local_entries(root, config)
        write_exclude(root, entries, written)
    else:
        write_exclude(root, None, written)
        write_if_changed(root / ".gitignore", gitignore_text(root, config), written)
    prd_dir = root / config["prd_dir"]
    if not prd_dir.is_dir():
        prd_dir.mkdir(parents=True)
        write_if_changed(prd_dir / ".gitkeep", "", written)
    write_inventory(root, written)
    print("written: %d file(s)%s" % (len(written), "" if written else " - nothing changed"))
    for item in written:
        print("  " + os.path.relpath(item, str(root)))
    print("trace: %s, public: %s" % (config["trace"], str(config["public"]).lower()))
    if kept:
        print("kept tracked (an exclude rule cannot hide a tracked file): %s"
              % ", ".join(kept))
    return 0


def cmd_trace(root, args):
    """Switch an existing project's mode; untrack commands are printed, never run."""
    path = root / CONFIG
    if not path.is_file():
        raise InitError(2, "init: %s missing - run init.py apply first" % CONFIG)
    config = read_json(path, CONFIG)
    answers = {}
    if args.mode:
        answers["trace"] = args.mode
    if args.public is not None:
        answers["public"] = args.public
    config["trace"], config["public"] = trace_keys(config, answers, False, switch=True)
    written = []
    write_if_changed(path, dump(config), written)
    if config["trace"] == "visible":
        write_exclude(root, None, written)
        write_if_changed(root / ".gitignore", gitignore_text(root, config), written)
        print("trace: visible, public: %s; the exclude block is gone"
              % str(config["public"]).lower())
        return 0
    entries, kept = local_entries(root, config)
    write_exclude(root, entries, written)
    print("trace: local, public: %s; %d path(s) excluded in %s"
          % (str(config["public"]).lower(), len(entries), exclude_file(root)))
    if kept:
        print("tracked framework paths - untrack them yourself (this command never runs these),"
              " or let init.py migrate-local do it with a backup first:")
        for rel in kept:
            print("  git rm --cached -r -q -- %s" % rel)
        print("then commit, and run init.py trace --mode local again to exclude them. "
              "The history keeps every committed version of these files: checking out an "
              "older commit overwrites the local copies, and switching back deletes them "
              "(see project-setup.md, Migration to trace local).")
    return 0


def framework_tracked(root, config):
    """Tracked framework paths migrate-local untracks: .poweragents/, tools/pa/,
    tools/pa-project/ and the PRD dir (its .gitkeep with it); never the rest of product/."""
    prd_dir = str(config.get("prd_dir") or "product/prd").strip().strip("/") + "/"
    return outermost([rel for rel in (".poweragents/", "tools/pa/", "tools/pa-project/", prd_dir)
                      if tracked_under(root, "/" + rel)])


def cmd_migrate_local(root, args):
    """visible -> local: the keys, a backup, the .gitignore block, the CLAUDE.md section and
    the exclude block; the untrack commands are printed, and run only with --apply."""
    path = root / CONFIG
    if not path.is_file():
        raise InitError(2, "init: %s missing - run init.py apply first" % CONFIG)
    if run_git(root, "status", "--porcelain", "--untracked-files=no"):
        raise InitError(2, "init: commit or stash tracked changes first; nothing done")
    config = read_json(path, CONFIG)
    answers = {"trace": "local"}
    if args.public is not None:
        answers["public"] = args.public
    config["trace"], config["public"] = trace_keys(config, answers, False, switch=True)
    written = []
    write_if_changed(path, dump(config), written)  # first: the backup holds the new keys
    untrack = framework_tracked(root, config)
    common = trace.git_common(root)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = common / "pa-migrate-backup" / stamp
    files = []
    for rel in untrack:
        files += tracked_under(root, "/" + rel)
    for rel in files:
        dest = backup / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if (root / rel).is_file():
            shutil.copy2(str(root / rel), str(dest))
    if untrack and args.apply:
        res = subprocess.run(["git", "rm", "--cached", "-r", "-q", "--"] + untrack,
                             cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             universal_newlines=True)
        if res.returncode != 0:
            raise InitError(2, "init: git rm --cached failed: %s (backup in %s)"
                            % (res.stdout.strip(), backup))
    gi = root / ".gitignore"
    if gi.is_file():
        text = gitignore_without_block(read_text(gi), config)
        if text != read_text(gi):
            if text.strip():
                gi.write_text(text, encoding="utf-8")
            else:
                gi.unlink()
            written.append(str(gi))
    claude = root / "CLAUDE.md"
    span = section_span(read_text(claude)) if claude.is_file() else None
    target = section_file(root, "local")
    moved = None
    if span:
        lines = read_text(claude).splitlines()
        moved = lines[span[0]]
        section = "\n".join(lines[span[0]:span[1]]).strip("\n") + "\n"
        rest = lines[:span[0]] + lines[span[1]:]
        claude.write_text("\n".join(rest).rstrip("\n") + "\n", encoding="utf-8")
        dest = root / target
        old = read_text(dest)
        if section.strip() not in old:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text((old.rstrip("\n") + "\n\n" if old.strip() else "") + section,
                            encoding="utf-8")
        written += [str(claude), str(dest)]
    entries, still = local_entries(root, config)
    write_exclude(root, entries, written)
    print("trace: local, public: %s" % str(config["public"]).lower())
    print("backup (a one-time copy, taken now; it is not updated later): %d tracked framework "
          "file(s) in %s" % (len(files), backup))
    print("moved from CLAUDE.md to %s: %s" % (target, moved) if moved
          else "CLAUDE.md: no `## PowerAgents` section to move")
    if untrack and args.apply:
        print("untracked: %s" % ", ".join(untrack))
    elif untrack:
        print("untrack the framework paths (not run; --apply runs them):")
        for rel in untrack:
            print("  git rm --cached -r -q -- %s" % rel)
        print("then run init.py trace --mode local again to exclude them")
    if still:
        print("still tracked (not excluded): %s" % ", ".join(still))
    print("commit (the subject names no PRD): git add -u && git commit -m "
          "\"chore: stop tracking local tooling\"")
    print("warning: the history keeps these files. Checking out a commit from before this one "
          "overwrites the local copies with the tracked ones, and switching back deletes "
          "them; other worktrees keep tracking them until their branches are rebased onto "
          "this commit. Restore the files (the config keeps trace and public as now): "
          "cp -R %s/. %s/" % (backup, root))
    return 0


# ---------------------------------------------------------------- check

def drift(root, source):
    out = []
    if source is None:
        out.append("note: no framework source found - tools not compared")
    elif (root / TOOLS).resolve() != (source / TOOLS).resolve():
        stale = tools_drift(root, source)
        if stale:
            out.append("tools/pa older than the framework source (%s): %s"
                       % (source, ", ".join(stale[:8]) + (" ..." if len(stale) > 8 else "")))
        if not (root / TOOLS / "VERSION").is_file():
            out.append("tools/pa/VERSION missing")
    path = root / CONFIG
    if not path.is_file():
        out.append("%s missing - run init.py apply" % CONFIG)
        config = {}
    else:
        config = read_json(path, CONFIG)
        gen = generated_config(detect(root), {})
        missing = [k for k in gen if k not in config]
        if missing:
            out.append("config keys missing: %s" % ", ".join(missing))
    skills = project_skills(root)
    inv_path = root / INVENTORY
    inventory = read_json(inv_path, INVENTORY).get("skills") or [] \
        if inv_path.is_file() else []
    if [s for s in skills] != inventory:
        known = {s.get("name"): s for s in inventory}
        new = [s["name"] for s in skills if s["name"] not in known]
        changed = [s["name"] for s in skills if s["name"] in known and known[s["name"]] != s]
        gone = sorted(set(known) - set(s["name"] for s in skills))
        if new:
            out.append("skills not in the inventory: %s" % ", ".join(new))
        if changed or gone:
            out.append("inventory out of date: %s" % ", ".join(changed + gone))
    loose = [s["name"] for s in skills if not s["trigger_first"]]
    if loose:
        out.append("descriptions not trigger-first (start with \"Use when ...\"): %s"
                   % ", ".join(loose))
    claude = root / "CLAUDE.md"
    if claude.is_file():
        lines = len(read_text(claude).splitlines())
        if lines > CLAUDE_MD_MAX:
            out.append("CLAUDE.md has %d lines (> %d): move sections read in every session "
                       "into a skill or a reference file" % (lines, CLAUDE_MD_MAX))
    if config and trace_mode_of(config) == "local":
        entries, kept = local_entries(root, config)
        # a tracked product/ holds owner documents, not drift; the PRD dir inside it is
        kept = outermost([k for k in kept if k != "product/"] + framework_tracked(root, config))
        if kept:
            out.append("trace local: tracked framework paths (init.py trace --mode local "
                       "prints the untrack commands): %s" % ", ".join(kept))
        if read_text(root / ".gitignore") != gitignore_without_block(
                read_text(root / ".gitignore"), config) and (root / ".gitignore").is_file():
            out.append("trace local: .gitignore still has the PowerAgents block - "
                       "init.py migrate-local removes it")
        if section_span(read_text(root / "CLAUDE.md")):
            out.append("trace local: CLAUDE.md has a PowerAgents section (a tracked trace) - "
                       "init.py migrate-local moves it to %s" % section_file(root, "local"))
        have = set(read_text(exclude_file(root)).splitlines())
        missing = [e for e in entries if e not in have]
        if missing:
            out.append("trace local: exclude entries missing in %s: %s - run init.py apply"
                       % (exclude_file(root), ", ".join(missing)))
    if run_git(root, "ls-files", "--error-unmatch", SETTINGS) is not None:
        out.append("%s is tracked; the executor profile writer owns it - "
                   "git rm --cached it" % SETTINGS)
    rules = config.get("executor_rules") or RULES
    roots = local_roots(root) + skill_root_candidates(source)
    if not resolve_rules(root, rules, roots):
        out.append("execution rules %s resolve nowhere" % rules)
    return out


def trace_mode_of(config):
    try:
        return trace.check(config)[0]
    except trace.TraceError:
        return "visible"


def cmd_check(root, args):
    items = drift(root, find_source(args.source))
    real = [i for i in items if not i.startswith("note:")]
    for item in items:
        print(item)
    if not real:
        print("no drift")
    return 1 if real else 0


def cmd_refresh(root, args):
    source = need_source(args.source)
    written = []
    install_tools(root, source, written)
    write_inventory(root, written)
    for item in written:
        print("refreshed " + os.path.relpath(item, str(root)))
    return cmd_check(root, args)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd")
    for name in ("detect", "apply", "skills", "check", "refresh", "trace", "migrate-local"):
        p = sub.add_parser(name)
        p.add_argument("--root")
        if name in ("apply", "check", "refresh"):
            p.add_argument("--source")
        if name == "apply":
            p.add_argument("--answers")
        if name == "trace":
            p.add_argument("--mode", choices=trace.TRACES)
        if name in ("trace", "migrate-local"):
            p.add_argument("--public", choices=("true", "false"))
        if name == "migrate-local":
            p.add_argument("--apply", action="store_true",
                           help="run the untrack commands (git rm --cached) too")
    args = parser.parse_args(argv)
    if not args.cmd:
        parser.print_help()
        return 2
    root = find_root(args.root)
    try:
        if args.cmd == "detect":
            print(json.dumps(detect(root), indent=2, ensure_ascii=False))
            return 0
        if args.cmd == "skills":
            written = []
            skills = write_inventory(root, written)
            print("%s: %d skill(s)%s" % (INVENTORY, len(skills),
                                         "" if written else ", unchanged"))
            return 0
        return {"apply": cmd_apply, "check": cmd_check, "refresh": cmd_refresh,
                "trace": cmd_trace, "migrate-local": cmd_migrate_local}[args.cmd](root, args)
    except InitError as exc:
        print(str(exc))
        return exc.code


if __name__ == "__main__":
    sys.exit(main())
