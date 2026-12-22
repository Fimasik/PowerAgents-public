#!/usr/bin/env python3
"""Usage journal: spend per window, session, PRD and command, from Claude Code transcripts.

Source: ~/.claude/projects/**/*.jsonl, sub-agent transcripts (subagents/) included;
--projects-dir or $PA_PROJECTS_DIR overrides. A request is one assistant message id
(counted once however many lines repeat it); its cost is its token counts times the
price table tools/pa/prices.json (longest model-id prefix wins; a version
newer than the table is priced as the newest one of its family, with a warning). A
model of a family missing from the table is counted in tokens and flagged `unpriced`, never priced as zero.

Subcommands:
  window [--hours 5]              spend in the last N hours and the last 7 days, by model
  sessions [--since 24h]          one row per session
  session ID [--first-request] [--resume-cost]
                                  requests, peak context, cost; --resume-cost: the next
                                  request with a warm and a cold cache, a fresh start, age
  by-prd [--events PATH]          sessions joined to PRDs through wave.py launch events
  by-command [--since 30d]        main-session spend by the slash command that started the
                                  turn, plus the sub-agents dispatched during it
  limits                          usage-limit hits with their reset time and the window spend
Common: --json, --now ISO (for reproducible windows), --projects-dir DIR.

Stdlib only, Python >= 3.9. Standalone: copied into other projects as tools/pa/usage.py.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

PRICES = Path(__file__).resolve().parent / "prices.json"
UTC = datetime.timezone.utc
WEEK_S = 7 * 24 * 3600
FIVE_HOURS_S = 5 * 3600
SYNTHETIC = "<synthetic>"
# The wording of the limit message is not a documented interface: this is the one
# place that knows it. Structured fields (resetsAt, rateLimitType) are read first.
LIMIT_PATTERN = re.compile(
    r"hit your (?P<kind>[\w -]*?)\s*limit\s*\W*\s*resets\s+(?P<when>[^()]+?)\s*"
    r"(?:\((?P<tz>[^)]+)\))?\s*$", re.I)
LIMIT_WORD = re.compile(r"limit", re.I)
NO_COMMAND = "(none)"
# claude-<family>-<major>[-<minor>]; an 8-digit release date is not a minor version
MODEL_ID = re.compile(r"claude-([a-z]+)-(\d{1,2})(?!\d)(?:-(\d{1,2})(?!\d))?")
_estimated = set()  # models already warned about in this run
# user records that continue the running turn instead of starting a new one
NOT_A_TURN = ("<task-notification>", "<local-command-stdout>", "<local-command-caveat>",
              "[bb system", "[bb message from thread", "[Request interrupted")


def warn(msg):
    print("usage: %s" % msg, file=sys.stderr)


# ---------------------------------------------------------------- time

def parse_ts(text):
    """Epoch seconds of an ISO timestamp ('Z' or an offset; naive = local), or None."""
    if not text:
        return None
    text = str(text).strip().replace("Z", "+00:00")
    text = re.sub(r"(\.\d+)", lambda m: (m.group(1) + "000000")[:7], text, count=1)
    try:
        dt = datetime.datetime.fromisoformat(text)
    except ValueError:
        return None
    return dt.timestamp()


def iso(epoch):
    return datetime.datetime.fromtimestamp(epoch, UTC).isoformat(timespec="seconds")


def duration(text):
    """'24h', '30d', '90m', '3600' -> seconds."""
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*([smhd]?)\s*$", str(text))
    if not m:
        raise argparse.ArgumentTypeError("not a duration: %r (use 90m, 24h, 30d)" % text)
    return float(m.group(1)) * {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}[m.group(2)]


# ---------------------------------------------------------------- prices

def load_prices(path=PRICES):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["models"]


def model_version(model):
    """('opus', (5, 6)) of 'claude-opus-5-6[-date]', or None for another shape."""
    m = MODEL_ID.match(str(model))
    return (m.group(1), (int(m.group(2)), int(m.group(3) or 0))) if m else None


def price_of(model, prices):
    """Longest-prefix row; a version newer than its whole family takes the newest row."""
    parsed = model_version(model)
    if parsed:
        family, version = parsed
        known = [(v[1], key) for key in prices for v in [model_version(key)]
                 if v and v[0] == family]
        if known and version > max(known)[0]:
            newest = max(known)[1]
            if model not in _estimated:
                _estimated.add(model)
                warn("%s is not in prices.json, priced as %s; add its row" % (model, newest))
            return prices[newest]
    best = None
    for key in prices:
        if str(model).startswith(key) and (best is None or len(key) > len(best)):
            best = key
    return prices[best] if best else None


def request_cost(req, prices):
    """USD of one request, or None when its model is not in the table."""
    p = price_of(req["model"], prices)
    if p is None:
        return None
    return (req["input"] * p["input"] + req["output"] * p["output"]
            + req["cache_read"] * p["cache_read"] + req["cw5"] * p["cache_write_5m"]
            + req["cw1h"] * p["cache_write_1h"]) / 1e6


def prompt_tokens(req):
    return req["input"] + req["cache_read"] + req["cw5"] + req["cw1h"]


# ---------------------------------------------------------------- transcripts

def projects_dir(arg=None):
    return Path(arg or os.environ.get("PA_PROJECTS_DIR")
                or os.path.expanduser("~/.claude/projects"))


def text_of(message):
    content = (message or {}).get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text", "") for b in content
                         if isinstance(b, dict) and b.get("type") == "text")
    return ""


def is_prompt(rec):
    """A user turn typed by a person or a command (not a tool result, not meta)."""
    if rec.get("type") != "user" or rec.get("isMeta") or rec.get("isSidechain"):
        return False
    content = (rec.get("message") or {}).get("content")
    if isinstance(content, list):
        return any(isinstance(b, dict) and b.get("type") == "text" for b in content)
    return isinstance(content, str)


def command_of(text):
    m = re.search(r"<command-name>\s*(/?[^<\s]+)\s*</command-name>", text or "")
    if not m:
        return None
    name = m.group(1)
    return name if name.startswith("/") else "/" + name


def limit_info(rec, text):
    """{reset_at, kind} of a limit message, {} for an unrecognised limit-like one."""
    info = (rec.get("apiErrorParams") or {}).get("rate_limit_info") or rec.get("quotaLimits") or {}
    reset = info.get("resetsAt") if isinstance(info, dict) else None
    kind = info.get("rateLimitType") if isinstance(info, dict) else None
    m = LIMIT_PATTERN.search(text.strip())
    if reset is None and m:
        reset = reset_from_text(m.group("when"), m.group("tz"), parse_ts(rec.get("timestamp")))
    if not kind and m:
        words = m.group("kind").strip().lower()
        kind = "five_hour" if "5-hour" in words or "five" in words else (
            "weekly" if "week" in words else (words or "unknown"))
    if reset is None:
        return {}
    return {"reset_at": float(reset), "kind": kind or "unknown"}


def reset_from_text(when, tz, after):
    """First moment after `after` matching '2am', '4:30pm' or 'Dec 9, 3pm' in zone `tz`."""
    if after is None:
        return None
    zone = None
    if tz:
        try:
            from zoneinfo import ZoneInfo
            zone = ZoneInfo(tz.strip())
        except Exception:  # unknown zone or no tz database: local time
            zone = None
    base = datetime.datetime.fromtimestamp(after, zone) if zone else \
        datetime.datetime.fromtimestamp(after).astimezone()
    when = when.strip().lower().replace(" at ", " ").replace(",", " ")
    m = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)", when)
    if not m:
        return None
    hour = int(m.group(1)) % 12 + (12 if m.group(3) == "pm" else 0)
    minute = int(m.group(2) or 0)
    day = re.search(r"([a-z]{3})[a-z]*\s+(\d{1,2})\b", when[:m.start()])
    cand = base.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if day:
        try:
            month = datetime.datetime.strptime(day.group(1), "%b").month
            cand = cand.replace(month=month, day=int(day.group(2)))
        except ValueError:
            return None
        if cand.timestamp() <= after:
            cand = cand.replace(year=cand.year + 1)
        return cand.timestamp()
    while cand.timestamp() <= after:
        cand += datetime.timedelta(days=1)
    return cand.timestamp()


class Corpus(object):
    """Requests (deduplicated), prompts and endings of every transcript under a directory."""

    def __init__(self, root, since=None, prices=None):
        self.root = Path(root) if root is not None else None
        self.prices = prices if prices is not None else load_prices()
        self.requests = {}   # message id -> request
        self.prompts = {}    # session -> [(ts, command or None)]
        self.sessions = {}   # session -> {cwd, files}
        self.endings = []    # last assistant record of each main transcript
        self.limit_msgs = []  # every synthetic limit-like message
        self.skipped = 0
        if self.root is not None and self.root.is_dir():
            for path in sorted(self.root.rglob("*.jsonl")):
                try:
                    if since is not None and path.stat().st_mtime < since:
                        continue
                except OSError:
                    continue
                self.read(path)
        if self.skipped:
            warn("skipped %d corrupt line(s)" % self.skipped)

    def read(self, path):
        sub = "subagents" in path.parts
        last = None
        try:
            fh = open(str(path), encoding="utf-8", errors="replace")
        except OSError:
            return
        with fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    self.skipped += 1
                    continue
                if not isinstance(rec, dict):
                    self.skipped += 1
                    continue
                sid = rec.get("sessionId")
                if not sid:
                    continue
                meta = self.sessions.setdefault(sid, {"cwd": None, "files": set()})
                meta["files"].add(str(path))
                if rec.get("cwd") and not sub and meta["cwd"] is None:
                    meta["cwd"] = rec["cwd"]
                ts = parse_ts(rec.get("timestamp"))
                if is_prompt(rec) and not sub and ts is not None:
                    text = text_of(rec.get("message"))
                    if text.lstrip().startswith(NOT_A_TURN):
                        continue
                    self.prompts.setdefault(sid, []).append((ts, command_of(text)))
                if rec.get("type") != "assistant":
                    continue
                msg = rec.get("message") or {}
                if not sub:
                    last = (rec, path)
                if msg.get("model") == SYNTHETIC or rec.get("isApiErrorMessage"):
                    text = text_of(msg)
                    if LIMIT_WORD.search(text) or rec.get("error") == "rate_limit":
                        self.limit_msgs.append((rec, text, path, sub))
                    continue
                usage = msg.get("usage")
                if not isinstance(usage, dict) or ts is None:
                    continue
                self.requests[msg.get("id") or rec.get("requestId") or rec.get("uuid")] = \
                    make_request(rec, msg, usage, ts, sid, sub, self.prices)
        if last:
            self.endings.append(last)

    # queries
    def between(self, start=None, end=None):
        return [r for r in self.requests.values()
                if (start is None or r["ts"] >= start) and (end is None or r["ts"] <= end)]

    def of_session(self, sid):
        return sorted((r for r in self.requests.values() if r["session"] == sid),
                      key=lambda r: r["ts"])

    def command_at(self, sid, ts):
        current = NO_COMMAND
        for at, cmd in sorted(self.prompts.get(sid, [])):
            if at > ts:
                break
            current = cmd or NO_COMMAND
        return current


def make_request(rec, msg, usage, ts, sid, sub, prices):
    created = int(usage.get("cache_creation_input_tokens") or 0)
    split = usage.get("cache_creation") if isinstance(usage.get("cache_creation"), dict) else None
    cw1h = int((split or {}).get("ephemeral_1h_input_tokens") or 0)
    cw5 = int((split or {}).get("ephemeral_5m_input_tokens") or 0) if split else created
    if split and cw5 + cw1h < created:  # an incomplete split: the rest at the 5-minute price
        cw5 = created - cw1h
    req = {"ts": ts, "session": sid, "model": msg.get("model") or "?",
           "sidechain": bool(sub or rec.get("isSidechain")),
           "input": int(usage.get("input_tokens") or 0),
           "output": int(usage.get("output_tokens") or 0),
           "cache_read": int(usage.get("cache_read_input_tokens") or 0),
           "cw5": cw5, "cw1h": cw1h}
    req["usd"] = request_cost(req, prices)
    return req


# ---------------------------------------------------------------- aggregation

TOKEN_KEYS = ("input", "output", "cache_read", "cw5", "cw1h")


def totals(requests):
    out = {"usd": 0.0, "requests": 0, "unpriced": 0}
    for k in TOKEN_KEYS:
        out[k] = 0
    for r in requests:
        out["requests"] += 1
        for k in TOKEN_KEYS:
            out[k] += r[k]
        if r["usd"] is None:
            out["unpriced"] += 1
        else:
            out["usd"] += r["usd"]
    return out


def window(corpus, hours, now):
    start = now - hours * 3600
    reqs = corpus.between(start, now)
    by_model = {}
    for r in reqs:
        by_model.setdefault(r["model"], []).append(r)
    models = {}
    for model, rs in sorted(by_model.items()):
        t = totals(rs)
        unpriced = t["unpriced"] == t["requests"]
        models[model] = dict(t, usd=None if unpriced else round(t["usd"], 9),
                             unpriced=bool(t["unpriced"]))
    week = totals(corpus.between(now - WEEK_S, now))
    win = totals(reqs)
    return {"now": iso(now), "hours": hours, "window_usd": round(win["usd"], 9),
            "week_usd": round(week["usd"], 9), "requests": win["requests"],
            "unpriced_requests": win["unpriced"], "by_model": models}


def window_spend(root, hours=5, now=None):
    """(window USD, 7-day USD) - the call wave.py makes."""
    now = time.time() if now is None else now
    corpus = Corpus(root, since=now - WEEK_S)
    w = window(corpus, hours, now)
    return w["window_usd"], w["week_usd"]


def context_of(req):
    """What the next request of the session carries: this prompt plus this answer."""
    return prompt_tokens(req) + req["output"]


def session_report(corpus, sid, now):
    reqs = corpus.of_session(sid)
    if not reqs:
        return None
    main = [r for r in reqs if not r["sidechain"]] or reqs
    t = totals(reqs)
    first, last = main[0], main[-1]
    price = price_of(last["model"], corpus.prices)
    wrote_1h = any(r["cw1h"] for r in main)
    ctx = context_of(last)
    out = {"session": sid, "cwd": corpus.sessions.get(sid, {}).get("cwd"),
           "requests": t["requests"], "usd": round(t["usd"], 9), "unpriced": t["unpriced"],
           "peak_context": max(prompt_tokens(r) for r in main),
           "first_request": {"ts": iso(first["ts"]), "model": first["model"],
                             "prompt_tokens": prompt_tokens(first), "usd": first["usd"]},
           "last_context": ctx, "last_ts": iso(last["ts"]), "age_s": int(now - last["ts"])}
    if price:
        write = price["cache_write_1h"] if wrote_1h else price["cache_write_5m"]
        out["warm_usd"] = round(ctx * price["cache_read"] / 1e6, 9)
        out["cold_usd"] = round(ctx * write / 1e6, 9)
        out["fresh_usd"] = round(prompt_tokens(first) * write / 1e6, 9)
        out["cache_ttl_s"] = 3600 if wrote_1h else 300
    return out


def find_session(corpus, ref):
    if ref in corpus.sessions:
        return ref
    hits = [s for s in corpus.sessions if s.startswith(ref)]
    return hits[0] if len(hits) == 1 else None


def by_command(corpus, since, now):
    groups = {}
    for r in corpus.between(since, now):
        cmd = corpus.command_at(r["session"], r["ts"])
        groups.setdefault(cmd, []).append(r)
    out = {}
    for cmd, rs in sorted(groups.items()):
        t = totals(rs)
        out[cmd] = {"usd": round(t["usd"], 9), "requests": t["requests"],
                    "subagent_requests": len([r for r in rs if r["sidechain"]]),
                    "sessions": len(set(r["session"] for r in rs)), "unpriced": t["unpriced"]}
    return out


def same_path(a, b):
    if not a or not b:
        return False
    return a.rstrip("/") == b.rstrip("/") or os.path.realpath(a) == os.path.realpath(b)


def by_prd(corpus, events):
    worktrees = {}
    for ev in events:
        if ev.get("event") in ("launched", "relaunched") and ev.get("worktree"):
            worktrees.setdefault(int(ev["prd"]), set()).add(ev["worktree"])
    out = {}
    for num, paths in sorted(worktrees.items()):
        sids = sorted(s for s, meta in corpus.sessions.items()
                      if any(same_path(meta["cwd"], p) for p in paths))
        t = totals(r for s in sids for r in corpus.of_session(s))
        out[str(num)] = {"usd": round(t["usd"], 9), "requests": t["requests"],
                         "sessions": sids, "unpriced": t["unpriced"]}
    return out


def limits(corpus):
    hits, unrecognised = {}, []
    for rec, text, path, sub in corpus.limit_msgs:
        ts = parse_ts(rec.get("timestamp"))
        info = limit_info(rec, text)
        if not info:
            unrecognised.append({"session": rec.get("sessionId"), "ts": iso(ts) if ts else None,
                                 "text": text.strip()[:160], "file": str(path)})
            continue
        key = (info["reset_at"], info["kind"])
        hit = hits.setdefault(key, {"reset_at": iso(info["reset_at"]), "kind": info["kind"],
                                    "first_hit": ts, "sessions": set()})
        hit["sessions"].add(rec.get("sessionId"))
        if ts is not None and (hit["first_hit"] is None or ts < hit["first_hit"]):
            hit["first_hit"] = ts
    rows = []
    for (reset, kind), hit in sorted(hits.items()):
        end = hit["first_hit"] or reset
        start = reset - FIVE_HOURS_S if kind == "five_hour" else end - WEEK_S
        rows.append({"reset_at": hit["reset_at"], "kind": kind,
                     "first_hit": iso(end), "sessions": len(hit["sessions"]),
                     "window_usd": round(totals(corpus.between(start, end))["usd"], 9)})
    return {"hits": rows, "unrecognised": unrecognised}


# ---------------------------------------------------------------- live session (wave.py)

def encode_dir(path):
    return re.sub(r"[^A-Za-z0-9]", "-", str(path))


def head_cwd(path, lines=30):
    try:
        with open(str(path), encoding="utf-8", errors="replace") as fh:
            for i, line in enumerate(fh):
                if i >= lines:
                    break
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict) and rec.get("cwd"):
                    return rec["cwd"]
    except OSError:
        pass
    return None


def find_transcript(root, worktree):
    """Newest main-session transcript whose recorded cwd is `worktree`, or None."""
    root = Path(root)
    if not root.is_dir() or not worktree:
        return None
    dirs = {root / encode_dir(worktree), root / encode_dir(os.path.realpath(worktree))}
    files = [f for d in dirs if d.is_dir() for f in d.glob("*.jsonl")]
    if not files:  # the directory name scheme changed: read only the heads of recent files
        cutoff = time.time() - WEEK_S
        files = [f for f in root.glob("*/*.jsonl") if f.stat().st_mtime >= cutoff]
    files = [f for f in files if same_path(head_cwd(f), str(worktree))]
    return max(files, key=lambda f: f.stat().st_mtime) if files else None


def live_state(root, worktree, now=None):
    """{transcript, session, context, age_s, limit} of the newest session in `worktree`.

    `limit` is {reset_at, kind} when the session's last assistant record is a limit
    message, {"kind": "unrecognised"} for a limit-like one without a reset; else None.
    """
    path = find_transcript(root, worktree)
    if path is None:
        return None
    now = time.time() if now is None else now
    corpus = Corpus(None)
    corpus.read(path)
    for sub in sorted((path.parent / path.stem / "subagents").glob("*.jsonl")):
        corpus.read(sub)
    main = sorted((r for r in corpus.requests.values() if not r["sidechain"]),
                  key=lambda r: r["ts"])
    state = {"transcript": str(path), "session": path.stem, "context": None,
             "age_s": None, "limit": None}
    if main:
        state["context"] = context_of(main[-1])
        state["age_s"] = int(now - main[-1]["ts"])
    if corpus.endings:
        rec, _ = corpus.endings[-1]
        msg = rec.get("message") or {}
        if msg.get("model") == SYNTHETIC or rec.get("isApiErrorMessage"):
            text = text_of(msg)
            if LIMIT_WORD.search(text) or rec.get("error") == "rate_limit":
                state["limit"] = limit_info(rec, text) or {"kind": "unrecognised"}
    return state


# ---------------------------------------------------------------- output

def money(v):
    return "unpriced" if v is None else "$%.2f" % v


def emit(args, data, lines):
    if args.json:
        print(json.dumps(data, indent=1, sort_keys=True))
    else:
        for line in lines:
            print(line)


def cmd_window(args, corpus, now):
    d = window(corpus, args.hours, now)
    lines = ["window %gh: %s   7 days: %s   requests %d%s"
             % (args.hours, money(d["window_usd"]), money(d["week_usd"]), d["requests"],
                (", unpriced %d" % d["unpriced_requests"]) if d["unpriced_requests"] else "")]
    for model, t in d["by_model"].items():
        lines.append("  %-28s %10s  %5d req" % (model, money(t["usd"]), t["requests"]))
    emit(args, d, lines)


def cmd_sessions(args, corpus, now):
    rows = []
    for sid in corpus.sessions:
        rep = session_report(corpus, sid, now)
        if rep and parse_ts(rep["last_ts"]) >= now - args.since:
            rows.append(rep)
    rows.sort(key=lambda r: r["last_ts"])
    lines = ["%-38s %9s %5s %8s  %s" % ("session", "usd", "req", "peak", "cwd")]
    lines += ["%-38s %9s %5d %8d  %s" % (r["session"], money(r["usd"]), r["requests"],
                                        r["peak_context"], r["cwd"] or "") for r in rows]
    emit(args, rows, lines)


def cmd_session(args, corpus, now):
    sid = find_session(corpus, args.id)
    rep = session_report(corpus, sid, now) if sid else None
    if rep is None:
        warn("no session %s" % args.id)
        return 1
    lines = ["%s  %d requests, %s, peak context %d" % (rep["session"], rep["requests"],
                                                      money(rep["usd"]), rep["peak_context"])]
    if args.first_request:
        f = rep["first_request"]
        lines.append("first request: %d prompt tokens, %s (%s)"
                     % (f["prompt_tokens"], money(f["usd"]), f["model"]))
    if args.resume_cost:
        lines.append("next request: context %d, last request %d min ago"
                     % (rep["last_context"], rep["age_s"] // 60))
        if "warm_usd" in rep:
            lines.append("  warm cache %s   cold cache %s   fresh start about %s"
                         % (money(rep["warm_usd"]), money(rep["cold_usd"]),
                            money(rep["fresh_usd"])))
            lines.append("  cache lifetime %d s: %s" % (
                rep["cache_ttl_s"], "probably warm" if rep["age_s"] < rep["cache_ttl_s"]
                else "cold - a fresh start with a handoff is cheaper when cold > fresh"))
    emit(args, rep, lines)
    return 0


def default_events():
    try:
        out = subprocess.run(["git", "rev-parse", "--git-common-dir"], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, universal_newlines=True)
    except OSError:
        return None
    if out.returncode != 0:
        return None
    return Path(out.stdout.strip()).resolve() / "pa-waves" / "events.jsonl"


def cmd_by_prd(args, corpus, now):
    path = Path(args.events) if args.events else default_events()
    if not path or not path.is_file():
        warn("no events file (wave.py journal); pass --events PATH")
        return 1
    events = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            ev = json.loads(line)
            int(ev["prd"])
            events.append(ev)
        except (ValueError, KeyError, TypeError):
            continue
    d = by_prd(corpus, events)
    lines = ["PRD-%03d %9s %5d req  %d session(s)" % (int(k), money(v["usd"]), v["requests"],
                                                     len(v["sessions"])) for k, v in d.items()]
    emit(args, d, lines)
    return 0


def cmd_by_command(args, corpus, now):
    d = by_command(corpus, now - args.since, now)
    lines = ["%-28s %9s %6d req (%d sub-agent) %4d session(s)"
             % (k, money(v["usd"]), v["requests"], v["subagent_requests"], v["sessions"])
             for k, v in sorted(d.items(), key=lambda kv: -kv[1]["usd"])]
    emit(args, d, lines)


def cmd_limits(args, corpus, now):
    d = limits(corpus)
    lines = ["%-25s %-10s %-25s %4s %9s" % ("reset_at", "kind", "first hit", "sess", "window")]
    lines += ["%-25s %-10s %-25s %4d %9s" % (h["reset_at"], h["kind"], h["first_hit"],
                                            h["sessions"], money(h["window_usd"]))
              for h in d["hits"]]
    lines += ["unrecognised %s %s: %s" % (u["ts"], u["session"], u["text"])
              for u in d["unrecognised"]]
    emit(args, d, lines)


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true")
    common.add_argument("--projects-dir")
    common.add_argument("--now", help="ISO time treated as now")
    parser = argparse.ArgumentParser(prog="usage.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command")
    sub.required = True
    p = sub.add_parser("window", parents=[common])
    p.add_argument("--hours", type=float, default=5)
    p.set_defaults(func=cmd_window, scope="week")
    p = sub.add_parser("sessions", parents=[common])
    p.add_argument("--since", type=duration, default=duration("24h"))
    p.set_defaults(func=cmd_sessions, scope="since")
    p = sub.add_parser("session", parents=[common])
    p.add_argument("id")
    p.add_argument("--first-request", action="store_true")
    p.add_argument("--resume-cost", action="store_true")
    p.set_defaults(func=cmd_session, scope="all")
    p = sub.add_parser("by-prd", parents=[common])
    p.add_argument("--events")
    p.set_defaults(func=cmd_by_prd, scope="all")
    p = sub.add_parser("by-command", parents=[common])
    p.add_argument("--since", type=duration, default=duration("30d"))
    p.set_defaults(func=cmd_by_command, scope="since")
    sub.add_parser("limits", parents=[common]).set_defaults(func=cmd_limits, scope="all")
    args = parser.parse_args(argv)
    now = time.time()
    if args.now:
        now = parse_ts(args.now)
        if now is None:
            parser.error("--now: not an ISO time: %r" % args.now)
    since = None  # files untouched since then cannot hold a request in range
    if args.scope == "week":
        since = now - max(WEEK_S, args.hours * 3600)
    elif args.scope == "since":
        since = now - args.since
    if args.now:
        since = None  # a past `now`: file times say nothing about it
    corpus = Corpus(projects_dir(args.projects_dir), since=since)
    return args.func(args, corpus, now) or 0


if __name__ == "__main__":
    sys.exit(main())
