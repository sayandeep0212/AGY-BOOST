import datetime
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = lambda skill, script: os.path.join(ROOT, "skills", skill, "scripts", script)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(script, args=(), cwd=None, env=None):
    e = dict(os.environ)
    e.pop("GEMINI_API_KEY", None)
    e.pop("GOOGLE_API_KEY", None)
    e.update(env or {})
    return subprocess.run([sys.executable, script] + list(args), cwd=cwd, env=e,
                          capture_output=True, text=True, timeout=60)


def put(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def get(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def git(cwd, *args):
    subprocess.run(["git"] + list(args), cwd=cwd, check=True, capture_output=True, text=True)


def make_repo():
    d = tempfile.mkdtemp()
    git(d, "init", "-q")
    git(d, "config", "user.email", "t@example.com")
    git(d, "config", "user.name", "t")
    put(os.path.join(d, "a.py"), "print('hi')\n")
    git(d, "add", ".")
    git(d, "commit", "-qm", "init")
    return d


class FastContext(unittest.TestCase):
    def test_repo_and_non_repo(self):
        d = make_repo()
        os.makedirs(os.path.join(d, "node_modules", "x"))
        put(os.path.join(d, "node_modules", "x", "big.js"), "x")
        put(os.path.join(d, "b.txt"), "new")
        r = run(S("quota-saver", "fast_context.py"), [d])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("?? b.txt", r.stdout)
        self.assertIn("a.py", r.stdout)
        self.assertNotIn("node_modules", r.stdout.split("PROJECT TREE")[1])
        plain = tempfile.mkdtemp()
        r = run(S("quota-saver", "fast_context.py"), [plain])
        self.assertEqual(r.returncode, 0)
        self.assertIn("not a git repository", r.stdout)

    def test_empty_git_repo_no_commits(self):
        d = tempfile.mkdtemp()
        git(d, "init", "-q")
        put(os.path.join(d, "first.py"), "x = 1\n")
        r = run(S("quota-saver", "fast_context.py"), [d])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("?? first.py", r.stdout)

    def test_bad_path(self):
        self.assertEqual(run(S("quota-saver", "fast_context.py"), ["/no/such/dir"]).returncode, 2)


class ContextAudit(unittest.TestCase):
    def test_flags_large_and_lock(self):
        d = tempfile.mkdtemp()
        put(os.path.join(d, "package-lock.json"), "x" * 60000)
        put(os.path.join(d, "app.min.js"), "y" * 50000)
        put(os.path.join(d, "small.py"), "z")
        r = run(S("context-audit", "context_audit.py"), [d])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[lockfile]", r.stdout)
        self.assertIn("[minified]", r.stdout)
        self.assertNotIn("small.py", r.stdout.split("SUGGESTED")[0].split("LARGEST FILES")[1])

    def test_git_ignore_annotations(self):
        d = make_repo()
        put(os.path.join(d, ".gitignore"), "ignored.log\n")
        put(os.path.join(d, "ignored.log"), "l" * 30000)
        put(os.path.join(d, "tracked.csv"), "c" * 30000)
        r = run(S("context-audit", "context_audit.py"), [d])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[git-ignored]  ignored.log", r.stdout)
        self.assertIn("[unignored]  tracked.csv", r.stdout)
        suggested = r.stdout.split("SUGGESTED AI-CONTEXT IGNORE PATTERNS")[1]
        self.assertIn("tracked.csv", suggested)
        self.assertNotIn("ignored.log", suggested)


class Handover(unittest.TestCase):
    def test_write_read(self):
        d = make_repo()
        p = os.path.join(d, "HANDOFF.md")
        r = run(S("session-handover", "handover.py"),
                ["write", "--goal", "Ship X", "--done", "A", "--done", "B",
                 "--tried", "Approach 1 failed due to timeout",
                 "--next", "C", "--verify", "python -m unittest",
                 "--file", "a.py", "--constraint", "Do not edit schema", "--note", "n"], cwd=d)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = get(p)
        for s in ("Ship X", "- A", "- B", "## Tried and failed", "Approach 1 failed",
                  "- C", "## Acceptance check", "python -m unittest",
                  "- a.py", "## Constraints", "Do not edit schema", "Branch:"):
            self.assertIn(s, text)
        r = run(S("session-handover", "handover.py"), ["read"], cwd=d)
        self.assertIn("Ship X", r.stdout)

    def test_read_missing(self):
        d = tempfile.mkdtemp()
        self.assertEqual(run(S("session-handover", "handover.py"), ["read"], cwd=d).returncode, 1)


class QuotaLog(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.env = {"AGY_BOOST_HOME": self.home}
        self.q = S("quota-guardian", "quota_log.py")

    def test_flow_and_pool_headroom_hint(self):
        r = run(self.q, ["status"], env=self.env)
        self.assertIn("No readings", r.stdout)
        run(self.q, ["add", "--pool", "Gemini", "--five-hour", "80", "--weekly", "50"], env=self.env)
        run(self.q, ["add", "--pool", "gemini", "--five-hour", "70", "--weekly", "40"], env=self.env)
        run(self.q, ["add", "--pool", "gemini", "--five-hour", "10", "--weekly", "10"], env=self.env)
        run(self.q, ["add", "--pool", "gemini", "--five-hour", "100", "--weekly", "100"], env=self.env)
        r = run(self.q, ["status"], env=self.env)
        self.assertEqual(r.returncode, 0)
        self.assertIn("gemini", r.stdout)
        self.assertNotIn("LOW", r.stdout)  # latest reading is 100
        r = run(self.q, ["report"], env=self.env)
        self.assertIn("4 readings", r.stdout)
        self.assertIn("looked like resets", r.stdout)
        run(self.q, ["add", "--pool", "claude", "--five-hour", "5", "--weekly", "5"], env=self.env)
        st = run(self.q, ["status"], env=self.env)
        self.assertIn("LOW", st.stdout)
        self.assertIn("Pool headroom: gemini", st.stdout)

    def test_budget_and_burn_projection(self):
        now = datetime.datetime.now().replace(microsecond=0)
        rows = [
            {"time": (now - datetime.timedelta(hours=30)).isoformat(), "pool": "gemini", "five_hour": 20, "weekly": 10, "note": "old"},
            {"time": (now - datetime.timedelta(hours=10)).isoformat(), "pool": "gemini", "five_hour": 100, "weekly": 100, "note": "reset"},
            {"time": (now - datetime.timedelta(hours=2)).isoformat(), "pool": "gemini", "five_hour": 60, "weekly": 60, "note": "work"},
            {"time": now.isoformat(), "pool": "claude", "five_hour": 95, "weekly": 85, "note": ""},
        ]
        put(os.path.join(self.home, "quota.jsonl"), "\n".join(json.dumps(x) for x in rows) + "\n")
        # Burned 40% in 8 hours = 5%/h (120%/day); with 60% left and 2 days left -> hits 0% in 12h (~36h before reset)
        r = run(self.q, ["budget", "--pool", "gemini", "--days-left", "2"], env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("safe daily budget: 30.0%/day", r.stdout)
        self.assertIn("5.00%/h", r.stdout)
        self.assertIn("hits 0%", r.stdout)
        # Missing pool without --weekly -> exit 2
        self.assertEqual(run(self.q, ["budget", "--pool", "unknown", "--days-left", "3"], env=self.env).returncode, 2)
        # Non-positive days-left -> non-zero
        self.assertNotEqual(run(self.q, ["budget", "--pool", "gemini", "--days-left", "0"], env=self.env).returncode, 0)

    def test_rejects_bad_percent(self):
        r = run(self.q, ["add", "--pool", "g", "--five-hour", "150", "--weekly", "5"], env=self.env)
        self.assertNotEqual(r.returncode, 0)

    def test_corrupt_line_ignored(self):
        put(os.path.join(self.home, "quota.jsonl"), "not json\n")
        r = run(self.q, ["status"], env=self.env)
        self.assertEqual(r.returncode, 0)


FAKE_AWS = "AKIA" + "ABCDEFGHIJKLMNOP"
FAKE_GH = "ghp_" + "a" * 36


class SecretGuard(unittest.TestCase):
    def test_staged_detects_and_hides(self):
        d = make_repo()
        put(os.path.join(d, "cfg.py"),
            "ok = 1\nKEY = '%s'\npassword = os.environ['PW']\ntoken = '%s'\n" % (FAKE_AWS, FAKE_GH))
        git(d, "add", "cfg.py")
        r = run(S("secret-guard", "scan_secrets.py"), ["--staged"], cwd=d)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("cfg.py:2  aws-access-key", r.stdout)
        self.assertIn("cfg.py:4  github-token", r.stdout)
        self.assertNotIn("password", r.stdout.split("secret-guard:")[1].split("Remove")[0].replace("hardcoded-credential", ""))
        self.assertNotIn(FAKE_AWS, r.stdout + r.stderr)
        self.assertNotIn(FAKE_GH, r.stdout + r.stderr)

    def test_clean_staged(self):
        d = make_repo()
        put(os.path.join(d, "ok.py"), "x = 1\n")
        git(d, "add", "ok.py")
        self.assertEqual(run(S("secret-guard", "scan_secrets.py"), cwd=d).returncode, 0)

    def test_paths_and_errors(self):
        d = tempfile.mkdtemp()
        put(os.path.join(d, ".env"), "API_KEY=abcd1234efgh5678\n")
        r = run(S("secret-guard", "scan_secrets.py"), ["--paths", d])
        self.assertEqual(r.returncode, 1)
        self.assertIn("hardcoded-credential-assignment", r.stdout)
        self.assertNotIn("abcd1234efgh5678", r.stdout)
        # not a git repo -> exit 2
        self.assertEqual(run(S("secret-guard", "scan_secrets.py"), ["--staged"], cwd=d).returncode, 2)

    def test_json_url_config_and_bracket_secrets(self):
        d = tempfile.mkdtemp()
        put(os.path.join(d, "secrets.json"),
            '{\n  "password": "mySuperSecretValue",\n'
            '  "db": "postgres://admin:dbPass1234@localhost:5432/app",\n'
            '  "api_key": "configSecretKey123",\n'
            '  "token": "[bracketedSecret99]"\n}\n')
        r = run(S("secret-guard", "scan_secrets.py"), ["--paths", d])
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("url-password", r.stdout)
        self.assertIn("hardcoded-credential-assignment", r.stdout)
        for leaked in ("mySuperSecretValue", "dbPass1234", "configSecretKey123", "bracketedSecret99"):
            self.assertNotIn(leaked, r.stdout)

    def test_secret_rules_in_sync_with_gemini_offload(self):
        sg = load_module("scan_secrets", S("secret-guard", "scan_secrets.py"))
        go = load_module("gemini_offload", S("gemini-offload", "gemini_offload.py"))
        sg_names = {name for name, _ in sg.RULES} - {"url-password"}
        go_names = {name for name, _ in go.REDACT}
        self.assertEqual(sg_names, go_names)
        self.assertTrue(hasattr(go, "URL_PW"))


class Handler(BaseHTTPRequestHandler):
    seen = {}

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        Handler.seen = {"path": self.path, "key": self.headers.get("x-goog-api-key"),
                        "body": json.loads(self.rfile.read(n))}
        if "fail429" in self.path:
            self.send_response(429)
            self.end_headers()
            self.wfile.write(json.dumps({"error": {"message": "quota"}}).encode())
            return
        out = {"candidates": [{"content": {"parts": [{"text": "feat: add cfg"}]}}]}
        if "empty" in self.path:
            out = {"candidates": [{"finishReason": "MAX_TOKENS"}]}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(out).encode())

    def log_message(self, *a):
        pass


class GeminiOffload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), Handler)
        cls.base = "http://127.0.0.1:%d" % cls.srv.server_port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self.g = S("gemini-offload", "gemini_offload.py")
        self.env = {"GEMINI_API_BASE": self.base, "GEMINI_API_KEY": "test-key-123"}

    def staged_repo(self):
        d = make_repo()
        put(os.path.join(d, "cfg.py"), "KEY = '%s'\nx = 1\n" % FAKE_AWS)
        put(os.path.join(d, "package-lock.json"), "{}\n")
        put(os.path.join(d, ".env.local"), "SECRET=supersecretvalue\n")
        git(d, "add", ".")
        return d

    def test_check(self):
        self.assertEqual(run(self.g, ["check"], env=self.env).returncode, 0)
        r = run(self.g, ["check"])
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("test-key", r.stdout)

    def test_commit_sends_redacted_diff_with_header_key(self):
        d = self.staged_repo()
        r = run(self.g, ["commit"], cwd=d, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("feat: add cfg", r.stdout)
        self.assertEqual(Handler.seen["key"], "test-key-123")
        self.assertNotIn("test-key-123", Handler.seen["path"])
        sent = Handler.seen["body"]["contents"][0]["parts"][0]["text"]
        self.assertNotIn(FAKE_AWS, sent)
        self.assertNotIn("supersecretvalue", sent)
        self.assertIn("[REDACTED]", sent)
        self.assertNotIn("package-lock.json", sent)
        self.assertIn("redacted", r.stderr)
        self.assertIn("aws-access-key: 1", r.stderr)
        self.assertIn("staged sensitive file(s) excluded", r.stderr)
        self.assertIn("skipped 1 lock/minified", r.stderr)

    def test_dry_run_needs_no_key_no_network(self):
        d = self.staged_repo()
        r = run(self.g, ["commit", "--dry-run"], cwd=d, env={"GEMINI_API_BASE": "http://127.0.0.1:1"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[dry run]", r.stdout)
        self.assertNotIn(FAKE_AWS, r.stdout)

    def test_redacts_json_url_and_excludes_prod_env(self):
        d = make_repo()
        put(os.path.join(d, "prod.env"), "SECRET=neverSendThis123\n")
        put(os.path.join(d, "cfg.json"),
            '{"password": "jsonSecretValue99", "db": "postgres://u:urlPass999@host/db"}\n')
        git(d, "add", ".")
        r = run(self.g, ["commit", "--dry-run"], cwd=d, env={"GEMINI_API_BASE": "http://127.0.0.1:1"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("prod.env", r.stderr)
        self.assertNotIn("neverSendThis123", r.stdout)
        self.assertNotIn("jsonSecretValue99", r.stdout)
        self.assertNotIn("urlPass999", r.stdout)
        self.assertIn("url-password: 1", r.stderr)

    def test_ask_and_errors(self):
        r = run(self.g, ["ask", "how", "undo", "commit"], env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run(self.g, ["ask", "q", "--model", "fail429"], env=self.env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("429", r.stderr)
        self.assertNotIn("test-key-123", r.stderr)
        r = run(self.g, ["ask", "q", "--model", "empty"], env=self.env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("MAX_TOKENS", r.stderr)
        self.assertEqual(run(self.g, ["ask", "q"]).returncode, 2)  # no key
        d = make_repo()
        r = run(self.g, ["commit"], cwd=d, env=self.env)  # nothing staged
        self.assertEqual(r.returncode, 2)
        self.assertIn("nothing staged", r.stderr)


class Installer(unittest.TestCase):
    def test_install_skip_preset_plugin_and_doctor(self):
        dest = tempfile.mkdtemp()
        i = os.path.join(ROOT, "install.py")
        r = run(i, ["--target", "custom", "--dest", dest, "--skills", "quota-saver", "model-router"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(dest, "quota-saver", "scripts", "fast_context.py")))
        self.assertIn("skip", run(i, ["--target", "custom", "--dest", dest, "--skills", "quota-saver"]).stdout)
        self.assertEqual(run(i, ["--skills", "nope", "--dry-run"]).returncode, 2)
        self.assertEqual(run(i, ["--target", "custom"]).returncode, 2)
        self.assertEqual(run(i, ["--skills", "quota-saver", "--preset", "minimal"]).returncode, 2)

        # Preset install
        pdest = tempfile.mkdtemp()
        r = run(i, ["--target", "custom", "--dest", pdest, "--preset", "minimal"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(pdest, "quota-saver", "SKILL.md")))
        self.assertFalse(os.path.exists(os.path.join(pdest, "pr-reviewer")))

        # Workspace plugin install (copies plugin.json + skills/)
        wdir = tempfile.mkdtemp()
        r = run(i, ["--target", "workspace-plugin", "--preset", "minimal"], cwd=wdir)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(wdir, ".agents", "plugins", "agy-boost", "plugin.json")))
        self.assertTrue(os.path.isfile(os.path.join(wdir, ".agents", "plugins", "agy-boost", "skills", "quota-saver", "SKILL.md")))

        # Doctor (read-only) and list
        doc = run(i, ["--doctor"], cwd=wdir)
        self.assertEqual(doc.returncode, 0, doc.stderr)
        self.assertIn("AGY BOOST DOCTOR", doc.stdout)
        self.assertIn("Nothing was modified", doc.stdout)
        lst = run(i, ["--list"])
        self.assertEqual(lst.returncode, 0)
        self.assertIn("strict-quota", lst.stdout)

        # Path-overlap protection
        overlap = run(i, ["--target", "custom", "--dest", os.path.join(ROOT, "skills", "quota-saver")])
        self.assertEqual(overlap.returncode, 2)
        self.assertIn("overlaps", overlap.stderr)

        # Force overwrite with staged replacement
        r_force = run(i, ["--target", "custom", "--dest", dest, "--skills", "quota-saver", "--force"])
        self.assertEqual(r_force.returncode, 0, r_force.stderr)
        self.assertIn("installed quota-saver", r_force.stdout)

        # --with-core copies agy.py and core/
        cdest = tempfile.mkdtemp()
        r_core = run(i, ["--target", "custom", "--dest", cdest, "--skills", "quota-saver", "--with-core"])
        self.assertEqual(r_core.returncode, 0, r_core.stderr)
        self.assertTrue(os.path.isfile(os.path.join(cdest, "agy.py")))
        self.assertTrue(os.path.isfile(os.path.join(cdest, "core", "agy_boost", "engine.py")))


class AgyCoreCLI(unittest.TestCase):
    def test_repo_task_context_and_impact(self):
        d = make_repo()
        os.makedirs(os.path.join(d, "src", "auth"), exist_ok=True)
        os.makedirs(os.path.join(d, "tests"), exist_ok=True)
        put(os.path.join(d, "package.json"), json.dumps({"dependencies": {"react": "^18.0.0"}, "devDependencies": {"vitest": "^1.0.0"}}))
        put(os.path.join(d, "src", "auth", "login.ts"), "export function login() { return true; }\n")
        put(os.path.join(d, "tests", "login.test.ts"), "test('login', () => {});\n")

        agy = os.path.join(ROOT, "agy.py")
        r_scan = run(agy, ["repo", "scan", d, "--json"])
        self.assertEqual(r_scan.returncode, 0, r_scan.stderr)
        scan = json.loads(r_scan.stdout)
        self.assertEqual(scan["schema_version"], "1.0")
        self.assertIn("TypeScript", scan["languages"])
        self.assertIn("react", scan["frameworks"])
        self.assertIn("vitest", scan["test_runners"])

        r_task = run(agy, ["task", "analyze", "Fix login auth", d, "--json"])
        self.assertEqual(r_task.returncode, 0, r_task.stderr)
        task = json.loads(r_task.stdout)
        self.assertTrue(any(f["path"] == "src/auth/login.ts" for f in task["relevant_files"]))
        self.assertTrue(any(f["path"] == "tests/login.test.ts" for f in task["related_tests"]))

        r_ctx = run(agy, ["context", "plan", "Fix login", d, "--json"])
        self.assertEqual(r_ctx.returncode, 0, r_ctx.stderr)

        r_imp = run(agy, ["impact", "analyze", d, "--json"])
        self.assertEqual(r_imp.returncode, 0, r_imp.stderr)
        imp = json.loads(r_imp.stdout)
        self.assertTrue(imp["is_git_repo"])
        self.assertTrue(any("auth" in p for p in imp["sensitive_hits"]))

    def test_modified_file_not_truncated_and_author_not_flagged(self):
        d = make_repo()
        os.makedirs(os.path.join(d, "auth"), exist_ok=True)
        put(os.path.join(d, "auth", "login.py"), "def login(): pass\n")
        git(d, "add", ".")
        git(d, "commit", "-qm", "add auth")
        # Modify tracked file so git status --porcelain has leading space: " M auth/login.py"
        put(os.path.join(d, "auth", "login.py"), "def login(): return True\n")
        agy = os.path.join(ROOT, "agy.py")
        imp = json.loads(run(agy, ["impact", "analyze", d, "--json"]).stdout)
        self.assertIn("auth/login.py", imp["changed_files"])
        self.assertNotIn("uth/login.py", imp["changed_files"])

        task = json.loads(run(agy, ["task", "analyze", "Show the author name", d, "--json"]).stdout)
        self.assertFalse(any("sensitive area" in r.lower() for r in task["risks"]))


class Validator(unittest.TestCase):
    def test_repo_valid_and_lint(self):
        r = run(os.path.join(ROOT, "validate.py"), ["--lint"])
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("ok   plugin.json", r.stdout)

    def test_plugin_manifest_validation(self):
        val = load_module("validate", os.path.join(ROOT, "validate.py"))
        d = tempfile.mkdtemp()
        bad = os.path.join(d, "plugin.json")
        put(bad, json.dumps({"name": "Bad Name", "description": "", "unknownField": 1, "suggestedPrompts": ["a", "b", "c", "d"]}))
        errs = val.check_plugin_manifest(bad)
        self.assertTrue(any("unknown top-level" in e for e in errs))
        self.assertTrue(any("kebab-case" in e for e in errs))
        self.assertTrue(any("at most 3" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
