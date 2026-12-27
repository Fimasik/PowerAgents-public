#!/usr/bin/env python3
"""Wave controller: run the PRD queue in parallel sessions without a model.

Reads PRD frontmatter from the target branch and an append-only event journal,
launches the `ready` PRDs of a pool the owner started, each in its own worktree and session,
detects landed PRDs, cleans up after them and collects their Closure into an inbox. When the
pool is done it tells the control thread, removes its schedule and waits for the next start.

Config: .poweragents/config.json in the repo root (example: tools/pa/config.example.json),
        with .poweragents/config.local.json of the main checkout on top (git-ignored, personal).
Routing: PRD class/type/risk -> model, effort, profile, verification (tools/pa/routing.json).
Profiles: tools/pa/profiles/<name>.json, written to <worktree>/.claude/settings.local.json.
Budget:  `budget` in the config gates launches by the spend of the 5-hour window
         (tools/pa/usage.py over the session transcripts); a session stopped by a usage
         limit waits for the reset, then resumes or restarts by `recovery` rules.
State:  <git common dir>/pa-waves/  (events.jsonl, lock/, inbox/, prompts/, verify/, reviews/,
         control, last-tick, brief-cursor.json, schedule/, cli/, forge.json of the fake forge)
Launchers: bb (threads) | cli (detached `claude -p`) | fake (tests).
Trace:  `trace` and `public` of the config (tools/pa/trace.py). local: PRDs are read from the
         main checkout's working tree (no ref holds them), the framework files are copied into
         each worktree, no shipped or claim commit is made and `shipped` is set on the main
         checkout's file after the landing. public: no `(PRD-N)` tag. A PRD's commits are found
         by the tag or by the journal <git common dir>/pa-trace/journal.jsonl, which the
         controller writes after each landing and promote.
Landing: risk decides who lands (routing `verify`): `checks` -> the executor lands itself,
         `evaluator` -> it stops at status `review` and the controller's gate (mechanical,
         then an evaluator session) lands it; `landing.mode: pr` does the same through pull
         requests (tools/pa/forge.py).

Subcommands:
  start [--control NAME]
                       the owner's command: a pool of the PRDs ready now ($BB_THREAD_ID or NAME
                       is the control thread), the schedule installed, one tick, the brief
  stop [--hard]        no pool member launches any more; running work lands, then the pool
                       ends. --hard: stop every session, leave the PRDs to the owner
  tick [--dry-run] [--scheduled]
                       land / review / stall / escalate, launch pool members, end a done pool;
                       silent unless something changed. --scheduled (the schedule's own call):
                       with no pool to serve, the schedule removes itself
  route ID             model effort profile verify of a PRD, and what decided each
  relaunch ID [--escalate] [--control NAME]
                       fresh session on the same branch; --escalate: one ladder step up; with
                       no pool running it reopens one ($BB_THREAD_ID or NAME) so it is landed
  status               one row per PRD: id, class, state
  brief [--new]        one screen, at most 25 lines (--new: only changes, else nothing)
  schedule install [--every S] | remove | status
                       run `tick` on a schedule: bb automation, else launchd, else cron
  inbox [--new]        Closure sections of landed PRDs (--new: unread only, then mark read)
  questions            '## Questions for the owner' of running and landed PRDs
  hold ID | release ID keep a PRD from launching / allow it again
  release --all        lift a hold of everything (after a weekly limit)
  attach | detach      record $BB_THREAD_ID as the control thread / forget it (starts nothing)
  events [--tail N]    the raw journal
  profile-check [--profile NAME] [--model sonnet]
                       prompt tokens of a session's first request, with and without NAME
  branch start [NAME]  personal target branch from promote.to (default day/<date>), written
                       to the local config only
  promote --all | --prd N [N ...]
                       the target branch, or the tagged commits of chosen PRDs, to promote.to
  claim ID             mark a PRD as taken (claim.strategy git | command)

Stdlib only, Python >= 3.9.
"""
import argparse
import datetime
import difflib
import hashlib
import json
import math
import os
import plistlib
import re
import shlex
import stat
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cleanup  # noqa: E402  (tools/pa/cleanup.py, same directory)
import forge  # noqa: E402  (tools/pa/forge.py, same directory)
import prd  # noqa: E402  (tools/pa/prd.py, same directory)
import usage  # noqa: E402  (tools/pa/usage.py, same directory)


def _load_trace():
    """tools/pa/trace.py by its path: the stdlib has a `trace` module too."""
    import importlib.util
    path = Path(__file__).resolve().parent / "trace.py"
    spec = importlib.util.spec_from_file_location("pa_trace", str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


trace = _load_trace()
LOCAL_COPY = (".poweragents", "tools/pa", "tools/pa-project", "CLAUDE.local.md",
              ".claude/rules/poweragents.md")  # excluded in trace local

CONFIG_PATH = ".poweragents/config.json"
LOCAL_CONFIG = ".poweragents/config.local.json"
TEMPLATE = Path(__file__).resolve().parent / "templates" / "executor-prompt.md"
REVIEW_TEMPLATE = Path(__file__).resolve().parent / "templates" / "reviewer-prompt.md"
EVIDENCE = Path(__file__).resolve().parent / "evidence.py"
ROUTING = Path(__file__).resolve().parent / "routing.json"
PRD_SCRIPT = Path(__file__).resolve().parent / "prd.py"
PROFILES = Path(__file__).resolve().parent / "profiles"
SETTINGS = ".claude/settings.local.json"
RULES_SKILL = "prd-execution"
PING = "Reply with one word: OK"
# set by a calling Claude session; they would change what a measured session loads
SESSION_ENV = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_CHILD_SESSION",
               "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_MESSAGING_SOCKET",
               "CLAUDE_CODE_MESSAGING_TOKEN", "CLAUDE_EFFORT",
               "CLAUDE_CODE_DISABLE_ADVISOR_TOOL")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
MODEL_TIERS = ("sonnet", "opus", "fable")  # cheapest first; Sonnet is the floor
BELOW_FLOOR = "haiku"
CONTINUE = ("This is a relaunch of unfinished work: continue from the state of the branch "
            "and the PRD's Progress block.")
LOCK_STALE_SECONDS = 600     # a lock without a live owner
LOCK_MAX_SECONDS = 2 * 3600  # a live owner's lock (a tick that hangs)
EVENTS = ("launched", "relaunched", "landed", "cleaned", "stalled", "held", "released",
          "note", "budget_hold", "limit_hit", "recovered", "held_all", "released_all",
          "review_started", "review_verdict", "fix_round", "needs_human", "promoted",
          "claimed", "claim_lost", "pool_started", "pool_stopped", "pool_done", "pool_left")
GLOBAL = 0  # the `prd` of events about the whole wave (budget_hold, held_all, pool_*, ...)
WINDOW_HOURS = 5
RESUME = "The usage limit has reset. Continue from the PRD's Progress block."
REVIEW_MODEL = "fable"  # the evaluator's model: always the best available
CALL_BUDGET = {"S": 10, "M": 20, "L": 30, "X": 45}  # reviewer tool calls by class (/pizdej)
VERDICTS = ("PROCEED", "FIX", "BLOCKED")
READY_LABEL = "ready-for-human"
VERDICT_DIR = ".pa-reviews"  # in the review worktree: a name no project uses, outside .git
CLAIM_REJECTS = 3  # ticks in a row with a refused claim push, then the PRD is held
MERGED_WAIT = 3  # ticks a forge-merged pull request may stay invisible on the target
TAG = re.compile(r"\(PRD-([0-9]+)\)(?:\s*\(#[0-9]+\))?\s*$")  # " (#N)": a squash merge
FIX_TEXT = ("Review round %d of %d: the work is not ready to land. Set status `building`, fix "
            "what follows, %s, set status `review` again and stop.\n\n")
TAG_HINT = "end each commit subject with the tag `python3 tools/pa/trace.py tag %d` prints"
NO_TAG_HINT = ("commit with no PRD name in the subjects (public), then "
               "`python3 tools/pa/trace.py record --prd %d --range <target>..HEAD`")
DEFAULTS = {
    "prd_dir": "product/prd",
    "landing": {"mode": "ff", "target": "main", "auto_merge": True, "max_fix_rounds": 2},
    "promote": {"to": "main", "mode": "ff"},
    "claim": {"strategy": "", "command": ""},  # "": none for mode ff, git for mode pr
    "forge": "gh",
    "launcher": "bb",
    "max_running": 3,
    "min_free_gb": 15,
    "routing": {},
    "models": {},
    "checks": {},
    "shared_paths": ["CLAUDE.md", "README.md"],
    "worktree": {"dir": ".claude/worktrees", "copy": [], "setup": ""},
    "cleanup": dict(cleanup.DEFAULTS, commands=[]),
    "permission_mode": "auto",
    "executor_rules": RULES_SKILL,
    "notify": "parent",  # parent: sessions are children of the control thread | none
    "schedule": {"every_s": 120},
    "skill_roots": [],
    "profile_extra": {},
    # `budget` has no default: without it nothing is gated
    "recovery": {"resume_max_context": 60000, "cache_ttl_s": 3600},
}


class WaveError(Exception):
    pass


def warn(msg):
    print("wave: %s" % msg, file=sys.stderr)


# ---------------------------------------------------------------- git

def run(cmd, cwd, shell=False):
    proc = subprocess.run(cmd, cwd=str(cwd), shell=shell, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, universal_newlines=True)
    return proc.returncode, proc.stdout


def git(cwd, *args):
    return run(["git"] + list(args), cwd)


def git_out(cwd, *args):
    rc, out = git(cwd, *args)
    if rc != 0:
        last = out.strip().splitlines()
        raise WaveError("git %s failed: %s" % (" ".join(args), last[-1] if last else ""))
    return out


# ---------------------------------------------------------------- context

class Ctx(object):
    """Paths, config and the resolved target ref of one invocation."""

    def __init__(self, cwd):
        rc, top = git(cwd, "rev-parse", "--show-toplevel")
        if rc != 0:
            raise WaveError("not inside a git repository")
        self.top = Path(top.strip())
        common = git_out(self.top, "rev-parse", "--git-common-dir").strip()
        self.common = (self.top / common).resolve()
        self.state = self.common / "pa-waves"
        self.main = self.main_checkout()
        cfg_file = self.top / CONFIG_PATH
        if not cfg_file.is_file():  # a linked worktree of a trace-local project has none
            cfg_file = self.main / CONFIG_PATH
        if not cfg_file.is_file():
            raise WaveError("no %s in %s (copy tools/pa/config.example.json)"
                            % (CONFIG_PATH, self.top))
        user = read_config(cfg_file, CONFIG_PATH)
        try:
            self.trace, self.public = trace.check(user, CONFIG_PATH)
        except trace.TraceError as exc:
            raise WaveError(str(exc))
        self.local = self.trace == "local"
        local = self.main / LOCAL_CONFIG  # personal: a teammate's target never goes shared
        self.cfg = merge(DEFAULTS, user)
        if local.is_file():
            self.cfg = merge(self.cfg, read_config(local, LOCAL_CONFIG))
        if self.cfg["notify"] not in ("parent", "none"):
            raise WaveError("%s: notify must be \"parent\" or \"none\"" % CONFIG_PATH)
        self.routing = load_routing(self.cfg["routing"])
        if os.environ.get("PA_LAUNCHER"):
            self.cfg["launcher"] = os.environ["PA_LAUNCHER"]
        self.mode = self.cfg["landing"].get("mode", "ff")
        if self.mode not in ("ff", "pr"):
            raise WaveError("%s: landing.mode must be \"ff\" or \"pr\"" % CONFIG_PATH)
        self.target = self.cfg["landing"]["target"]
        self.target_ref = self.resolve_target()
        self._user = None

    def main_checkout(self):
        out = git_out(self.top, "worktree", "list", "--porcelain")
        for line in out.splitlines():
            if line.startswith("worktree "):
                return Path(line[len("worktree "):])
        return self.top

    def resolve_target(self, quiet=False):
        """The target's ref; mode pr reads the fetched remote branch first (the shared truth)."""
        refs = ["refs/heads/%s" % self.target, "refs/remotes/origin/%s" % self.target]
        if self.mode == "pr":
            refs.reverse()
        for ref in refs:
            if git(self.main, "rev-parse", "-q", "--verify", ref + "^{commit}")[0] == 0:
                return ref
        if not quiet:
            warn("target branch %s not found; reading PRDs from HEAD" % self.target)
        return "HEAD"

    def path(self, *parts):
        return self.state.joinpath(*parts)

    @property
    def user(self):
        """git user.name: the owner a claim writes and eligibility compares with."""
        if self._user is None:
            rc, out = git(self.main, "config", "user.name")
            self._user = out.strip() if rc == 0 else ""
        return self._user


def legacy_below(ctx):
    """Config `legacy_below`: ids below it are the old PRD format, never launched (default 0)."""
    try:
        return int(ctx.cfg.get("legacy_below") or 0)
    except (TypeError, ValueError):
        raise WaveError("%s: legacy_below must be a number" % CONFIG_PATH)


def read_config(path, name):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError as exc:
        raise WaveError("%s is not valid JSON: %s" % (name, exc))
    if not isinstance(data, dict):
        raise WaveError("%s is not a JSON object" % name)
    return data


def merge(base, over):
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            out[k] = merge(base[k], v)
        else:
            out[k] = v
    return out


# ---------------------------------------------------------------- routing

