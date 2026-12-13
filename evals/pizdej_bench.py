#!/usr/bin/env python3
"""/pizdej cost and recall benchmark on seeded-defect and clean fixture repositories.

  pizdej_bench.py run --label baseline|after [--n 5] [--only NAME ...] [--model opus] [--jobs 2]
                     [--source REF]
  pizdej_bench.py compare

`run` builds each fixture of evals/gen_pizdej_fixtures.py (BENCH_FIXTURES) as a git repository
(`main` = base with the PRD, `feature` = the change) with this checkout's /pizdej, evaluator,
verification skill and tools/pa copied in, runs `/pizdej` headless there once, and records per
fixture: verdict, seeded defect found or not, false FIX on a clean fixture, cost, requests and
peak context (CLI result JSON + the session and sub-agent transcripts), the path taken
(evaluator / mechanical / inline) and the evaluator's call count. --n = how many seeded
fixtures to run (the clean ones always run). A run that errored is redone on the next `run`
with the same label; finished runs are kept (--redo runs them again).

Raw runs: evals/results/pizdej-bench/<label>/<fixture>.json. Summary of every label:
evals/results/pizdej-bench.json.

`compare` prints the table and exits 1 when, after against baseline, recall dropped, false FIX
verdicts on clean fixtures rose, the median cost is above 65 % of the baseline, or a run errored.

Stdlib only, Python >= 3.9.
"""
import argparse
import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "evals"))
sys.path.insert(0, str(REPO / "tools" / "pa"))
import gen_pizdej_fixtures as fixtures  # noqa: E402
import replay  # noqa: E402  (session_env, record_result, DENY)

RESULTS = REPO / "evals" / "results"
SUMMARY = RESULTS / "pizdej-bench.json"
COST_BAR = 0.65
SESSION_TIMEOUT = 2400
LABEL = re.compile(r"^[a-z][a-z0-9-]*$")
VERDICT = re.compile(r"\b(PROCEED|FIX|BLOCKED)\b")
ALLOWED = ["Bash", "Read", "Write", "Glob", "Grep", "Agent", "SendMessage", "Skill"]

PROMPT = ("/pizdej Review the work on branch `feature` (base: `main`) against its spec {prd}. "
          "This is a review only: change no file except the report files, and run no fix round - "
          "stop after the first verdict. Then write review-findings.md in the repository root: "
          "the first line is the verdict (PROCEED, FIX or BLOCKED), then one problem per line; "
          "with no problems, only the verdict.")


# ---------------------------------------------------------------- transcripts

def transcript_files(session_id):
    """(main transcript or None, [(agent type, sub-agent transcript)])."""
    base = Path.home() / ".claude" / "projects"
    mains = sorted(base.glob("*/%s.jsonl" % session_id))
    subs = []
    for path in sorted(base.glob("*/%s/subagents/agent-*.jsonl" % session_id)):
        meta = path.with_name(path.name[:-len(".jsonl")] + ".meta.json")
        try:
            kind = json.loads(meta.read_text()).get("agentType", "?")
        except (OSError, ValueError):
            kind = "?"
        subs.append((kind, path))
    return (mains[0] if mains else None), subs


def transcript_stats(path):
    """requests, peak context, tool calls [(name, input)], deferred tool names."""
    seen, calls, deferred = {}, {}, None
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {"requests": 0, "peak_context": 0, "calls": [], "deferred_tools": None}
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        att = entry.get("attachment") or {}
        if deferred is None and att.get("type") == "deferred_tools_delta":
            deferred = sorted(att.get("addedNames") or [])
        if entry.get("type") != "assistant":
            continue
        msg = entry.get("message") or {}
        usage = msg.get("usage") or {}
        context = (usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0)
                   + usage.get("cache_creation_input_tokens", 0))
        key = msg.get("id") or entry.get("uuid")
        seen[key] = max(seen.get(key, 0), context)
        for block in msg.get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                calls[block.get("id")] = (block.get("name"), block.get("input") or {})
    return {"requests": len(seen), "peak_context": max(seen.values() or [0]),
            "calls": list(calls.values()), "deferred_tools": deferred}


