#!/usr/bin/env python3
"""Replay benchmark: re-execute a shipped PRD and score the result mechanically.

  replay.py run (--prd-file PATH --ship COMMIT | --fixture ID) --arm NAME --model M --effort E
  replay.py compare --arm A --against B [--fixtures ID,ID...]
  replay.py report

A run clones the repository at the commit before the PRD shipped, starts one headless
`claude` session there and runs the PRD's checks (or a verify script) on what it left.
Results: <out>/<id>-<arm>/{result.json,score.json,diffstat.txt,verify.txt}.
Needs a `trace: visible` repository: it reads the PRD from git commits, which a `local`
project never makes. Under `public` the task's commit message carries no tag (trace.tag).

Stdlib only, Python >= 3.9.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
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

PRD_TOOL = Path(__file__).resolve().parent / "prd.py"
FIXTURES_DIR = "scripts/replay-fixtures"
CLONE_MARKER = ".git/pa-replay-clone"
SESSION_TIMEOUT = 3600
VERIFY_TIMEOUT = 600

NAME = re.compile(r"^[A-Za-z0-9._-]+$")
RESULT_LINE = re.compile(r"^(PASS|FAIL) (\S+)\s*$", re.M)
SCORE_LINE = re.compile(r"^SCORE (\d+)/(\d+)\s*$", re.M)
MODEL_ALIASES = ("sonnet", "opus", "fable", "haiku")

DENY = ["Artifact", "Workflow", "ScheduleWakeup", "AskUserQuestion", "ReportFindings",
        "WebSearch", "WebFetch", "Bash(git push:*)"]
# Variables a calling Claude session leaves behind. They would tie the replay to that
# session or override the model and effort that are being measured.
SESSION_VARS = (
    "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_CHILD_SESSION",
    "CLAUDE_CODE_SESSION_ATTENDED", "CLAUDE_CODE_CHILD_NOTES_DIR", "CLAUDE_CODE_MESSAGING_SOCKET",
    "CLAUDE_CODE_MESSAGING_TOKEN", "CLAUDE_CODE_SSE_PORT", "CLAUDE_CODE_EXECPATH",
    "CLAUDE_CODE_ARTIFACT", "CLAUDE_AGENT_SDK_VERSION", "CLAUDE_PID", "CLAUDE_EFFORT",
    "CLAUDE_CODE_EFFORT_LEVEL", "CLAUDE_CODE_SUBAGENT_MODEL",
)

TASK = """Execute the PRD at {prd} in this repository (the current directory). You are the only session working on it.
- Read the PRD fully, then implement exactly what it specifies.
- Run every check the PRD defines (its checks block, or every 'Verify with' command and Verification Manifest row); fix until they pass.
- When everything passes, commit the changes of this PRD (git add files by name; message '<type>: <summary>{tag}').
- Do not push. Do not touch anything outside this directory and nothing under ~/.claude. No web access.
{rules}- Final answer: at most 4 lines - the commit hash and which checks are not green (or 'all green')."""
RULES_LINE = ("- Also follow the rules in .pa-replay/rules.md. Where they differ from the points above "
              "on how to work, the rules file wins; the limits on pushing, paths and web access stay.\n")
SUBAGENT = """Dispatch exactly ONE sub-agent with the Agent tool (subagent_type: general-purpose{model}) and give it the task below verbatim. Do not implement the task yourself and do not read the PRD yourself. When the sub-agent returns, run 'git log -1 --oneline' and answer in at most 4 lines.