def load_routing(override):
    """routing.json with the project's partial `routing` object on top, validated."""
    try:
        base = json.loads(ROUTING.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise WaveError("cannot load %s: %s" % (ROUTING, exc))
    if not isinstance(override, dict):
        raise WaveError("%s: routing must be an object" % CONFIG_PATH)
    table = merge(base, override)
    try:
        models = [entry.get("model") for key in ("implement", "type_overrides")
                  for entry in table[key].values()]
        for step in table["ladder"]:
            model, effort = step.split("/")
            if effort not in EFFORTS:
                raise ValueError("unknown effort in ladder step %r" % step)
            models.append(model)
        for model in models:
            if model and BELOW_FLOOR in model.lower():
                raise ValueError("%r is below Sonnet, the floor" % model)
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise WaveError("routing table: %s" % exc)
    return table


def source_of(ctx, *keys):
    """'config a.b' when the project overrides that entry, else 'routing.json a.b'."""
    node = ctx.cfg["routing"]
    for key in keys:
        node = node.get(key) if isinstance(node, dict) else None
    return "%s %s" % ("routing.json" if node is None else "config", ".".join(keys[:2]))


def resolve(ctx, fm):
    """({model, effort, profile, verify, advisor}, {field: deciding source}) of one PRD.

    Per field: frontmatter model/effort, else the table (class, then type override).
    """
    table = ctx.routing
    cls = fm.get("class") if fm.get("class") in table["implement"] else "M"
    risk = fm.get("risk") if fm.get("risk") in table["verify"] else "high"
    kind = str(fm.get("type", ""))
    entry = table["implement"][cls]
    route = {"model": entry.get("model", "sonnet"), "effort": entry.get("effort", "medium"),
             "profile": table["profile"].get(cls, "lean"), "verify": table["verify"][risk],
             "advisor": bool(entry.get("advisor"))}
    source = {"model": source_of(ctx, "implement", cls, "model"),
              "effort": source_of(ctx, "implement", cls, "effort"),
              "profile": source_of(ctx, "profile", cls),
              "verify": source_of(ctx, "verify", risk)}
    over = table["type_overrides"].get(kind, {})
    below = over.get("below_class")
    if not below or (below in prd.ENUMS["class"]
                     and prd.ENUMS["class"].index(cls) < prd.ENUMS["class"].index(below)):
        for field in ("model", "effort"):
            if over.get(field):
                route[field] = over[field]
                source[field] = source_of(ctx, "type_overrides", kind, field)
        floor = over.get("min_effort")
        if floor and effort_rank(route["effort"]) < effort_rank(floor):
            route["effort"] = floor
            source["effort"] = source_of(ctx, "type_overrides", kind, "min_effort")
    for field in ("model", "effort"):
        if fm.get(field):
            route[field] = fm[field]
            source[field] = "frontmatter"
    return route, source


def effort_rank(effort):
    return EFFORTS.index(effort) if effort in EFFORTS else -1


def tier_rank(model, effort):
    """Comparable (model, effort), or None for a model of unknown strength."""
    for rank, name in enumerate(MODEL_TIERS):
        if name in str(model):
            return rank, effort_rank(effort)
    return None


def next_step(ladder, model, effort):
    """The first ladder step above model/effort as (model, effort), or None."""
    steps = [tuple(step.split("/")) for step in ladder]
    if (model, effort) in steps:
        rest = steps[steps.index((model, effort)) + 1:]
        return rest[0] if rest else None
    here = tier_rank(model, effort)
    if here is None:
        return None
    return next((s for s in steps if (tier_rank(*s) or (-1, -1)) > here), None)


# ---------------------------------------------------------------- PRDs on target

def load_prds(ctx, ref=None):
    """{id: {file, path, slug, fm}} for every numbered PRD on `ref` (target by default); in
    trace local the files of the main checkout's working tree (`path` absolute), any ref."""
    ref = ref or ctx.target_ref
    prd_dir = ctx.cfg["prd_dir"].rstrip("/")
    if ctx.local:
        folder = ctx.main / prd_dir
        names = sorted(p.name for p in folder.iterdir() if p.is_file()) \
            if folder.is_dir() else []
    else:
        rc, out = git(ctx.main, "ls-tree", "--name-only", "%s:%s" % (ref, prd_dir))
        if rc != 0:
            return {}
        names = out.splitlines()
    prds = {}
    for name in names:
        num = prd.file_number(name)
        if num is None or not name.endswith(".md"):
            continue
        path = str(ctx.main / prd_dir / name) if ctx.local else "%s/%s" % (prd_dir, name)
        text = prd_file_text(ctx, ref, path)
        if text is None:
            continue
        slug = re.sub(r"^[0-9]{3}_", "", name)[:-3]
        prds[num] = {"file": name, "path": path, "slug": slug,
                     "fm": prd.parse_frontmatter(text) or {}, "text": text}
    return prds


def show(ctx, ref, path):
    rc, out = git(ctx.main, "show", "%s:%s" % (ref, path))
    return out if rc == 0 else None


def prd_file_text(ctx, ref, path):
    """A PRD's text on `ref`; in trace local the main checkout's file (no ref holds it)."""
    if ctx.local:
        try:
            return Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
    return show(ctx, ref, path)


def section(text, heading):
    """Body of a `## heading` section, or None."""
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


# ---------------------------------------------------------------- events

def read_events(ctx):
    path = ctx.path("events.jsonl")
    if not path.exists():
        return []
    out = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
            if not isinstance(ev, dict) or ev.get("event") not in EVENTS:
                raise ValueError("not an event")
            ev["prd"] = int(ev["prd"])
        except (ValueError, KeyError, TypeError):
            warn("events.jsonl:%d: skipped corrupt line" % i)
            continue
        out.append(ev)
    return out


def append_event(ctx, num, event, **payload):
    ctx.state.mkdir(parents=True, exist_ok=True)
    ev = {"ts": datetime.datetime.now().isoformat(timespec="seconds"), "prd": num, "event": event}
    ev.update(payload)
    with open(str(ctx.path("events.jsonl")), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(ev) + "\n")
    return ev


# the review gate's part of a PRD's runtime state, reset by a new launch
GATE = {"review": None, "gated": None, "fix_head": None, "verdict": None, "misses": 0,
        "fix_rounds": 0, "needs_human": None, "approved": None}  # approved: the PROCEEDed head


def blank_rt():
    rt = {"launch": None, "landed": False, "cleaned": False, "cleanup_due": False,
          "stalled": False, "held": False,
          "relaunches": 0, "limit": None, "claim_lost": False, "claimed": False,
          "claim_rejects": 0}
    rt.update(GATE)
    return rt


def fold(events):
    """Per-PRD runtime state: launch (last session), relaunches, landed, cleaned, stalled, held,
    and the review gate: open review, gated head, last verdict, fix rounds, needs human."""
    st = {}
    for ev in events:
        if ev["prd"] == GLOBAL:
            continue
        s = st.setdefault(ev["prd"], blank_rt())
        kind = ev["event"]
        if kind == "launched":
            s.update(launch=ev, landed=False, cleaned=False, cleanup_due=False, stalled=False,
                     relaunches=0, limit=None, claim_lost=False, **GATE)
        elif kind == "relaunched":  # a fresh session: the owner's or the ladder's new start
            s.update(launch=ev, stalled=False, relaunches=s["relaunches"] + 1, limit=None,
                     **GATE)
        elif kind == "review_started":
            s.update(review=ev, gated=ev.get("head"), stalled=False)
        elif kind == "review_verdict":
            none = ev.get("verdict") == "none"
            s.update(review=None, verdict=ev, misses=s["misses"] + 1 if none else 0,
                     approved=ev.get("head") if ev.get("verdict") == "PROCEED" else None)
        elif kind == "fix_round" and ev.get("drift"):
            # a worktree to clean up needs no commit: the gate runs again once it is clean
            s.update(fix_rounds=ev.get("round", s["fix_rounds"] + 1), review=None,
                     stalled=False)
        elif kind == "fix_round":
            s.update(fix_rounds=ev.get("round", s["fix_rounds"] + 1), gated=ev.get("head"),
                     fix_head=ev.get("head"), approved=None, review=None, stalled=False)
        elif kind == "needs_human":
            s.update(needs_human=ev, review=None)
        elif kind == "claimed":
            s.update(claim_lost=False, claimed=True, claim_rejects=0)
        elif kind == "claim_lost":
            s.update(claim_lost=True, claim_rejects=0)
        elif kind == "note" and ev.get("claim") == "rejected":
            s["claim_rejects"] += 1
        elif kind == "limit_hit":
            s["limit"] = ev
        elif kind == "recovered":
            s.update(stalled=False, limit=None)
        elif kind == "landed":
            s.update(landed=True, cleanup_due=ev.get("cleanup") == "deferred")
        elif kind == "cleaned":
            s.update(cleaned=True, cleanup_due=False)
        elif kind == "stalled":
            s.update(stalled=True, stall_reason=ev.get("reason"))
        elif kind == "held":
            s.update(held=True, held_reason=ev.get("reason"))
        elif kind == "released":
            s.update(held=False, claim_lost=False, claim_rejects=0)
    return st


def wave_state(events):
    """Whole-wave state: held_all (until release --all), the last budget_hold, limit end."""
    out = {"held_all": False, "budget_hold": None, "limit_until": None}
    for ev in events:
        kind = ev["event"]
        if kind == "held_all":
            out["held_all"] = True
        elif kind == "released_all":
            out["held_all"] = False
        elif kind == "budget_hold":
            out["budget_hold"] = ev
        elif kind == "limit_hit" and ev.get("reset_at") and ev.get("kind") == "five_hour":
            # any other limit holds everything until `release --all`, not until its reset
            reset = usage.parse_ts(ev["reset_at"])
            if reset and (out["limit_until"] is None or reset > out["limit_until"]):
                out["limit_until"] = reset
    return out


def limit_active(wave, now=None):
    now = time.time() if now is None else now
    return wave["held_all"] or (wave["limit_until"] is not None and now < wave["limit_until"])


def in_flight(runtime):
    """Launched and not landed (running or stalled)."""
    return {n: s for n, s in runtime.items() if s["launch"] and not s["landed"]}


HARD_STOP = "hard stop"  # the needs_human reason of `stop --hard`


class Halted(Exception):
    """`stop --hard` came in while a tick ran: the tick acts no more. Not a WaveError, so no
    handler on the way takes it for a failed step and tries something else."""


def hard_stopped(events):
    """The last pool event is a `stop --hard`: nothing is spawned, resumed or landed until
    the owner's next `start` or `relaunch`."""
    for ev in reversed(events):
        if ev["event"] in ("pool_started", "pool_done"):
            return False
        if ev["event"] == "pool_stopped" and ev.get("hard"):
            return True
    return False


def halt_check(ctx):
    """Right before a tick spawns, resumes or lands: Halted after a hard stop."""
    if getattr(ctx, "guard", False) and hard_stopped(read_events(ctx)):
        raise Halted()


def started_across(ctx, runner, num, item, session):
    """A session this tick started or resumed while `stop --hard` came in: it is stopped too
    and left to the owner, like the ones the stop saw."""
    if not getattr(ctx, "guard", False) or not hard_stopped(read_events(ctx)):
        return
    try:
        runner.stop(session)
    except (WaveError, OSError) as exc:  # a repeated `stop --hard` tries it again
        warn("%03d: %s" % (num, exc))
        append_event(ctx, GLOBAL, "note", reason="hard stop: not stopped %s" % session)
    if not (fold(read_events(ctx)).get(num) or {}).get("needs_human"):
        needs_human(ctx, num, item, HARD_STOP, "its session %s started while `stop --hard` "
                    "came in and was stopped" % session)
    raise Halted()


def worked_on(runtime, alive=()):
    """In-flight PRDs the controller still works on: the one notion behind launch slots and the
    pool's life. Running, in review, stalled while a usage-limit recovery is pending, or with a
    session alive again (`alive`: in-flight ids whose session this tick saw running, e.g. the
    owner answered in a stalled thread). One that needs the owner counts only while its session
    runs, and never after a hard stop."""
    out = []
    for num, s in in_flight(runtime).items():
        human = s.get("needs_human")
        if human:
            if num in alive and human.get("reason") != HARD_STOP:
                out.append(num)
        elif not s.get("stalled") or s.get("limit") or num in alive:
            out.append(num)
    return sorted(out)


CLEANUP_WAITS = ("landed; its worktree and branch go when its session ends, the pool "
                 "stays open until then")


def cleanup_due(runtime):
    """Landed while its session still ran; the worktree and session are not cleaned yet."""
    return sorted(n for n, s in runtime.items()
                  if s["launch"] and s["landed"] and s.get("cleanup_due") and not s["cleaned"])


def pool_state(events):
    """The pool the owner started and that has not ended, or None.

    ids: its members (PRDs ready at a `start`); flight: PRDs in flight at a start, reported
    with it; stopped: `stop` was given, no member launches any more."""
    pool = None
    for ev in events:
        kind = ev["event"]
        if kind == "pool_started":
            if pool is None:
                pool = {"ids": set(), "flight": set(), "stopped": False, "left": {}}
            pool["ids"].update(int(n) for n in ev.get("ids") or [])
            pool["flight"].update(int(n) for n in ev.get("flight") or [])
            pool["stopped"] = False  # a start is the owner's command again
        elif kind == "pool_stopped" and pool is not None:
            pool["stopped"] = True
            if ev.get("hard"):
                pool = None
        elif kind == "pool_left" and pool is not None:  # no longer ready: needs a new start
            for row in ev.get("left") or []:
                pool["ids"].discard(int(row["prd"]))
                pool["left"][int(row["prd"])] = row.get("reason", "")
        elif kind == "pool_done":
            pool = None
    return pool


def poolable(states):
    """What a `start` takes: not excluded by its own state (status ready, not held, not owned
    by someone else, not legacy); needs and a busy touch only make it wait."""
    return sorted(n for n, s in states.items() if s == "eligible" or s.startswith("blocked: "))


# ---------------------------------------------------------------- eligibility

def norm(p):
    p = p.strip()
    while p.startswith("./"):
        p = p[2:]
    return p.rstrip("/")


def overlaps(a, b, shared):
    a, b = norm(a), norm(b)
    if not a or not b or a in shared or b in shared:
        return False
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def touch_conflict(touch, others, shared):
    """First PRD id in `others` ({id: touch list}) that shares a path with `touch`."""
    for other, paths in sorted(others.items()):
        if any(overlaps(a, b, shared) for a in touch for b in paths):
            return other
    return None


def as_list(v):
    return v if isinstance(v, list) else []


def shared_paths(ctx):
    return set(norm(p) for p in ctx.cfg.get("shared_paths") or [])


def classify(prds, runtime, shared, me="", legacy=0):
    """State of every PRD (cap-free) and the ordered list of eligible ids.

    `me`: the git user; a `ready` PRD whose `owner` is someone else is not eligible.
    """
    flight = in_flight(runtime)
    busy = {n: as_list(prds[n]["fm"].get("touch")) if n in prds else [] for n in flight}
    states, eligible = {}, []
    for num in sorted(prds):
        fm = prds[num]["fm"]
        rt = runtime.get(num, {})
        status = fm.get("status", "")
        if num in flight and rt.get("needs_human"):
            states[num] = "NEEDS HUMAN"  # a held landing (e.g. a PRD edited since launch)
        elif status == "shipped":
            states[num] = "shipped"
        elif num in flight:
            if rt.get("needs_human"):
                states[num] = "NEEDS HUMAN"
            elif rt.get("review"):
                states[num] = "review"
            else:
                states[num] = "STALLED" if rt.get("stalled") else "running"
        elif num < legacy:
            states[num] = "legacy"  # old PRD format: never launched by the controller
        elif status != "ready" and not (status == "building" and me and rt.get("claimed")
                                        and str(fm.get("owner") or "") == me):
            # building + owner me + claimed in this journal, not in flight: a launch that
            # failed after the claim. Another clone with the same user.name never has it.
            states[num] = status or "?"
        elif rt.get("held"):
            states[num] = "held"
        elif rt.get("claim_lost"):
            states[num] = "taken"  # the claim went to someone else; `release` retries
        elif fm.get("owner") and me and str(fm["owner"]) != me:
            states[num] = "owned: %s" % fm["owner"]
        else:
            unmet = [n for n in as_list(fm.get("needs"))
                     if prds.get(n, {}).get("fm", {}).get("status") != "shipped"]
            clash = touch_conflict(as_list(fm.get("touch")), busy, shared)
            if unmet:
                states[num] = "blocked: needs %s" % ",".join(str(n) for n in unmet)
            elif clash is not None:
                states[num] = "blocked: touch %d" % clash
            else:
                states[num] = "eligible"
                eligible.append(num)
    return states, eligible


def free_gb(path):
    override = os.environ.get("PA_FREE_GB")
    if override:
        return float(override)
    return shutil.disk_usage(str(path)).free / float(1 << 30)


# ---------------------------------------------------------------- launchers

class FakeLauncher(object):
    """Test launcher: records calls in fake.jsonl, reads states from fake-state.json."""

    def __init__(self, ctx):
        self.ctx = ctx

    def record(self, call):
        self.ctx.state.mkdir(parents=True, exist_ok=True)
        with open(str(self.ctx.path("fake.jsonl")), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(call) + "\n")

    def spawn(self, spec):
        session = "fake-%03d-%d" % (spec["prd"], int(time.time() * 1000) % 100000)
        prompt = Path(spec["prompt_file"]).read_text(encoding="utf-8")  # what a session gets
        call = dict(spec, op="spawn", session=session, prompt=prompt)
        self.record(call)
        return session

    def state(self, session):
        path = self.ctx.path("fake-state.json")
        data = json.loads(path.read_text()) if path.exists() else {}
        return data.get(session, "running")

    def archive(self, session):
        self.record({"op": "archive", "session": session})

    @property
    def auto_retry(self):
        return os.environ.get("PA_FAKE_AUTO_RETRY", "") == "1"

    def resume(self, session, text):
        self.record({"op": "resume", "session": session, "text": text})

    def tell(self, session, text):
        self.record({"op": "tell", "session": session, "text": text})

    def stop(self, session):
        self.record({"op": "stop", "session": session})


class BbLauncher(object):
    """bb threads: one thread per PRD, the worktree as its environment.

    auto_retry: bb's bundled provider-retry plugin retries a turn stopped by a
    subscription-window limit by itself (`bb guide providers`, checked 2026-12-08).
    """

    auto_retry = True

    def __init__(self, ctx):
        self.ctx = ctx
        self.bb = os.environ.get("BB_CLI") or shutil.which("bb") or "bb"

    def call(self, *args):
        """(exit code, stdout, stderr); stdout alone carries bb's JSON."""
        try:
            proc = subprocess.run([self.bb] + list(args), cwd=str(self.ctx.main),
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  universal_newlines=True)
        except OSError as exc:
            return 127, "", str(exc)
        return proc.returncode, proc.stdout, proc.stderr

    def project(self):
        """Id of the bb project whose source is this repository, or None."""
        rc, out, err = self.call("project", "list", "--include-personal", "--json")
        if rc != 0:
            raise WaveError("bb project list failed: %s" % (out + err).strip()[:200])
        rows = load_list(out)
        here = os.path.realpath(str(self.ctx.main))
        for row in rows:
            if any(s.get("path") and os.path.realpath(s["path"]) == here
                   for s in row.get("sources") or []):
                return row.get("id")
        return None

    def spawn(self, spec):
        args = ["thread", "spawn", "--json", "--environment", spec["worktree"],
                "--model", spec["model"], "--reasoning-level", spec["effort"],
                "--prompt-file", spec["prompt_file"], "--title", spec["title"],
                "--permission-mode", spec["permission_mode"]]
        if spec.get("parent"):
            args += ["--parent-thread", spec["parent"]]
        try:  # a scheduled tick has no BB_PROJECT_ID to default from
            project = self.project()
        except WaveError:
            project = None
        if project:
            args += ["--project", project]
        rc, out, err = self.call(*args)
        if rc != 0:
            raise WaveError("bb thread spawn failed: %s" % (out + err).strip()[:300])
        data = parse_json(out)
        thread = data.get("thread", data) if isinstance(data, dict) else {}
        tid = thread.get("id") if isinstance(thread, dict) else None
        if not tid:  # the thread exists; never undo the worktree under it
            m = re.search(r"thr_[A-Za-z0-9]+", out)
            tid = m.group(0) if m else "unknown"
            warn("bb thread spawn: no id in JSON output, using %s" % tid)
        return tid

    def state(self, session):
        rc, out, err = self.call("thread", "show", session, "--json")
        data = parse_json(out)
        if not isinstance(data, dict):
            return "running"  # bb did not answer: never stall on a transient failure
        if data.get("ok") is False:
            code = (data.get("error") or {}).get("code", "")
            return "gone" if code == "thread_not_found" else "running"
        thread = data.get("thread", data)
        if not isinstance(thread, dict):
            return "running"
        if thread.get("archived") or thread.get("archivedAt"):
            return "gone"
        status = str(thread.get("status", "")).lower()
        if status == "idle":
            return "idle"
        if status in ("error", "failed"):
            return "failed"
        return "running"

    def archive(self, session):
        rc, out, err = self.call("thread", "archive", session)
        if rc != 0:
            warn("bb thread archive %s failed: %s" % (session, (out + err).strip()[:200]))

    def resume(self, session, text):
        rc, out, err = self.call("thread", "tell", session, text)
        if rc != 0:
            raise WaveError("bb thread tell %s failed: %s" % (session, (out + err).strip()[:200]))

    def tell(self, session, text):
        self.resume(session, text)

    def stop(self, session):
        rc, out, err = self.call("thread", "stop", session)
        if rc != 0:
            raise WaveError("bb thread stop %s failed: %s" % (session, (out + err).strip()[:200]))


def parse_json(out):
    """The first JSON object in `out`, ignoring text before and after it."""
    start = out.find("{")
    if start < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(out[start:])[0]
    except ValueError:
        return None


def load_list(out, key=None):
    """The JSON array in `out` (or under `key` of the object there); [] when there is none."""
    start = min([i for i in (out.find("["), out.find("{")) if i >= 0] or [-1])
    if start < 0:
        return []
    try:
        data = json.JSONDecoder().raw_decode(out[start:])[0]
    except ValueError:
        return []
    if isinstance(data, dict):
        data = data.get(key)
    return [row for row in data if isinstance(row, dict)] if isinstance(data, list) else []


def process_start(pid):
    """When process `pid` started, as `ps` prints it; "" if unknown."""
    try:
        proc = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True,
                              env=dict(os.environ, LC_ALL="C", TZ="UTC"))
    except OSError:
        return ""
    return proc.stdout.strip()


