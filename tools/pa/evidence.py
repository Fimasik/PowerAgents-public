#!/usr/bin/env python3
"""Build the evidence pack a reviewer reads instead of re-collecting it.

  evidence.py pack [--prd PATH] [--base REF] [--out FILE] [--cap N]

One markdown file with:
  - a summary: the spec path, its risk and class, how many checks ran and whether
    every one was green, how many lines changed, and a base warning when the diff
    cannot be trusted (the inputs of the /pizdej risk rule);
  - the PRD's checks (`prd.py verify --json --verbose`, run once): criteria ids,
    a result row per check, and the command and output tail of each failed one;
  - each non-empty `checks` command from `.poweragents/config.json` except `blast`:
    the command, its exit code and its last 30 lines;
  - `git diff --stat <base>`, new and deleted files (untracked files count as new);
  - the diff against <base> (working tree included), at most --cap lines and
    --cap-bytes bytes per file; a file over a cap, and every binary file, is listed
    with its size so the reader opens it by range;
  - the output of the optional `checks.blast` command.

"Checks green: yes" needs at least one executed check and no failed one; a malformed
config is reported and counts as not green.

--base default: the merge base of HEAD and the landing target (the config's
`landing.target`, then `main`, then `master`); none of them exists → exit 2, pass
--base. A base equal to HEAD (the work sits on the target or has landed) gives a
`Base warning` line. --out default: <git common dir>/pa-evidence/<slug>.md.
Exit 0 even when checks fail (the failures are the evidence); 2 on a usage error.

Stdlib only, Python >= 3.9.
"""
import argparse
import fnmatch
import json
import os
import re
import signal
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRD_TOOL = HERE / "prd.py"
sys.path.insert(0, str(HERE))
import prd as prd_tool  # noqa: E402  (load_checks: the PRD's check commands)

CONFIG = ".poweragents/config.json"
CAP = 400
CAP_BYTES = 40000
TAIL = 30
TIMEOUT = 600
SNIFF = 8000
FRONT = re.compile(r"\A---\n(.*?)\n---\n", re.S)


class PackError(Exception):
    """Inputs the pack cannot be built from."""


def git(root, *args):
    proc = subprocess.run(["git", "--literal-pathspecs", "-c", "core.quotepath=off"] + list(args),
                          cwd=str(root),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          universal_newlines=True, errors="replace")
    return proc.returncode, proc.stdout


def tail(text, n=TAIL):
    lines = text.rstrip("\n").splitlines()
    return "\n".join(lines[-n:])


def run(cmd, root):
    # its own process group: a timeout ends everything the command started
    proc = subprocess.Popen(["bash", "-c", cmd], cwd=str(root), stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, universal_newlines=True,
                            errors="replace", start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=TIMEOUT)
        return proc.returncode, out
    except subprocess.TimeoutExpired:
        # TERM first: prd.py verify then ends the checks it started in their own sessions
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        try:  # bounded: a child that left the group may still hold the pipe open
            proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.stdout.close()
            proc.wait()
        return 124, "timeout after %d s" % TIMEOUT


def fence(text):
    body = text if text.strip() else "(no output)"
    return "```\n%s\n```" % body.rstrip("\n").replace("```", "` ` `")


def quote(s):
    return "'" + s.replace("'", "'\\''") + "'"


# ---------------------------------------------------------------- inputs

def load_config(root):
    """(config dict, problems). A malformed file or section is a problem, not a crash."""
    path = Path(root) / CONFIG
    if not path.is_file():
        return {}, []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return {}, ["%s is not valid JSON: %s" % (CONFIG, exc)]
    if not isinstance(data, dict):
        return {}, ["%s is not a JSON object" % CONFIG]
    problems = []
    for key in ("checks", "landing"):
        if key in data and not isinstance(data[key], dict):
            problems.append("`%s` in %s is not an object; ignored" % (key, CONFIG))
            data[key] = {}
    for name, cmd in (data.get("checks") or {}).items():
        if not isinstance(cmd, str):
            problems.append("`checks.%s` is not a command string; not run" % name)
    return data, problems


def ref_exists(root, ref):
    return git(root, "rev-parse", "--verify", "--quiet", ref + "^{commit}")[0] == 0


def merge_base(root, ref):
    code, out = git(root, "merge-base", "HEAD", ref)
    if code != 0 or not out.strip():
        raise PackError("%s and HEAD have no merge base; pass --base" % ref)
    return out.strip()


def local_branch(root, name):
    return git(root, "show-ref", "--verify", "--quiet", "refs/heads/" + name)[0] == 0


