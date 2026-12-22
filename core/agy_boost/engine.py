"""Deterministic repository, context, task, and change-impact analysis (stdlib only)."""
import json
import os
import re
import subprocess

from . import SCHEMA_VERSION

SKIP_DIRS = {
    ".git", "node_modules", ".next", ".nuxt", "dist", "build", "out", "target",
    "__pycache__", ".venv", "venv", ".idea", ".vscode", ".cache", "coverage",
    ".turbo", ".gradle", ".pytest_cache", ".mypy_cache", ".agy-boost",
}

LOCKFILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock",
    "Cargo.lock", "Gemfile.lock", "composer.lock", "go.sum", "uv.lock",
}

BINARY_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz",
    ".tar", ".mp4", ".mov", ".mp3", ".woff", ".woff2", ".ttf", ".eot", ".so",
    ".dll", ".exe", ".bin", ".class", ".jar", ".pyc", ".sqlite", ".db",
}

LANG_BY_EXT = {
    ".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".go": "Go",
    ".rs": "Rust", ".java": "Java", ".kt": "Kotlin", ".rb": "Ruby",
    ".php": "PHP", ".cs": "C#", ".cpp": "C++", ".c": "C",
}

ENTRY_NAMES = {
    "main.py", "app.py", "server.py", "cli.py", "manage.py", "agy.py",
    "index.js", "index.ts", "main.ts", "main.tsx", "app.tsx", "server.ts",
    "main.go", "main.rs", "lib.rs",
}

SENSITIVE_KEYWORDS = {"auth", "authentication", "authorization", "login", "token", "secret", "password", "security", "permission", "migration", "schema"}


def _has_sensitive_term(text):
    return bool(SENSITIVE_KEYWORDS & set(re.findall(r"[a-z0-9]+", text.lower())))


def _git_changed_files(cwd):
    """Return list of changed/untracked paths using porcelain -z, or None if not a git repo."""
    try:
        r = subprocess.run(["git", "status", "--porcelain", "-z", "-uall"],
                           cwd=cwd, capture_output=True, timeout=15)
        if r.returncode != 0:
            return None
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    entries = r.stdout.decode("utf-8", errors="replace").split("\0")
    changed = []
    i = 0
    while i < len(entries):
        entry = entries[i]
        if len(entry) >= 4:
            status = entry[:2]
            path = entry[3:].replace("\\", "/")
            changed.append(path)
            if status[0] in ("R", "C") or status[1] in ("R", "C"):
                i += 1  # skip the old path in rename/copy
        i += 1
    return changed
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "how", "in",
    "into", "is", "it", "of", "on", "or", "that", "the", "this", "to", "with",
    "fix", "add", "update", "implement", "refactor", "check", "bug", "issue",
}


def _git(args, cwd):
    try:
        r = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True, timeout=15)
        return r.stdout.strip() if r.returncode == 0 else None
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None


def _walk_files(root, max_files=5000):
    root = os.path.realpath(os.path.abspath(root))
    files = []
    for cur, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith(".git"))
        for name in sorted(names):
            path = os.path.join(cur, name)
            if os.path.islink(path):
                continue
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            files.append((rel, path, size))
            if len(files) >= max_files:
                return files, True
    return files, False


def _is_test_path(rel):
    low = rel.lower()
    base = os.path.basename(low)
    return (
        low.startswith(("tests/", "test/", "__tests__/"))
        or "/tests/" in low
        or "/__tests__/" in low
        or base.startswith("test_")
        or base.endswith(("_test.py", ".test.js", ".test.ts", ".test.tsx", ".spec.js", ".spec.ts"))
    )