class CliLauncher(object):
    """Headless `claude -p`, one detached process per turn, for a machine without bb.

    <state>/cli/<session>.{meta,pid,json,err}: how it was started, the process, its
    result (stdout) and stderr.
    """

    auto_retry = False

    def __init__(self, ctx):
        self.ctx = ctx

    def file(self, session, ext):
        return self.ctx.path("cli", "%s.%s" % (session, ext))

    def spawn(self, spec):
        session = str(uuid.uuid4())
        meta = {k: spec[k] for k in ("prd", "worktree", "model", "effort", "permission_mode")}
        self.file(session, "meta").parent.mkdir(parents=True, exist_ok=True)
        self.file(session, "meta").write_text(json.dumps(meta), encoding="utf-8")
        if spec.get("stdin_prompt"):  # the prompt holds a secret: never in the process list
            with open(spec["prompt_file"], "rb") as stdin:
                problem = self.start(session, meta, ["-p"], ["--session-id", session], stdin)
        else:
            prompt = Path(spec["prompt_file"]).read_text(encoding="utf-8")
            problem = self.start(session, meta, ["-p", prompt], ["--session-id", session])
        if problem:  # the session exists as a failed one; `relaunch` after the fix
            self.file(session, "json").write_text(
                json.dumps({"is_error": True, "result": problem}), encoding="utf-8")
            warn("%03d: %s" % (spec["prd"], problem))
        return session

    def start(self, session, meta, head, ident, stdin=None):
        """Run claude detached in the worktree; None, or why it did not start (one line)."""
        claude = shutil.which("claude")
        if not claude:
            return "claude is not on PATH"
        cmd = [claude] + head + ["--model", meta["model"], "--effort", meta["effort"],
                                 "--permission-mode", meta["permission_mode"]]
        cmd += ident + ["--output-format", "json"]
        cap = (self.ctx.cfg.get("budget") or {}).get("per_prd_usd")
        if cap is not None:
            cmd += ["--max-budget-usd", str(cap)]
        env = {k: v for k, v in os.environ.items() if k not in SESSION_ENV}
        if self.file(session, "pid").exists():
            self.file(session, "pid").unlink()
        try:
            with open(str(self.file(session, "json")), "wb") as out, \
                    open(str(self.file(session, "err")), "wb") as err:
                proc = subprocess.Popen(cmd, cwd=meta["worktree"], env=env,
                                        stdin=stdin or subprocess.DEVNULL, stdout=out, stderr=err,
                                        start_new_session=True)  # outlives the tick
        except OSError as exc:
            return "claude did not start: %s" % exc
        self.file(session, "pid").write_text("%d\n%s\n" % (proc.pid, process_start(proc.pid)))
        return None

    def alive(self, session):
        try:
            pid, started = self.file(session, "pid").read_text().split("\n")[:2]
            pid = int(pid)
        except (OSError, ValueError):
            return False
        try:
            if os.waitpid(pid, os.WNOHANG)[0] == pid:
                return False  # our own child, finished
        except OSError:
            pass
        try:
            os.kill(pid, 0)
        except OSError:
            return False
        now = process_start(pid)
        return not (started and now and now != started)  # a reused pid is another process

    def result(self, session):
        try:
            data = json.loads(self.file(session, "json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if isinstance(data, list):
            data = next((e for e in reversed(data)
                         if isinstance(e, dict) and e.get("type") == "result"), None)
        return data if isinstance(data, dict) else None

    def state(self, session):
        if not self.file(session, "meta").is_file():
            return "gone"
        if self.alive(session):
            return "running"
        result = self.result(session)
        if result is None or result.get("is_error") \
                or str(result.get("subtype", "")).startswith("error"):
            return "failed"
        return "idle"

    def reason(self, session):
        """One line saying why a failed session failed."""
        result = self.result(session) or {}
        text = str(result.get("result") or result.get("subtype") or "").strip()
        if not text:
            err = self.file(session, "err")
            lines = err.read_text(errors="replace").strip().splitlines() if err.exists() else []
            text = lines[-1] if lines else "no result from claude"
        return clip(text.splitlines()[0], 80)

    def archive(self, session):
        pass  # a finished process leaves nothing to put away

    def resume(self, session, text):
        if not self.file(session, "meta").is_file():
            raise WaveError("cli session %s: no record of it" % session)
        if self.alive(session):
            raise WaveError("cli session %s is still running" % session)
        meta = read_json(self.file(session, "meta"), "cli session %s" % session)
        problem = self.start(session, meta, ["-p", text, "--resume", session], [])
        if problem:
            raise WaveError(problem)

    def tell(self, session, text):
        """No thread to write to: the owner's inbox file, and stdout."""
        path = self.ctx.path("inbox", "pool.md")
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(str(path), "a", encoding="utf-8") as fh:
            fh.write("## %s (to %s)\n\n%s\n\n"
                     % (datetime.datetime.now().isoformat(timespec="seconds"), session, text))
        print(text)

    def stop(self, session):
        """Terminate the recorded process (its own process group: started detached)."""
        if not self.alive(session):
            return
        pid = int(self.file(session, "pid").read_text().split("\n")[0])
        try:
            os.killpg(pid, signal.SIGTERM)
        except OSError:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError as exc:
                raise WaveError("cli session %s: %s" % (session, exc))


def launcher(ctx):
    kind = ctx.cfg["launcher"]
    if kind == "cli":
        return CliLauncher(ctx)
    if kind == "fake":
        return FakeLauncher(ctx)
    if kind == "bb":
        return BbLauncher(ctx)
    raise WaveError("unknown launcher %r (bb | cli | fake)" % kind)


# ---------------------------------------------------------------- skills

def resolve_skill(ctx, wt, ref):
    """Absolute path of a skill name's SKILL.md, or of a rules file given as a path; or None.

    Name order: the repo (the session's worktree, then the main checkout), `skill_roots`,
    user scope (flat, then one level of grouping), the plugin root.
    """
    ref = str(ref)
    repo = (Path(wt), ctx.main)
    if "/" in ref or ref.endswith(".md"):
        path = Path(os.path.expanduser(ref))
        found = [path] if path.is_absolute() else [base / path for base in repo]
    else:
        user = Path(os.path.expanduser("~/.claude/skills"))
        dirs = [base / ".claude/skills" for base in repo]
        dirs += [ctx.main / os.path.expanduser(root) for root in ctx.cfg["skill_roots"]]
        dirs += [user] + sorted(d for d in user.glob("*") if d.is_dir())
        if os.environ.get("CLAUDE_PLUGIN_ROOT"):
            dirs.append(Path(os.environ["CLAUDE_PLUGIN_ROOT"]) / ".claude/skills")
        found = [d / ref / "SKILL.md" for d in dirs]
    return next((str(p) for p in found if p.is_file()), None)


def reading_list(ctx, wt, fm):
    """Files a session reads first: the execution rules, then the PRD's `skills:`."""
    skills = fm.get("skills") or []
    paths = []
    for ref in [ctx.cfg.get("executor_rules") or RULES_SKILL] + (
            skills if isinstance(skills, list) else [skills]):
        path = resolve_skill(ctx, wt, ref)
        if path is None:
            raise WaveError("skill %s not found (repo, skill_roots, ~/.claude/skills, "
                            "plugin root)" % ref)
        if path not in paths:
            paths.append(path)
    return paths


# ---------------------------------------------------------------- profiles

def read_json(path, what):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise WaveError("%s: %s" % (what, exc))
    if not isinstance(data, dict):
        raise WaveError("%s: not a JSON object" % what)
    return data


def build_settings(ctx, name):
    """The main checkout's local settings with the profile and `profile_extra` on top."""
    local = ctx.main / SETTINGS
    base = read_json(local, SETTINGS) if local.is_file() else {}
    profile = read_json(PROFILES / ("%s.json" % name), "profile %s" % name)
    extra = ctx.cfg["profile_extra"]
    if not isinstance(extra, dict) or not isinstance(extra.get("env") or {}, dict):
        raise WaveError("%s: profile_extra must be {deny: [...], env: {...}}" % CONFIG_PATH)
    permissions = dict(base.get("permissions") or {})
    deny = list(permissions.get("deny") or [])
    env = dict(base.get("env") or {})
    for layer in (profile.get("permissions") or {}, extra):
        rules = layer.get("deny") or []
        if not isinstance(rules, list):
            raise WaveError("profile %s: deny must be a list" % name)
        deny += rules
    for layer in (profile, extra):
        env.update(layer.get("env") or {})
    if ctx.cfg["landing"].get("mode", "ff") == "ff":
        deny.append("Bash(git push:*)")  # ff lands locally; a pr landing has to push
    permissions["deny"] = list(dict.fromkeys(deny))
    out = dict(base)
    out.update(profile)  # any other settings key of the profile wins
    out["permissions"] = permissions
    if env:
        out["env"] = env
    return out


def write_settings(ctx, wt, name):
    """Put the profile where a session started in `wt` reads it."""
    wt = Path(wt)
    if git(wt, "ls-files", "--error-unmatch", "--", SETTINGS)[0] == 0:
        raise WaveError("%s is tracked by git in the worktree" % SETTINGS)
    data = build_settings(ctx, name)
    path = wt / SETTINGS
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():  # never write through into someone else's file
        path.unlink()
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def guard_state(ctx, wt):
    """An executor's file tools never reach the controller's state nor a review worktree
    (its verdict file). Bash is not covered: the verdict nonce therefore lives only in the
    reviewer's prompt (journal: its hash)."""
    path = Path(wt) / SETTINGS
    data = json.loads(path.read_text(encoding="utf-8"))
    perms = data.setdefault("permissions", {})
    reviews = ctx.main / ctx.cfg["worktree"].get("dir", ".claude/worktrees")
    rules = ["%s(/%s/**)" % (tool, ctx.state) for tool in ("Read", "Edit", "Write")]
    rules += ["%s(/%s/*-review/**)" % (tool, reviews) for tool in ("Read", "Edit", "Write")]
    perms["deny"] = list(dict.fromkeys(list(perms.get("deny") or []) + rules))
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def allow_prd_edit(wt, path):
    """trace local: the session edits its PRD in the main checkout (an absolute path)."""
    settings = Path(wt) / SETTINGS
    data = json.loads(settings.read_text(encoding="utf-8"))
    perms = data.setdefault("permissions", {})
    rules = ["%s(/%s)" % (tool, path) for tool in ("Read", "Edit")]
    perms["allow"] = list(dict.fromkeys(list(perms.get("allow") or []) + rules))
    settings.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def drop_settings(wt):
    """An ignored settings file goes with the worktree; an unignored one blocks its removal."""
    rc, out = git(wt, "status", "--porcelain", "--untracked-files=all", "--", SETTINGS)
    if rc == 0 and out.startswith("??"):
        (Path(wt) / SETTINGS).unlink()


# ---------------------------------------------------------------- launch

def render_prompt(ctx, num, item, branch, reading, note=""):
    text = TEMPLATE.read_text(encoding="utf-8")
    values = {
        "{prd_path}": item["path"],
        "{id}": "%03d" % num,
        "{branch}": branch,
        "{target}": ctx.target,
        "{landing_mode}": ctx.mode,
        "{landing}": landing_kind(ctx, item),
        "{skills}": "Read these files first: %s." % ", ".join(reading),
    }
    for key, value in values.items():
        text = text.replace(key, str(value))
    if ctx.local:  # the template's "do not touch the main checkout" has this one exception
        text = "%s\n\nTrace local: the PRD exists only at %s in the main checkout, outside git. " \
               "Edit it there in place; never `git add` or commit it.\n" % (text.rstrip("\n"),
                                                                           item["path"])
    if note:
        text = "%s\n\n%s\n" % (text.rstrip("\n"), note)
    out = ctx.path("prompts", "%03d.md" % num)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return out


def copy_into(src_root, dst_root, rel):
    src, dst = src_root / rel, dst_root / rel
    if not src.exists():
        warn("copy: %s does not exist in the main checkout" % rel)
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(str(src), str(dst), symlinks=True, dirs_exist_ok=True)
    else:
        shutil.copy2(str(src), str(dst))


def prepare_worktree(ctx, wt):
    """What a new worktree gets before a session starts in it (profile aside)."""
    wt_cfg = ctx.cfg["worktree"]
    copy_local(ctx, wt)
    for rel in wt_cfg.get("copy") or []:
        copy_into(ctx.main, wt, rel)
    setup = wt_cfg.get("setup")
    if setup:
        rc, out = run(setup, wt, shell=True)
        if rc != 0:
            raise WaveError("worktree setup failed: %s" % out.strip()[-300:])


def copy_local(ctx, wt):
    """trace local: the excluded framework files, which a new worktree does not have."""
    if ctx.local:
        for rel in LOCAL_COPY:
            if (ctx.main / rel).exists():
                copy_into(ctx.main, wt, rel)


def branch_exists(ctx, branch):
    return git(ctx.main, "rev-parse", "-q", "--verify", "refs/heads/%s" % branch)[0] == 0


def spawn_session(ctx, runner, num, item, wt, branch, model, effort, note=""):
    route, _ = resolve(ctx, item["fm"])
    try:  # a session never starts without its rules or its prohibitions
        prompt = render_prompt(ctx, num, item, branch, reading_list(ctx, wt, item["fm"]), note)
        write_settings(ctx, wt, route["profile"])
        guard_state(ctx, wt)
        if ctx.local:
            allow_prd_edit(wt, item["path"])
    except WaveError as exc:
        reason = " ".join(str(exc).split())
        append_event(ctx, num, "note", reason="launch refused: %s" % reason)
        raise WaveError(reason)
    parent = control_thread(ctx) if ctx.cfg["notify"] == "parent" else ""
    halt_check(ctx)
    return runner.spawn({
        "prd": num, "worktree": str(wt), "branch": branch,
        "model": ctx.cfg["models"].get(model, model), "effort": effort,
        "profile": route["profile"], "advisor": route["advisor"],
        "prompt_file": str(prompt), "title": "PRD-%03d %s" % (num, item["slug"]),
        "permission_mode": ctx.cfg.get("permission_mode", "auto"), "parent": parent})


def control_thread(ctx):
    control = ctx.path("control")
    return control.read_text().strip() if control.exists() else ""


def task_fields(item):
    return {key: item["fm"].get(key) for key in ("class", "type", "risk")}


def branch_name(ctx, num, item):
    """prd/NNN-slug; `public`: wave/<hash>, a pushed name that names no PRD."""
    if ctx.public:
        return "wave/%s" % hashlib.sha1(("%03d-%s" % (num, item["slug"])).encode("utf-8")) \
            .hexdigest()[:10]
    return "prd/%03d-%s" % (num, item["slug"])


def snapshot_path(ctx, num):
    return ctx.path("snapshots", "%03d.md" % num)


def accepted_path(ctx, num):
    """The diffs the owner accepted with `relaunch --accept-prd-changes` since the launch."""
    return ctx.path("snapshots", "%03d-accepted.diff" % num)


def spec_view(text):
    """What the gate trusts in a PRD: risk, class, type, touch and the checks block."""
    fm = prd.parse_frontmatter(text or "") or {}
    checks, _ = prd.load_checks(text or "")
    lines = ["%s: %s" % (k, json.dumps(fm.get(k), sort_keys=True))
             for k in ("risk", "class", "type", "touch")]
    return lines + json.dumps(checks, indent=1, sort_keys=True).splitlines()


def frozen_item(ctx, num, item):
    """trace local: (item, diff). The executor can edit the live PRD in the main checkout, so
    the gate runs the checks of the snapshot taken at launch; a live risk, class, type, touch
    or checks block that differs from it is returned as a diff (NEEDS HUMAN)."""
    path = snapshot_path(ctx, num)
    if not path.is_file():  # launched before snapshots existed: freeze what is there now
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(item["text"], encoding="utf-8")
    snap = path.read_text(encoding="utf-8")
    diff = list(difflib.unified_diff(spec_view(snap), spec_view(item["text"]),
                                     "launch snapshot", "live PRD", lineterm=""))
    gated = dict(item, text=snap, fm=dict(item["fm"], **{
        k: (prd.parse_frontmatter(snap) or {}).get(k) for k in ("risk", "class", "type",
                                                                "touch")}))
    return gated, "\n".join(diff)


def gated_item(ctx, num, item):
    """trace local: the PRD as the launch snapshot has it (`frozen_item`); else `item`."""
    if item and ctx.local and snapshot_path(ctx, num).is_file():
        return frozen_item(ctx, num, item)[0]
    return item


def accept_prd_changes(ctx, num, item):
    """trace local: the live PRD becomes the gate's spec; the diff goes to the event log."""
    if not ctx.local:
        raise WaveError("--accept-prd-changes: only trace local gates on a launch snapshot")
    _, diff = frozen_item(ctx, num, item)
    snap = snapshot_path(ctx, num)
    full = "\n".join(difflib.unified_diff(snap.read_text(encoding="utf-8").splitlines(),
                                          item["text"].splitlines(), "launch snapshot",
                                          "accepted PRD", lineterm=""))
    if full:  # the pack shows it: the reviewer judges against the accepted PRD
        with open(str(accepted_path(ctx, num)), "a", encoding="utf-8") as fh:
            fh.write(full + "\n")
    snap.write_text(item["text"], encoding="utf-8")
    append_event(ctx, num, "note", reason="PRD changes accepted by the owner", diff=diff)
    print("%03d: the live PRD is the gate's spec now%s" % (num, "" if diff else " (no change)"))


SNAPSHOT_DIFF = ("the PRD's checks, risk, class, type or touch changed since launch (trace "
                 "local: the gate runs the launch snapshot); accept them with `wave.py "
                 "relaunch %03d --accept-prd-changes`, or restore the PRD and relaunch")


def launch(ctx, runner, num, item):
    wt_cfg = ctx.cfg["worktree"]
    wt = ctx.main / wt_cfg.get("dir", ".claude/worktrees") / ("%03d" % num)
    branch = branch_name(ctx, num, item)
    created = False
    if not wt.exists():
        if branch_exists(ctx, branch):
            rc, out = git(ctx.main, "worktree", "add", str(wt), branch)
        else:
            rc, out = git(ctx.main, "worktree", "add", str(wt), "-b", branch, ctx.target_ref)
        if rc != 0:
            raise WaveError("git worktree add failed: %s" % out.strip()[-300:])
        created = True
    try:
        prepare_worktree(ctx, wt)
        route, _ = resolve(ctx, item["fm"])
        model, effort = route["model"], route["effort"]
        session = spawn_session(ctx, runner, num, item, wt, branch, model, effort)
    except (WaveError, OSError, Halted) as exc:
        if created:  # undo, so the next tick can try again cleanly
            drop_settings(wt)
            git(ctx.main, "worktree", "remove", str(wt))
            if not commits_ahead(ctx, branch):
                git(ctx.main, "branch", "-d", branch)
        if isinstance(exc, Halted):
            raise
        raise WaveError(str(exc))
    if ctx.local:  # the gate trusts this copy, not the live file the executor edits
        snap = snapshot_path(ctx, num)
        snap.parent.mkdir(parents=True, exist_ok=True)
        snap.write_text(item["text"], encoding="utf-8")
        if accepted_path(ctx, num).is_file():  # a fresh launch: no accepted change yet
            accepted_path(ctx, num).unlink()
    append_event(ctx, num, "launched", session=session, model=model, effort=effort,
                 worktree=str(wt), branch=branch, base=rev(ctx, ctx.target_ref) or "",
                 **task_fields(item))
    started_across(ctx, runner, num, item, session)
    print("launched %03d %s (%s, %s) %s" % (num, item["slug"], model, effort, session))


def commits_ahead(ctx, branch):
    rc, out = git(ctx.main, "rev-list", "--count", "%s..%s" % (ctx.target_ref, branch))
    return rc != 0 or out.strip() != "0"


# ---------------------------------------------------------------- relaunch

def relaunch(ctx, runner, num, item, last, escalate, archive_old=True):
    """Fresh session in the same worktree and branch; the old one is archived."""
    old = (last.get("model"), last.get("effort"))
    new = next_step(ctx.routing["ladder"], *old) if escalate else old
    if new is None:
        raise WaveError("%03d: %s/%s is at the top of the ladder or not comparable with it"
                        % ((num,) + old))
    wt, branch = last.get("worktree", ""), last.get("branch", "")
    if not wt or not Path(wt).is_dir():
        raise WaveError("%03d: worktree %s is missing" % (num, wt or "?"))
    # spawn first: a failed spawn must not leave the PRD without its session
    session = spawn_session(ctx, runner, num, item, wt, branch, new[0], new[1], CONTINUE)
    append_event(ctx, num, "relaunched", session=session, model=new[0], effort=new[1],
                 worktree=wt, branch=branch, old_session=last.get("session"),
                 base=last.get("base", ""),
                 **dict(task_fields(item), **{"from": "%s/%s" % old, "to": "%s/%s" % new}))
    started_across(ctx, runner, num, item, session)
    if archive_old:
        runner.archive(last.get("session", ""))
    print("relaunched %03d %s/%s -> %s/%s %s" % ((num,) + old + new + (session,)))


def checks_red(ctx, num, item, wt):
    """`prd.py verify` in the worktree fails (exit 1; 2 means it could not run).

    The commands come from the PRD on the target, never from the worktree copy: the
    executor can edit that one, and the controller runs outside its permission mode. In
    trace local no ref holds the PRD: they come from the main checkout's file, which the
    executor may edit, so the safety gate of `prd.py verify` is the only guard there.
    """
    if not wt or not Path(wt).is_dir():
        return False
    reviewed = ctx.path("verify", "%03d.md" % num)
    reviewed.parent.mkdir(parents=True, exist_ok=True)
    reviewed.write_text(item["text"], encoding="utf-8")
    rc, out = run([sys.executable, str(PRD_SCRIPT), "verify", str(reviewed), "--json"], wt)
    if rc == prd.EXIT_BLOCKED:  # not red: nothing ran, a higher tier would not help
        needs_human(ctx, num, item, blocked_text(num, item, out))
        return False
    return rc == 1


def blocked_text(num, item, out):
    """The NEEDS HUMAN reason for checks the safety gate of `prd.py verify` blocked."""
    data = parse_json(out)
    rows = data.get("checks", []) if isinstance(data, dict) else []
    what = "; ".join("%s (%s)" % (r.get("id"), r.get("reason", "?"))
                     for r in rows if r.get("result") == "BLOCKED") or clip(out, 200)
    return ("PRD check blocked by the safety gate: %s; run `prd.py approve-check %s` in a "
            "terminal, then `relaunch %03d`" % (what, item["path"], num))


def auto_escalate(ctx, runner, num, item, rt):
    """One step up for a turn that ended with red checks; a second stall is the owner's."""
    last = rt["launch"]
    tier = "%s/%s" % (last.get("model"), last.get("effort"))
    ladder = ctx.routing["ladder"]
    # a tier picked by hand outside the ladder is left to the owner
    if rt["held"] or rt["relaunches"] or not item or tier not in ladder[:-1]:
        return False
    if limit_active(wave_state(read_events(ctx))):
        return False  # a new session would start into the limit
    if not checks_red(ctx, num, item, last.get("worktree")):
        return False
    if runner.state(last.get("session", "")) != "idle":
        return False  # a new turn started while the checks ran
    try:
        relaunch(ctx, runner, num, item, last, escalate=True)
    except (WaveError, OSError) as exc:
        print("relaunch %03d failed: %s" % (num, exc))
        return False
    return True


# ---------------------------------------------------------------- budget and limits

def projects(ctx):
    return usage.projects_dir()


def threshold(ctx):
    return int(ctx.cfg["recovery"].get("resume_max_context", 60000))


def budget_state(ctx):
    """None without a `budget` key; else spend, limits and whether launches are held."""
    b = ctx.cfg.get("budget")
    if not isinstance(b, dict) or not b:
        return None
    win, week = usage.window_spend(projects(ctx), WINDOW_HOURS)
    keep = 1 - float(b.get("reserve_pct") or 0) / 100.0
    out = {"window_usd": win, "week_usd": week, "window_limit": b.get("window_usd"),
           "weekly_limit": b.get("weekly_usd"), "reasons": []}
    if b.get("window_usd") is not None:
        out["window_line"] = float(b["window_usd"]) * keep
        if win >= out["window_line"]:
            out["reasons"].append("window $%.2f >= $%.2f" % (win, out["window_line"]))
    if b.get("weekly_usd") is not None:
        out["week_line"] = float(b["weekly_usd"]) * keep
        if week >= out["week_line"]:
            out["reasons"].append("week $%.2f >= $%.2f" % (week, out["week_line"]))
    return out


def budget_line(state):
    text = "budget: $%.2f / " % state["window_usd"]
    text += ("$%.2f window" % float(state["window_limit"])) if state["window_limit"] is not None \
        else "no window limit"
    if "window_line" in state:
        text += " (launches stop at $%.2f)" % state["window_line"]
    text += ", 7 days $%.2f" % state["week_usd"]
    if state["weekly_limit"] is not None:
        text += " / $%.2f" % float(state["weekly_limit"])
    return text


def budget_hold(ctx, wave, state):
    """True when launches wait for the budget; `budget_hold` is journalled once per window."""
    if not state or not state["reasons"]:
        return False
    last = wave["budget_hold"]
    since = usage.parse_ts(last["ts"]) if last else None
    if since is None or time.time() - since >= WINDOW_HOURS * 3600:
        append_event(ctx, GLOBAL, "budget_hold", reason="; ".join(state["reasons"]),
                     window_usd=round(state["window_usd"], 2))
    print("wave: budget hold (%s); not launching" % "; ".join(state["reasons"]))
    return True


def check_limit(ctx, runner, num, rt, events, wave):
    """Journal `limit_hit` when the PRD's session ended at a usage limit; True if it did."""
    ev = rt["launch"]
    state = usage.live_state(projects(ctx), ev.get("worktree"))
    lim = (state or {}).get("limit")
    if not lim:
        return False
    if lim.get("kind") == "unrecognised":
        append_event(ctx, num, "note", reason="session ended with an unrecognised "
                     "limit-like message (usage.py limits); treated as a plain stall")
        return False
    reset = usage.iso(lim["reset_at"])
    if any(e["event"] == "limit_hit" and e["prd"] == num and e.get("reset_at") == reset
           for e in events):
        return False  # handled already (a fresh session may not have its own transcript yet)
    big = state["context"] is None or state["context"] > threshold(ctx)
    archived = False
    if big and runner.auto_retry:  # the launcher would re-send the whole context cold
        runner.archive(ev.get("session", ""))
        archived = True
    append_event(ctx, num, "limit_hit", session=ev.get("session"), reset_at=reset,
                 kind=lim["kind"], context=state["context"], transcript=state["session"],
                 archived=archived)
    print("LIMIT %03d until %s (%s, context %s)" % (num, reset, lim["kind"], state["context"]))
    if lim["kind"] != "five_hour" and not wave["held_all"]:
        append_event(ctx, GLOBAL, "held_all", reason="%s limit hit by %03d; "
                     "wave.py release --all to continue" % (lim["kind"], num))
        wave["held_all"] = True
        print("HELD ALL: %s limit - release with wave.py release --all" % lim["kind"])
    return True


def recover_one(ctx, runner, prds, runtime, wave):
    """After the reset, one stopped PRD per tick: resume a small session, restart a large one."""
    if limit_active(wave):
        return False
    for num, rt in sorted(in_flight(runtime).items()):
        lim = rt.get("limit")
        if not lim or rt.get("needs_human"):  # a hard stop left it to the owner
            continue
        size = lim.get("context")
        try:
            if size is not None and size <= threshold(ctx) and not lim.get("archived"):
                if not runner.auto_retry:
                    halt_check(ctx)
                    runner.resume(lim.get("session", ""), RESUME)
                append_event(ctx, num, "recovered", how="resume", context=size,
                             session=lim.get("session"), sent=not runner.auto_retry)
                if not runner.auto_retry:
                    started_across(ctx, runner, num, prds.get(num), lim.get("session", ""))
            else:
                item = gated_item(ctx, num, prds.get(num))
                if not item:
                    raise WaveError("%03d is not on %s" % (num, ctx.target_ref))
                relaunch(ctx, runner, num, item, rt["launch"], escalate=False,
                         archive_old=not lim.get("archived"))
                append_event(ctx, num, "recovered", how="fresh", context=size,
                             session=lim.get("session"))
        except (WaveError, OSError) as exc:
            print("recovery %03d failed: %s" % (num, exc))
            return False
        print("recovered %03d (context %s)" % (num, size))
        return True
    return False


# ---------------------------------------------------------------- landing

def landed(ctx, num, item, ref=None, launch_ev=None, why=None):
    """Status shipped (on the target; trace local: in the main checkout's file) and a commit
    of the PRD reachable from the target: tagged `(PRD-N)` (not public) or in the journal.
    With `launch_ev`, a branch tip that reached the target is journalled (an executor that
    landed itself and did not record): trace local, before any shortcut; visible, as before
    PRD-049, only when no tag or row links the PRD yet. A list `why` gets the reason when
    that range cannot be told."""
    ref = ref or ctx.target_ref
    if not item or item["fm"].get("status") != "shipped":
        return False
    if not ctx.local and work_on(ctx, num, ref):
        return True
    if launch_ev:
        reason = journal_tip(ctx, num, launch_ev, ref)
        if reason and why is not None:
            why.append(reason)
    return work_on(ctx, num, ref)


def work_on(ctx, num, ref):
    """A commit of the PRD reachable from `ref`: tagged (not public) or journalled."""
    if not ctx.public:
        tag = "(PRD-%03d)" % num
        rc, out = git(ctx.main, "log", ref, "--format=%s", "-F", "--grep", tag)
        if rc == 0 and any(int((TAG.search(s) or [0, -1])[1]) == num
                           for s in out.splitlines()):
            return True
    return bool(trace.commits(ctx.common, num, ref, cwd=ctx.main))


def journal_tip(ctx, num, launch_ev, ref):
    """Journal the commits of a launch's branch that landed on `ref`: base..tip without what
    `ref` held before the landing (an owner commit there is never the PRD's), when the tip
    is not the launch base and belongs to no other PRD (an executor that landed itself and
    did not record). None, or why the landed range cannot be told."""
    branch, base = launch_ev.get("branch"), launch_ev.get("base")
    tip = rev(ctx, "refs/heads/%s" % branch) if branch else None
    if not tip or not base or tip == base or \
            git(ctx.main, "merge-base", "--is-ancestor", tip, ref)[0] != 0 or \
            git(ctx.main, "merge-base", "--is-ancestor", tip, base)[0] == 0:
        return None
    owner = trace.owner_map(ctx.common).get(tip)
    m = TAG.search(git(ctx.main, "log", "-1", "--format=%s", tip)[1].strip())
    if owner not in (None, num) or (m and int(m.group(1)) != num):
        return None
    if not ctx.local:  # visible: unchanged by PRD-049, the launch base bounds the range
        record_range(ctx, num, base, tip)
        return None
    if owner == num:  # a tick journalled the branch up to this tip (target..tip)
        return None
    before = before_landing(ctx, branch, base, tip, ref)
    if before is None:
        return ("no reflog of %s before %s landed; journal the PRD's commits (not an owner's): "
                "trace.py record --prd %d --range %s..%s --landed"
                % (ctx.target, tip[:10], num, base, tip))
    record_range(ctx, num, base, tip, exclude=[before])
    return None


def reflog(ctx, ref):
    """[(sha, unix time, message)] of `ref`'s reflog, newest first; None without one."""
    rc, out = git(ctx.main, "reflog", "show", "--date=unix", "--format=%H%x1f%gd%x1f%gs", ref)
    if rc != 0 or not out.strip():
        return None
    entries = []
    for line in out.splitlines():
        sha, _, rest = line.partition("\x1f")
        selector, _, how = rest.partition("\x1f")
        m = re.search(r"@\{([0-9]+)\}$", selector)
        entries.append((sha, int(m.group(1)) if m else None, how))
    return entries


def before_landing(ctx, branch, base, tip, ref):
    """What `ref` held before the branch's first landing: the newest reflog value of `ref`
    that does not reach `tip` and is not an earlier landing of the branch. A value counts as
    an earlier landing only when the branch held it before `ref` did, or when `ref`'s reflog
    entry names the branch (`merge <branch>`); an owner commit that reached `ref` by a merge,
    a pull or a cherry-pick, and that the branch was synced to later, bounds the range.
    None when the reflog does not go back that far."""
    entries = reflog(ctx, ref)
    if entries is None:
        return None
    held = {}  # sha -> when the branch first held it
    for sha, when, _ in reflog(ctx, "refs/heads/%s" % branch) or []:
        if when is not None:
            held[sha] = min(when, held.get(sha, when))
    names = re.compile(r"(^|[\s:])%s([\s:]|$)" % re.escape(branch))
    for sha, when, how in entries:
        if git(ctx.main, "merge-base", "--is-ancestor", tip, sha)[0] == 0:
            continue  # the landing itself, or later
        earlier = sha in held and ((when is not None and held[sha] < when) or names.search(how))
        if earlier and git(ctx.main, "merge-base", "--is-ancestor", sha, base)[0] != 0:
            continue  # an earlier landing of the same branch
        return sha
    return None


def record_range(ctx, num, old, new, src="controller", exclude=()):
    """Journal the commits of old..new (a landing) not reachable from `exclude`, except those
    another PRD's tag or journal row already claims (a range from the launch base can hold
    other landings)."""
    if not old or not new or old == new:
        return
    rc, out = git(ctx.main, "log", "--reverse", "--format=%H%x1f%s", "%s..%s" % (old, new),
                  *["^%s" % sha for sha in exclude])
    if rc != 0:
        return
    owners, shas = trace.owner_map(ctx.common), []
    for line in out.splitlines():
        sha, _, subject = line.partition("\x1f")
        m = TAG.search(subject)
        if owners.get(sha, num) == num and (not m or int(m.group(1)) == num):
            shas.append(sha)
    trace.record(ctx.common, num, shas, src)


def unmatched_rows(ctx, num):
    """Lost journal rows of the PRD (in-flight rows a rewrite left off the target) that no
    landed commit of the PRD matches by patch or by subject, as remedy lines."""
    rows = trace.unmatched_lost(ctx.main, num, [ctx.target_ref],
                                trace.local_heads(ctx.main) + [ctx.target_ref])
    return ["journal row %s %r of PRD-%03d matches no landed commit; if its work is gone or "
            "replaced: python3 tools/pa/trace.py supersede --prd %d --sha %s"
            % (r["sha"][:10], r.get("subject", ""), num, num, r["sha"]) for r in rows]


def write_inbox(ctx, num, item):
    closure = section(item["text"], "## Closure") or "(no ## Closure section)"
    review = read_review_log(ctx, num)
    path = ctx.path("inbox", "%03d.md" % num)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# PRD-%03d %s - landed %s\n\n## Closure\n%s\n%s"
                    % (num, item["slug"], datetime.date.today().isoformat(), closure,
                       "\n## Review\n%s\n" % review if review else ""),
                    encoding="utf-8")


def clean_up(ctx, runner, num, launch_ev):
    """clean_up_steps; no error leaves a landing without its `cleaned` event, and a
    worktree left in place is reported to the owner in the PRD's inbox entry."""
    try:
        notes = clean_up_steps(ctx, runner, num, launch_ev)
    except Exception as exc:  # any error: journalled as a note, never retried silently
        notes = ["cleanup failed: %s: %s" % (type(exc).__name__, exc)]
    wt = launch_ev.get("worktree", "")
    if wt and Path(wt).exists():
        notes.append("worktree %s needs the owner" % wt)
        path = ctx.path("inbox", "%03d.md" % num)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(str(path), "a", encoding="utf-8") as fh:
                fh.write("\n## Cleanup - NEEDS THE OWNER\n%s\n"
                         % "\n".join("- %s" % n for n in notes))
        except OSError:
            pass
    return notes


def clean_up_steps(ctx, runner, num, launch_ev):
    """After a landing only: archive the session, remove the worktree's builds, copy its
    kept artifacts into the main checkout (never overwriting: one that differs from main's
    is saved next to it as `<stem>.PRD-NNN<ext>`), remove the worktree (never forced),
    delete the branch only when the target holds it, run `cleanup.commands`, then
    remove DerivedData of worktrees that are gone (when enabled)."""
    runner.archive(launch_ev.get("session", ""))
    wt = launch_ev.get("worktree", "")
    opts = cleanup.settings(ctx.cfg)
    notes = []
    left = remove_review(ctx, review_dir(ctx, num), num)  # a reviewer outliving its verdict
    if left:
        notes.append("review worktree had: %s" % clip(left, 120))
    if wt and Path(wt).exists():
        try:
            cleanup.builds(wt, out=lambda line: None, keep_dirs=opts.get("keep_dirs"))
        except (cleanup.Refused, OSError) as exc:
            notes.append("builds kept: %s" % exc)
        rc, dirty = git(wt, "status", "--porcelain", "--untracked-files=no")
        kept = skipped = None
        if rc != 0 or dirty.strip():  # it stays: nothing is moved out of it
            notes.append("worktree %s left in place: modified tracked files: %s"
                         % (wt, clip(" ".join(dirty.split()), 120)))
        else:
            try:
                kept = cleanup.keep_artifacts(wt, ctx.main, opts.get("keep_dirs"),
                                              tag="PRD-%03d" % num)
                skipped = kept[1]
            except (cleanup.Refused, OSError) as exc:  # removing it now would lose them
                notes.append("worktree %s left in place: artifacts not copied: %s" % (wt, exc))
        if skipped:
            notes.append("differs from main, not copied: %s" % clip(", ".join(skipped), 120))
        if kept is not None and kept.saved:
            notes.append("differs from main, saved: %s" % clip(", ".join(
                "%s as %s" % (rel, Path(as_).name) for rel, as_ in kept.saved), 160))
        if skipped is not None:
            drop_settings(wt)
            rc, out = git(ctx.main, "worktree", "remove", wt)
            if rc != 0:
                last = out.strip().splitlines()
                notes.append("worktree %s left in place: %s"
                             % (wt, last[-1] if last else "?"))
    branch = launch_ev.get("branch", "")
    if branch and branch_exists(ctx, branch):
        if git(ctx.main, "merge-base", "--is-ancestor", "refs/heads/%s" % branch,
               ctx.target_ref)[0] != 0:
            notes.append("branch %s kept (not merged into %s)" % (branch, ctx.target))
        else:
            rc, out = git(ctx.main, "branch", "-d", branch)
            if rc != 0:
                notes.append("branch %s kept: %s" % (branch, last_line(out)))
    for cmd in ctx.cfg["cleanup"].get("commands") or []:
        rc, out = run(cmd.replace("{worktree}", wt), ctx.main, shell=True)
        if rc != 0:
            notes.append("cleanup command failed: %s" % cmd)
    try:
        cleanup.derived_data(ctx.main, ctx.cfg, out=lambda line: None)
    except (cleanup.Refused, OSError) as exc:
        notes.append("DerivedData not cleaned: %s" % exc)
    return notes


# ---------------------------------------------------------------- who lands

def landing_kind(ctx, item):
    """`self` (the executor lands), `review` (the controller's gate lands) or `pr`."""
    if ctx.mode == "pr":
        return "pr"
    route, _ = resolve(ctx, item["fm"])
    return "self" if route["verify"] == "checks" else "review"


def rev(ctx, ref):
    rc, out = git(ctx.main, "rev-parse", "-q", "--verify", ref + "^{commit}")
    return out.strip() if rc == 0 else None


def branch_status(ctx, item, branch):
    text = prd_file_text(ctx, "refs/heads/%s" % branch, item["path"]) if branch else None
    return (prd.parse_frontmatter(text) or {}).get("status") if text else None


def last_line(out):
    lines = [l for l in str(out).strip().splitlines() if l.strip()]
    return lines[-1] if lines else "?"


def checked_out_at(ctx, branch):
    """The worktree that has `branch` checked out, or None."""
    path = None
    for line in git_out(ctx.main, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line.strip() == "branch refs/heads/%s" % branch:
            return Path(path)
    return None


def ff_update(ctx, branch, src):
    """Fast-forward local `branch` to `src`; None, or why not (one line). Never forced."""
    new, old = rev(ctx, src), rev(ctx, "refs/heads/%s" % branch)
    if new is None:
        return "%s does not exist" % src
    if old is None:
        return "no local branch %s" % branch
    if old == new:
        return None
    if git(ctx.main, "merge-base", "--is-ancestor", old, new)[0] != 0:
        return "%s is not a fast-forward of %s" % (src, branch)
    at = checked_out_at(ctx, branch)
    if at is not None:
        rc, out = git(at, "merge", "--ff-only", "-q", new)
    else:  # compare-and-swap: refused when the branch moved meanwhile
        rc, out = git(ctx.main, "update-ref", "refs/heads/%s" % branch, new, old)
    return None if rc == 0 else last_line(out)


# ---------------------------------------------------------------- review gate

def review_dir(ctx, num):
    root = ctx.main / ctx.cfg["worktree"].get("dir", ".claude/worktrees")
    return root / ("%03d-review" % num)


def review_log(ctx, num, text):
    path = ctx.path("reviews", "%03d.log" % num)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "a", encoding="utf-8") as fh:
        fh.write("- %s %s\n" % (datetime.datetime.now().isoformat(timespec="seconds"),
                                text.rstrip("\n").replace("\n", "\n  ")))


def read_review_log(ctx, num):
    path = ctx.path("reviews", "%03d.log" % num)
    return path.read_text(encoding="utf-8").rstrip("\n") if path.exists() else ""


def needs_human(ctx, num, item, reason, details=""):
    """The controller stops acting on this PRD: event, review log, inbox entry; nothing merged."""
    append_event(ctx, num, "needs_human", reason=clip(reason, 300))
    review_log(ctx, num, "NEEDS HUMAN: %s%s" % (reason, "\n" + details if details else ""))
    path = ctx.path("inbox", "%03d.md" % num)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# PRD-%03d %s - NEEDS HUMAN %s\n\n%s\n\n## Review\n%s\n"
                    % (num, item["slug"] if item else "?", datetime.date.today().isoformat(),
                       reason, read_review_log(ctx, num)), encoding="utf-8")
    print("NEEDS HUMAN %03d: %s" % (num, reason))