def default_base(root, config):
    """(merge base, the ref it came from). A configured landing.target must be a local
    branch: falling back to another branch would diff against the wrong history."""
    target = (config.get("landing") or {}).get("target")
    if isinstance(target, str) and target:
        if not local_branch(root, target):
            raise PackError("landing.target `%s` is not a local branch; fetch it as a local "
                            "branch or pass --base" % target)
        return merge_base(root, target), target
    for ref in ("main", "master"):
        if local_branch(root, ref):
            return merge_base(root, ref), ref
    raise PackError("no landing target to diff against (no landing.target, no main, no master); "
                    "pass --base")


def base_warning(root, base, ref):
    head = git(root, "rev-parse", "HEAD")[1].strip()
    if git(root, "rev-parse", base + "^{commit}")[1].strip() == head:
        return ("the merge base of `%s` and HEAD is HEAD - the work sits on the landing target or "
                "has already landed, so only uncommitted changes show; pass --base <commit before "
                "the work>" % ref)
    return ""


def prd_front(text):
    m = FRONT.match(text)
    fields = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line and not line.startswith((" ", "\t", "-")):
                key, value = line.split(":", 1)
                fields[key.strip()] = value.strip()
    return fields


def prd_results(prd, root):
    """Return (front matter fields, verify JSON or None, error text, {id: cmd})."""
    try:
        text = (Path(root) / prd).read_text(encoding="utf-8")
    except OSError as exc:
        return {}, None, "cannot read %s: %s" % (prd, exc), {}
    checks, _ = prd_tool.load_checks(text)
    cmds = {c.get("id"): c.get("cmd", "") for c in (checks or []) if isinstance(c, dict)}
    code, out = run("%s %s verify %s --json --verbose --root %s" % (
        quote(sys.executable), quote(str(PRD_TOOL)), quote(prd), quote(str(root))), root)
    try:  # stderr is merged in: decode the first JSON document, ignore the rest
        data = json.JSONDecoder().raw_decode(out[out.index("{"):])[0] if "{" in out else None
    except ValueError:
        data = None
    if data is None:
        return prd_front(text), None, tail(out) or "prd.py verify exited %d" % code, cmds
    return prd_front(text), data, "", cmds


def parse_touch(raw):
    """`[a, b/c.py]` from PRD front matter -> ['a', 'b/c.py']."""
    raw = (raw or "").strip()
    if raw.startswith("[") and raw.endswith("]"):
        raw = raw[1:-1]
    return [p.strip().strip("'\"") for p in raw.split(",") if p.strip()]


def in_touch(path, touch):
    for entry in touch:
        entry = entry.rstrip("/")
        if path == entry or path.startswith(entry + "/") or fnmatch.fnmatchcase(path, entry):
            return True
    return False


def is_binary(data):
    return b"\0" in data[:SNIFF]


def changes(root, base):
    """Per-file dicts: status, path, added, deleted, diff text, untracked, binary, bytes."""
    files = []
    code, names = git(root, "diff", "--name-status", "-z", "--no-renames", base)
    if code != 0:
        raise PackError("git diff against %s failed" % base)
    numstat = {}
    for record in git(root, "diff", "--numstat", "-z", "--no-renames", base)[1].split("\0"):
        parts = record.split("\t", 2)
        if len(parts) == 3:
            binary = parts[0] == "-" and parts[1] == "-"
            add = int(parts[0]) if parts[0].isdigit() else 0
            rem = int(parts[1]) if parts[1].isdigit() else 0
            numstat[parts[2]] = (add, rem, binary)
    fields = names.split("\0")
    for i in range(0, len(fields) - 1, 2):
        status, path = fields[i][:1], fields[i + 1]
        if not status or not path:
            continue
        add, rem, binary = numstat.get(path, (0, 0, False))
        diff = "" if binary else git(root, "diff", "--no-renames", base, "--", path)[1]
        full = Path(root) / path
        size = full.stat().st_size if full.is_file() else 0
        files.append({"status": status, "path": path, "add": add, "rem": rem, "diff": diff,
                      "untracked": False, "binary": binary, "bytes": size})
    for path in filter(None, git(root, "ls-files", "-z", "--others", "--exclude-standard")[1].split("\0")):
        try:
            data = (Path(root) / path).read_bytes()
        except OSError:
            continue
        entry = {"status": "A", "path": path, "rem": 0, "untracked": True, "bytes": len(data),
                 "binary": is_binary(data), "add": 0, "diff": ""}
        if not entry["binary"]:
            lines = data.decode("utf-8", errors="replace").splitlines()
            entry["add"] = len(lines)
            entry["diff"] = "--- /dev/null\n+++ b/%s (untracked)\n%s" % (
                path, "".join("+%s\n" % l for l in lines))
        files.append(entry)
    return files