TASK FOR THE SUB-AGENT:
{task}"""


class ReplayError(Exception):
    """A problem with the inputs or the setup; no run is recorded."""


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def session_env():
    env = {k: v for k, v in clean_env().items() if k not in SESSION_VARS}
    env["CLAUDE_CODE_DISABLE_ADVISOR_TOOL"] = "1"
    return env


def git_bytes(cwd, *args):
    proc = subprocess.run(["git"] + [str(a) for a in args], cwd=str(cwd), env=clean_env(),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        raise ReplayError("git %s: %s" % (" ".join(str(a) for a in args),
                                          proc.stderr.decode("utf-8", "replace").strip()))
    return proc.stdout


def git(cwd, *args):
    return git_bytes(cwd, *args).decode("utf-8", "replace").strip()


def source_repo():
    return Path(git(Path.cwd(), "rev-parse", "--show-toplevel"))


def common_dir():
    return (Path.cwd() / git(Path.cwd(), "rev-parse", "--git-common-dir")).resolve()


def out_dir(args):
    return Path(args.out).resolve() if args.out else common_dir() / "pa-replay"


def write_json(path, data):
    path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- run: inputs

def resolve_inputs(args, repo):
    """Merge a fixture file with the command line; the command line wins."""
    fixture = {}
    fixtures = repo / FIXTURES_DIR
    if args.fixture:
        fixture = read_json(fixtures / ("%s.json" % args.fixture))
        if fixture is None:
            raise ReplayError("no readable fixture %s/%s.json" % (FIXTURES_DIR, args.fixture))
    prd_file = args.prd_file or fixture.get("prd_file")
    ship = args.ship or fixture.get("ship")
    if not prd_file or not ship:
        raise ReplayError("give --fixture ID, or --prd-file and --ship")
    stem = Path(prd_file).stem
    number = stem.split("_", 1)[0]
    run_id = args.fixture or number
    if not NAME.match(run_id) or not NAME.match(args.arm):
        raise ReplayError("fixture id and --arm may hold letters, digits, '.', '_' and '-' only")

    ship = git(repo, "rev-parse", "--verify", "%s^{commit}" % ship)
    base = args.base or fixture.get("base") or "%s^" % ship
    base = git(repo, "rev-parse", "--verify", "%s^{commit}" % base)

    verify = None
    if args.verify:
        verify = Path(args.verify).resolve()
    elif fixture.get("verify"):
        verify = fixtures / fixture["verify"]
    if verify and not verify.is_file():
        raise ReplayError("verify script not found: %s" % verify)
    rules = Path(args.rules).resolve() if args.rules else None
    if rules and not rules.is_file():
        raise ReplayError("rules file not found: %s" % rules)

    overlay = args.overlay or fixture.get("overlay") or []
    for path in overlay:
        if Path(path).is_absolute() or ".." in Path(path).parts or not (repo / path).exists():
            raise ReplayError("overlay path must exist inside the repository: %s" % path)

    return {"id": run_id, "number": number, "prd_file": prd_file, "ship": ship, "base": base,
            "prd_from": args.prd_from or fixture.get("prd_from") or "ship",
            "verify": verify, "rules": rules, "overlay": [Path(p).as_posix() for p in overlay]}


# ---------------------------------------------------------------- run: clone

def remove_clone(clone):
    """Delete a clone this tool made; anything else at that path is left alone."""
    if not clone.exists():
        return
    if not (clone / CLONE_MARKER).exists() and any(clone.iterdir()):
        raise ReplayError("%s exists and is not a replay clone; remove it by hand" % clone)
    shutil.rmtree(str(clone))


def make_clone(clone, inputs, repo):
    """Clone at the base with no way back to the shipped result by name; return (setup commit, PRD)."""
    remove_clone(clone)
    clone.parent.mkdir(parents=True, exist_ok=True)
    git(repo, "clone", "-q", "--local", "--no-checkout", common_dir(), clone)
    (clone / CLONE_MARKER).write_text("made by tools/pa/replay.py\n", encoding="utf-8")
    # unreferenced objects (the ship commit) are needed for scoring
    git(clone, "config", "gc.auto", "0")
    git(clone, "config", "user.name", "replay")
    git(clone, "config", "user.email", "replay@localhost")
    git(clone, "checkout", "-q", "--detach", inputs["base"])
    git(clone, "remote", "remove", "origin")
    for ref in git(clone, "for-each-ref", "--format=%(refname)").splitlines():
        git(clone, "update-ref", "-d", ref)
    shutil.rmtree(str(clone / ".git" / "logs"), ignore_errors=True)
    for name in ("ORIG_HEAD", "FETCH_HEAD"):
        if (clone / ".git" / name).exists():
            (clone / ".git" / name).unlink()

    source = inputs["base"] if inputs["prd_from"] == "base" else inputs["ship"]
    prd = git_bytes(repo, "show", "%s:%s" % (source, inputs["prd_file"]))
    if inputs["prd_from"] == "ship":
        prd = re.sub(rb"(?m)^status: shipped$", b"status: ready", prd, count=1)
    target = clone / inputs["prd_file"]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(prd)
    git(clone, "add", "-f", "--", inputs["prd_file"])

    junk = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store")
    for path in inputs["overlay"]:
        dest = clone / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        if (repo / path).is_dir():
            shutil.copytree(str(repo / path), str(dest), ignore=junk, dirs_exist_ok=True)
        else:
            shutil.copy2(str(repo / path), str(dest))
        git(clone, "add", "-f", "--", path)
    git(clone, "commit", "-q", "--allow-empty", "-m", "docs(prd): PRD-%s ready" % inputs["number"])

    if inputs["rules"]:
        (clone / ".pa-replay").mkdir(exist_ok=True)
        shutil.copyfile(str(inputs["rules"]), str(clone / ".pa-replay" / "rules.md"))
        exclude = clone / ".git" / "info" / "exclude"
        exclude.parent.mkdir(exist_ok=True)
        with open(str(exclude), "a", encoding="utf-8") as handle:
            handle.write("\n.pa-replay/\n")
    return git(clone, "rev-parse", "HEAD"), prd


# ---------------------------------------------------------------- run: session

def task_text(inputs, repo):
    """The executor's task; the commit tag comes from trace.tag (none when public)."""
    return TASK.format(prd=inputs["prd_file"], tag=trace.tag(int(inputs["number"]), repo),
                       rules=RULES_LINE if inputs["rules"] else "")