def check_dir(ctx, num):
    root = ctx.main / ctx.cfg["worktree"].get("dir", ".claude/worktrees")
    return root / ("%03d-check" % num)


def drop_checkout(ctx, path):
    path = Path(path)
    if path.exists():
        git(ctx.main, "worktree", "remove", "--force", str(path))
    if path.exists():
        shutil.rmtree(str(path), ignore_errors=True)
    git(ctx.main, "worktree", "prune")


def mechanical(ctx, num, item, head, pack=None):
    """Failures of the PRD's checks (as on the target) and the config checks, run in a
    throwaway checkout of `head` (`worktree.copy` and `worktree.setup` as for a launch):
    what the checks write, and what the executor's worktree holds besides its commits
    (ignored files included), decide nothing. With `pack`, the evidence pack is built there
    when the checks are green. WaveError when the checkout or the pack cannot be made."""
    cwd = check_dir(ctx, num)
    drop_checkout(ctx, cwd)
    try:
        git_out(ctx.main, "worktree", "add", "-q", "--detach", str(cwd), head)
        prepare_worktree(ctx, cwd)
        failures = run_checks(ctx, num, item, cwd)
        if pack and not failures:
            spec = str(ctx.path("verify", "%03d.md" % num)) if ctx.local else item["path"]
            rc, out = run([sys.executable, str(EVIDENCE), "pack", "--prd", spec,
                           "--base", ctx.target_ref, "--out", str(pack)], cwd)
            if rc != 0:
                raise WaveError("evidence pack failed: %s" % last_line(out))
            if ctx.local:
                with open(str(pack), "a", encoding="utf-8") as fh:
                    fh.write(prd_changes(ctx, num, item))
        return failures
    finally:
        drop_checkout(ctx, cwd)


def run_checks(ctx, num, item, wt):
    reviewed = ctx.path("verify", "%03d.md" % num)
    reviewed.parent.mkdir(parents=True, exist_ok=True)
    reviewed.write_text(item["text"], encoding="utf-8")
    rc, out = run([sys.executable, str(PRD_SCRIPT), "verify", str(reviewed), "--json"], wt)
    if rc == prd.EXIT_BLOCKED:  # the callers turn this into NEEDS HUMAN, never a fix round
        raise WaveError(blocked_text(num, item, out))
    data = parse_json(out)
    failures = []
    if rc == 2 or not isinstance(data, dict):
        failures.append("prd.py verify could not run: %s" % clip(out, 200))
    elif data.get("wrong"):
        failures.append("PRD checks red: %s" % " ".join(data["wrong"]))
    for name in ("build", "test", "lint"):
        cmd = (ctx.cfg.get("checks") or {}).get(name)
        if not cmd:
            continue
        rc, out = run(cmd, wt, shell=True)
        if rc != 0:
            tail = " | ".join(out.strip().splitlines()[-5:])
            failures.append("checks.%s exit %d: %s" % (name, rc, clip(tail, 400)))
    return failures


def findings_text(findings):
    lines = []
    for f in findings:
        lines.append("- [%s] %s - %s - %s" % (f.get("severity", "?"), f.get("title", "?"),
                                              f.get("where", "?"), f.get("scenario", "?")))
    return "\n".join(lines) or "- (no findings given)"


def fix_round(ctx, runner, num, item, rt, head, reason, details, drift=False):
    """Findings back to the executor, one round more; past max_fix_rounds a human decides."""
    done = rt["fix_rounds"]
    limit = int(ctx.cfg["landing"].get("max_fix_rounds", 2))
    if done >= limit:
        needs_human(ctx, num, item, "%s after %d fix rounds (max_fix_rounds %d)"
                    % (reason, done, limit), details)
        return
    session = rt["launch"].get("session", "")
    try:
        hint = (NO_TAG_HINT if ctx.public else TAG_HINT) % num
        halt_check(ctx)
        runner.resume(session, FIX_TEXT % (done + 1, limit, hint) + details)
    except (WaveError, OSError) as exc:
        needs_human(ctx, num, item, "cannot resume the executor for a fix round: %s" % exc,
                    details)
        return
    extra = {"drift": True} if drift else {}
    append_event(ctx, num, "fix_round", round=done + 1, head=head, reason=reason,
                 session=session, **extra)
    review_log(ctx, num, "fix round %d (%s)\n%s" % (done + 1, reason, details))
    started_across(ctx, runner, num, item, session)
    print("fix round %d %03d: %s" % (done + 1, num, reason))


def verdict_path(rwt, num):
    """The verdict file lives in the reviewer's own checkout, never under `.git`
    (a protected directory for Claude Code); it is read before the checkout goes."""
    return Path(rwt) / VERDICT_DIR / ("%03d.json" % num)


PRD_CHANGES = "PRD changes since launch"


def prd_changes(ctx, num, item):
    """trace local: the pack section with the full diff, prose included, of the live PRD
    (which the executor may edit) against the launch snapshot the gate runs."""
    path = snapshot_path(ctx, num)
    snap = path.read_text(encoding="utf-8") if path.is_file() else item["text"]
    live = prd_file_text(ctx, ctx.target_ref, item["path"]) or ""
    diff = "\n".join(difflib.unified_diff(snap.splitlines(), live.splitlines(),
                                          "launch snapshot", "live PRD", lineterm=""))
    acc = accepted_path(ctx, num)
    accepted = acc.read_text(encoding="utf-8").strip() if acc.is_file() else ""
    return "\n\n## %s\n\n%s\n%s" % (
        PRD_CHANGES, ("```diff\n%s\n```" % diff) if diff
        else "No change: the live PRD equals the snapshot the gate runs.",
        ("\nAccepted by the owner with `relaunch --accept-prd-changes` (the snapshot the gate "
         "runs already holds them; judge the work against them):\n\n```diff\n%s\n```\n"
         % accepted) if accepted else "")


def render_review(ctx, num, item, pack, rwt, nonce):
    cls = item["fm"].get("class")
    skill = resolve_skill(ctx, rwt, "verification") or "the verification skill"
    text = REVIEW_TEMPLATE.read_text(encoding="utf-8")
    for key, value in (("{id}", "%03d" % num), ("{prd_path}", item["path"]), ("{pack}", pack),
                       ("{worktree}", rwt), ("{budget}", CALL_BUDGET.get(cls, 20)),
                       ("{skill}", skill), ("{nonce}", nonce)):
        text = text.replace(key, str(value))
    if ctx.local:
        text += ("\n\nTrace local: the PRD file is the live copy the executor could edit; "
                 "the gate ran the launch snapshot. Read the section \"%s\" at the end of "
                 "the evidence pack: it holds the full diff of the live PRD against that "
                 "snapshot. Judge the work against the snapshot, and report any change to the "
                 "spec there as a finding.\n" % PRD_CHANGES)
    out = ctx.path("prompts", "%03d-review.md" % num)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return out


def review_settings(ctx, rwt, num):
    """The `review` profile, plus an Edit rule for the verdict file alone. The profile's
    bare `Edit` deny wins over it, so the reviewer writes the file with Bash (template)."""
    write_settings(ctx, rwt, "review")
    path = Path(rwt) / SETTINGS
    data = json.loads(path.read_text(encoding="utf-8"))
    perms = data.setdefault("permissions", {})
    perms["allow"] = list(perms.get("allow") or []) + ["Edit(/%s)" % verdict_path(rwt, num)]
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def remove_review(ctx, rwt, num):
    """What the reviewer left behind (porcelain, the verdict file aside), then the review
    worktree goes, forced: it holds no work, only a checkout of the PRD branch's commits."""
    rwt = Path(rwt)
    if not rwt.exists():
        git(ctx.main, "worktree", "prune")  # gone from disk but still registered
        return ""
    drop_settings(rwt)
    rc, out = git(rwt, "status", "--porcelain", "--untracked-files=all")
    mine = "%s/%03d.json" % (VERDICT_DIR, num)
    left = "\n".join(l for l in out.splitlines() if l.strip() and not l.endswith(mine)) \
        if rc == 0 else "git status failed: %s" % last_line(out)
    rc, out = git(ctx.main, "worktree", "remove", "--force", str(rwt))
    if rc != 0:
        left += "\nreview worktree %s left in place: %s" % (rwt, last_line(out))
    return left


def worktree_drift(ctx, wt, head):
    """None when `wt` is clean and its HEAD is `head`; else why not. The gate judges and
    lands commits, so a working tree that differs from them is never checked or landed."""
    if not wt or not Path(wt).is_dir():
        return "worktree %s is missing" % (wt or "?")
    rc, out = git(wt, "rev-parse", "HEAD")
    if rc != 0 or out.strip() != head:
        return "its HEAD %s is not the gated head %s" % (out.strip()[:10], str(head)[:10])
    spec = ["--", ".", ":(exclude)%s" % SETTINGS]
    spec += [":(exclude)%s" % norm(rel) for rel in ctx.cfg["worktree"].get("copy") or []]
    if ctx.local:
        spec += [":(exclude)%s" % rel for rel in LOCAL_COPY]
    rc, out = git(wt, "status", "--porcelain", "--untracked-files=all", *spec)
    if rc != 0:
        return "git status failed: %s" % last_line(out)
    if out.strip():
        return "the worktree is not clean: %s" % clip(" ".join(out.split()), 200)
    return None


def start_review(ctx, runner, num, item, rt, head, pack):
    """Detached review worktree, `review` profile, evaluator session (the evidence pack
    was built by the mechanical step)."""
    halt_check(ctx)
    rwt = review_dir(ctx, num)
    remove_review(ctx, rwt, num)
    git(ctx.main, "worktree", "prune")
    cls = item["fm"].get("class")
    model = ctx.cfg["models"].get(REVIEW_MODEL, REVIEW_MODEL)
    effort = "high" if cls in ("L", "X") else "medium"
    nonce = uuid.uuid4().hex[:16]  # binds the verdict file to this round's reviewer
    try:
        git_out(ctx.main, "worktree", "add", "-q", "--detach", str(rwt), head)
        if os.path.lexists(str(rwt / VERDICT_DIR)):  # reserved: the branch must not shape it
            raise WaveError("the branch carries %s/, the reviewer's verdict path" % VERDICT_DIR)
        (rwt / VERDICT_DIR).mkdir()  # the reviewer's heredoc needs the directory
        copy_local(ctx, rwt)  # trace local: prd.py and the check wrappers for the reviewer
        review_settings(ctx, rwt, num)
        prompt = render_review(ctx, num, item, pack, rwt, nonce)
        parent = control_thread(ctx) if ctx.cfg["notify"] == "parent" else ""
        session = runner.spawn({
            "prd": num, "worktree": str(rwt), "branch": "", "model": model, "effort": effort,
            "profile": "review", "advisor": False, "prompt_file": str(prompt),
            "title": "PRD-%03d review" % num, "stdin_prompt": True,
            "permission_mode": ctx.cfg.get("permission_mode", "auto"), "parent": parent})
    except (WaveError, OSError) as exc:
        prompt_gone(ctx, num)
        remove_review(ctx, rwt, num)
        needs_human(ctx, num, item, "reviewer did not start: %s" % exc)
        return
    prompt_gone(ctx, num)  # the launcher has read it; the nonce stays with the reviewer
    append_event(ctx, num, "review_started", session=session, worktree=str(rwt), head=head,
                 round=rt["fix_rounds"] + 1, model=model, effort=effort,
                 nonce_sha256=digest(nonce))
    started_across(ctx, runner, num, item, session)
    print("review %03d started (%s, %s) %s" % (num, model, effort, session))


