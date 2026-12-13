#!/usr/bin/env python3
"""Report what the skill descriptions cost and whether they work as triggers.

Every skill description is part of every session's prefix, so it must start with
the situation that should load the skill and stay short.

    python3 scripts/skill_budget.py [--max-chars 560] [--max-avg 420]

Exits 1 when a description is missing, is not trigger-first, is longer than
--max-chars, or the average length is above --max-avg.
"""
import argparse
import re
import sys
from pathlib import Path

TRIGGERS = ("Use when ", "Use whenever ")


def split_frontmatter(text):
    """Return (frontmatter, body); the frontmatter is '' when there is none."""
    match = re.match(r"---\n(.*?)\n---(?:\n|$)", text, re.S)
    return (match.group(1), text[match.end():]) if match else ("", text)


def read_description(frontmatter):
    match = re.search(r"^description:[ \t]*(.*)$", frontmatter, re.M)
    if not match:
        return ""
    value = match.group(1).strip()
    if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1]
    # A block scalar (| or >) is not the one-line form the budget measures.
    return "" if value[:1] in ("|", ">") else value


def mentions(text, name):
    """True when text loads or points at the skill, not merely uses the word."""
    n = re.escape(name)
    pattern = (
        r"`{n}`|Skill\({n}\)|skills/{n}(?![\w-])|(?<![\w-]){n} skill\b"
        r"|^\s*-\s+{n}\s*$"
    ).format(n=n)
    return re.search(pattern, text, re.M) is not None


def read_all(directory):
    return {p.stem: p.read_text(encoding="utf-8") for p in sorted(directory.rglob("*.md"))}


def collect(root):
    claude = root / ".claude"
    commands = read_all(claude / "commands")
    agents = read_all(claude / "agents")
    skills = []
    for path in sorted((claude / "skills").glob("*/SKILL.md")):
        name = path.parent.name
        frontmatter, body = split_frontmatter(path.read_text(encoding="utf-8"))
        skills.append({
            "name": name,
            "description": read_description(frontmatter),
            "body_lines": len(body.strip().splitlines()),
            "references": len(list((path.parent / "references").glob("*.md"))),
            "commands": [c for c, text in commands.items() if mentions(text, name)],
            "agents": [a for a, text in agents.items() if mentions(text, name)],
        })
    return skills


def problems(skills, max_chars, max_avg):
    if not skills:
        return ["no skills found"]
    found = []
    for skill in skills:
        name, description = skill["name"], skill["description"]
        if not description:
            found.append("%s: no frontmatter description" % name)
            continue
        if not description.startswith(TRIGGERS):
            found.append("%s: description is not trigger-first" % name)
        if len(description) > max_chars:
            found.append("%s: description is %d characters (max %d)"
                         % (name, len(description), max_chars))
    average = average_length(skills)
    if average > max_avg:
        found.append("average description length %.1f is above %d" % (average, max_avg))
    return found


def average_length(skills):
    lengths = [len(s["description"]) for s in skills if s["description"]]
    return sum(lengths) / len(lengths) if lengths else 0.0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--max-chars", type=int, default=560)
    parser.add_argument("--max-avg", type=int, default=420)
    args = parser.parse_args(argv)

    skills = collect(args.root)
    print("%-28s %5s %-7s %4s %5s  loaded by" % ("skill", "chars", "trigger", "refs", "body"))
    for s in skills:
        print("%-28s %5d %-7s %4d %5d  commands: %s; agents: %s" % (
            s["name"], len(s["description"]),
            "yes" if s["description"].startswith(TRIGGERS) else "no",
            s["references"], s["body_lines"],
            ",".join(s["commands"]) or "-", ",".join(s["agents"]) or "-"))
    print("total: %d skills, %d description characters, average %.1f" % (
        len(skills), sum(len(s["description"]) for s in skills), average_length(skills)))

    found = problems(skills, args.max_chars, args.max_avg)
    for line in found:
        print("FAIL " + line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