def _is_non_context(rel, size):
    low = rel.lower()
    base = os.path.basename(low)
    ext = os.path.splitext(low)[1]
    if os.path.basename(rel) in LOCKFILES:
        return "lockfile"
    if ext in BINARY_EXT:
        return "binary"
    if low.endswith((".min.js", ".min.css", ".map")):
        return "minified"
    if ext in {".csv", ".tsv", ".jsonl", ".ndjson", ".sql", ".log"} and size > 20 * 1024:
        return "large-data-log"
    return None


def scan_repo(root="."):
    root = os.path.realpath(os.path.abspath(root))
    if not os.path.isdir(root):
        raise ValueError("not a directory: %s" % root)

    files, truncated = _walk_files(root)
    lang_counts = {}
    manifests = []
    entry_points = []
    test_files = []
    source_dirs = set()
    test_dirs = set()

    for rel, path, size in files:
        base = os.path.basename(rel)
        ext = os.path.splitext(base.lower())[1]
        if ext in LANG_BY_EXT:
            lang = LANG_BY_EXT[ext]
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
        if base in {"package.json", "pyproject.toml", "requirements.txt", "Cargo.toml", "go.mod", "pom.xml", "build.gradle"}:
            manifests.append(rel)
        if base in ENTRY_NAMES and rel.count("/") <= 2:
            entry_points.append(rel)
        if _is_test_path(rel):
            test_files.append(rel)
            test_dirs.add(rel.split("/")[0] if "/" in rel else ".")
        elif ext in LANG_BY_EXT and "/" in rel:
            source_dirs.add(rel.split("/")[0])

    pkg_managers = []
    frameworks = []
    test_runners = []
    if "package.json" in manifests:
        pkg_managers.append("npm/node")
        try:
            with open(os.path.join(root, "package.json"), encoding="utf-8") as f:
                pkg = json.load(f)
            deps = {}
            deps.update(pkg.get("dependencies") or {})
            deps.update(pkg.get("devDependencies") or {})
            for fw in ("next", "react", "vue", "svelte", "express", "fastify", "hono"):
                if fw in deps:
                    frameworks.append(fw)
            for tr in ("vitest", "jest", "mocha", "playwright", "cypress"):
                if tr in deps:
                    test_runners.append(tr)
        except (OSError, ValueError):
            pass
    if "pyproject.toml" in manifests or "requirements.txt" in manifests:
        pkg_managers.append("python")
        if any(f.endswith(".py") for f in test_files):
            test_runners.append("unittest/pytest")
    if "Cargo.toml" in manifests:
        pkg_managers.append("cargo")
        test_runners.append("cargo test")
    if "go.mod" in manifests:
        pkg_managers.append("go")
        test_runners.append("go test")

    branch = _git(["rev-parse", "--abbrev-ref", "HEAD"], root)
    status = _git(["status", "-s"], root)
    git_info = {
        "is_repo": branch is not None,
        "branch": branch or "(no git)",
        "dirty_files": len([l for l in (status or "").splitlines() if l.strip()]),
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "root": root,
        "project": os.path.basename(root),
        "file_count": len(files),
        "truncated": truncated,
        "languages": [k for k, _ in sorted(lang_counts.items(), key=lambda kv: -kv[1])],
        "manifests": manifests,
        "package_managers": pkg_managers,
        "frameworks": frameworks,
        "test_runners": sorted(set(test_runners)),
        "source_dirs": sorted(source_dirs)[:10],
        "test_dirs": sorted(test_dirs)[:10],
        "entry_points": entry_points[:10],
        "git": git_info,
    }


def _task_tokens(text):
    return [w for w in re.findall(r"[a-z0-9_]+", text.lower()) if len(w) > 2 and w not in STOPWORDS]


