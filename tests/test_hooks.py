#!/usr/bin/env python3
"""
Integration tests for Jarvis's Claude Code hooks.

Each test runs a hook exactly the way Claude Code does: through hooks/hooks.json's
wrapper (scripts/run_py.sh), with the event's JSON on stdin, and checks the exit code
and JSON output. Every test gets its own throwaway JARVIS_HOME and guard folder, so
nothing touches ~/.claude.

Run from the repo root:   python3 -m unittest discover -s tests -v
Needs: Python 3 standard library, bash and git.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
WRAPPER = os.path.join(SCRIPTS, "run_py.sh")


class HookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jarvis-test-")
        self.home = os.path.join(self.tmp, "home")
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("JARVIS_")}
        self.env.update(JARVIS_HOME=self.home, JARVIS_GUARD_DIR=os.path.join(self.home, "guard"))
        self.session = "test-session"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def hook(self, script, *args, payload=None, env=None):
        """Run a hook like Claude Code does. Returns (exit_code, parsed_json_or_None, stderr)."""
        e = dict(self.env, **(env or {}))
        p = subprocess.run(["bash", WRAPPER, script, *args], input=json.dumps(payload or {}),
                           capture_output=True, text=True, env=e, timeout=30)
        out = p.stdout.strip()
        return p.returncode, (json.loads(out) if out else None), p.stderr

    # --- helpers for tool events ---
    def tool(self, name, tool_input, **extra):
        return dict(session_id=self.session, tool_name=name, tool_input=tool_input, **extra)

    def pre(self, name, tool_input):
        return self.hook("jarvis_guard.py", "pre", payload=self.tool(name, tool_input))

    def ok(self, name, tool_input, **extra):
        return self.hook("jarvis_guard.py", "post", payload=self.tool(name, tool_input, **extra))

    def failed(self, name, tool_input, error="exit code 1"):
        return self.hook("jarvis_guard.py", "fail", payload=self.tool(name, tool_input, error=error))

    def stop(self, active=False):
        return self.hook("jarvis_verify.py", payload=dict(session_id=self.session, stop_hook_active=active))

    def stats(self):
        with open(os.path.join(self.home, "stats.json")) as f:
            return json.load(f)

    @staticmethod
    def context(out):
        return (out or {}).get("hookSpecificOutput", {}).get("additionalContext", "")


class GuardTests(HookTest):
    """Loop guard: only failures count; warn at 2, block at 4; an edit resets."""

    def test_repeated_successful_calls_are_never_blocked(self):
        cmd = {"command": "npm test"}
        for _ in range(20):
            code, _, _ = self.pre("Bash", cmd)
            self.assertEqual(code, 0)
            code, out, _ = self.ok("Bash", cmd)
            self.assertEqual(code, 0)
            self.assertNotIn("jarvis-guard", self.context(out))

    def test_repeated_screenshots_are_never_blocked(self):
        shot = {"action": "screenshot"}
        for _ in range(10):
            self.assertEqual(self.pre("mcp__browser__computer", shot)[0], 0)
            self.ok("mcp__browser__computer", shot)

    def test_warns_at_two_failures_and_blocks_after_four(self):
        cmd = {"command": "make build"}
        results = []
        for i in range(1, 5):
            self.assertEqual(self.pre("Bash", cmd)[0], 0, f"try {i} should be allowed")
            _, out, _ = self.failed("Bash", cmd)
            results.append(self.context(out))
        self.assertEqual(results[0], "", "1 failure: no warning")
        self.assertIn("failed 2 times", results[1])
        self.assertIn("failed 3 times", results[2])
        code, _, err = self.pre("Bash", cmd)
        self.assertEqual(code, 2, "5th identical try after 4 failures must be blocked")
        self.assertIn("BLOCKED", err)
        self.assertEqual(self.stats().get("loops_blocked"), 1)

    def test_different_calls_do_not_add_up(self):
        for i in range(6):
            cmd = {"command": f"make target{i}"}
            self.assertEqual(self.pre("Bash", cmd)[0], 0)
            self.failed("Bash", cmd)

    def test_file_edit_resets_failures(self):
        cmd = {"command": "pytest"}
        for _ in range(4):
            self.pre("Bash", cmd)
            self.failed("Bash", cmd)
        self.assertEqual(self.pre("Bash", cmd)[0], 2)
        self.ok("Edit", {"file_path": "/p/app.py", "old_string": "a", "new_string": "b"})
        self.assertEqual(self.pre("Bash", cmd)[0], 0, "after an edit the retry is a new attempt")

    def test_success_clears_that_calls_failures(self):
        cmd = {"command": "pytest"}
        for _ in range(3):
            self.failed("Bash", cmd)
        self.ok("Bash", cmd)
        self.failed("Bash", cmd)
        _, out, _ = self.failed("Bash", cmd)
        self.assertIn("failed 2 times", self.context(out), "count restarted after the success")

    def test_own_block_and_user_interrupt_are_not_counted(self):
        cmd = {"command": "make"}
        self.failed("Bash", cmd, error="[jarvis-guard] BLOCKED: ...")
        self.hook("jarvis_guard.py", "fail", payload=self.tool("Bash", cmd, error="x", is_interrupt=True))
        self.assertEqual(self.pre("Bash", cmd)[0], 0)
        _, out, _ = self.failed("Bash", cmd)
        self.assertEqual(self.context(out), "", "only 1 real failure so far")

    def test_ignored_tools_and_off_switch(self):
        for _ in range(6):
            self.failed("TodoWrite", {"todos": []})
        self.assertEqual(self.pre("TodoWrite", {"todos": []})[0], 0)
        cmd = {"command": "x"}
        for _ in range(5):
            self.failed("Bash", cmd)
        code, _, _ = self.hook("jarvis_guard.py", "pre", payload=self.tool("Bash", cmd), env={"JARVIS_GUARD_OFF": "1"})
        self.assertEqual(code, 0)

    def test_bad_input_fails_open(self):
        p = subprocess.run(["bash", WRAPPER, "jarvis_guard.py", "pre"], input="not json",
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 0)

    def test_token_alert_when_crossing_step(self):
        transcript = os.path.join(self.tmp, "session.jsonl")
        with open(transcript, "w") as f:
            for i in range(3):
                f.write(json.dumps({"type": "assistant", "message": {"id": f"m{i}", "model": "x", "usage": {
                    "input_tokens": 100, "cache_creation_input_tokens": 0, "output_tokens": 100}}}) + "\n")
        env = {"JARVIS_TOKEN_STEP": "500", "JARVIS_TOKEN_EVERY": "1"}
        code, out, _ = self.hook("jarvis_guard.py", "post", env=env,
                                 payload=self.tool("Read", {"file_path": "a"}, transcript_path=transcript))
        self.assertEqual(code, 0)
        self.assertIn("600", self.context(out))
        code, out, _ = self.hook("jarvis_guard.py", "post", env=env,
                                 payload=self.tool("Read", {"file_path": "b"}, transcript_path=transcript))
        self.assertIsNone(out, "no second alert until the next 500")


class VerifyTests(HookTest):
    """'Did you test it?' Stop hook, fed by the guard's records."""

    def test_code_edit_without_test_is_sent_back_once(self):
        self.ok("Edit", {"file_path": "/p/src/login.ts"})
        code, out, _ = self.stop()
        self.assertEqual(code, 0)
        self.assertEqual(out["decision"], "block")
        self.assertIn("login.ts", out["reason"])
        self.assertEqual(self.stats().get("untested_finishes_caught"), 1)

    def test_never_fires_twice_in_a_row(self):
        self.ok("Edit", {"file_path": "/p/a.py"})
        self.assertIsNone(self.stop(active=True)[1])

    def test_edit_then_test_passes(self):
        self.ok("Write", {"file_path": "/p/a.py"})
        self.ok("Bash", {"command": "python -m pytest -q"})
        self.assertIsNone(self.stop()[1])

    def test_failing_test_still_counts_as_checked(self):
        self.ok("Edit", {"file_path": "/p/a.go"})
        self.failed("Bash", {"command": "go test ./..."})
        self.assertIsNone(self.stop()[1])

    def test_edit_after_test_needs_another_check(self):
        self.ok("Edit", {"file_path": "/p/a.py"})
        self.ok("Bash", {"command": "pytest"})
        self.ok("Edit", {"file_path": "/p/b.py"})
        self.assertEqual(self.stop()[1]["decision"], "block")

    def test_docs_and_config_edits_are_left_alone(self):
        for path in ("/p/README.md", "/p/notes.txt", "/p/config.json", "/p/.env.example"):
            self.ok("Edit", {"file_path": path})
        self.assertIsNone(self.stop()[1])

    def test_mobile_checks_count(self):
        for cmd in ("flutter test", "flutter analyze", "./gradlew testDebugUnitTest", "xcodebuild test -scheme App",
                    "fastlane scan", "detox test -c ios.sim.debug", "maestro test flows/", "swiftlint", "./gradlew detekt"):
            with self.subTest(command=cmd):
                self.ok("Edit", {"file_path": "/p/lib/main.dart"})
                self.ok("Bash", {"command": cmd})
                self.assertIsNone(self.stop()[1])
        self.ok("Edit", {"file_path": "/p/App/LoginView.swift"})
        self.ok("Bash", {"command": "fastlane beta"})  # an upload, not a check
        self.assertEqual(self.stop()[1]["decision"], "block")

    def test_non_test_commands_do_not_count(self):
        self.ok("Edit", {"file_path": "/p/a.rb"})
        self.ok("Bash", {"command": "ls -la && cat a.rb"})
        self.assertEqual(self.stop()[1]["decision"], "block")

    def test_each_turn_starts_clean(self):
        self.ok("Edit", {"file_path": "/p/a.py"})
        self.stop()  # sent back, state cleared
        self.assertIsNone(self.stop()[1], "next turn with no edits: quiet")

    def test_off_switch(self):
        self.ok("Edit", {"file_path": "/p/a.py"})
        code, out, _ = self.hook("jarvis_verify.py", payload={"session_id": self.session}, env={"JARVIS_VERIFY_CHECK": "0"})
        self.assertIsNone(out)