# ---------------------------------------------------------------- run

def grade(fx, findings):
    """(verdict or None, seeded defect found)."""
    m = VERDICT.search(findings or "")
    verdict = m.group(1) if m else None
    flagged = verdict in ("FIX", "BLOCKED")
    found = bool(fx["seeded"] and flagged and any(
        all(re.search(rx, findings, re.I) for rx in group) for group in fx["find"]))
    return verdict, found


def tooling_root(source):
    """This checkout, or the tooling paths of git ref `source` extracted into a temp dir
    (a baseline redone after the change still runs the version from before it)."""
    if not source:
        return REPO
    root = Path(tempfile.mkdtemp(prefix="pizdej-bench-src-"))
    paths = [p for p in fixtures.TOOLING if subprocess.run(
        ["git", "cat-file", "-e", "%s:%s" % (source, p)], cwd=str(REPO),
        stderr=subprocess.DEVNULL).returncode == 0]
    archive = subprocess.run(["git", "archive", source] + paths, cwd=str(REPO),
                             stdout=subprocess.PIPE, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(root)], input=archive, check=True)
    return root


def tooling(root):
    """The tooling to copy; evidence.py only when that /pizdej uses it, so a baseline
    evaluator cannot find and use a pack script its /pizdej does not know."""
    pizdej = (root / ".claude" / "commands" / "pizdej.md").read_text(encoding="utf-8")
    return tuple(t for t in fixtures.TOOLING if not t.endswith("evidence.py") or "evidence.py" in pizdej)


PACK_CMD = re.compile(r"(?m)(?:^|&&|;|\|\|)\s*(?:\w+=\S+\s+)*(?:\S*python3?\s+)?\S*evidence\.py\s+pack\b")


def run_one(fx, label, args, work):
    repo = work / fx["name"]
    shutil.rmtree(str(repo), ignore_errors=True)
    fixtures.build_repo(fx, str(repo), str(args.root), tooling(args.root))
    command = ["claude", "-p", PROMPT.format(prd=fx["prd_path"]), "--model", args.model,
               "--output-format", "json", "--permission-mode", "auto",
               "--max-budget-usd", str(args.budget),
               "--allowedTools"] + ALLOWED + ["--disallowedTools"] + replay.DENY
    started = time.time()
    try:
        proc = subprocess.run(command, cwd=str(repo), env=replay.session_env(), stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
                              errors="replace", timeout=SESSION_TIMEOUT)
        code, out, err = proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        code, out, err = 124, "", "timeout after %d s" % SESSION_TIMEOUT
    tmp = repo / ".git" / "bench-result.json"
    result, failed = replay.record_result(tmp, code, out, err)
    findings_path = repo / "review-findings.md"
    findings = findings_path.read_text(encoding="utf-8", errors="replace") if findings_path.is_file() else ""
    verdict, found = grade(fx, findings)

    main, subs = transcript_files(result.get("session_id", "none"))
    main_stats = transcript_stats(main) if main else {"requests": 0, "peak_context": 0, "calls": []}
    evaluators = [transcript_stats(p) for kind, p in subs if kind.split(":")[-1] == "evaluator"]
    others = [transcript_stats(p) for kind, p in subs if kind.split(":")[-1] != "evaluator"]
    pack_built = any(n == "Bash" and PACK_CMD.search(str(i.get("command", "")))
                     for n, i in main_stats["calls"])
    path = "evaluator" if evaluators else ("mechanical" if pack_built else "inline")
    record = {
        "fixture": fx["name"], "kind": fx["kind"], "seeded": fx["seeded"], "risk": fx["risk"],
        "label": label, "model": args.model, "date": date.today().isoformat(),
        "verdict": verdict, "found": found,
        "false_fix": (not fx["seeded"]) and verdict in ("FIX", "BLOCKED"),
        "error": failed or verdict is None,
        "error_detail": (result.get("stderr") or result.get("result") or "")[-500:] if failed else (
            "" if verdict else "no verdict in review-findings.md"),
        "cost_usd": round(result.get("total_cost_usd") or 0, 4),
        "turns": result.get("num_turns") or 0,
        "minutes": round((time.time() - started) / 60.0, 2),
        "requests": main_stats["requests"] + sum(s["requests"] for s in evaluators + others),
        "peak_context": max([main_stats["peak_context"]] + [s["peak_context"] for s in evaluators + others]),
        "path": path, "pack_built": pack_built,
        "send_message": any(n == "SendMessage" for n, _ in main_stats["calls"]),
        "evaluator_dispatches": len(evaluators),
        "evaluator_calls": sum(len(s["calls"]) for s in evaluators),
        "evaluator_peak_context": max([s["peak_context"] for s in evaluators] or [0]),
        # the restricted evaluator (tools: line) sees few deferred tools; an unrestricted one sees all
        "evaluator_deferred_tools": len(evaluators[0]["deferred_tools"] or []) if evaluators else None,
        "other_subagents": [kind for kind, _ in subs if kind.split(":")[-1] != "evaluator"],
        "session_id": result.get("session_id"),
        "findings": findings.strip()[:2000],
    }
    return record