# ---------------------------------------------------------------- render

def split_inline(files, cap, cap_bytes):
    """(files to inline, lines naming the files that are not inlined)."""
    inline, over = [], []
    for f in files:
        lines = f["diff"].rstrip("\n").splitlines()
        size = len(f["diff"].encode("utf-8", errors="replace"))
        if f["binary"]:
            over.append("- `%s`: binary, %d bytes — not inlined" % (f["path"], f["bytes"]))
        elif len(lines) > cap:
            over.append("- `%s`: %d diff lines (+%d -%d), over the line cap — open it by range"
                        % (f["path"], len(lines), f["add"], f["rem"]))
        elif size > cap_bytes:
            over.append("- `%s`: %d diff bytes (+%d -%d lines), over the byte cap — open it by range"
                        % (f["path"], size, f["add"], f["rem"]))
        else:
            inline.append(f)
    return inline, over


def render_checks(root, prd, config, problems):
    """(spec lines, check lines, front matter, executed count, green, manual count)."""
    spec = ["## Spec", ""]
    checks = ["## Checks", ""]
    front, executed, failed, manual = {}, 0, 0, 0
    if prd:
        front, verify, verify_error, cmds = prd_results(prd, root)
        spec.append("- PRD: `%s` (%s)" % (prd, front.get("id", "no id")))
        checks += ["### PRD checks (`prd.py verify --json --verbose`)", ""]
        if verify is None:
            failed += 1
            checks += ["prd.py verify failed:", "", fence(verify_error), ""]
        else:
            rows = verify.get("checks", [])
            ids = [c["id"] for c in rows if c.get("kind", "new") != "guard"]
            spec.append("- Acceptance criteria: %s" % (", ".join(ids) or "none"))
            checks += ["| id | kind | result |", "|---|---|---|"]
            details = []
            for c in rows:
                result = c.get("result")
                checks.append("| %s | %s | %s |" % (c.get("id"), c.get("kind", "new"), result))
                if result == "MANUAL":
                    manual += 1
                    continue
                executed += 1
                if result == "FAIL":
                    failed += 1
                    details += ["#### %s failed: `%s`" % (c.get("id"), cmds.get(c.get("id"), "")),
                                "", fence(tail(c.get("output", ""))), ""]
                elif result == "BLOCKED":  # the safety gate did not run it: counts as failed
                    failed += 1
                    details += ["#### %s blocked (not run): `%s`" % (c.get("id"),
                                                                    cmds.get(c.get("id"), "")),
                                "", fence(c.get("reason", "")), ""]
            checks += [""] + details
    else:
        spec.append("No PRD given: diff-only pack.")

    checks += ["### Project checks (`%s`)" % CONFIG, ""]
    for problem in problems:
        checks.append("- config problem: %s" % problem)
    if problems:
        checks.append("")
    configured = [(k, v) for k, v in (config.get("checks") or {}).items()
                  if k != "blast" and isinstance(v, str) and v.strip()]
    if not configured:
        checks += ["no `checks` configured.", ""]
    for name, cmd in configured:
        code, output = run(cmd, root)
        executed += 1
        if code != 0:
            failed += 1
        checks += ["#### %s: `%s` — exit %d" % (name, cmd, code), "", fence(tail(output)), ""]
    green = executed > 0 and failed == 0 and not problems
    return spec, checks, front, executed, green, manual