class SafetyTests(HookTest):
    """Safety net: asks only when work can really be lost; passes routine commands; remembers 'allow'."""

    def setUp(self):
        super().setUp()
        self.repo = os.path.realpath(os.path.join(self.tmp, "repo"))
        os.makedirs(self.repo)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@t")
        self.git("config", "user.name", "t")
        self.write("a.txt", "x\n")
        self.git("add", "a.txt")
        self.git("commit", "-qm", "init")

    def git(self, *a):
        return subprocess.run(["git", *a], cwd=self.repo, check=True, capture_output=True, text=True).stdout

    def write(self, name, text):
        path = os.path.join(self.repo, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)

    def check(self, command, cwd=None, env=None):
        code, out, _ = self.hook("jarvis_safety.py", env=env, payload={"session_id": self.session, "tool_name": "Bash",
                                                                       "cwd": cwd or self.repo, "tool_input": {"command": command}})
        self.assertEqual(code, 0, "safety hook must never block by exit code")
        if out is None:
            return None
        hso = out["hookSpecificOutput"]
        self.assertEqual(hso["permissionDecision"], "ask", "it may only ever ask, never allow or deny")
        return hso["permissionDecisionReason"]

    def asks(self, command, **kw):
        why = self.check(command, **kw)
        self.assertIsNotNone(why, f"should ask before: {command}")
        return why

    def passes(self, command, **kw):
        self.assertIsNone(self.check(command, **kw), f"should pass: {command}")

    # --- push ---
    def test_force_push_asks_only_for_shared_branches(self):
        for c in ("git push --force origin main", "git push -f", "git push --force-with-lease origin main",
                  "git push origin +main", "git push -f origin HEAD:develop", "git push -f origin release/2.0",
                  "git push --mirror", "git push --all --force"):
            with self.subTest(command=c):
                self.asks(c)
        self.git("checkout", "-qb", "feature/login")
        for c in ("git push -f", "git push --force-with-lease", "git push -f origin feature/login",
                  "git push origin +feature/login", "git push --force origin HEAD"):
            with self.subTest(command=c):
                self.passes(c)

    def test_remote_delete_asks_only_for_shared_branches(self):
        self.asks("git push origin --delete main")
        self.asks("git push origin :staging")
        self.passes("git push origin --delete feature/old")
        self.passes("git push origin :feature/old")
        self.passes("git push origin main")

    # --- reset / clean / checkout ---
    def test_reset_hard_asks_only_when_something_is_lost(self):
        self.passes("git reset --hard")                       # clean tree: nothing to lose
        self.write("a.txt", "changed\n")
        self.assertIn("uncommitted", self.asks("git reset --hard"))
        self.git("checkout", "--", "a.txt")
        self.write("b.txt", "1\n"); self.git("add", "b.txt"); self.git("commit", "-qm", "two")
        self.assertIn("drops commits", self.asks("git reset --hard HEAD~1"))
        self.git("branch", "ahead")
        self.git("reset", "-q", "--hard", "HEAD~1")
        self.passes("git reset --hard ahead")                 # fast-forward: nothing lost

    def test_clean_asks_only_when_files_would_go(self):
        self.passes("git clean -fd")
        self.write("junk/tmp.log", "x")
        self.assertIn("1 untracked", self.asks("git clean -fd"))
        self.passes("git clean -nd")                          # dry run

    def test_discard_all_asks_only_when_there_are_changes(self):
        for c in ("git checkout -- .", "git restore ."):
            with self.subTest(command=c):
                self.passes(c)
        self.write("a.txt", "changed\n")
        for c in ("git checkout -- .", "git checkout .", "git restore ."):
            with self.subTest(command=c):
                self.asks(c)
        self.passes("git restore --staged .")                 # only unstages
        self.passes("git checkout -- a.txt")                  # one file: normal work

    def test_branch_delete_asks_only_for_unmerged_work(self):
        self.git("branch", "merged-one")
        self.passes("git branch -D merged-one")
        self.git("checkout", "-qb", "wip")
        self.write("w.txt", "1\n"); self.git("add", "w.txt"); self.git("commit", "-qm", "wip")
        self.git("checkout", "-q", "main")
        self.assertIn("`wip`", self.asks("git branch -D wip"))
        self.passes("git branch -d wip")                      # git itself refuses unmerged -d

    def test_stash_drop_always_asks(self):
        self.asks("git stash drop")
        self.asks("git stash clear")

    # --- rm --- (paths are only worked out, never touched, so the project can be a made-up
    # folder outside the temp area; a real temp project would make its neighbours "temp space")
    FAKE_PROJECT = os.path.join(os.path.expanduser("~"), "jarvis-test-project")

    def test_rm_asks_for_dangerous_targets(self):
        for c in ("rm -rf /", "rm -rf ~", "rm -rf ~/", "rm -rf $HOME", 'rm -rf "$HOME"', "rm -rf ~/Documents",
                  "rm -rf .", "rm -rf *", "rm -rf ./*", "rm -rf ..", "rm -rf ../other", "rm -fr /usr/local/x",
                  "sudo rm -rf /var/lib/x", "rm -rf $UNKNOWN_VAR", "rm -rf ${UNSET}/", "rm -rf $(pwd)",
                  "cd ~ && rm -rf Documents", "cd .. && rm -rf jarvis-test-project"):
            with self.subTest(command=c):
                self.asks(c, cwd=self.FAKE_PROJECT)

    def test_rm_passes_routine_cleanup(self):
        tmpdir = os.path.realpath(tempfile.gettempdir())
        for c in ("rm -rf node_modules", "rm -rf ./dist build", "rm -rf build/*", "rm -rf src/generated",
                  "rm -rf /tmp/jarvis-x", f"rm -rf {tmpdir}/x",
                  "S=/tmp/scratch; rm -rf $S/g3 $S/h3", "export D=/tmp/x && rm -rf \"$D\"",
                  "rm -rf ~/Library/Developer/Xcode/DerivedData", "rm -rf ~/Library/Developer/Xcode/DerivedData/*",
                  "rm -rf ~/Library/Caches/com.example.app", "rm -rf ~/.cache/pip", "rm a.txt", "rm -r build",
                  "cd /tmp && rm -rf scratch"):
            with self.subTest(command=c):
                self.passes(c, cwd=self.FAKE_PROJECT)

    def test_rm_tmpdir_depends_on_whether_it_is_set(self):
        # macOS always sets $TMPDIR; Linux often doesn't, and then `$TMPDIR/cache` is really `/cache`.
        set_env = {"TMPDIR": os.path.realpath(tempfile.gettempdir())}
        self.passes("rm -rf $TMPDIR/cache", cwd=self.FAKE_PROJECT, env=set_env)
        self.passes("rm -rf ${TMPDIR}/cache", cwd=self.FAKE_PROJECT, env=set_env)
        self.env.pop("TMPDIR", None)
        self.asks("rm -rf $TMPDIR/cache", cwd=self.FAKE_PROJECT)

    # --- sql ---
    def test_sql(self):
        for c in ("psql -c 'DROP TABLE users'", "mysql -e 'DELETE FROM orders;'", "psql -c 'TRUNCATE sessions'",
                  "redis-cli flushall"):
            with self.subTest(command=c):
                self.asks(c)
        for c in ("psql -c 'DELETE FROM orders WHERE id = 1'", "psql -c 'SELECT 1'", "echo 'drop table'"):
            with self.subTest(command=c):
                self.passes(c)

    # --- secrets ---
    def test_asks_before_committing_an_env_file(self):
        self.write(".env", "API_KEY=abc\n")
        self.assertIn(".env", self.asks("git add . && git commit -m x"))

    def test_harmless_config_files_pass(self):
        self.write(".env.example", "API_KEY=\n")
        self.write(".npmrc", "registry=https://registry.npmjs.org/\n")
        self.git("add", ".env.example", ".npmrc")
        self.passes("git commit -m x")

    def test_asks_before_committing_real_looking_keys(self):
        cases = {
            "AWS access key": 'aws = "AKIAABCDEFGHIJKLMNOP"\n',
            "private key": "-----BEGIN RSA PRIVATE KEY-----\nabc\n",
            "GitHub token": "t = 'ghp_" + "a" * 36 + "'\n",
            "npm token": "//registry.npmjs.org/:_authToken=npm_" + "b" * 36 + "\n",
            "hard-coded password": 'password = "Hv9#kq2LmZ7pRw"\n',
        }
        for what, content in cases.items():
            with self.subTest(what=what):
                self.write("c.py", content)
                self.git("add", "c.py")
                self.asks("git commit -m x")
                self.git("reset", "-q")

    def test_placeholder_passwords_pass(self):
        self.write("tests/conftest.py", 'password = "test-password-123"\napi_key = "your-api-key-here"\nsecret = "changeme-please"\n')
        self.git("add", "tests/conftest.py")
        self.passes("git commit -m x")

    def test_commit_all_flag_scans_unstaged_changes(self):
        self.write("a.txt", 'key = "AKIAABCDEFGHIJKLMNOP"\n')
        self.asks("git commit -am x")

    def test_clean_commit_passes(self):
        self.write("c.py", "print('hello')\n")
        self.git("add", "c.py")
        self.passes("git commit -m x")

    # --- remembering 'allow' ---
    def test_allowed_command_is_not_asked_again_this_session(self):
        cmd = "git push -f origin main"
        self.asks(cmd)
        # Claude Code ran it after the prompt, so the user allowed it:
        self.hook("jarvis_guard.py", "post", payload=self.tool("Bash", {"command": cmd}, cwd=self.repo))
        self.passes(cmd)
        self.asks("git push -f origin develop")               # a different command still asks
        self.session = "another-session"
        self.asks(cmd)                                        # a new session asks again

    def test_denied_command_is_asked_again(self):
        cmd = "git push -f origin main"
        self.asks(cmd)                                        # denied: it never ran, no post event
        self.asks(cmd)

    def test_counts_catches_and_can_be_turned_off(self):
        self.asks("git stash clear")
        self.assertEqual(self.stats().get("risky_commands_caught"), 1)
        code, out, _ = self.hook("jarvis_safety.py", env={"JARVIS_SAFETY": "0"},
                                 payload={"tool_name": "Bash", "cwd": self.repo, "tool_input": {"command": "git stash clear"}})
        self.assertIsNone(out)

    def test_known_gaps_are_documented_not_hidden(self):
        """The safety net reads the command text. Indirect forms get past it, which is why the
        docs say Claude Code's own permissions are the real boundary. If one of these starts
        being caught, great: move it to the 'asks' tests."""
        for c in ['bash -c "$(echo cm0gLXJmIH4= | base64 -d)"', "eval \"$CMD\""]:
            with self.subTest(command=c):
                self.passes(c)