def session_command(args, inputs):
    task = task_text(inputs, source_repo())
    deny = list(DENY)
    if args.mode == "subagent":
        model = ", model: %s" % args.model if args.model in MODEL_ALIASES else ""
        prompt = SUBAGENT.format(model=model, task=task)
    else:
        prompt = task + "\n- Do not dispatch sub-agents."
        deny.append("Agent")
    command = ["claude", "-p", prompt, "--model", args.model, "--effort", args.effort,
               "--output-format", "json", "--permission-mode", "auto"]
    if args.budget is not None:
        command += ["--max-budget-usd", str(args.budget)]
    return command + ["--allowedTools", "Bash", "--disallowedTools"] + deny


def run_session(command, clone):
    """Return (return code, stdout, stderr)."""
    try:
        proc = subprocess.run(command, cwd=str(clone), env=session_env(), stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              universal_newlines=True, errors="replace", timeout=SESSION_TIMEOUT)
    except subprocess.TimeoutExpired:
        return 124, "", "timeout after %d s" % SESSION_TIMEOUT
    return proc.returncode, proc.stdout, proc.stderr


def record_result(path, returncode, stdout, stderr):
    """Write result.json as the CLI returned it; describe the failure when there is one."""
    try:
        data = json.loads(stdout)
    except ValueError:
        data = None
    if isinstance(data, list):
        data = next((d for d in data if isinstance(d, dict) and d.get("type") == "result"), None)
    if not isinstance(data, dict):
        data = None
    error = returncode != 0 or data is None or bool(data.get("is_error"))
    if not error:
        path.write_text(stdout, encoding="utf-8")
        return data, False
    failure = dict(data or {"stdout": stdout[-4000:]})
    failure.update(is_error=True, returncode=returncode, stderr=stderr[-4000:])
    write_json(path, failure)
    return failure, True


def usage_numbers(result, wall_seconds):
    models = result.get("modelUsage") or {}
    if models:  # covers sub-agents, which `usage` does not
        tokens = sum(m.get("outputTokens", 0) for m in models.values())
    else:
        tokens = (result.get("usage") or {}).get("output_tokens", 0)
    duration = result.get("duration_ms")
    seconds = duration / 1000.0 if duration else wall_seconds
    return {"cost_usd": result.get("total_cost_usd") or 0, "turns": result.get("num_turns") or 0,
            "minutes": round(seconds / 60.0, 2), "output_tokens": tokens,
            "permission_denials": len(result.get("permission_denials") or [])}


# ---------------------------------------------------------------- run: score

def compare_with_ship(clone, setup, inputs):
    """Files touched by only one side, and the distance to the shipped tree."""
    skip = [inputs["prd_file"]] + inputs["overlay"]

    def kept(listing):
        return {f for f in listing.splitlines()
                if f and not any(f == s or f.startswith(s.rstrip("/") + "/") for s in skip)}

    mine = kept(git(clone, "diff", "--name-only", "--no-renames", setup)) \
        | kept(git(clone, "ls-files", "--others", "--exclude-standard"))
    real = kept(git(clone, "diff", "--name-only", "--no-renames", inputs["base"], inputs["ship"]))
    pathspec = ["--", "."] + [":(exclude)%s" % s for s in skip]
    return {"files_only_replay": sorted(mine - real), "files_only_ship": sorted(real - mine),
            "shortstat": git(clone, "diff", "--shortstat", inputs["ship"], "HEAD", *pathspec),
            "stat": git(clone, "diff", "--stat", setup, "HEAD")}