def digest(nonce):
    return hashlib.sha256(str(nonce).encode("utf-8")).hexdigest()


def prompt_gone(ctx, num):
    """The reviewer prompt holds the round's nonce: it leaves the state directory at once."""
    path = ctx.path("prompts", "%03d-review.md" % num)
    if path.exists():
        path.unlink()


def read_verdict(ctx, num, nonce_hash, path):
    """{verdict, findings} from the review checkout's verdict file, or None when missing,
    malformed or without this round's nonce."""
    try:  # a regular file only, never through a symlink
        fd = os.open(str(path), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        return None
    try:
        with os.fdopen(fd, "r", encoding="utf-8") as fh:
            data = json.loads(fh.read()) if stat.S_ISREG(os.fstat(fh.fileno()).st_mode) \
                else None
    except (OSError, ValueError):
        data = None
    if not isinstance(data, dict) or data.get("verdict") not in VERDICTS:
        return None
    if digest(data.get("nonce")) != nonce_hash:
        review_log(ctx, num, "verdict file without this round's nonce: ignored")
        return None
    findings = data.get("findings")
    findings = [f for f in findings if isinstance(f, dict)] if isinstance(findings, list) else []
    return {"verdict": data["verdict"], "findings": findings}


def poll_review(ctx, runner, num, item, rt, wave):
    """True when the reviewer's turn is over and its verdict was acted on."""
    ev = rt["review"]
    if limit_active(wave) or runner.state(ev.get("session", "")) == "running":
        return False  # a reviewer stopped by a usage limit is judged after the reset
    rwt = ev.get("worktree", "")
    verdict = read_verdict(ctx, num, ev.get("nonce_sha256"), verdict_path(rwt, num))
    left = remove_review(ctx, rwt, num)
    runner.archive(ev.get("session", ""))
    kind = verdict["verdict"] if verdict else "none"
    findings = verdict["findings"] if verdict else []
    if kind == "PROCEED":
        moved = worktree_drift(ctx, rt["launch"].get("worktree", ""), ev.get("head"))
        if rev(ctx, "refs/heads/%s" % rt["launch"].get("branch", "")) != ev.get("head"):
            moved = "the branch moved after the reviewer started"
        if moved:  # what the reviewer approved is not what would land
            kind = "stale"
            review_log(ctx, num, "PROCEED not used: %s" % moved)
    append_event(ctx, num, "review_verdict", verdict=kind, findings=len(findings),
                 session=ev.get("session"), head=ev.get("head"))
    review_log(ctx, num, "verdict %s, %d findings; left in the review worktree: %s"
               % (kind, len(findings), left or "nothing"))
    print("review %03d: %s" % (num, kind))
    details = findings_text(findings)
    if kind == "none":
        if rt["misses"] >= 1:
            needs_human(ctx, num, item, "no valid verdict file twice")
        return True  # retried once: the gate runs again on the next tick
    if kind == "stale":
        return True  # the gate runs again: on the new head, or it finds the tree unclean
    if kind == "BLOCKED":
        needs_human(ctx, num, item, "reviewer verdict BLOCKED", details)
    elif kind == "FIX":
        fix_round(ctx, runner, num, item, rt, ev.get("head"), "reviewer FIX", details)
    elif ctx.mode == "pr":
        rt["approved"] = ev.get("head")
        pr_land(ctx, runner, num, item, rt)
    else:
        land_ff(ctx, runner, num, item, rt, ev.get("head"))
    return True


def ship_in_worktree(ctx, num, item, wt, expected):
    """On a clean worktree at `expected`: `prd.py status shipped` and the controller's tagged
    commit holding the PRD file alone. Returns the commit id that may land."""
    drift = worktree_drift(ctx, wt, expected)
    if drift:
        raise WaveError(drift)
    if ctx.local:  # no shipped commit: `shipped` goes on the main checkout's file after landing
        return expected
    path = Path(wt) / item["path"]
    rc, out = run([sys.executable, str(PRD_SCRIPT), "status", str(path), "shipped"], wt)
    if rc != 0:
        raise WaveError("prd.py status shipped: %s" % last_line(out))
    subject = "chore: mark shipped" if ctx.public else \
        "chore: PRD-%03d shipped (PRD-%03d)" % (num, num)
    git_out(wt, "commit", "-q", "--only", "-m", subject, "--", item["path"])
    shipped = git_out(wt, "rev-parse", "HEAD").strip()
    trace.record(ctx.common, num, [shipped], "controller")
    parent = git_out(wt, "rev-parse", "HEAD^").strip()
    changed = git_out(wt, "diff", "--name-only", "HEAD^", "HEAD").split()
    if parent != expected or changed != [item["path"]]:
        raise WaveError("the shipped commit is not the PRD file alone on the reviewed head")
    return shipped


def land_ff(ctx, runner, num, item, rt, reviewed):
    """After PROCEED in mode ff: rebase if the target moved, shipped, fast-forward to the
    shipped commit id (never to whatever the branch name points at by then)."""
    wt, branch = rt["launch"].get("worktree", ""), rt["launch"].get("branch", "")
    current = git(ctx.main, "branch", "--show-current")[1].strip()
    if current != ctx.target:
        return needs_human(ctx, num, item, "PROCEED, not landed: the main checkout is on %s, "
                           "not %s" % (current or "a detached HEAD", ctx.target))
    drift = worktree_drift(ctx, wt, reviewed)
    if drift:
        return needs_human(ctx, num, item, "PROCEED, not landed: %s" % drift)
    expected = reviewed
    for attempt in range(3):  # the target may move again while the re-check runs: once more
        if git(wt, "merge-base", "--is-ancestor", ctx.target_ref, "HEAD")[0] == 0:
            break
        if attempt == 2:
            return needs_human(ctx, num, item, "PROCEED, not landed: %s moved again during "
                               "two re-checks after a rebase; `relaunch %03d` or land by hand"
                               % (ctx.target, num))
        rc, out = git(wt, "rebase", "-q", ctx.target_ref)
        if rc != 0:
            git(wt, "rebase", "--abort")
            return needs_human(ctx, num, item, "PROCEED, not landed: rebase onto %s conflicts: "
                               "%s" % (ctx.target, last_line(out)))
        expected = git_out(wt, "rev-parse", "HEAD").strip()  # the reviewed commits, replayed
        try:
            failures = mechanical(ctx, num, item, expected)  # the rebase brought new code
        except WaveError as exc:
            return needs_human(ctx, num, item, "PROCEED, not landed: re-check after the "
                               "rebase could not run: %s" % exc)
        if failures:
            return fix_round(ctx, runner, num, item, rt, expected,
                             "mechanical red after rebase",
                             "\n".join("- " + f for f in failures))
    halt_check(ctx)
    try:
        shipped = ship_in_worktree(ctx, num, item, wt, expected)
    except WaveError as exc:
        return needs_human(ctx, num, item, "PROCEED, not landed: %s" % exc)
    before = rev(ctx, ctx.target_ref)
    halt_check(ctx)
    rc, out = git(ctx.main, "merge", "--ff-only", "-q", shipped)
    if rc != 0:
        return needs_human(ctx, num, item, "PROCEED, not landed: merge --ff-only of %s refused "
                           "(%s); the target moved or the main checkout is not clean; "
                           "`relaunch %03d` or land by hand" % (shipped[:10], last_line(out), num))
    record_range(ctx, num, before, shipped)
    if ctx.local:
        why = set_shipped(ctx, num, item)
        if why:
            return needs_human(ctx, num, item, "landed %s, but %s" % (shipped[:10], why))
    review_log(ctx, num, "landed %s by the controller onto %s" % (shipped[:10], ctx.target))
    print("landed %03d onto %s by the controller" % (num, ctx.target))


def set_shipped(ctx, num, item):
    """trace local: `prd.py status shipped` on the main checkout's file; None, or why not."""
    if (prd.parse_frontmatter(prd_file_text(ctx, None, item["path"]) or "") or {}) \
            .get("status") == "shipped":
        return None
    rc, out = run([sys.executable, str(PRD_SCRIPT), "status", item["path"], "shipped"],
                  ctx.main)
    return None if rc == 0 else "prd.py status shipped: %s" % last_line(out)


def forge_of(ctx):
    return forge.get(ctx.cfg.get("forge", "gh"), ctx.main, ctx.state)


def ci_state(ctx, num, f, number):
    """Forge checks; "none" after checks were once seen for this PRD reads as pending
    (CI has not registered on a freshly pushed head yet)."""
    checks = f.checks(number)
    seen = ctx.path("reviews", "%03d.ci" % num)
    if checks in ("pass", "fail", "pending"):
        seen.parent.mkdir(parents=True, exist_ok=True)
        seen.write_text(checks + "\n", encoding="utf-8")
    elif seen.exists():
        checks = "pending"
    return checks


def pr_land(ctx, runner, num, item, rt):
    """Mode pr, once approved (PROCEED, or risk low): CI green -> shipped -> merge or label."""
    wt, branch = rt["launch"].get("worktree", ""), rt["launch"].get("branch", "")
    try:
        f = forge_of(ctx)
        pr = f.find_pr(branch)
        if not pr:
            return needs_human(ctx, num, item, "no pull request for %s; the executor opens it "
                               "with forge.py open-pr" % branch)
        state = str(pr.get("state", "")).upper()
        if state == "MERGED":  # landed shows on the fetched target
            return pr_merged(ctx, num, item, rt, pr)
        if state == "CLOSED":
            return needs_human(ctx, num, item, "pull request #%s is closed" % pr["number"])
        if pr.get("base") and pr["base"] != ctx.target:
            return needs_human(ctx, num, item, "pull request #%s targets %s, not %s"
                               % (pr["number"], pr["base"], ctx.target))
        status = branch_status(ctx, item, branch)
        head = rev(ctx, "refs/heads/%s" % branch)
        if rt["approved"] and not approved_tip(ctx, item, rt["approved"], head, status):
            return needs_human(ctx, num, item, "the branch moved after the reviewer's PROCEED "
                               "(%s, approved %s)" % (str(head)[:10], rt["approved"][:10]))
        checks = ci_state(ctx, num, f, pr["number"])
        if checks == "pending":
            return
        if checks == "fail":
            if status == "shipped":
                return needs_human(ctx, num, item, "CI red on the shipped commit of #%s"
                                   % pr["number"])
            return fix_round(ctx, runner, num, item, rt, head, "CI red",
                             "- pull request #%s: CI checks failed" % pr["number"])
        if status != "shipped" and not ctx.local:
            drift = worktree_drift(ctx, wt, head)
            if drift:
                return unclean_round(ctx, runner, num, item, rt, head, drift)
            halt_check(ctx)
            try:
                ship_in_worktree(ctx, num, item, wt, head)
            except WaveError as exc:  # e.g. a commit hook refused it: not a retry
                return needs_human(ctx, num, item, "the shipped commit failed: %s" % exc)
            halt_check(ctx)
            rc, out = git(wt, "push", "-q", "origin", branch)
            if rc != 0:
                return needs_human(ctx, num, item, "push of the shipped commit refused: %s"
                                   % last_line(out))
            print("shipped %03d on #%s; merges when its checks are green" % (num, pr["number"]))
            return
        record_range(ctx, num, ctx.target_ref, head, "pr")  # before a squash can hide them
        if not ctx.cfg["landing"].get("auto_merge", True):
            if READY_LABEL not in (pr.get("labels") or []):
                f.label(pr["number"], READY_LABEL)
                review_log(ctx, num, "pull request #%s labelled %s" % (pr["number"], READY_LABEL))
                print("labelled #%s %s (auto_merge is off)" % (pr["number"], READY_LABEL))
            return
        halt_check(ctx)
        try:
            # refused when the pull request's head is another commit; public: a neutral subject
            f.merge(pr["number"], head,
                    subject="Merge pull request #%s" % pr["number"] if ctx.public else None)
        except forge.ForgeError as exc:  # a conflict, a branch rule, a moved head: not a retry
            return needs_human(ctx, num, item, "the forge refused to merge #%s: %s"
                               % (pr["number"], exc))
        review_log(ctx, num, "pull request #%s merged by the controller" % pr["number"])
        print("merged #%s for %03d" % (pr["number"], num))
    except (forge.ForgeError, WaveError) as exc:
        print("pr %03d: %s" % (num, exc))


def pr_merged(ctx, num, item, rt, pr):
    """A merged pull request: journal the merge commit when the forge names it (a squash;
    the branch's own commits were journalled at the merge or label call), and in trace
    local set `shipped` on the main checkout's file."""
    merge = pr.get("merge_commit")
    if merge and not rev(ctx, merge):
        git(ctx.main, "fetch", "-q", "origin")
    if merge and rev(ctx, merge):
        trace.record(ctx.common, num, [rev(ctx, merge)], "pr")
    if ctx.local:
        why = set_shipped(ctx, num, item)
        if why:
            return needs_human(ctx, num, item, "pull request #%s merged, but %s"
                               % (pr.get("number"), why))
    seen = ctx.path("reviews", "%03d.merged" % num)
    if work_on(ctx, num, ctx.target_ref):
        return
    count = int(seen.read_text() or 0) + 1 if seen.exists() else 1
    seen.parent.mkdir(parents=True, exist_ok=True)
    seen.write_text(str(count), encoding="utf-8")
    if count >= MERGED_WAIT:  # never wait silently for a merge the target does not show
        return needs_human(ctx, num, item, "pull request #%s is merged on the forge, but no "
                           "commit of it reaches %s after %d ticks (a squash merge commit "
                           "the forge did not name?); journal it: trace.py record --prd %d "
                           "--range A..B --landed" % (pr.get("number"), ctx.target_ref,
                                                      count, num))
    print("pr %03d: #%s merged on the forge, not on %s yet (%d of %d)"
          % (num, pr.get("number"), ctx.target_ref, count, MERGED_WAIT))


def approved_tip(ctx, item, approved, head, status):
    """`head` is the approved commit, or that commit plus only the controller's shipped one."""
    if head == approved:
        return True
    if status != "shipped" or rev(ctx, "%s^" % head) != approved:
        return False
    rc, out = git(ctx.main, "diff", "--name-only", approved, head)
    return rc == 0 and out.split() == [item["path"]]


def gate_step(ctx, runner, num, item, rt, state, budget, wave):
    """The controller's part for a PRD that does not land itself. True when it acted or waits
    (the stall rules are skipped), False when the PRD is the stall rules' business."""
    kind = landing_kind(ctx, item)
    if kind == "self":
        return False
    if rt["review"]:
        if budget[0] and poll_review(ctx, runner, num, item, rt, wave):
            budget[0] -= 1
        return True
    if state == "running":
        return False
    branch = rt["launch"].get("branch", "")
    status, head = branch_status(ctx, item, branch), rev(ctx, "refs/heads/%s" % branch)
    if status not in ("review", "shipped") or head is None:
        return False
    route, _ = resolve(ctx, item["fm"])
    if kind == "pr" and (rt["approved"] or route["verify"] == "checks") \
            and head != rt["fix_head"]:
        pr_land(ctx, runner, num, item, rt)
        return True
    retry = rt["verdict"] is not None and rt["verdict"].get("verdict") in ("none", "stale") \
        and rt["misses"] < 2
    if status != "review" or (head == rt["gated"] and not retry):
        return False  # the executor has not answered the last round: stall rules
    if limit_active(wave) or not budget[0]:
        return True  # a reviewer would start into the limit; or one gate per tick
    budget[0] -= 1
    wt = rt["launch"].get("worktree", "")
    drift = worktree_drift(ctx, wt, head)
    if drift:
        unclean_round(ctx, runner, num, item, rt, head, drift)
        return True
    pack = ctx.path("reviews", "%03d-pack.md" % num)
    pack.parent.mkdir(parents=True, exist_ok=True)
    try:
        failures = mechanical(ctx, num, item, head, pack)
    except WaveError as exc:
        needs_human(ctx, num, item, "mechanical step could not run: %s" % exc)
        return True
    if failures:
        fix_round(ctx, runner, num, item, rt, head, "mechanical red",
                  "\n".join("- " + f for f in failures))
    else:
        start_review(ctx, runner, num, item, rt, head, pack)
    return True


def unclean_round(ctx, runner, num, item, rt, head, drift):
    """A fix round that may need no commit: the gate runs again once the session is idle
    and the worktree is clean (the gated head is not recorded)."""
    fix_round(ctx, runner, num, item, rt, head, "worktree not clean",
              "- %s. Commit everything before setting `review`: the gate checks and "
              "lands the committed head." % drift, drift=True)


# ---------------------------------------------------------------- claim

def claim_strategy(ctx):
    """Configured, else (open question 1) git in mode pr with an `origin` to share, else none."""
    strategy = (ctx.cfg.get("claim") or {}).get("strategy") or ""
    if not strategy:
        shared = ctx.mode == "pr" and git(ctx.main, "remote", "get-url", "origin")[0] == 0
        strategy = "git" if shared else "none"
    if strategy == "git" and ctx.local:  # it would commit the PRD to the shared target
        warn("claim.strategy git commits the PRD, which trace local never does: using none "
             "(a team uses trace visible)")
        return "none"
    return strategy


def set_front(text, **fields):
    """`text` with frontmatter keys set: an existing line replaced, a new one after status."""
    lines = text.splitlines(True)
    split = prd.split_frontmatter(text)
    if split is None:
        raise WaveError("no frontmatter")
    start, end = split[1], split[2]
    for key, value in fields.items():
        found = next((i for i in range(start, end) if re.match(r"^%s\s*:" % key, lines[i])),
                     None)
        if found is not None:
            lines[found] = "%s: %s\n" % (key, value)
        else:
            at = next((i + 1 for i in range(start, end) if lines[i].startswith("status:")), end)
            lines.insert(at, "%s: %s\n" % (key, value))
            end += 1
    return "".join(lines)


def claim(ctx, num, item):
    """True when this user now holds the PRD (strategy none: always); events claimed/claim_lost."""
    strategy, me = claim_strategy(ctx), ctx.user
    rt = fold(read_events(ctx)).get(num) or blank_rt()
    if strategy == "none":
        return True
    if strategy == "command":
        cmd = (ctx.cfg.get("claim") or {}).get("command") or ""
        if not cmd:
            raise WaveError("claim.strategy is command but claim.command is empty")
        cmd = cmd.replace("{id}", "%03d" % num).replace("{user}", shlex.quote(me)) \
            .replace("{status}", "building")
        rc, out = run(cmd, ctx.main, shell=True)
        if rc == 0:
            append_event(ctx, num, "claimed", by=me, strategy="command")
            return True
        append_event(ctx, num, "claim_lost", strategy="command",
                     reason="claim command exit %d: %s" % (rc, clip(out, 200)))
        print("claim %03d lost: command exit %d" % (num, rc))
        return False
    if strategy == "git":
        return claim_git(ctx, num, item, me, rt)
    raise WaveError("unknown claim.strategy %r (none | git | command)" % strategy)


def claim_git(ctx, num, item, me, rt):
    """status building + owner on the remote target, pushed; a rejected push re-reads.
    `rt`: this journal's runtime state of the PRD (its own claim, earlier refusals)."""
    remote = "refs/remotes/origin/%s" % ctx.target
    for _ in range(2):
        rc, out = git(ctx.main, "fetch", "-q", "origin", ctx.target)
        if rc != 0:
            raise WaveError("git fetch origin %s: %s" % (ctx.target, last_line(out)))
        fm = prd.parse_frontmatter(show(ctx, remote, item["path"]) or "") or {}
        owner, status = str(fm.get("owner") or ""), fm.get("status")
        if status == "building" and owner == me and rt["claimed"]:
            return True  # ours already: this journal claimed it (a launch failed after it)
        if status != "ready" or (owner and owner != me):
            append_event(ctx, num, "claim_lost", strategy="git", owner=owner,
                         reason="status %s, owner %s on origin/%s" % (status, owner or "-",
                                                                      ctx.target))
            print("claim %03d lost: %s holds it (%s)" % (num, owner or "?", status))
            return False
        root = ctx.main / ctx.cfg["worktree"].get("dir", ".claude/worktrees")
        root.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix="claim-%03d-" % num, dir=str(root)))
        try:
            git_out(ctx.main, "worktree", "add", "-q", "--detach", str(tmp), remote)
            path = tmp / item["path"]
            path.write_text(set_front(path.read_text(encoding="utf-8"), status="building",
                                      owner=me), encoding="utf-8")
            git_out(tmp, "add", "--", item["path"])
            git_out(tmp, "commit", "-q", "-m", "chore: claim" if ctx.public else
                    "chore: claim PRD-%03d (PRD-%03d)" % (num, num))
            trace.record(ctx.common, num, [git_out(tmp, "rev-parse", "HEAD").strip()],
                         "controller")
            halt_check(ctx)
            rc, out = git(tmp, "push", "-q", "origin", "HEAD:refs/heads/%s" % ctx.target)
        finally:  # a throwaway checkout of one commit; nothing in it is work
            git(ctx.main, "worktree", "remove", "--force", str(tmp))
            if tmp.exists():
                shutil.rmtree(str(tmp), ignore_errors=True)
        if rc == 0:
            git(ctx.main, "fetch", "-q", "origin", ctx.target)
            append_event(ctx, num, "claimed", by=me, strategy="git")
            if rev(ctx, "refs/heads/%s" % ctx.target):
                why = ff_update(ctx, ctx.target, remote)
                if why:
                    warn("claim %03d: local %s not updated: %s" % (num, ctx.target, why))
            print("claimed %03d as %s" % (num, me))
            return True
        # rejected: someone moved first; fetch again and look at the PRD once more
    # not lost: nobody else holds it as far as we know; retried, then held
    if rt["claim_rejects"] + 1 >= CLAIM_REJECTS:
        append_event(ctx, num, "held", reason="claim push rejected on %d ticks in a row: %s"
                     % (CLAIM_REJECTS, last_line(out)))
        print("claim %03d: push rejected on %d ticks, held; wave.py release %03d"
              % (num, CLAIM_REJECTS, num))
        return False
    append_event(ctx, num, "note", claim="rejected",
                 reason="claim push rejected twice; retried next tick")
    print("claim %03d: push rejected twice, retry next tick" % num)
    return False