class PromptTests(HookTest):
    """Trigger hook: auto vs named mode, setup offer, feedback invite."""

    def prompt(self, text, cwd=None, env=None):
        _, out, _ = self.hook("jarvis_prompt.py", payload={"prompt": text, "cwd": cwd or self.tmp}, env=env)
        return self.context(out)

    def test_addressed_messages_always_reach_jarvis(self):
        for p in ("jarvis fix login", "Jarvis, test auth", "hey jarvis, the page is broken",
                  "@jarvis review this", "can you check this, jarvis?", "jarvis, can you test auth",
                  "jarvis can you test auth", "jarvis, is the build green?", "Jarvis: does login work?",
                  "ok jarvis can you deploy staging"):
            with self.subTest(prompt=p):
                self.assertIn("talking to Jarvis", self.prompt(p, env={"JARVIS_MODE": "named"}))

    def test_mentions_are_not_addressing(self):
        for p in ("how do I uninstall the jarvis plugin?", "jarvis plugin is broken", "jarvis hooks are slow",
                  "jarvis can detected without jarvis word right?", "jarvis doesn't work on windows",
                  "jarvis is great", "Jarvis's agents are slow", "jarvis keeps asking me",
                  "jarvis asked me for permission too many times", "jarvis commands are not showing"):
            with self.subTest(prompt=p):
                self.assertNotIn("talking to Jarvis", self.prompt(p))

    def test_auto_mode_adds_note_to_real_messages_only(self):
        self.assertIn("Auto mode", self.prompt("fix the login bug on the orders page"))
        for p in ("yes go ahead", "/jarvis:review", "!ls -la now please", "what is 2+2"):
            with self.subTest(prompt=p):
                self.assertEqual(self.prompt(p), "")

    def test_named_mode_stays_quiet_unless_addressed(self):
        self.assertEqual(self.prompt("fix the login bug on the orders page", env={"JARVIS_MODE": "named"}), "")

    def test_mode_switch_is_saved(self):
        subprocess.run([sys.executable, os.path.join(SCRIPTS, "jarvis_mode.py"), "named"],
                       env=self.env, capture_output=True, check=True)
        self.assertEqual(self.prompt("fix the login bug on the orders page"), "")

    def test_setup_is_offered_never_done(self):
        proj = os.path.join(self.tmp, "proj")
        os.makedirs(os.path.join(proj, ".git"))
        note = self.prompt("jarvis fix the bug", cwd=proj)
        self.assertIn("offer", note)
        self.assertIn("unless the user says yes", note)
        self.assertFalse(os.path.exists(os.path.join(proj, ".claude")), "hook must not write to the project")

    def test_no_setup_offer_outside_projects(self):
        self.assertNotIn("brief", self.prompt("jarvis hi", cwd=self.tmp))

    def test_feedback_invite_comes_once(self):
        env = {"JARVIS_FEEDBACK_AFTER": "3"}
        seen = [("jarvis feedback" in self.prompt(f"jarvis task {i}", env=env)) for i in range(6)]
        self.assertEqual(seen, [False, False, True, False, False, False])