def score_checks(clone, prd):
    """Score with the checks of the PRD as it was handed out; None without a checks block."""
    with tempfile.TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / "prd.md"
        snapshot.write_bytes(prd)
        proc = subprocess.run(
            [sys.executable, str(PRD_TOOL), "verify", str(snapshot), "--json", "--root", str(clone)],
            env=clean_env(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            universal_newlines=True, errors="replace")
    if proc.returncode == 2:
        return None
    try:
        checks = [c for c in json.loads(proc.stdout)["checks"] if c["result"] != "MANUAL"]
    except (ValueError, KeyError):
        raise ReplayError("prd.py verify gave no report: %s" % proc.stderr.strip())
    return {"passed": sum(c["result"] == "PASS" for c in checks), "total": len(checks),
            "ids": [c["id"] for c in checks],
            "failed_ids": [c["id"] for c in checks if c["result"] != "PASS"],
            "output": proc.stdout}


def score_script(clone, script, ship):
    """Run a verify script that prints `PASS id` / `FAIL id` lines and `SCORE p/t`."""
    first = script.read_text(encoding="utf-8", errors="replace").split("\n", 1)[0]
    interpreter = first[2:].split() if first.startswith("#!") else ["bash"]
    try:
        proc = subprocess.run(interpreter + [str(script), ship], cwd=str(clone), env=clean_env(),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              universal_newlines=True, errors="replace", timeout=VERIFY_TIMEOUT)
        output = proc.stdout
    except subprocess.TimeoutExpired:
        output = "timeout after %d s\n" % VERIFY_TIMEOUT
    lines = RESULT_LINE.findall(output)
    total_line = SCORE_LINE.search(output)
    # no SCORE line means the script did not finish: nothing counts as a full score
    passed, total = (int(total_line.group(1)), int(total_line.group(2))) if total_line else (0, 0)
    return {"passed": passed, "total": total, "ids": [i for _, i in lines],
            "failed_ids": [i for result, i in lines if result == "FAIL"], "output": output}


def score_clone(clone, prd, inputs):
    score = score_checks(clone, prd)
    if score is None and inputs["verify"]:
        score = score_script(clone, inputs["verify"], inputs["ship"])
    if score is None:
        score = {"passed": 0, "total": 0, "ids": [], "failed_ids": [],
                 "output": "no checks block in the PRD and no verify script\n"}
    return score


def is_full(score):
    return bool(score) and not score.get("error") and score["total"] > 0 \
        and score["passed"] == score["total"]


def keep_old(run_dir):
    """Move the previous run aside as result.N.json, score.N.json, ..."""
    n = 1
    while (run_dir / ("result.%d.json" % n)).exists():
        n += 1
    for name in ("result.json", "score.json", "diffstat.txt", "verify.txt"):
        path = run_dir / name
        if path.exists():
            path.rename(run_dir / ("%s.%d%s" % (path.stem, n, path.suffix)))


def cmd_run(args):
    repo = source_repo()
    inputs = resolve_inputs(args, repo)
    label = "%s-%s" % (inputs["id"], args.arm)
    run_dir = out_dir(args) / label
    result_path = run_dir / "result.json"

    if result_path.exists() and not args.force:
        score = read_json(run_dir / "score.json")
        print("skip %s: result exists (--force runs it again)" % label)
    else:
        if not shutil.which("claude"):
            raise ReplayError("`claude` is not on PATH")
        run_dir.mkdir(parents=True, exist_ok=True)
        keep_old(run_dir)
        clone = Path(tempfile.gettempdir()) / "pa-replay" / label
        setup, prd = make_clone(clone, inputs, repo)

        started = time.time()
        returncode, stdout, stderr = run_session(session_command(args, inputs), clone)
        wall = time.time() - started
        result, error = record_result(result_path, returncode, stdout, stderr)

        diff = compare_with_ship(clone, setup, inputs)  # before the checks touch the tree
        scored = score_clone(clone, prd, inputs)
        if error:
            scored.update(passed=0, failed_ids=scored["ids"])
        score = {"fixture": inputs["id"], "arm": args.arm, "model": args.model,
                 "effort": args.effort, "mode": args.mode, "budget_usd": args.budget,
                 "rules": str(inputs["rules"]) if inputs["rules"] else None,
                 "base": inputs["base"], "ship": inputs["ship"], "error": error,
                 "passed": scored["passed"], "total": scored["total"],
                 "failed_ids": scored["failed_ids"]}
        score.update(usage_numbers(result, wall))
        score.update({k: diff[k] for k in ("files_only_replay", "files_only_ship", "shortstat")})
        (run_dir / "diffstat.txt").write_text(
            "%s\n\nagainst the shipped commit: %s\nonly in replay: %s\nonly in ship: %s\n" % (
                diff["stat"], diff["shortstat"], " ".join(diff["files_only_replay"]),
                " ".join(diff["files_only_ship"])), encoding="utf-8")
        (run_dir / "verify.txt").write_text(scored["output"], encoding="utf-8")
        write_json(run_dir / "score.json", score)
        if args.keep:
            print("clone kept: %s" % clone)
        else:
            remove_clone(clone)

    if score:
        print("%s: %d/%d%s cost $%.2f turns %d -> %s" % (
            label, score["passed"], score["total"], " ERROR" if score["error"] else "",
            score["cost_usd"], score["turns"], run_dir))
    return 1 if args.expect_full and not is_full(score) else 0


# ---------------------------------------------------------------- compare / report

def load_scores(directory):
    scores = []
    for path in sorted(directory.glob("*/score.json")):
        score = read_json(path)
        if score:
            scores.append(score)
    return sorted(scores, key=lambda s: (s["fixture"], s["arm"]))


def print_table(rows):
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    for row in rows:
        print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip())


