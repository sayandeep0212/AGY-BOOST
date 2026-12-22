#!/usr/bin/env python3
"""Install AGY BOOST skills (or full Antigravity plugin) locally (copy, no network).

Examples:
  python install.py --list
  python install.py --doctor
  python install.py                                 # all skills -> ./.agents/skills
  python install.py --preset strict-quota           # install a curated subset
  python install.py --target plugin                 # -> ~/.gemini/config/plugins/agy-boost
  python install.py --target global                 # -> ~/.gemini/antigravity/skills
  python install.py --skills quota-saver gemini-offload --dry-run
  python install.py --target custom --dest /some/path
Targets: workspace (.agents/skills), workspace-legacy (.agent/skills),
         global (~/.gemini/antigravity/skills), global-config (~/.gemini/config/skills),
         claude (~/.claude/skills), plugin (~/.gemini/config/plugins/agy-boost),
         workspace-plugin (.agents/plugins/agy-boost), custom (--dest).
Antigravity versions differ on these folders; run --doctor or check /agy-customizations.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, "skills")
MANIFEST = os.path.join(ROOT, "plugin.json")
HOME = os.path.expanduser("~")

TARGETS = {
    "workspace": lambda: os.path.join(os.getcwd(), ".agents", "skills"),
    "workspace-legacy": lambda: os.path.join(os.getcwd(), ".agent", "skills"),
    "global": lambda: os.path.join(HOME, ".gemini", "antigravity", "skills"),
    "global-config": lambda: os.path.join(HOME, ".gemini", "config", "skills"),
    "claude": lambda: os.path.join(HOME, ".claude", "skills"),
    "plugin": lambda: os.path.join(HOME, ".gemini", "config", "plugins", "agy-boost"),
    "workspace-plugin": lambda: os.path.join(os.getcwd(), ".agents", "plugins", "agy-boost"),
}

PLUGIN_TARGETS = {"plugin", "workspace-plugin"}

PRESETS = {
    "strict-quota": ["quota-saver", "session-handover", "quota-guardian", "context-audit", "model-router"],
    "code-quality": ["test-first-fix", "debug-loop-breaker", "pr-reviewer", "secret-guard"],
    "minimal": ["quota-saver", "session-handover", "model-router"],
}


def available():
    return sorted(n for n in os.listdir(SRC) if os.path.isfile(os.path.join(SRC, n, "SKILL.md")))


def _is_overlapping(path_a, path_b):
    """Return True if path_a and path_b are equal or one is inside the other."""
    a = os.path.realpath(os.path.abspath(path_a))
    b = os.path.realpath(os.path.abspath(path_b))
    try:
        return os.path.commonpath([a, b]) in (a, b)
    except ValueError:
        return False


def safe_replace_dir(src_dir, dest_dir):
    """Stage src_dir to a sibling temp dir, back up dest_dir if present, and swap with rollback."""
    parent = os.path.dirname(os.path.abspath(dest_dir))
    os.makedirs(parent, exist_ok=True)
    stage_dir = tempfile.mkdtemp(prefix=".agy-stage-", dir=parent)
    backup_dir = None
    try:
        staged_target = os.path.join(stage_dir, "payload")
        shutil.copytree(src_dir, staged_target,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        if os.path.exists(dest_dir):
            backup_dir = tempfile.mkdtemp(prefix=".agy-bak-", dir=parent)
            os.rmdir(backup_dir)
            os.replace(dest_dir, backup_dir)
        os.replace(staged_target, dest_dir)
        if backup_dir and os.path.exists(backup_dir):
            shutil.rmtree(backup_dir, ignore_errors=True)
    except Exception:
        if backup_dir and os.path.exists(backup_dir) and not os.path.exists(dest_dir):
            try:
                os.replace(backup_dir, dest_dir)
            except OSError:
                pass
        raise
    finally:
        if os.path.exists(stage_dir):
            shutil.rmtree(stage_dir, ignore_errors=True)


def run_doctor():
    print("=== AGY BOOST DOCTOR (read-only) ===")
    print("Python: %s" % sys.version.split()[0])
    try:
        r = subprocess.run(["git", "--version"], capture_output=True, text=True, timeout=10)
        git_info = r.stdout.strip() if r.returncode == 0 else "unavailable"
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        git_info = "not found"
    print("Git:    %s" % git_info)
    print("\nDetected skill / plugin folders:")
    found_targets = []
    for name, fn in TARGETS.items():
        path = fn()
        parent = os.path.dirname(path) if name in PLUGIN_TARGETS else path
        exists = os.path.isdir(path)
        parent_exists = os.path.isdir(parent)
        if exists:
            status = "EXISTS"
            found_targets.append(name)
        elif parent_exists:
            status = "parent exists"
            if name in PLUGIN_TARGETS:
                found_targets.append(name)
        else:
            status = "not found"
        print("  %-18s %-14s %s" % (name, status, path))

    print("\nRecommendation:")
    if "plugin" in found_targets:
        print("  Global plugin folder detected -> python install.py --target plugin")
    elif "global-config" in found_targets:
        print("  Global config skills folder detected -> python install.py --target global-config")
    elif "global" in found_targets:
        print("  Global Antigravity skills folder detected -> python install.py --target global")
    elif "workspace" in found_targets:
        print("  Workspace skills folder detected -> python install.py --target workspace")
    else:
        print("  No existing folder detected. Start with workspace install:")
        print("    python install.py --target workspace")
        print("  Or as an Antigravity plugin:")
        print("    python install.py --target plugin")
    print("\nNothing was modified.")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    p.add_argument("--target", choices=list(TARGETS) + ["custom"], default="workspace")
    p.add_argument("--dest", help="folder for --target custom")
    p.add_argument("--skills", nargs="+", help="skill names (default: all)")
    p.add_argument("--preset", choices=sorted(PRESETS), help="install a curated skill subset")
    p.add_argument("--force", action="store_true", help="overwrite existing skill folders (with backup/rollback)")
    p.add_argument("--with-core", action="store_true", help="also copy agy.py and core/ into destination")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--list", action="store_true", help="list skills and presets, then exit")
    p.add_argument("--doctor", action="store_true", help="check environment and detected folders (read-only)")
    a = p.parse_args(argv)

    if a.doctor:
        return run_doctor()

    names = available()
    if a.list:
        print("Skills:")
        for n in names:
            print("  " + n)
        print("\nPresets:")
        for k, v in sorted(PRESETS.items()):
            print("  %-14s %s" % (k, ", ".join(v)))
        return 0

    if a.skills and a.preset:
        print("error: use either --skills or --preset, not both", file=sys.stderr)
        return 2

    chosen = a.skills or (PRESETS[a.preset] if a.preset else names)
    unknown = [s for s in chosen if s not in names]
    if unknown:
        print("error: unknown skill(s): %s\navailable: %s" % (", ".join(unknown), ", ".join(names)), file=sys.stderr)
        return 2
    if a.target == "custom":
        if not a.dest:
            print("error: --target custom needs --dest", file=sys.stderr)
            return 2
        dest = os.path.abspath(a.dest)
    else:
        dest = TARGETS[a.target]()

    if _is_overlapping(dest, SRC):
        print("error: destination %s overlaps with source skills directory %s" % (dest, SRC), file=sys.stderr)
        return 2

    is_plugin = a.target in PLUGIN_TARGETS
    skills_dest = os.path.join(dest, "skills") if is_plugin else dest

    print("Destination: %s%s" % (dest, "  (dry run)" if a.dry_run else ""))
    if is_plugin:
        if not os.path.isfile(MANIFEST):
            print("error: plugin.json not found at %s" % MANIFEST, file=sys.stderr)
            return 2
        out_manifest = os.path.join(dest, "plugin.json")
        if os.path.exists(out_manifest) and not a.force:
            print("  skip  plugin.json (exists; use --force to overwrite)")
        elif a.dry_run:
            print("  would install plugin.json")
        else:
            os.makedirs(dest, exist_ok=True)
            shutil.copy2(MANIFEST, out_manifest)
            print("  installed plugin.json")

    for s in chosen:
        out = os.path.join(skills_dest, s)
        if os.path.exists(out) and not a.force:
            print("  skip  %s (exists; use --force to overwrite)" % s)
            continue
        if a.dry_run:
            print("  would install %s" % s)
            continue
        safe_replace_dir(os.path.join(SRC, s), out)
        print("  installed %s" % s)

    if a.with_core:
        core_src = os.path.join(ROOT, "core")
        agy_src = os.path.join(ROOT, "agy.py")
        core_out = os.path.join(dest, "core")
        agy_out = os.path.join(dest, "agy.py")
        if a.dry_run:
            print("  would install agy.py and core/")
        else:
            if not os.path.exists(core_out) or a.force:
                safe_replace_dir(core_src, core_out)
                print("  installed core/")
            else:
                print("  skip  core/ (exists; use --force to overwrite)")
            if not os.path.exists(agy_out) or a.force:
                os.makedirs(dest, exist_ok=True)
                shutil.copy2(agy_src, agy_out)
                print("  installed agy.py")
            else:
                print("  skip  agy.py (exists; use --force to overwrite)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError):
            pass
        sys.exit(0)