# ---------------------------------------------------------------- lock

def lock_owner(lock):
    try:
        return int((lock / "owner").read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True  # exists, owned by someone else
    return True


def drop_lock(lock):
    try:
        (lock / "owner").unlink()
    except OSError:
        pass
    try:
        os.rmdir(str(lock))
    except OSError:
        pass


def take_lock(ctx):
    """One tick at a time. A gate step can run longer than LOCK_STALE_SECONDS, so a lock whose
    owner is alive is kept until LOCK_MAX_SECONDS."""
    lock = ctx.path("lock")
    ctx.state.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            os.mkdir(str(lock))
            (lock / "owner").write_text("%d\n" % os.getpid())
            return lock
        except FileExistsError:
            try:
                age = time.time() - lock.stat().st_mtime
            except OSError:
                continue
            owner = lock_owner(lock)
            live = owner is not None and pid_alive(owner)
            if age <= (LOCK_MAX_SECONDS if live else LOCK_STALE_SECONDS):
                return None
            drop_lock(lock)
    return None


# ---------------------------------------------------------------- commands

def locked(ctx, action, busy=0, wait=0):
    """`action` under the tick lock; an owner's command waits up to `wait` seconds for it."""
    lock = take_lock(ctx)
    deadline = time.time() + wait
    while lock is None and time.time() < deadline:
        time.sleep(1)
        lock = take_lock(ctx)
    if lock is None:
        print("wave: another tick holds the lock; nothing done")
        return busy
    try:
        return action()
    finally:
        if lock_owner(lock) == os.getpid():  # a taken-over lock belongs to the other tick
            drop_lock(lock)


def cmd_tick(ctx, args):
    if args.dry_run:
        return tick(ctx, None, dry=True)
    ctx.scheduled = args.scheduled

    def action():
        ctx.path("last-tick").touch()  # the lock goes with the tick; its time stays here
        return tick(ctx, launcher(ctx), dry=False)
    rc = locked(ctx, action)
    finish_schedule(ctx)
    return rc


def finish_schedule(ctx):
    """Remove the schedule when a pool ended; True unless a removal failed.

    Last, after the journal, the message and the lock: removing a launchd job stops the tick
    it runs (bootout), and bb does not say what deleting an automation does to its run in
    progress. Checked against the journal again first: a pool started since then keeps it.
    A failed removal is journalled, shown by `status`, and retried by the next scheduled tick."""
    if not getattr(ctx, "end_schedule", False):
        return True
    ctx.end_schedule = False
    if pool_state(read_events(ctx)) is not None:
        print("schedule: kept, a new pool has started")
        return True
    removed, broken = remove_schedules(ctx)
    if removed:
        print("schedule: removed from %s" % ", ".join(removed))
    if broken:
        append_event(ctx, GLOBAL, "note", schedule="left", reason="not removed: %s"
                     % ", ".join(broken))
        print("SCHEDULE NOT REMOVED (%s): wave.py schedule remove" % ", ".join(broken))
        return False
    if removed and schedule_left(read_events(ctx)):
        append_event(ctx, GLOBAL, "note", schedule="removed")
    return True


def schedule_left(events):
    """The last schedule note says a removal failed."""
    notes = [e for e in events if e["event"] == "note" and e.get("schedule")]
    return bool(notes) and notes[-1]["schedule"] == "left"


def schedule_installed(ctx):
    try:
        adapters, _ = schedules(ctx)
        return any(a.installed() for a in adapters)
    except (WaveError, OSError):
        return False


def control_of(args):
    return os.environ.get("BB_THREAD_ID", "").strip() or (getattr(args, "control", "") or "").strip()


def open_pool(ctx, control, ids, flight, pool):
    """The owner's start: schedule, control thread, `pool_started`. A refused install changes
    nothing. A running pool keeps its schedule (and its `--every`)."""
    if pool is None or not schedule_installed(ctx):
        install_schedule(ctx)
    ctx.path("control").write_text(control + "\n")
    append_event(ctx, GLOBAL, "pool_started", ids=ids, flight=flight, control=control)


def cmd_start(ctx, args):
    control = control_of(args)
    if not control:
        warn("no control thread: run start from a bb thread, or pass --control NAME")
        return 2
    started = []

    def action():
        fetch_target(ctx)
        prds = load_prds(ctx)
        events = read_events(ctx)
        runtime, pool = fold(events), pool_state(events)
        states, _ = classify(prds, runtime, shared_paths(ctx), ctx.user, legacy_below(ctx))
        ids = [n for n in poolable(states) if pool is None or n not in pool["ids"]]
        flight, due = sorted(in_flight(runtime)), cleanup_due(runtime)
        if not ids and not flight and not due and pool is None:
            print("start: nothing is ready and nothing is in flight; no pool started")
            return 0
        open_pool(ctx, control, ids, flight, pool)
        print("pool %s: %s; control thread %s"
              % ("extended" if pool else "started",
                 ", ".join("%03d" % n for n in ids) or "nothing new is ready", control))
        started.append(True)
        ctx.path("last-tick").touch()
        return tick(ctx, launcher(ctx), dry=False)
    rc = locked(ctx, action, busy=1, wait=60)
    finish_schedule(ctx)
    if started:
        for line in brief_screen(ctx):
            print(line)
    return rc


def cmd_stop(ctx, args):
    """Without the tick lock: a tick that holds it sees the stop before its next launch. A
    hard stop is journalled before the journal is read, so a session a tick started in
    between is in the read and is stopped too."""
    if not args.hard:
        if pool_state(read_events(ctx)) is None:
            print("stop: no pool is running")
            return 0
        append_event(ctx, GLOBAL, "pool_stopped")
        print("pool stopped: nothing more launches; running work lands, then the "
              "controller stops")
        return 0
    append_event(ctx, GLOBAL, "pool_stopped", hard=True)
    runtime = fold(read_events(ctx))
    flight = in_flight(runtime)
    runner, prds, failed = launcher(ctx), load_prds(ctx), []
    for num, rt in sorted(runtime.items()):
        if num not in flight and num not in cleanup_due(runtime):
            continue
        # one that needs the owner already, or landed and still answering, may run: stop it
        sessions = [rt["launch"].get("session"), (rt["review"] or {}).get("session")]
        for session in [s for s in sessions if s]:
            try:
                runner.stop(session)
            except (WaveError, OSError) as exc:
                warn("%03d: %s" % (num, exc))
                failed.append(session)
        if num in flight and not rt["needs_human"]:  # never relaunched, resumed or escalated
            needs_human(ctx, num, prds.get(num), HARD_STOP)
    if failed:
        append_event(ctx, GLOBAL, "note", reason="hard stop: not stopped %s" % ", ".join(failed))
    if ctx.path("control").exists():
        ctx.path("control").unlink()
    ctx.end_schedule = True
    print("hard stop: %s; worktrees and branches stay for the owner"
          % ("stopped " + ", ".join("%03d" % n for n in sorted(flight)) if flight
             else "nothing was running"))
    ok = finish_schedule(ctx)
    if failed:  # a repeated `stop --hard` tries them again
        print("NOT STOPPED: %s - stop them by hand" % ", ".join(failed))
    return 0 if ok and not failed else 1


def cmd_route(ctx, args):
    item = load_prds(ctx).get(args.id)
    if not item:
        raise WaveError("no PRD %03d on %s" % (args.id, ctx.target_ref))
    route, source = resolve(ctx, item["fm"])
    fields = ("model", "effort", "profile", "verify")
    print(" ".join(str(route[f]) for f in fields))
    for field in fields:
        print("%s: %s" % (field, source[field]))
    return 0


def cmd_relaunch(ctx, args):
    control = control_of(args)

    def action():
        runner = launcher(ctx)
        events = read_events(ctx)
        rt = in_flight(fold(events)).get(args.id)
        item = load_prds(ctx).get(args.id)
        if not rt or not item:
            raise WaveError("%03d is not launched and unlanded" % args.id)
        if args.accept_prd_changes:
            accept_prd_changes(ctx, args.id, item)
        item = gated_item(ctx, args.id, item)  # trace local: routing and prompt as launched
        if landed(ctx, args.id, item):
            raise WaveError("%03d has landed; the next tick cleans it up" % args.id)
        if runner.state(rt["launch"].get("session", "")) == "running":
            raise WaveError("%03d: its session is still running" % args.id)
        wave = wave_state(read_events(ctx))
        if limit_active(wave):
            raise WaveError("usage limit: %s" % ("everything held - release --all"
                            if wave["held_all"] else "until %s" % usage.iso(wave["limit_until"])))
        reopen = pool_state(events) is None  # nothing would land it: the command reopens one
        marker = ctx.path("control")
        before = marker.read_text() if marker.exists() else None
        if reopen:
            if not control:
                raise WaveError("no pool is running: relaunch from a bb thread, or pass "
                                "--control NAME, to reopen one for %03d" % args.id)
            marker.write_text(control + "\n")  # the new session reports to it

        def undo():  # a pool reopens only for a relaunch that happened
            if reopen and before is None:
                marker.unlink()
            elif reopen:
                marker.write_text(before)
        try:
            if args.escalate or not resume_idle(ctx, runner, args.id, rt["launch"]):
                relaunch(ctx, runner, args.id, item, rt["launch"], args.escalate)
        except BaseException:
            undo()
            raise
        if reopen:
            try:
                open_pool(ctx, control, [], [args.id], None)
            except (WaveError, OSError) as exc:
                undo()
                raise WaveError("%03d relaunched, but no pool reopened: %s; `wave.py start` "
                                "reopens one" % (args.id, exc))
            print("pool reopened for %03d; control thread %s" % (args.id, control))
        return 0
    return locked(ctx, action, busy=1)  # asked to act and did not


def resume_idle(ctx, runner, num, last):
    """The recovery rule for a session idle past the cache lifetime: a small one is resumed."""
    state = usage.live_state(projects(ctx), last.get("worktree"))
    ttl = int(ctx.cfg["recovery"].get("cache_ttl_s", 3600))
    if not state or state["age_s"] is None or state["age_s"] <= ttl:
        return False
    if state["context"] is None or state["context"] > threshold(ctx):
        return False
    if runner.state(last.get("session", "")) == "gone":
        return False  # nothing to continue: a fresh session
    runner.resume(last.get("session", ""), CONTINUE)
    append_event(ctx, num, "recovered", how="resume", context=state["context"],
                 session=last.get("session"), sent=True, idle_s=state["age_s"])
    print("resumed %03d (idle %d min, context %d)" % (num, state["age_s"] // 60,
                                                      state["context"]))
    return True


def deferred_cleanups(ctx, runner, runtime):
    """Clean up after PRDs that landed while their session was still running, once it ended."""
    for num, rt in sorted(runtime.items()):
        if not (rt["launch"] and rt["landed"] and rt["cleanup_due"] and not rt["cleaned"]):
            continue
        ev = rt["launch"]
        if runner.state(ev.get("session", "")) == "running":
            continue
        notes = clean_up(ctx, runner, num, ev)
        append_event(ctx, num, "cleaned", worktree=ev.get("worktree"), reason="; ".join(notes))
        rt["cleaned"] = True
        print("cleaned %03d%s" % (num, (" - " + "; ".join(notes)) if notes else ""))


def fetch_target(ctx):
    """Mode pr: the shared target is the remote branch; read it fresh."""
    if ctx.mode != "pr":
        return
    rc, out = git(ctx.main, "fetch", "-q", "origin")
    if rc != 0:
        warn("git fetch origin failed: %s" % last_line(out))
    ctx.target_ref = ctx.resolve_target(quiet=True)


def tick(ctx, runner, dry):
    """One controller step. From the moment a `stop --hard` is journalled, it spawns,
    resumes, relaunches and lands nothing, also in the step it is in the middle of."""
    ctx.guard = not dry
    try:
        return tick_steps(ctx, runner, dry)
    except Halted:
        print("hard stop: this tick acts no more")
        return 0
    finally:
        ctx.guard = False


def tick_steps(ctx, runner, dry):
    fetch_target(ctx)
    prds = load_prds(ctx)
    events = read_events(ctx)
    runtime = fold(events)
    wave = wave_state(events)
    gates = [1]  # review gate steps left in this tick
    seen, alive = len(events), set()  # alive: in-flight sessions this tick saw running
    # 1. landings, review gates and stalls of launched PRDs
    if not dry:
        deferred_cleanups(ctx, runner, runtime)
    for num, rt in sorted(in_flight(runtime).items()):
        ev = rt["launch"]
        if dry:
            continue
        if hard_stopped_since(ctx, seen):
            return 0  # `stop --hard` came in during this tick: act no more
        state = runner.state(ev.get("session", ""))
        if state == "running":
            alive.add(num)
        tip = rev(ctx, "refs/heads/%s" % ev["branch"]) if ev.get("branch") else None
        if tip:  # the branch's own commits, journalled while they are still told apart
            record_range(ctx, num, ctx.target_ref, tip)
        item = prds.get(num)
        if item and ctx.local:  # before a landing is accepted: the spec it was judged by
            item, diff = frozen_item(ctx, num, item)
            if diff:
                if not rt["needs_human"]:
                    needs_human(ctx, num, item, SNAPSHOT_DIFF % num, diff)
                continue
        why = []
        if landed(ctx, num, item, launch_ev=ev, why=why) or (why and ctx.local):
            if state == "running" and ctx.local:
                continue  # the executor may still write journal rows; next tick
            why = why + unmatched_rows(ctx, num) if ctx.local else []
            if why:  # the journal is the link: a landing that drops work is not accepted
                if not rt["needs_human"]:
                    needs_human(ctx, num, item, "landed, but " + why[0], "\n".join(why))
                continue
            # in-flight rows are provisional: those a landed commit replaced go
            trace.supersede_lost(ctx.main, num, [ctx.target_ref], "landed")
            write_inbox(ctx, num, prds[num])
            if state == "running":  # the executor is still writing its final answer:
                # the landing counts now, its worktree and session go once it has ended
                append_event(ctx, num, "landed", session=ev.get("session"), cleanup="deferred")
                rt["landed"] = True
                print("landed %03d - cleanup when its session ends" % num)
                continue
            append_event(ctx, num, "landed", session=ev.get("session"))
            notes = clean_up(ctx, runner, num, ev)
            append_event(ctx, num, "cleaned", worktree=ev.get("worktree"),
                         reason="; ".join(notes))
            rt["landed"] = True
            print("landed %03d%s" % (num, (" - " + "; ".join(notes)) if notes else ""))
            continue
        if rt["needs_human"]:
            continue  # the controller does not act until a relaunch
        if item and gate_step(ctx, runner, num, item, rt, state, gates, wave):
            continue
        if state in ("idle", "failed", "gone") and not rt["stalled"]:
            why = state
            if state == "failed" and hasattr(runner, "reason"):
                why = "failed: %s" % runner.reason(ev.get("session", ""))
            append_event(ctx, num, "stalled", session=ev.get("session"), reason=why)
            rt["stalled"] = True
            print("STALLED %03d (session %s)" % (num, why))
            if check_limit(ctx, runner, num, rt, events, wave):
                continue
            # failed or gone is mostly a usage limit: only a normally ended turn escalates.
            # `stalled` is journalled first, so a slow verify cannot be repeated.
            if state == "idle" and auto_escalate(ctx, runner, num, item, rt):
                rt["stalled"] = False
    # 2. after a usage limit: wait for the reset, then one recovery per tick
    if not dry:
        if hard_stopped_since(ctx, seen):
            return 0
        events = read_events(ctx)
        runtime, wave = fold(events), wave_state(events)
        if recover_one(ctx, runner, prds, runtime, wave):
            events = read_events(ctx)
            runtime, wave = fold(events), wave_state(events)
    # 3. launches: members of the owner's pool only, while it runs and has a control thread
    events = read_events(ctx)
    pool = pool_state(events)
    if pool is None:
        if dry:
            states, _ = classify(prds, runtime, shared_paths(ctx), ctx.user, legacy_below(ctx))
            take = poolable(states)
            print("no pool started; %s" % ("`wave.py start` would take %s"
                  % ", ".join("%03d" % n for n in take) if take else "nothing is ready for one"))
        elif getattr(ctx, "scheduled", False) and not worked_on(runtime, alive):
            # a schedule with no pool to serve: installed by hand, or a removal that failed
            ctx.end_schedule = True
        return 0
    if not dry:
        drop_unready(ctx, prds, runtime, pool)
    if not pool["stopped"] and control_thread(ctx):
        launch_members(ctx, runner, dry, prds, runtime, wave, pool["ids"], alive)
    elif dry:
        print("pool %s; no launches" % ("stopped" if pool["stopped"] else "has no control thread"))
    if not dry:
        check_pool(ctx, runner, pool, alive)
    return 0


def hard_stopped_since(ctx, seen):
    """A `stop --hard` journalled after the first `seen` events."""
    return any(e["event"] == "pool_stopped" and e.get("hard") for e in read_events(ctx)[seen:])


def drop_unready(ctx, prds, runtime, pool):
    """A member that is no longer `ready` (e.g. set back to draft) leaves the pool: setting
    it ready again needs a new start."""
    states, _ = classify(prds, runtime, shared_paths(ctx), ctx.user, legacy_below(ctx))
    left = []
    for num in sorted(pool["ids"]):
        status = prds[num]["fm"].get("status") if num in prds else None
        if num in in_flight(runtime) or (runtime.get(num) or {}).get("landed") \
                or status == "shipped":
            continue
        if num not in prds or states.get(num) == (status or "?"):
            left.append({"prd": num, "reason": "status %s" % (status or "gone")})
    if left:
        append_event(ctx, GLOBAL, "pool_left", left=left)
        for row in left:
            pool["ids"].discard(row["prd"])
            pool["left"][row["prd"]] = row["reason"]
        print("left the pool: %s" % ", ".join("%03d (%s)" % (r["prd"], r["reason"]) for r in left))


def launch_members(ctx, runner, dry, prds, runtime, wave, members, alive=()):
    shared = shared_paths(ctx)
    running = len(worked_on(runtime, alive))  # a PRD left to the owner holds no slot
    max_running = int(ctx.cfg.get("max_running", 3))
    min_free = float(ctx.cfg.get("min_free_gb", 15))
    budget = None
    while True:
        _, eligible = classify(prds, runtime, shared, ctx.user, legacy_below(ctx))
        eligible = [n for n in eligible if n in members]
        if not eligible:
            return 0
        num = eligible[0]
        if wave["held_all"]:
            print("wave: everything held after a weekly limit; wave.py release --all")
            return 0
        if limit_active(wave):
            print("wave: usage limit until %s; not launching" % usage.iso(wave["limit_until"]))
            return 0
        if budget is None:  # read the transcripts only when there is something to launch
            budget = budget_state(ctx) or {}
            if dry and budget.get("reasons"):
                print("would hold: budget (%s)" % "; ".join(budget["reasons"]))
                return 0
            if not dry and budget_hold(ctx, wave, budget):
                return 0
        if running >= max_running:
            if dry:
                print("would wait: %d running of %d" % (running, max_running))
            return 0
        gb = free_gb(ctx.main)
        if gb < min_free:
            print("wave: free disk %.1f GB < %s GB; not launching" % (gb, min_free))
            return 0
        item = prds[num]
        if not dry:  # a stop or detach since this tick began is honoured before a launch
            now = pool_state(read_events(ctx))
            if now is None or now["stopped"] or not control_thread(ctx):
                return 0
        if dry:
            route, _ = resolve(ctx, item["fm"])
            print("would launch %03d %s (%s, %s)"
                  % (num, item["slug"], route["model"], route["effort"]))
        else:
            try:
                if not claim(ctx, num, item):
                    runtime.setdefault(num, blank_rt())["claim_lost"] = True
                    continue
                launch(ctx, runner, num, item)
            except WaveError as exc:
                append_event(ctx, num, "held", reason="launch failed: %s" % exc)
                print("launch %03d failed, held: %s" % (num, exc))
                runtime.setdefault(num, blank_rt())["held"] = True
                continue
        runtime[num] = {"launch": {"prd": num}, "landed": False, "cleaned": False,
                        "stalled": False, "held": False}
        running += 1


def can_launch(prds, runtime, pool, shared, me="", legacy=0, alive=(), control=True):
    """Pool members that can still launch: eligible, or blocked only by the touch of a PRD
    still worked on, or by needs on PRDs that are worked on or can launch themselves.
    A touch held by a PRD nobody works on (stalled, left to the owner) never frees itself.
    A stopped pool, or one without a control thread, launches nothing more."""
    if pool is None or pool["stopped"] or not control:
        return []
    states, _ = classify(prds, runtime, shared, me, legacy)
    work = set(worked_on(runtime, alive))
    busy = {n: as_list(prds[n]["fm"].get("touch")) if n in prds else []
            for n in in_flight(runtime)}
    waiting = [n for n in sorted(pool["ids"]) if n in poolable(states)]
    can, changed = set(), True
    while changed:
        changed = False
        for num in waiting:
            if num in can:
                continue
            fm = prds[num]["fm"]
            unmet = [n for n in as_list(fm.get("needs"))
                     if prds.get(n, {}).get("fm", {}).get("status") != "shipped"]
            if any(n not in can and n not in work for n in unmet):
                continue
            touch = as_list(fm.get("touch"))
            holders = [o for o, paths in busy.items()
                       if any(overlaps(a, b, shared) for a in touch for b in paths)]
            if any(o not in work for o in holders):
                continue
            can.add(num)
            changed = True
    return sorted(can)


def pool_report(prds, runtime, pool, states, control=True):
    """What became of each member (and of what was in flight at a start), with the reason."""
    out = {"shipped": [], "needs_human": [], "stalled": [], "held": [], "not_started": []}
    for num in sorted(pool["ids"] | pool["flight"] | set(pool["left"])):
        if num in pool["left"] and num not in pool["ids"]:
            out["not_started"].append({"prd": num, "reason": "left the pool: %s"
                                       % pool["left"][num]})
            continue
        rt = runtime.get(num) or blank_rt()
        if rt["landed"] or prds.get(num, {}).get("fm", {}).get("status") == "shipped":
            out["shipped"].append(num)
        elif rt["launch"] and rt["needs_human"]:
            out["needs_human"].append({"prd": num, "reason": rt["needs_human"].get("reason", "")})
        elif rt["launch"] and rt["stalled"]:
            out["stalled"].append({"prd": num, "reason": rt.get("stall_reason") or "stalled"})
        elif rt["held"]:
            out["held"].append({"prd": num, "reason": rt.get("held_reason") or "held"})
        else:
            state = states.get(num, "not on the target branch")
            if pool["stopped"] and state == "eligible":
                state = "pool stopped"
            elif not control and state == "eligible":
                state = "no control thread (detached)"
            out["not_started"].append({"prd": num, "reason": state})
    return out


def pool_text(report):
    parts = []
    if report["shipped"]:
        parts.append("shipped " + ", ".join("%03d" % n for n in report["shipped"]))
    for key, label in (("needs_human", "needs human"), ("stalled", "stalled"),
                       ("held", "held"), ("not_started", "not started")):
        if report[key]:
            parts.append("%s %s" % (label, ", ".join("%03d (%s)" % (r["prd"], clip(r["reason"], 80))
                                                     for r in report[key])))
    return ("Pool done: %s. The controller has stopped; the next pool starts with "
            "`wave.py start`." % ("; ".join(parts) or "no PRDs"))


def check_pool(ctx, runner, pool, alive=()):
    """The last action of a tick: end the pool when nothing of it is left to do. A landing
    whose cleanup waits for its session to end keeps the pool (and its schedule) alive, so
    no landed PRD's worktree or branch outlives the pool (owner, 2026-12-23)."""
    prds = load_prds(ctx)  # this tick's landings changed what is shipped
    runtime = fold(read_events(ctx))
    if worked_on(runtime, alive) or cleanup_due(runtime):
        return False
    shared, control = shared_paths(ctx), bool(control_thread(ctx))
    if can_launch(prds, runtime, pool, shared, ctx.user, legacy_below(ctx), alive, control):
        return False
    states, _ = classify(prds, runtime, shared, ctx.user, legacy_below(ctx))
    report = pool_report(prds, runtime, pool, states, control)
    text = pool_text(report)
    append_event(ctx, GLOBAL, "pool_done", **report)
    control = control_thread(ctx)
    if control:
        try:
            runner.tell(control, text)
        except (WaveError, OSError) as exc:
            warn("pool done, but the control thread was not told: %s" % exc)
    if ctx.path("control").exists():
        ctx.path("control").unlink()
    ctx.end_schedule = True  # removed after the lock is dropped: see remove_schedules
    if not isinstance(runner, CliLauncher):  # the cli launcher's tell prints it
        print(text)
    return True


def cmd_status(ctx, args):
    fetch_target(ctx)
    prds = load_prds(ctx)
    runtime = fold(read_events(ctx))
    states, _ = classify(prds, runtime, shared_paths(ctx), ctx.user, legacy_below(ctx))
    print("%-4s %-5s %s" % ("id", "class", "state"))
    for num in sorted(prds):
        if num < legacy_below(ctx):
            continue
        print("%03d  %-5s %s" % (num, prds[num]["fm"].get("class", "-"), states[num]))
    wave = wave_state(read_events(ctx))
    if control_thread(ctx):
        print("control thread: %s" % control_thread(ctx))
    events = read_events(ctx)
    pool = pool_state(events)
    if pool is not None:
        print("pool: %s%s" % (", ".join("%03d" % n for n in sorted(pool["ids"])) or "-",
                              " (stopped)" if pool["stopped"] else ""))
    elif schedule_left(events):
        print("schedule: not removed after the pool ended - wave.py schedule remove")
    for num in cleanup_due(runtime):
        print("cleanup %03d: %s" % (num, CLEANUP_WAITS))
    budget = budget_state(ctx)
    if budget:
        print(budget_line(budget))
        per_prd = (ctx.cfg.get("budget") or {}).get("per_prd_usd")
        if per_prd is not None:  # reported here; only the cli launcher also passes it as a cap
            spent = usage.by_prd(usage.Corpus(projects(ctx)), read_events(ctx))
            for key, row in sorted(spent.items()):
                if row["usd"] > float(per_prd):
                    print("over per_prd_usd: %03d $%.2f > $%.2f" % (int(key), row["usd"],
                                                                   float(per_prd)))
    if wave["held_all"]:
        print("held: everything (weekly limit) - wave.py release --all")
    elif limit_active(wave):
        print("usage limit until %s" % usage.iso(wave["limit_until"]))
    unread = list_inbox(ctx, new=True)
    if unread:
        print("inbox: %d new - wave.py inbox --new" % len(unread))
    return 0


def list_inbox(ctx, new):
    box = ctx.path("inbox")
    files = sorted(box.glob("*.md")) if box.is_dir() else []
    if not new:
        read = box / "read"
        files = sorted(files + (sorted(read.glob("*.md")) if read.is_dir() else []),
                       key=lambda p: p.name)
    return files


def cmd_inbox(ctx, args):
    files = list_inbox(ctx, new=args.new)
    for f in files:
        print(f.read_text(encoding="utf-8").rstrip())
        print("----------")
        if args.new:
            dest = ctx.path("inbox", "read")
            dest.mkdir(parents=True, exist_ok=True)
            os.replace(str(f), str(dest / f.name))
    return 0


def owner_questions(ctx, prds, runtime):
    """(id, line, landed) of every '## Questions for the owner' line of launched PRDs."""
    for num, rt in sorted(runtime.items()):
        if not rt["launch"]:
            continue
        item = prds.get(num)
        text = item["text"] if item and rt["landed"] else None
        if not rt["landed"] and rt["launch"].get("branch"):
            ref = "refs/heads/%s" % rt["launch"]["branch"]
            path = item["path"] if item else None
            text = prd_file_text(ctx, ref, path) if path else None
        body = section(text, "## Questions for the owner") if text else None
        for line in (body or "").splitlines():
            if line.strip():
                yield num, line, rt["landed"]


def cmd_questions(ctx, args):
    last = None
    for num, line, _ in owner_questions(ctx, load_prds(ctx), fold(read_events(ctx))):
        if num != last:
            print("== PRD-%03d" % num)
            last = num
        print(line)
    return 0


# ---------------------------------------------------------------- brief

BRIEF_LINES = 25
# lines per block of the one screen; with the header and the spend line they make 25
BRIEF_CAPS = (("attention", 5), ("running", 6), ("next", 1), ("blocked", 3), ("held", 1),
              ("landed", 4), ("question", 3))


def clip(text, width=120):
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[:width - 1] + "…"


def labelled(label, text):
    """A line of `brief`: clipped text behind a label padded to 8 (clip would eat the pad)."""
    return "%-8s %s" % (label, clip(text, 111))


def title(item):
    if not item:
        return "?"
    head = next((l[2:] for l in item["text"].splitlines() if l.startswith("# ")), item["slug"])
    return clip(head, 40)


def stall_kind(ctx, num, item, rt, wave):
    """(label, what to do) of a stalled PRD; NEEDS HUMAN = the controller will not act."""
    if rt["limit"]:
        if wave["held_all"]:
            return "NEEDS HUMAN", "weekly limit: /wave release --all"
        return "STALLED", "usage limit, recovers by itself after the reset"
    branch = rt["launch"].get("branch")
    text = prd_file_text(ctx, "refs/heads/%s" % branch, item["path"]) \
        if item and branch else None
    if text and (prd.parse_frontmatter(text) or {}).get("status") == "review":
        return "NEEDS HUMAN", "waits for review and landing"
    why = rt.get("stall_reason") or "stopped"
    if rt["relaunches"]:
        return "NEEDS HUMAN", "stopped again after a relaunch (%s)" % why
    return "STALLED", "/wave relaunch %d (session %s)" % (num, why)


def brief_facts(ctx, new):
    """{block: [(key, line)]}. A key changes exactly when its fact is news again.

    `new` also takes landings whose inbox item was read already.
    """
    prds = load_prds(ctx)
    events = read_events(ctx)
    runtime, wave = fold(events), wave_state(events)
    states, _ = classify(prds, runtime, shared_paths(ctx), ctx.user, legacy_below(ctx))
    facts = {name: [] for name, _ in BRIEF_CAPS}

    def add(block, key, label, text):
        facts[block].append((key, labelled(label, text)))

    if wave["held_all"]:
        add("attention", "held_all", "NEEDS HUMAN",
            "everything is held after a weekly limit: /wave release --all")
    elif limit_active(wave):
        until = usage.iso(wave["limit_until"])
        add("attention", "limit:%s" % until, "LIMIT", "nothing launches before %s" % until)
    hold = wave["budget_hold"]
    since = usage.parse_ts(hold["ts"]) if hold else None
    if since and time.time() - since < WINDOW_HOURS * 3600:
        add("attention", "budget:%s" % hold["ts"], "BUDGET",
            "launches were held at %s: %s" % (hold["ts"][11:16], hold.get("reason")))

    for num, rt in sorted(in_flight(runtime).items()):
        ev, item = rt["launch"], prds.get(num)
        name = "%03d %s" % (num, title(item))
        if rt["needs_human"]:
            add("attention", "nh:%d:%s" % (num, rt["needs_human"].get("ts")), "NEEDS HUMAN",
                "%s - %s (inbox %03d)" % (name, rt["needs_human"].get("reason"), num))
        elif rt["review"]:
            rev_ev = rt["review"]
            add("running", "review:%d:%s" % (num, rev_ev.get("session")), "REVIEW",
                "%s - round %s, %s/%s" % (name, rev_ev.get("round"), rev_ev.get("model"),
                                          rev_ev.get("effort")))
        elif rt["stalled"]:
            label, todo = stall_kind(ctx, num, item, rt, wave)
            add("attention", "stalled:%d:%s:%s" % (num, ev.get("session"), label), label,
                "%s - %s" % (name, todo))
        else:
            at = usage.parse_ts(ev.get("ts"))
            add("running", "run:%d:%s" % (num, ev.get("session")), "RUNNING",
                "%s - %d min, %s/%s" % (name, (time.time() - at) // 60 if at else 0,
                                        ev.get("model"), ev.get("effort")))
    for num in cleanup_due(runtime):  # these keep the pool open
        add("running", "cleanup:%d:%s" % (num, runtime[num]["launch"].get("session")),
            "CLEANUP", "%s - %s" % ("%03d %s" % (num, title(prds.get(num))), CLEANUP_WAITS))
    for num in sorted(prds):
        state, name = states[num], "%03d %s" % (num, title(prds[num]))
        if state == "eligible":
            add("next", "next:%d" % num, "NEXT", name)
        elif state.startswith("blocked: "):
            add("blocked", "blocked:%d:%s" % (num, state), "BLOCKED",
                "%s - %s" % (name, state[len("blocked: "):]))
        elif state == "held":
            why = runtime[num].get("held_reason") or "by hand"
            if why.startswith("launch failed"):
                add("attention", "held:%d:%s" % (num, why), "NEEDS HUMAN",
                    "%03d fix, then /wave release %d - %s" % (num, num, why))
            else:
                add("held", "held:%d" % num, "HELD", name)

    unread = {f.name for f in list_inbox(ctx, new=True)}
    for path in list_inbox(ctx, new=not new):
        text = path.read_text(encoding="utf-8")
        if "NEEDS HUMAN" in text.split("\n", 1)[0]:
            continue  # shown under attention while it lasts
        body = section(text, "## Closure") or ""
        first = next((l.strip().lstrip("-* ") for l in body.splitlines() if l.strip()), "")
        add("landed", "landed:%s" % path.stem, "LANDED", "%s %s" % (path.stem, first))
    for num, line, done in owner_questions(ctx, prds, runtime):
        if new or not done or "%03d.md" % num in unread:
            add("question", "q:%d:%s" % (num, line), "QUESTION",
                "%03d %s" % (num, line.strip().lstrip("-* ")))
    return facts


def brief_screen(ctx):
    facts = brief_facts(ctx, new=False)
    out = ["wave: %d running, %d need attention, %d next, %d blocked; last tick %s"
           % (len(facts["running"]), len(facts["attention"]), len(facts["next"]),
              len(facts["blocked"]), last_tick(ctx))]
    for block, cap in BRIEF_CAPS:
        lines = [line for _, line in facts[block]]
        if len(lines) > cap and cap == 1:
            label = lines[0].split()[0]
            lines = [labelled(label, ", ".join(l[9:] for l in lines))]
        elif len(lines) > cap:
            lines = lines[:cap - 1] + ["         +%d more %s" % (len(lines) - cap + 1, block)]
        out += lines
    budget = budget_state(ctx)
    if budget:
        out.append(budget_line(budget))
    else:
        window, week = usage.window_spend(projects(ctx), WINDOW_HOURS)
        out.append("spend: $%.2f in %d hours, $%.2f in 7 days (no budget set)"
                   % (window, WINDOW_HOURS, week))
    return out


def brief_changes(ctx):
    """Lines of facts not shown by the previous `brief --new`; only those shown are marked."""
    facts = brief_facts(ctx, new=True)
    current = [fact for block, _ in BRIEF_CAPS for fact in facts[block]]
    cursor = ctx.path("brief-cursor.json")
    try:
        seen = set(json.loads(cursor.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        seen = set()
    fresh = [(key, line) for key, line in current if key not in seen]
    shown = fresh if len(fresh) <= BRIEF_LINES else fresh[:BRIEF_LINES - 1]
    keep = (seen & {key for key, _ in current}) | {key for key, _ in shown}
    ctx.state.mkdir(parents=True, exist_ok=True)
    cursor.write_text(json.dumps(sorted(keep)), encoding="utf-8")
    out = [line for _, line in shown]
    if len(fresh) > len(shown):
        out.append("+%d more: run brief --new again" % (len(fresh) - len(shown)))
    return out


def cmd_brief(ctx, args):
    for line in brief_changes(ctx) if args.new else brief_screen(ctx):
        print(line)
    return 0


# ---------------------------------------------------------------- schedule

def last_tick(ctx):
    try:
        at = ctx.path("last-tick").stat().st_mtime
    except OSError:
        return "never"
    return "%d min ago" % ((time.time() - at) // 60)


def timezone_name():
    zone = os.environ.get("TZ", "").lstrip(":")
    if "/" in zone and not zone.startswith("/"):
        return zone
    real = os.path.realpath("/etc/localtime")
    return real.split("zoneinfo/", 1)[1] if "zoneinfo/" in real else "UTC"


def cron_expr(every_s):
    minutes = max(1, int(math.ceil(every_s / 60.0)))
    if minutes > 59:
        raise WaveError("every %d s: this scheduler takes at most 59 minutes" % every_s)
    return "*/%d * * * *" % minutes


def write_tick_script(ctx):
    """The one thing every scheduler runs. PATH is the installer's: schedulers have little."""
    if not (ctx.main / CONFIG_PATH).is_file():
        raise WaveError("no %s in the main checkout %s, where the scheduled tick runs"
                        % (CONFIG_PATH, ctx.main))
    local = "tools/pa/wave.py"
    script = local if (ctx.main / local).is_file() else str(Path(__file__).resolve())
    path = ctx.path("schedule", "tick.sh")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/bash\nexport PATH=%s\nunset %s\ncd %s || exit 1\n"
                    "exec python3 %s tick --scheduled\n"
                    % (shlex.quote(os.environ.get("PATH", os.defpath)), " ".join(SESSION_ENV),
                       shlex.quote(str(ctx.main)), shlex.quote(script)), encoding="utf-8")
    return path


class FakeSchedule(object):
    name = "fake"

    def __init__(self, ctx):
        self.file = ctx.path("schedule", "fake")

    def available(self):
        return True

    def installed(self):
        return str(self.file) if self.file.exists() else None

    def install(self, script, every_s):
        self.file.write_text("%d\n" % every_s)

    def remove(self):
        if self.file.exists():
            self.file.unlink()


class BbSchedule(object):
    """A bb script automation: no model runs, so a tick costs nothing."""

    name = "bb"

    def __init__(self, ctx):
        self.ctx = ctx
        self.bb = BbLauncher(ctx)
        self.label = "pa-wave %s" % ctx.main.name
        self.project = None

    def available(self):
        """bb is here and knows this repository; raises when bb cannot be asked."""
        if not shutil.which(self.bb.bb):
            return False
        self.project = self.bb.project()
        return self.project is not None

    def call(self, *args):
        rc, out, err = self.bb.call("automation", *(args + ("--project", self.project, "--json")))
        if rc != 0:
            raise WaveError("bb automation %s failed: %s" % (args[0], (out + err).strip()[:300]))
        return out

    def ids(self):
        return [row.get("id") for row in load_list(self.call("list"), "automations")
                if row.get("name") == self.label]

    def installed(self):
        ids = self.ids()
        return "automation '%s' (%s)" % (self.label, ", ".join(ids)) if ids else None

    def install(self, script, every_s):
        expr = cron_expr(every_s)
        self.remove()
        self.call("create", "--name", self.label, "--cron", expr, "--timezone", timezone_name(),
                  "--script-file", str(script), "--interpreter", "bash",
                  "--working-directory", str(self.ctx.main), "--timeout", "900000")

    def remove(self):
        for aid in self.ids():
            self.call("delete", aid, "--yes")


class LaunchdSchedule(object):
    name = "launchd"

    def __init__(self, ctx):
        self.ctx = ctx
        self.label = "com.poweragents.wave." + re.sub(r"[^A-Za-z0-9._-]", "-", ctx.main.name)
        self.plist = Path.home() / "Library" / "LaunchAgents" / (self.label + ".plist")

    def available(self):
        return sys.platform == "darwin" and bool(shutil.which("launchctl"))

    def owner(self):
        """The repository the plist ticks, or None without one."""
        if not self.plist.is_file():
            return None
        try:
            with open(str(self.plist), "rb") as fh:
                return plistlib.load(fh).get("WorkingDirectory")
        except Exception:  # plistlib raises several unrelated types
            return "an unreadable plist"

    def installed(self):
        owner = self.owner()
        if owner == str(self.ctx.main):
            return str(self.plist)
        if owner is None and self.loaded():
            return "%s (loaded, its plist is gone)" % self.target()
        return None

    def target(self):
        return "gui/%d/%s" % (os.getuid(), self.label)

    def loaded(self):
        """launchd still holds this repository's job with no plist left (a bootout failed
        after the plist went): it stays removable by its label. Its arguments name this
        repository's tick script, which tells it from a namesake's job."""
        rc, out = run(["launchctl", "print", self.target()], self.ctx.main)
        return rc == 0 and str(self.ctx.path("schedule", "tick.sh")) in out

    def launchctl(self, verb):
        return run(["launchctl", verb, "gui/%d" % os.getuid(), str(self.plist)], self.ctx.main)

    def install(self, script, every_s):
        owner = self.owner()
        if owner not in (None, str(self.ctx.main)):
            raise WaveError("%s belongs to %s (same directory name)" % (self.plist, owner))
        self.remove()
        self.plist.parent.mkdir(parents=True, exist_ok=True)
        log = str(script.parent / "tick.log")
        with open(str(self.plist), "wb") as fh:
            plistlib.dump({"Label": self.label, "ProgramArguments": ["/bin/bash", str(script)],
                           "StartInterval": every_s, "WorkingDirectory": str(self.ctx.main),
                           "StandardOutPath": log, "StandardErrorPath": log,
                           "AbandonProcessGroup": True}, fh)
        rc, out = self.launchctl("bootstrap")
        if rc != 0:  # a bootout still in progress refuses the first try
            time.sleep(1)
            rc, out = self.launchctl("bootstrap")
        if rc != 0:
            self.plist.unlink()
            raise WaveError("launchctl bootstrap failed: %s" % out.strip()[:300])

    def remove(self):
        if self.installed():
            # the plist first: a bootout stops the job, and with it a tick removing its own
            # schedule at the end of a pool; without the plist launchd never loads it again
            if self.plist.is_file():
                self.plist.unlink()
            target = self.target()
            rc, out = run(["launchctl", "bootout", target], self.ctx.main)
            if rc != 0 and run(["launchctl", "print", target], self.ctx.main)[0] == 0:
                raise WaveError("launchctl bootout %s failed, the job is still loaded: %s"
                                % (target, out.strip()[:200]))


class CronSchedule(object):
    name = "cron"

    def __init__(self, ctx):
        self.tag = "# pa-wave:%s" % ctx.main

    def available(self):
        return bool(shutil.which("crontab"))

    def crontab(self, arg, text=None):
        try:
            return subprocess.run(["crontab", arg], input=text, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, universal_newlines=True)
        except OSError as exc:
            raise WaveError("crontab: %s" % exc)

    def lines(self):
        proc = self.crontab("-l")
        if proc.returncode == 0:
            return proc.stdout.splitlines()
        if "no crontab" in proc.stderr.lower():
            return []
        # writing now would replace a crontab that could not be read
        raise WaveError("crontab -l failed, nothing changed: %s" % proc.stderr.strip()[:200])

    def write(self, lines):
        proc = self.crontab("-", "".join(line + "\n" for line in lines))
        if proc.returncode != 0:
            raise WaveError("crontab - failed: %s" % proc.stderr.strip()[:200])

    def mine(self, line):
        return line.rstrip().endswith(" " + self.tag)

    def installed(self):
        return "crontab line %s" % self.tag if any(map(self.mine, self.lines())) else None

    def install(self, script, every_s):
        line = "%s /bin/bash %s >> %s 2>&1 %s" % (
            cron_expr(every_s), shlex.quote(str(script)),
            shlex.quote(str(script.parent / "tick.log")), self.tag)
        self.write([l for l in self.lines() if not self.mine(l)] + [line])

    def remove(self):
        lines = self.lines()
        keep = [l for l in lines if not self.mine(l)]
        if keep != lines:
            self.write(keep)


SCHEDULES = (BbSchedule, LaunchdSchedule, CronSchedule)  # in the order of preference


def schedules(ctx):
    """(usable adapters in order, why others could not be checked)."""
    forced = os.environ.get("PA_SCHEDULE_ADAPTER")
    if forced:
        kind = {c.name: c for c in SCHEDULES + (FakeSchedule,)}.get(forced)
        if not kind:
            raise WaveError("unknown PA_SCHEDULE_ADAPTER %r" % forced)
        adapter = kind(ctx)
        if forced == "bb" and not adapter.available():
            raise WaveError("this repository is not a bb project")
        return [adapter], []
    found, broken = [], []
    for kind in SCHEDULES:
        adapter = kind(ctx)
        try:
            if adapter.available():
                found.append(adapter)
        except WaveError as exc:
            broken.append("%s: %s" % (adapter.name, exc))
    return found, broken


def install_schedule(ctx, every=None, adapters=None):
    if adapters is None:
        adapters, broken = schedules(ctx)
        if broken:  # a fallback now could end in two schedules
            raise WaveError("cannot check %s; nothing installed" % "; ".join(broken))
    if not adapters:
        raise WaveError("no scheduler found (bb project, launchd or crontab)")
    configured = (ctx.cfg.get("schedule") or {}).get("every_s", 120)
    every = int(every if every is not None else configured)
    if every < 1:
        raise WaveError("--every must be a positive number of seconds")
    chosen, script = adapters[0], write_tick_script(ctx)
    for other in adapters[1:]:
        try:
            other.remove()
        except (WaveError, OSError) as exc:
            warn("%s: %s" % (other.name, exc))
    chosen.install(script, every)
    period = "%d s" % every if chosen.name in ("launchd", "fake") \
        else "%d min" % math.ceil(every / 60.0)
    print("schedule: installed with %s, tick every %s" % (chosen.name, period))


def remove_schedules(ctx):
    """Every installed schedule of this repository: (names removed, names not removed)."""
    adapters, broken = schedules(ctx)
    for why in broken:
        warn("cannot check %s" % why)
    removed, failed = [], [why.split(":")[0] for why in broken]
    for adapter in adapters:
        try:
            if adapter.installed():
                adapter.remove()
                removed.append(adapter.name)
        except (WaveError, OSError) as exc:
            warn("%s: %s" % (adapter.name, exc))
            failed.append(adapter.name)
    return removed, failed


def cmd_schedule(ctx, args):
    adapters, broken = schedules(ctx)
    for why in broken:
        warn("cannot check %s" % why)
    if args.action == "install":
        if broken:  # a fallback now could end in two schedules
            return 2
        install_schedule(ctx, args.every, adapters)
        return 0
    found = []
    for adapter in adapters:
        try:
            detail = adapter.installed()
            if detail and args.action == "remove":
                adapter.remove()
        except (WaveError, OSError) as exc:
            warn("%s: %s" % (adapter.name, exc))
            broken.append(adapter.name)
            continue
        if detail:
            found.append((adapter.name, detail))
    if args.action == "status":
        text = "; ".join("%s - %s" % pair for pair in found) or "not installed"
        print("schedule: %s; last tick: %s" % (text, last_tick(ctx)))
        return 0
    removed = ", ".join(name for name, _ in found)
    if not broken and schedule_left(read_events(ctx)):
        append_event(ctx, GLOBAL, "note", schedule="removed")
    print("schedule: %s" % ("removed from %s" % removed if found else "not installed"))
    return 2 if broken else 0


def cmd_hold(ctx, args):
    append_event(ctx, args.id, "held", reason=args.reason or "by hand")
    print("held %03d" % args.id)
    return 0


def cmd_release(ctx, args):
    pool = pool_state(read_events(ctx))
    if args.all:
        append_event(ctx, GLOBAL, "released_all")
        print("released everything%s" % ("" if pool else "; no pool is running, so nothing "
                                          "launches before `wave.py start`"))
        return 0
    if args.id is None:
        raise WaveError("release needs an id or --all")
    append_event(ctx, args.id, "released")
    member = pool is not None and args.id in pool["ids"] and not pool["stopped"]
    print("released %03d%s" % (args.id, "" if member else
                               "; not in a running pool: it launches with the next "
                               "`wave.py start`"))
    return 0


def cmd_attach(ctx, args):
    tid = os.environ.get("BB_THREAD_ID", "").strip()
    if not tid:
        warn("BB_THREAD_ID is not set; run attach from the control thread")
        return 2
    ctx.state.mkdir(parents=True, exist_ok=True)
    ctx.path("control").write_text(tid + "\n")
    print("attached: %s is the control thread; %s" % (tid, "new sessions report to it"
          if ctx.cfg["notify"] == "parent" else "notify is none, sessions do not report"))
    return 0


def cmd_detach(ctx, args):
    tid = control_thread(ctx)
    if not tid:
        print("detached: no control thread was recorded")
        return 0
    ctx.path("control").unlink()
    pool = pool_state(read_events(ctx))
    if pool is not None and not pool["stopped"]:  # attach alone never starts it again
        append_event(ctx, GLOBAL, "pool_stopped", reason="detach")
    print("detached: %s is no longer the control thread%s"
          % (tid, "; the pool is stopped, running work lands" if pool else ""))
    return 0


def cmd_events(ctx, args):
    path = ctx.path("events.jsonl")
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    read_events(ctx)  # warn about corrupt lines
    for line in lines[-args.tail:] if args.tail else lines:
        print(line)
    return 0


# ---------------------------------------------------------------- claim, day branch, promote

def cmd_claim(ctx, args):
    if claim_strategy(ctx) == "none":
        print("claim.strategy is none: nothing to claim")
        return 0
    fetch_target(ctx)
    item = load_prds(ctx).get(args.id)
    if not item:
        raise WaveError("no PRD %03d on %s" % (args.id, ctx.target_ref))
    return 0 if claim(ctx, args.id, item) else 1


def ensure_ignored(ctx, rel):
    """Keep a personal file out of git without touching a tracked .gitignore."""
    if git(ctx.main, "check-ignore", "-q", rel)[0] == 0:
        return
    exclude = ctx.common / "info" / "exclude"
    exclude.parent.mkdir(parents=True, exist_ok=True)
    text = exclude.read_text(encoding="utf-8") if exclude.exists() else ""
    if text and not text.endswith("\n"):
        text += "\n"
    exclude.write_text(text + "/%s\n" % rel, encoding="utf-8")


def promote_source(ctx, name):
    """Local ref of `name`, else its remote-tracking ref, else None."""
    for ref in ("refs/heads/%s" % name, "refs/remotes/origin/%s" % name):
        if rev(ctx, ref):
            return ref
    return None


def cmd_branch(ctx, args):
    name = args.name or "day/%s" % datetime.date.today().isoformat()
    to = ctx.cfg["promote"].get("to") or "main"
    if branch_exists(ctx, name):
        print("branch %s exists; using it" % name)
    else:
        src = promote_source(ctx, to)
        if not src:
            raise WaveError("promote.to %s does not exist here or on origin" % to)
        git_out(ctx.main, "branch", "--no-track", name, src)
        print("created %s from %s" % (name, to))
    local = ctx.main / LOCAL_CONFIG
    data = read_config(local, LOCAL_CONFIG) if local.is_file() else {}
    landing = data.get("landing") if isinstance(data.get("landing"), dict) else {}
    landing["target"] = name
    data["landing"] = landing
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    ensure_ignored(ctx, LOCAL_CONFIG)
    print("landing target is now %s (in %s, not shared)" % (name, LOCAL_CONFIG))
    if ctx.mode == "ff" and git(ctx.main, "branch", "--show-current")[1].strip() != name:
        print("mode ff lands in the main checkout: git switch %s there" % name)
    if ctx.mode == "pr" and not rev(ctx, "refs/remotes/origin/%s" % name):
        print("mode pr opens pull requests against it: git push -u origin %s" % name)
    return 0


def tagged_commits(ctx, base, tip):
    """[(sha, subject, PRD id or None)] of base..tip in landing order, merges left out; the
    id comes from the `(PRD-N)` tag, else from the journal."""
    out = git_out(ctx.main, "log", "--reverse", "--no-merges", "--format=%H%x1f%s",
                  "%s..%s" % (base, tip))
    owners = trace.owner_map(ctx.common)
    rows = []
    for line in out.splitlines():
        sha, _, subject = line.partition("\x1f")
        m = TAG.search(subject)
        rows.append((sha, subject, int(m.group(1)) if m else owners.get(sha)))
    return rows


def deliver(ctx, mode, branch, to, title, body, src=None):
    """ff: fast-forward `to` to `src` (default: local `branch`); pr: push `branch` unless
    `src` is its remote-tracking ref already, and open a pull request."""
    src = src or "refs/heads/%s" % branch
    if mode == "ff":
        why = ff_update(ctx, to, src)
        if why:
            raise WaveError("%s not promoted: %s; to rebase the day branch: git rebase %s"
                            % (to, why, to))
        return "fast-forward of %s" % to
    if src != "refs/remotes/origin/%s" % branch:
        rc, out = git(ctx.main, "push", "-q", "origin", "%s:refs/heads/%s" % (src, branch))
        if rc != 0:
            raise WaveError("git push origin %s: %s" % (branch, last_line(out)))
    try:
        pr = forge_of(ctx).open_pr(branch, to, title, body)
    except forge.ForgeError as exc:
        raise WaveError("pull request %s -> %s: %s" % (branch, to, exc))
    return "pull request #%s" % pr["number"]


def cmd_promote(ctx, args):
    to = ctx.cfg["promote"].get("to") or "main"
    mode = ctx.cfg["promote"].get("mode") or "ff"
    if mode not in ("ff", "pr"):
        raise WaveError("promote.mode must be \"ff\" or \"pr\"")
    if to == ctx.target:
        raise WaveError("the landing target is %s itself: nothing to promote" % to)
    to_ref = ("refs/heads/%s" % to) if mode == "ff" else promote_source(ctx, to)
    if not to_ref or not rev(ctx, to_ref):
        raise WaveError("promote.to %s: no %s branch" % (to, "local" if mode == "ff" else ""))
    if args.all:
        fetch_target(ctx)
        rows = tagged_commits(ctx, to_ref, ctx.target_ref)
        if not rows:
            print("nothing to promote: %s has nothing that %s lacks" % (ctx.target_ref, to))
            return 0
        ids = sorted(set(r[2] for r in rows if r[2] is not None))
        how = deliver(ctx, mode, ctx.target, to, "promote %s to %s" % (ctx.target, to),
                      "\n".join("- %s" % r[1] for r in rows), src=ctx.target_ref)
        append_event(ctx, GLOBAL, "promoted", prds=ids, to=to, mode=mode, branch=ctx.target)
        print("promoted %s to %s: %d commits, %s" % (ctx.target, to, len(rows), how))
        return 0
    return promote_prds(ctx, sorted(set(args.prd)), to, to_ref, mode)


def promote_prds(ctx, ids, to, to_ref, mode):
    here, there = load_prds(ctx), load_prds(ctx, to_ref)
    for num in ids:
        if num not in here:
            raise WaveError("no PRD %03d on %s" % (num, ctx.target))
    def shipped_there(n):
        if ctx.local:  # no ref holds a PRD: shipped here and its work reachable from `to`
            return landed(ctx, n, here.get(n), to_ref)
        return there.get(n, {}).get("fm", {}).get("status") == "shipped"

    unmet = ["PRD-%03d needs %s" % (num, ",".join(str(n) for n in missing))
             for num in ids
             for missing in [[n for n in as_list(here[num]["fm"].get("needs"))
                              if n not in ids and not shipped_there(n)]]
             if missing]
    if unmet:
        print("promote refused (needs neither included nor shipped on %s): %s"
              % (to, "; ".join(unmet)))
        return 1
    rows = tagged_commits(ctx, to_ref, ctx.target_ref)
    problems = []
    for num in ids:
        idx = [i for i, row in enumerate(rows) if row[2] == num]
        if not idx:
            problems.append("PRD-%03d has no commit tagged (PRD-%03d) or journalled on %s "
                            "that %s lacks" % (num, num, ctx.target, to))
            continue
        for sha, subject, tag in rows[idx[0]:idx[-1] + 1]:
            if tag is None:
                problems.append("untagged commit %s %r inside PRD-%03d's range"
                                % (sha[:10], subject, num))
    lost = []
    if ctx.local or ctx.public:  # the journal is the link: work it lost would be left out
        lost = ["PRD-%03d's journalled commit %s %r is not on %s and no journalled commit "
                "of the same patch is" % (num, row["sha"][:10], row.get("subject", ""),
                                          ctx.target)
                for num in ids
                for row in trace.lost_rows(ctx.main, num, [ctx.target_ref, to_ref])]
    if problems or lost:
        print("promote stopped:\n  " + "\n  ".join(problems + lost))
        if lost:
            print("after a rebase or an amend, journal the rewritten commits again: python3 "
                  "tools/pa/trace.py rejournal --range %s..%s (then promote again)"
                  % (to, ctx.target))
            print("a row whose work is gone, or replaced by a commit you recorded, is "
                  "acknowledged with:")
            for num in ids:
                for row in trace.lost_rows(ctx.main, num, [ctx.target_ref, to_ref]):
                    print("  python3 tools/pa/trace.py supersede --prd %d --sha %s"
                          % (num, row["sha"]))
        if problems:
            print("a commit that belongs to a PRD gets its link with: python3 tools/pa/trace.py "
                  "record --prd N --range A..B --landed (then promote again)")
        return 1
    picks = [row for row in rows if row[2] in ids]
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    branch = "promote/%s" % stamp if ctx.public else \
        "promote/%s-%s" % (stamp, "-".join("%03d" % n for n in ids))
    root = ctx.main / ctx.cfg["worktree"].get("dir", ".claude/worktrees")
    root.mkdir(parents=True, exist_ok=True)
    wt = root / ("promote-%s" % stamp)
    git_out(ctx.main, "worktree", "add", "-q", "--no-track", "-b", branch, str(wt), to_ref)
    for sha, subject, num in picks:
        rc, out = git(wt, "cherry-pick", "--no-commit", sha)
        path = here[num]["path"]  # whole from the target: it may have been authored there
        if not ctx.local and show(ctx, ctx.target_ref, path) is not None:
            git_out(wt, "checkout", ctx.target_ref, "--", path)
        conflicts = git_out(wt, "diff", "--name-only", "--diff-filter=U").split()
        if conflicts or (rc != 0 and git(wt, "diff", "--cached", "--quiet")[0] == 0):
            print("promote stopped: cherry-pick of %s %r conflicts in %s\n"
                  "conflicting PRDs: PRD-%03d\nbranch %s left for you in %s"
                  % (sha[:10], subject, ", ".join(conflicts) or last_line(out), num, branch, wt))
            return 1
        if git(wt, "diff", "--cached", "--quiet")[0] == 0:
            continue  # only the PRD file, already taken whole
        git_out(wt, "commit", "-q", "-C", sha)
        trace.record(ctx.common, num, [git_out(wt, "rev-parse", "HEAD").strip()], "promote")
    for num in ids:
        rc, out = run([sys.executable, str(PRD_SCRIPT), "verify", here[num]["path"]], wt)
        if rc != 0:
            print("promote stopped: PRD-%03d checks red on %s: %s\nbranch %s left in %s"
                  % (num, branch, clip(out, 200), branch, wt))
            return 1
    names = ", ".join("PRD-%03d" % n for n in ids)
    if ctx.public:  # no PRD name on the forge: the PRDs' own titles, an empty body
        title = "; ".join(forge.pr_text(here[n]["path"], True)[0] for n in ids)[:200] \
            if ctx.local else "promote %d change(s) to %s" % (len(picks), to)
        body = ""
    else:
        title, body = "promote %s to %s" % (names, to), "\n".join("- %s" % r[1] for r in picks)
    try:
        how = deliver(ctx, mode, branch, to, title, body)
    except WaveError as exc:
        print("promote stopped: %s\nbranch %s left in %s" % (exc, branch, wt))
        return 1
    git(ctx.main, "worktree", "remove", str(wt))
    tip = rev(ctx, "refs/heads/%s" % branch)
    if mode == "ff" and tip and rev(ctx, "refs/heads/%s" % to) == tip:
        git(ctx.main, "update-ref", "-d", "refs/heads/%s" % branch, tip)  # all of it is on `to`
    append_event(ctx, GLOBAL, "promoted", prds=ids, to=to, mode=mode, branch=branch)
    print("promoted %s to %s: %d commits, %s" % (names, to, len(picks), how))
    print("%s keeps its own history; to rebase it: git rebase %s, then journal the rewritten "
          "commits again: python3 tools/pa/trace.py rejournal --range %s..%s"
          % (ctx.target, to, to, ctx.target))
    return 0


# ---------------------------------------------------------------- profile check

def first_request_tokens(wt, model):
    """Prompt tokens (input + cache read + cache write) of one headless session's first request."""
    claude = shutil.which("claude")
    if not claude:
        raise WaveError("claude is not on PATH")
    env = {k: v for k, v in os.environ.items() if k not in SESSION_ENV}
    try:
        proc = subprocess.run(
            [claude, "-p", PING, "--model", model, "--output-format", "stream-json", "--verbose"],
            cwd=str(wt), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, universal_newlines=True, timeout=300)
    except subprocess.TimeoutExpired:
        raise WaveError("claude did not answer in 300 s")
    for line in proc.stdout.splitlines():
        event = parse_json(line)
        if isinstance(event, dict) and event.get("type") == "assistant":
            usage = (event.get("message") or {}).get("usage") or {}
            total = sum(usage.get(key) or 0 for key in
                        ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
            if proc.returncode == 0 and total:
                return total
    raise WaveError("claude exit %d, no usable first request: %s"
                    % (proc.returncode, (proc.stderr or proc.stdout).strip()[-300:]))


def cmd_profile_check(ctx, args):
    """Measure in a throwaway worktree prepared as at launch, beside the real ones."""
    build_settings(ctx, args.profile)  # fail before any paid request
    root = ctx.main / ctx.cfg["worktree"].get("dir", ".claude/worktrees")
    root.mkdir(parents=True, exist_ok=True)
    wt = Path(tempfile.mkdtemp(prefix="profile-check-", dir=str(root)))
    model = ctx.cfg["models"].get(args.model, args.model)
    try:
        git_out(ctx.main, "worktree", "add", "--detach", str(wt), ctx.target_ref)
        prepare_worktree(ctx, wt)
        plain = first_request_tokens(wt, model)
        write_settings(ctx, wt, args.profile)
        trimmed = first_request_tokens(wt, model)
        print("%s %d" % (args.profile, trimmed))
        print("none %d" % plain)
    finally:
        drop_settings(wt)
        git(ctx.main, "worktree", "remove", str(wt))
        if wt.exists():
            try:
                wt.rmdir()  # empty when `worktree add` never succeeded
            except OSError:
                warn("temporary worktree left in place: %s" % wt)
    return 0


# ---------------------------------------------------------------- main

def main(argv=None):
    parser = argparse.ArgumentParser(prog="wave.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command")
    sub.required = True
    p = sub.add_parser("tick")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--scheduled", action="store_true",
                   help="run by the schedule: with no pool to serve, it removes itself")
    p.set_defaults(func=cmd_tick)
    p = sub.add_parser("start")
    p.add_argument("--control", help="the control thread's name outside bb")
    p.set_defaults(func=cmd_start)
    p = sub.add_parser("stop")
    p.add_argument("--hard", action="store_true")
    p.set_defaults(func=cmd_stop)
    sub.add_parser("status").set_defaults(func=cmd_status)
    p = sub.add_parser("route")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_route)
    p = sub.add_parser("relaunch")
    p.add_argument("id", type=int)
    p.add_argument("--escalate", action="store_true")
    p.add_argument("--accept-prd-changes", action="store_true",
                   help="trace local: the live PRD replaces the launch snapshot")
    p.add_argument("--control", help="with no pool running: the control thread outside bb")
    p.set_defaults(func=cmd_relaunch)
    p = sub.add_parser("inbox")
    p.add_argument("--new", action="store_true")
    p.set_defaults(func=cmd_inbox)
    sub.add_parser("questions").set_defaults(func=cmd_questions)
    for name, func in (("hold", cmd_hold), ("release", cmd_release)):
        p = sub.add_parser(name)
        p.add_argument("id", type=int, nargs="?" if name == "release" else None)
        if name == "hold":
            p.add_argument("--reason")
        else:
            p.add_argument("--all", action="store_true")
        p.set_defaults(func=func)
    sub.add_parser("attach").set_defaults(func=cmd_attach)
    sub.add_parser("detach").set_defaults(func=cmd_detach)
    p = sub.add_parser("brief")
    p.add_argument("--new", action="store_true")
    p.set_defaults(func=cmd_brief)
    p = sub.add_parser("schedule")
    p.add_argument("action", choices=("install", "remove", "status"))
    p.add_argument("--every", type=int)
    p.set_defaults(func=cmd_schedule)
    p = sub.add_parser("events")
    p.add_argument("--tail", type=int, default=0)
    p.set_defaults(func=cmd_events)
    p = sub.add_parser("profile-check")
    p.add_argument("--profile", default="lean")
    p.add_argument("--model", default="sonnet")
    p.set_defaults(func=cmd_profile_check)
    p = sub.add_parser("claim")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_claim)
    p = sub.add_parser("branch")
    p.add_argument("action", choices=("start",))
    p.add_argument("name", nargs="?")
    p.set_defaults(func=cmd_branch)
    p = sub.add_parser("promote")
    which = p.add_mutually_exclusive_group(required=True)
    which.add_argument("--all", action="store_true")
    which.add_argument("--prd", type=int, nargs="+")
    p.set_defaults(func=cmd_promote)
    args = parser.parse_args(argv)
    try:
        ctx = Ctx(Path.cwd())
        return args.func(ctx, args)
    except WaveError as exc:
        warn(str(exc))
        return 2


if __name__ == "__main__":
    sys.exit(main())