def raw_dir(label):
    return RESULTS / "pizdej-bench" / label


def summarize(label, runs):
    seeded = [r for r in runs if r["seeded"]]
    clean = [r for r in runs if not r["seeded"]]
    costs = [r["cost_usd"] for r in runs]
    med = lambda xs: round(statistics.median(xs), 4) if xs else 0  # noqa: E731
    return {
        "label": label, "date": max([r["date"] for r in runs] or [""]),
        "model": runs[0]["model"] if runs else None,
        "n_seeded": len(seeded), "seeded_found": sum(r["found"] for r in seeded),
        "recall": round(sum(r["found"] for r in seeded) / len(seeded), 4) if seeded else 0,
        "n_clean": len(clean), "false_fix": sum(r["false_fix"] for r in clean),
        "errors": sum(r["error"] for r in runs),
        "median_cost_usd": med(costs), "total_cost_usd": round(sum(costs), 4),
        "median_cost_seeded_usd": med([r["cost_usd"] for r in seeded]),
        "median_cost_clean_usd": med([r["cost_usd"] for r in clean]),
        "median_requests": med([r["requests"] for r in runs]),
        "median_peak_context": med([r["peak_context"] for r in runs]),
        "mechanical": sum(r["path"] == "mechanical" for r in runs),
        "runs": sorted(runs, key=lambda r: (not r["seeded"], r["fixture"])),
    }