def render(root, prd, base, label, cap, cap_bytes, config, problems, warning):
    head = git(root, "rev-parse", "--short", "HEAD")[1].strip()
    base_sha = git(root, "rev-parse", "--short", base)[1].strip()
    files = changes(root, base)
    text_files = [f for f in files if not f["binary"]]
    changed = sum(f["add"] + f["rem"] for f in text_files)

    out = ["# Evidence pack", "",
           "Built %s by tools/pa/evidence.py. Base: %s (%s), HEAD %s, working tree included."
           % (datetime.now().strftime("%Y-%m-%d %H:%M"), label, base_sha, head), ""]
    spec, checks, front, executed, green, manual = render_checks(root, prd, config, problems)
    if green:
        green_text = "yes"
    elif executed == 0:
        green_text = "no (no check was run)"
    else:
        green_text = "no"
    summary = ["## Summary", "",
               "- Spec: %s" % ("`%s`" % prd if prd else "none (diff only)"),
               "- Risk: %s" % front.get("risk", "unknown"),
               "- Class: %s" % front.get("class", "unknown"),
               "- Checks run: %d" % executed,
               "- Checks green: %s" % green_text,
               "- Manual checks: %d" % manual,
               "- Changed lines: %d in %d files" % (changed, len(files))]
    inline, over = split_inline(files, cap, cap_bytes)
    summary.append("- Files not inlined: %d (over a cap or binary)" % len(over))
    if prd:
        touch = parse_touch(front.get("touch"))
        outside = [f["path"] for f in files if f["path"] != prd and not in_touch(f["path"], touch)]
        summary.append("- Status: %s" % front.get("status", "unknown"))
        summary.append("- Outside touch: %s" % (", ".join("`%s`" % p for p in outside) or "none"))
    if warning:
        summary.append("- Base warning: %s" % warning)
    summary.append("")

    stat = git(root, "diff", "--stat", base)[1].rstrip()
    untracked = [f["path"] for f in files if f["untracked"]]
    if untracked:
        stat += "\n untracked: %s" % ", ".join(untracked)
    diffstat = ["## Diff stat (`git diff --stat %s`)" % base_sha, "",
                fence(stat if files else "No changes between base and the working tree."), ""]
    new = [f["path"] for f in files if f["status"] == "A"]
    deleted = [f["path"] for f in files if f["status"] == "D"]
    nd = ["## New and deleted files", "",
          "- new: %s" % (", ".join("`%s`" % p for p in new) or "none"),
          "- deleted: %s" % (", ".join("`%s`" % p for p in deleted) or "none"), ""]
    diff = ["## Diff (cap %d lines and %d bytes per file)" % (cap, cap_bytes), ""]
    if not files:
        diff += ["No changes between base and the working tree.", ""]
    for f in inline:
        diff += ["### %s" % f["path"], "", "```diff",
                 f["diff"].rstrip("\n").replace("```", "` ` `"), "```", ""]
    if over:
        diff += ["Files not inlined:", ""] + over + [""]

    blast_cmd = (config.get("checks") or {}).get("blast")
    blast = []
    if isinstance(blast_cmd, str) and blast_cmd.strip():
        code, output = run(blast_cmd, root)
        blast = ["## Blast radius (`%s` — exit %d)" % (blast_cmd, code), "", fence(tail(output, 60)), ""]

    return "\n".join(out + summary + spec + [""] + checks + diffstat + nd + diff + blast)


def slug(root, prd):
    if prd:
        return Path(prd).stem
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD")[1].strip()
    if branch and branch != "HEAD":
        return re.sub(r"[^A-Za-z0-9._-]+", "-", branch)
    return "head-" + git(root, "rev-parse", "--short", "HEAD")[1].strip()


def cmd_pack(args):
    code, top = git(".", "rev-parse", "--show-toplevel")
    if code != 0:
        print("evidence: not inside a git repository", file=sys.stderr)
        return 2
    root = Path(top.strip())
    config, problems = load_config(root)
    if args.prd and not (root / args.prd).is_file():
        print("evidence: no PRD at %s" % args.prd, file=sys.stderr)
        return 2
    try:
        if args.base:
            if not ref_exists(root, args.base):
                raise PackError("unknown base %s" % args.base)
            ref = args.base
            base = merge_base(root, ref)
        else:
            base, ref = default_base(root, config)
        label = "merge base of `%s` and HEAD" % ref
        text = render(root, args.prd, base, label, args.cap, args.cap_bytes, config, problems,
                      base_warning(root, base, ref))
    except PackError as exc:
        print("evidence: %s" % exc, file=sys.stderr)
        return 2
    if args.out:
        out = Path(args.out)
    else:
        common = Path(git(root, "rev-parse", "--git-common-dir")[1].strip())
        if not common.is_absolute():
            common = root / common
        out = common / "pa-evidence" / ("%s.md" % slug(root, args.prd))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(out)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="evidence.py", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("pack")
    p.add_argument("--prd", help="PRD path relative to the repository root")
    p.add_argument("--base", help="git ref to diff against")
    p.add_argument("--out", help="output file")
    p.add_argument("--cap", type=int, default=CAP, help="max diff lines inlined per file")
    p.add_argument("--cap-bytes", type=int, default=CAP_BYTES, help="max diff bytes inlined per file")
    p.set_defaults(func=cmd_pack)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