def analyze_task(description, root=".", limit=10):
    profile = scan_repo(root)
    files, _ = _walk_files(profile["root"])
    terms = _task_tokens(description)
    changed_list = _git_changed_files(profile["root"])
    dirty = set(changed_list or [])

    relevant = []
    related_tests = []
    excluded = []
    approx_bytes = 0

    for rel, path, size in files:
        reason_excl = _is_non_context(rel, size)
        if reason_excl:
            excluded.append({"path": rel, "reason": reason_excl})
            continue
        low = rel.lower()
        score = 0
        evidence = []
        matched_terms = [t for t in terms if t in low]
        if matched_terms:
            score += 3 * len(matched_terms)
            evidence.append("path matches: " + ", ".join(matched_terms))
        if rel in dirty:
            score += 2
            evidence.append("modified in git working tree")
        if os.path.basename(rel) in ENTRY_NAMES:
            score += 1
            evidence.append("entry point")

        if _is_test_path(rel):
            if score > 0:
                related_tests.append({"path": rel, "score": score, "evidence": evidence})
        elif score > 0:
            relevant.append({"path": rel, "score": score, "size_bytes": size, "evidence": evidence})

    relevant.sort(key=lambda x: (-x["score"], x["path"]))
    related_tests.sort(key=lambda x: (-x["score"], x["path"]))
    top_relevant = relevant[:limit]
    top_tests = related_tests[:5]
    approx_bytes = sum(x["size_bytes"] for x in top_relevant)

    risks = []
    if _has_sensitive_term(description):
        risks.append("Task touches sensitive area (auth/security/schema); review carefully and run secret-guard.")
    if profile["git"]["dirty_files"] > 0:
        risks.append("%d uncommitted file(s) already in working tree." % profile["git"]["dirty_files"])

    return {
        "schema_version": SCHEMA_VERSION,
        "task": {"description": description, "terms": terms},
        "repository": {"root": profile["root"], "languages": profile["languages"], "test_runners": profile["test_runners"]},
        "relevant_files": top_relevant,
        "related_tests": top_tests,
        "excluded_from_context": excluded[:15],
        "risks": risks,
        "context_estimate": {
            "value": approx_bytes // 4,
            "unit": "approximate_tokens",
            "method": "bytes_div_4_heuristic",
        },
        "recommended_steps": [
            "Inspect only the top relevant files and line ranges.",
            "Run targeted tests before and after editing." if top_tests else "Identify or add a minimal test before editing.",
            "Keep edits narrow; re-run `agy impact analyze` before committing.",
        ],
    }


def analyze_impact(root="."):
    root = os.path.realpath(os.path.abspath(root))
    if not os.path.isdir(root):
        raise ValueError("not a directory: %s" % root)
    changed = _git_changed_files(root)
    if changed is None:
        return {
            "schema_version": SCHEMA_VERSION,
            "is_git_repo": False,
            "changed_files": [],
            "tests_changed": [],
            "sensitive_hits": [],
            "concerns": ["Not a git repository; cannot compute working-tree diff."],
            "recommendation": "Initialize git or pass specific files.",
        }

    tests_changed = [p for p in changed if _is_test_path(p)]
    non_test_changed = [p for p in changed if not _is_test_path(p)]
    sensitive_hits = [p for p in changed if _has_sensitive_term(p)]
    dep_hits = [p for p in changed if os.path.basename(p) in {"package.json", "pyproject.toml", "requirements.txt", "Cargo.toml", "go.mod"} | LOCKFILES]

    concerns = []
    if sensitive_hits:
        concerns.append("Sensitive area modified: " + ", ".join(sensitive_hits[:5]))
    if dep_hits:
        concerns.append("Dependency/lockfile modified: " + ", ".join(dep_hits[:5]))
    if non_test_changed and not tests_changed:
        concerns.append("Source/config files changed without any test file changes.")

    rec = "Review recommended" if concerns else ("Clean working tree" if not changed else "Low-risk change")
    return {
        "schema_version": SCHEMA_VERSION,
        "is_git_repo": True,
        "changed_files": changed,
        "tests_changed": tests_changed,
        "sensitive_hits": sensitive_hits,
        "dependency_hits": dep_hits,
        "concerns": concerns,
        "recommendation": rec,
    }