def load_summary():
    try:
        return json.loads(SUMMARY.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def cmd_run(args):
    if not LABEL.match(args.label):
        print("bench: label must match %s" % LABEL.pattern, file=sys.stderr)
        return 2
    seeded = [f for f in fixtures.BENCH_FIXTURES if f["seeded"]][:args.n]
    chosen = seeded + [f for f in fixtures.BENCH_FIXTURES if not f["seeded"]]
    if args.only:
        chosen = [f for f in fixtures.BENCH_FIXTURES if f["name"] in args.only]
        if len(chosen) != len(set(args.only)):
            print("bench: unknown fixture in --only", file=sys.stderr)
            return 2
    out = raw_dir(args.label)
    out.mkdir(parents=True, exist_ok=True)
    todo = []
    for fx in chosen:
        path = out / ("%s.json" % fx["name"])
        if path.is_file() and not args.redo:
            try:
                if not json.loads(path.read_text())["error"]:
                    continue
            except (ValueError, KeyError):
                pass
        todo.append(fx)
    args.root = tooling_root(args.source)
    work = Path(args.work or tempfile.mkdtemp(prefix="pizdej-bench-%s-" % args.label))
    print("bench: %d to run, %d kept; work dir %s" % (len(todo), len(chosen) - len(todo), work), flush=True)

    def job(fx):
        record = run_one(fx, args.label, args, work)
        (out / ("%s.json" % fx["name"])).write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
        print("  %-28s %-8s found=%-5s cost=$%.2f path=%s%s" % (
            fx["name"], record["verdict"], record["found"], record["cost_usd"], record["path"],
            "  ERROR " + record["error_detail"][:120] if record["error"] else ""), flush=True)
        return record

    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        list(pool.map(job, todo))

    runs = []
    for path in sorted(out.glob("*.json")):
        try:
            runs.append(json.loads(path.read_text()))
        except ValueError:
            continue
    summary = load_summary()
    summary[args.label] = summarize(args.label, runs)
    RESULTS.mkdir(parents=True, exist_ok=True)
    SUMMARY.write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    s = summary[args.label]
    print("bench %s: recall %d/%d, false FIX %d/%d, errors %d, median $%.2f, total $%.2f -> %s" % (
        args.label, s["seeded_found"], s["n_seeded"], s["false_fix"], s["n_clean"], s["errors"],
        s["median_cost_usd"], s["total_cost_usd"], SUMMARY.relative_to(REPO)))
    return 1 if s["errors"] else 0


# ---------------------------------------------------------------- compare

def cmd_compare(args):
    summary = load_summary()
    if "baseline" not in summary or "after" not in summary:
        print("bench: need both labels baseline and after in %s" % SUMMARY, file=sys.stderr)
        return 2
    b, a = summary["baseline"], summary["after"]
    rows = {}
    for side, s in (("baseline", b), ("after", a)):
        for r in s["runs"]:
            rows.setdefault(r["fixture"], {})[side] = r
    cell = lambda r: "-" if r is None else "%s %s $%.2f %s/%d" % (  # noqa: E731
        r["verdict"], "found" if r["found"] else ("FALSE-FIX" if r["false_fix"] else "."),
        r["cost_usd"], r["path"][:4], r["evaluator_calls"])
    print("| fixture | baseline | after |")
    print("|---|---|---|")
    for name in sorted(rows, key=lambda n: (not rows[n].get("baseline", rows[n].get("after"))["seeded"], n)):
        print("| %s | %s | %s |" % (name, cell(rows[name].get("baseline")), cell(rows[name].get("after"))))
    ratio = a["median_cost_usd"] / b["median_cost_usd"] if b["median_cost_usd"] else float("inf")
    print("| recall | %d/%d | %d/%d |" % (b["seeded_found"], b["n_seeded"], a["seeded_found"], a["n_seeded"]))
    print("| false FIX (clean) | %d/%d | %d/%d |" % (b["false_fix"], b["n_clean"], a["false_fix"], a["n_clean"]))
    print("| median cost | $%.2f | $%.2f (%.0f %%) |" % (b["median_cost_usd"], a["median_cost_usd"], 100 * ratio))
    print("| total cost | $%.2f | $%.2f |" % (b["total_cost_usd"], a["total_cost_usd"]))
    print("| median peak context | %d | %d |" % (b["median_peak_context"], a["median_peak_context"]))
    print("| median requests | %s | %s |" % (b["median_requests"], a["median_requests"]))
    print("cell: verdict, found / FALSE-FIX / ., cost, path (eval/mech/inli) / evaluator calls")
    problems = []
    if a["recall"] < b["recall"]:
        problems.append("recall dropped")
    if a["false_fix"] > b["false_fix"]:
        problems.append("false FIX on clean fixtures rose")
    if ratio > COST_BAR:
        problems.append("median cost %.0f %% of baseline > %.0f %%" % (100 * ratio, 100 * COST_BAR))
    if a["errors"] or b["errors"]:
        problems.append("errored runs")
    print("RESULT: " + ("FAIL - " + "; ".join(problems) if problems else "PASS"))
    return 1 if problems else 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pizdej_bench.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run")
    p.add_argument("--label", required=True)
    p.add_argument("--n", type=int, default=5, help="seeded fixtures to run (clean ones always run)")
    p.add_argument("--only", action="append", help="run only this fixture (repeatable)")
    p.add_argument("--model", default="opus", help="model of the /pizdej session")
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--budget", type=float, default=25.0, help="--max-budget-usd per session")
    p.add_argument("--work", help="directory for the fixture repositories")
    p.add_argument("--redo", action="store_true", help="run finished fixtures again")
    p.add_argument("--source", help="git ref to take /pizdej, the evaluator, the skill and tools/pa from")
    p.set_defaults(func=cmd_run)
    p = sub.add_parser("compare")
    p.set_defaults(func=cmd_compare)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