def cmd_compare(args):
    scores = {(s["fixture"], s["arm"]): s for s in load_scores(out_dir(args))}
    if args.fixtures:
        fixtures = [f.strip() for f in args.fixtures.split(",") if f.strip()]
    else:
        fixtures = sorted({f for f, arm in scores if arm in (args.arm, args.against)})
    if not fixtures:
        print("compare: no runs of %s or %s" % (args.arm, args.against), file=sys.stderr)
        return 1

    def ratio(score):
        return score["passed"] / score["total"] if score["total"] else 0.0

    rows = [["fixture", args.arm, args.against, "verdict"]]
    failed = False
    for fixture in fixtures:
        pair = [scores.get((fixture, arm)) for arm in (args.arm, args.against)]
        if None in pair:
            verdict = "missing"
        else:
            verdict = "below" if ratio(pair[0]) < ratio(pair[1]) else "ok"
        failed = failed or verdict != "ok"
        rows.append([fixture] + ["%d/%d" % (s["passed"], s["total"]) if s else "-" for s in pair]
                    + [verdict])
    print_table(rows)
    return 1 if failed else 0


def cmd_report(args):
    scores = load_scores(out_dir(args))
    if not scores:
        print("report: no runs in %s" % out_dir(args))
        return 0
    rows = [["fixture", "arm", "model", "effort", "mode", "cost_usd", "turns", "minutes",
             "score", "failed"]]
    for s in scores:
        failed = (["ERROR"] if s["error"] else []) + s["failed_ids"]
        if s.get("budget_usd") is not None:
            failed.append("(budget %s)" % s["budget_usd"])
        rows.append([s["fixture"], s["arm"], s["model"], s["effort"], s["mode"],
                     "%.2f" % s["cost_usd"], str(s["turns"]), "%.1f" % s["minutes"],
                     "%d/%d" % (s["passed"], s["total"]), " ".join(failed) or "-"])
    print_table(rows)
    return 0


# ---------------------------------------------------------------- main

def main(argv=None):
    parser = argparse.ArgumentParser(prog="replay.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command")
    sub.required = True

    p = sub.add_parser("run", help="execute a shipped PRD again and score it")
    p.add_argument("--fixture", help="read the inputs from %s/<ID>.json" % FIXTURES_DIR)
    p.add_argument("--prd-file", help="repository path of the PRD")
    p.add_argument("--ship", help="the commit that shipped it")
    p.add_argument("--base", help="the commit to start from (default: SHIP^)")
    p.add_argument("--prd-from", choices=["base", "ship"], help="where the PRD text comes from")
    p.add_argument("--arm", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--effort", required=True)
    p.add_argument("--mode", choices=["session", "subagent"], default="session")
    p.add_argument("--rules", help="working rules handed to the session")
    p.add_argument("--verify", help="scoring script for a PRD without a checks block")
    p.add_argument("--budget", type=float, help="--max-budget-usd; changes what is measured")
    p.add_argument("--out", help="result directory (default: <git dir>/pa-replay)")
    p.add_argument("--expect-full", action="store_true", help="exit 1 unless all checks pass")
    p.add_argument("--force", action="store_true", help="run again, keeping the old result")
    p.add_argument("--keep", action="store_true", help="do not remove the clone")
    p.add_argument("--overlay", nargs="+", help="working-tree paths added to the setup commit")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("compare", help="exit 1 if one arm scores below another")
    p.add_argument("--arm", required=True)
    p.add_argument("--against", required=True)
    p.add_argument("--fixtures", help="comma separated ids (default: every fixture of either arm)")
    p.add_argument("--out")
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("report", help="one row per run")
    p.add_argument("--out")
    p.set_defaults(func=cmd_report)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ReplayError as exc:
        print("replay: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