class SessionAndStatsTests(HookTest):
    def test_session_creates_home_and_says_nothing(self):
        code, out, _ = self.hook("jarvis_session.py", payload={"cwd": ROOT})
        self.assertEqual(code, 0)
        self.assertIsNone(out, "session start must not add anything to the conversation")
        for rel in ("rules.md", "memory/learnings.md", "memory/changelog.md", "agent-notes"):
            self.assertTrue(os.path.exists(os.path.join(self.home, rel)), rel)

    def test_session_keeps_existing_files(self):
        os.makedirs(self.home)
        with open(os.path.join(self.home, "rules.md"), "w") as f:
            f.write("- my rule\n")
        self.hook("jarvis_session.py")
        with open(os.path.join(self.home, "rules.md")) as f:
            self.assertEqual(f.read(), "- my rule\n")

    def test_feedback_report_has_numbers_and_no_paths(self):
        self.hook("jarvis_prompt.py", payload={"prompt": "jarvis hi", "cwd": self.tmp})
        p = subprocess.run([sys.executable, os.path.join(SCRIPTS, "jarvis_feedback.py")],
                           env=self.env, capture_output=True, text=True, check=True)
        self.assertIn("Requests to Jarvis: 1", p.stdout)
        self.assertNotIn(self.tmp, p.stdout, "feedback draft must not leak local paths")
        j = json.loads(subprocess.run([sys.executable, os.path.join(SCRIPTS, "jarvis_feedback.py"), "--json"],
                                      env=self.env, capture_output=True, text=True, check=True).stdout)
        self.assertEqual(j["requests"], 1)

    def test_no_python_means_hooks_switch_off_quietly(self):
        p = subprocess.run(["/bin/bash", WRAPPER, "jarvis_guard.py", "pre"], input="{}",
                           capture_output=True, text=True, env={"PATH": "/nonexistent"})
        self.assertEqual((p.returncode, p.stdout), (0, ""))


class ScannerTests(HookTest):
    def test_paths_with_spaces_stay_whole(self):
        app = os.path.join(self.tmp, "My App")
        os.makedirs(os.path.join(app, "unit tests"))
        os.makedirs(os.path.join(app, "tests"))
        open(os.path.join(app, "package.json"), "w").close()
        open(os.path.join(self.tmp, "jest.config.js"), "w").close()
        out = subprocess.run(["bash", os.path.join(SCRIPTS, "scan_project.sh"), self.tmp],
                             capture_output=True, text=True, check=True).stdout
        self.assertIn("- ./My App/package.json", out)
        self.assertIn("- dir: ./My App/tests", out)
        self.assertIn("- config: ./jest.config.js", out)
        self.assertNotRegex(out, r"(?m)^- (\./My|App/)\S*$", "a path was split at the space")

    def test_scanner_is_read_only(self):
        before = sorted(os.listdir(self.tmp))
        subprocess.run(["bash", os.path.join(SCRIPTS, "scan_project.sh"), self.tmp], capture_output=True, check=True)
        self.assertEqual(sorted(os.listdir(self.tmp)), before)


class PackagingTests(unittest.TestCase):
    """The plugin's files are consistent with each other."""

    def test_manifests_parse_and_version_is_in_changelog(self):
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json")) as f:
            version = json.load(f)["version"]
        with open(os.path.join(ROOT, ".claude-plugin", "marketplace.json")) as f:
            json.load(f)
        with open(os.path.join(ROOT, "CHANGELOG.md")) as f:
            self.assertIn(f"v{version}", f.read(), "add a CHANGELOG line for this version")

    def test_every_hook_script_exists(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json")) as f:
            hooks = json.load(f)["hooks"]
        for event, groups in hooks.items():
            for g in groups:
                for h in g["hooks"]:
                    m = re.search(r"run_py\.sh\"? (\S+\.py)", h["command"])
                    self.assertTrue(m, h["command"])
                    self.assertTrue(os.path.exists(os.path.join(SCRIPTS, m.group(1))), m.group(1))

    def test_agents_match_their_files_and_reviewer_is_read_only(self):
        for name in os.listdir(os.path.join(ROOT, "agents")):
            with open(os.path.join(ROOT, "agents", name)) as f:
                head = f.read().split("---")[1]
            fields = dict(l.split(": ", 1) for l in head.strip().splitlines())
            self.assertEqual(fields["name"], name[:-3])
            if name == "jarvis-reviewer.md":
                tools = {t.strip() for t in fields["tools"].split(",")}
                self.assertFalse(tools & {"Bash", "Edit", "Write", "NotebookEdit"}, "reviewer must not be able to change anything")

    def test_estimator_always_gives_both_numbers_and_is_read_only(self):
        with open(os.path.join(ROOT, "agents", "jarvis-estimator.md")) as f:
            text = f.read()
        tools = {t.strip() for t in re.search(r"^tools: (.+)$", text, re.M).group(1).split(",")}
        self.assertFalse(tools & {"Bash", "Edit", "Write", "NotebookEdit"}, "estimator must be read-only")
        for must in ("Man hours", "Claude Code hours", "Never give only one column", "Buffer once"):
            self.assertIn(must, text)
        with open(os.path.join(ROOT, "commands", "estimate.md")) as f:
            self.assertIn("jarvis-estimator", f.read())
        with open(os.path.join(ROOT, "SKILL.md")) as f:
            self.assertIn("`jarvis-estimator`", f.read(), "estimates must be routed to the estimator")

    def test_agent_count_is_the_same_everywhere(self):
        n = len([a for a in os.listdir(os.path.join(ROOT, "agents")) if a.endswith(".md")])
        words = {7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}
        for rel in ("README.md", "SKILL.md", ".claude-plugin/plugin.json", "docs/index.html"):
            with open(os.path.join(ROOT, rel)) as f:
                text = f.read()
            # Team-size claims only ("9 specialist agents", "the 9 specialists", the site's stat),
            # not task sizes like "1–2 specialist agents" or "up to 2 specialists".
            claims = re.findall(r"(?<![\d\u2013-])\b(\d+)(?:</b><span>| )specialist agents", text)
            claims += re.findall(r"\b(?:of the|the) (\d+) specialists\b|\*\*(\d+) specialists", text)
            for c in claims:
                c = c if isinstance(c, str) else next(x for x in c if x)
                self.assertEqual(int(c), n, f"{rel} claims {c} specialists but there are {n} agents")
            for k, w in words.items():
                if k != n:
                    self.assertNotRegex(text, rf"(?i)\b{w} specialists", rel)

    def test_agent_descriptions_are_valid_yaml(self):
        # An unquoted ": " inside a description breaks strict YAML parsers.
        for name in os.listdir(os.path.join(ROOT, "agents")):
            with open(os.path.join(ROOT, "agents", name)) as f:
                head = f.read().split("---")[1]
            desc = re.search(r"^description: (.+)$", head, re.M).group(1)
            if ": " in desc or desc.startswith(("'", '"', "[", "{")):
                self.assertTrue(desc.startswith('"') and desc.endswith('"'), f"{name}: quote the description")
                json.loads(desc)

    GUIDE_SECTIONS = ["## Detect & check first", "## Architecture", "## Coding standards", "## Concurrency & lifecycle",
                      "## State, data & networking", "## Debugging playbook", "## Performance", "## Testing",
                      "## Build, release & store", "## Security", "## Review checklist", "## Commands"]

    def test_stack_guides_have_every_section_and_stay_small(self):
        folder = os.path.join(ROOT, "references", "stacks")
        with open(os.path.join(folder, "README.md")) as f:
            index = f.read()
        guides = sorted(g for g in os.listdir(folder) if g.endswith(".md") and g != "README.md")
        self.assertTrue({"android.md", "ios.md", "flutter.md", "react-native.md"} <= set(guides))
        for g in guides:
            with self.subTest(guide=g):
                with open(os.path.join(folder, g)) as f:
                    text = f.read()
                heads = [l.strip() for l in text.splitlines() if l.startswith("## ")]
                self.assertEqual(heads, self.GUIDE_SECTIONS, "same sections, same order, in every guide")
                self.assertIn("override this guide", text, "project conventions must win")
                self.assertLessEqual(len(text.splitlines()), 260, "guides are loaded into context: keep them short")
                checklist = text.split("## Review checklist")[1].split("## Commands")[0]
                self.assertGreaterEqual(checklist.count("- [ ]"), 10)
                self.assertIn(f"`{g}`", index, "list the guide in references/stacks/README.md")

    def test_coding_agents_read_the_stack_guide(self):
        for a in ("jarvis-coder", "jarvis-mobile", "jarvis-qa", "jarvis-reviewer", "jarvis-devops", "jarvis-estimator"):
            with open(os.path.join(ROOT, "agents", a + ".md")) as f:
                self.assertIn("Stack guide", f.read(), a)
        with open(os.path.join(ROOT, "templates", "agent-brief.md")) as f:
            self.assertIn("**Stack guide:**", f.read())
        with open(os.path.join(ROOT, "SKILL.md")) as f:
            skill = f.read()
        self.assertIn("`jarvis-mobile`", skill)
        self.assertIn("references/stacks/README.md", skill)

    def test_version_is_the_same_everywhere(self):
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json")) as f:
            version = json.load(f)["version"]
        with open(os.path.join(ROOT, ".claude-plugin", "marketplace.json")) as f:
            for entry in json.load(f)["plugins"]:
                self.assertIn(entry.get("version", version), (version,), "marketplace.json version disagrees with plugin.json")
        with open(os.path.join(ROOT, "docs", "index.html")) as f:
            badge = re.search(r'class="badge">v<b>([\d.]+)</b>', f.read())
        self.assertTrue(badge, "website version badge missing")
        self.assertEqual(badge.group(1), version, "update the version badge in docs/index.html")
        with open(os.path.join(ROOT, "CHANGELOG.md")) as f:
            self.assertIn(f"v{version}", f.read())

    def test_every_agent_and_command_is_listed_in_the_docs(self):
        agents = sorted(a[:-3] for a in os.listdir(os.path.join(ROOT, "agents")) if a.endswith(".md"))
        commands = sorted(c[:-3] for c in os.listdir(os.path.join(ROOT, "commands")) if c.endswith(".md"))
        with open(os.path.join(ROOT, "README.md")) as f:
            readme = f.read()
        with open(os.path.join(ROOT, "docs", "index.html")) as f:
            site = f.read()
        with open(os.path.join(ROOT, "references", "team-roster.md")) as f:
            roster = f.read()
        tree = re.search(r"^  agents/ +(.+)$", readme, re.M).group(1)
        cmd_tree = re.search(r"^  commands/ +(.+)$", readme, re.M).group(1)
        for a in agents:
            with self.subTest(agent=a):
                self.assertIn(a.replace("jarvis-", "-") if a != "jarvis-coder" else a, tree, "README 'Where things live'")
                self.assertIn(f"'{a}'", site, "website team list")
                self.assertIn(f"`{a}`", roster, "references/team-roster.md")
        for c in commands:
            with self.subTest(command=c):
                self.assertIn(f":{c}", cmd_tree, "README 'Where things live'")
                self.assertIn(f"'/jarvis:{c}'", site, "website command list")

    def test_new_tech_rule_is_wired_in(self):
        with open(os.path.join(ROOT, "SKILL.md")) as f:
            self.assertIn("New or unfamiliar tech", f.read())
        with open(os.path.join(ROOT, "templates", "agent-brief.md")) as f:
            self.assertIn("**Versions & docs:**", f.read())
        for a in ("jarvis-coder", "jarvis-mobile", "jarvis-devops", "jarvis-qa"):
            with open(os.path.join(ROOT, "agents", a + ".md")) as f:
                self.assertIn("never guess an API", f.read(), a)

    def test_commands_have_quoted_descriptions(self):
        for name in os.listdir(os.path.join(ROOT, "commands")):
            with open(os.path.join(ROOT, "commands", name)) as f:
                head = f.read().split("---")[1]
            m = re.search(r'^description: "(.+)"$', head, re.M)
            self.assertTrue(m, f"{name}: description must be a quoted string")


if __name__ == "__main__":
    unittest.main()
