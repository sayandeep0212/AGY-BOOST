"""CLI entrypoint for AGY BOOST Core (`agy.py` / `python -m core.agy_boost`)."""
import argparse
import json
import os
import sys

from . import engine


def _print_json(data):
    print(json.dumps(data, indent=2))


def cmd_repo_scan(a):
    try:
        data = engine.scan_repo(a.path)
    except ValueError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    if a.json:
        _print_json(data)
        return 0
    print("Repository profile: %s" % data["project"])
    print("  Languages:        %s" % (", ".join(data["languages"]) or "(none detected)"))
    print("  Package managers: %s" % (", ".join(data["package_managers"]) or "(none)"))
    print("  Frameworks:       %s" % (", ".join(data["frameworks"]) or "(none)"))
    print("  Test runners:     %s" % (", ".join(data["test_runners"]) or "(none)"))
    print("  Entry points:     %s" % (", ".join(data["entry_points"]) or "(none)"))
    print("  Git:              branch=%s, dirty=%d" % (data["git"]["branch"], data["git"]["dirty_files"]))
    return 0


def cmd_task_analyze(a):
    try:
        data = engine.analyze_task(a.description, a.path)
    except ValueError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    if a.json:
        _print_json(data)
        return 0
    print("Task analysis: %s" % data["task"]["description"])
    print("  Relevant files:")
    if not data["relevant_files"]:
        print("    (no strong path/git matches; run targeted grep)")
    for item in data["relevant_files"]:
        print("    - %s (%s)" % (item["path"], "; ".join(item["evidence"])))
    print("  Related tests:")
    for item in data["related_tests"] or [{"path": "(none matched)", "evidence": []}]:
        print("    - %s" % item["path"])
    est = data["context_estimate"]
    print("  Context estimate: ~%d %s (%s)" % (est["value"], est["unit"], est["method"]))
    for r in data["risks"]:
        print("  Risk: %s" % r)
    return 0


def cmd_impact_analyze(a):
    try:
        data = engine.analyze_impact(a.path)
    except ValueError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    if a.json:
        _print_json(data)
        return 0
    print("Change impact summary (%s)" % data["recommendation"])
    print("  Changed files: %d" % len(data["changed_files"]))
    print("  Tests changed: %d" % len(data["tests_changed"]))
    for c in data["concerns"]:
        print("  Concern: %s" % c)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="agy", description="AGY BOOST Core — local-first developer intelligence CLI.")
    sub = p.add_subparsers(dest="group", required=True)

    rp = sub.add_parser("repo", help="repository intelligence")
    rsub = rp.add_subparsers(dest="cmd", required=True)
    rs = rsub.add_parser("scan", help="scan repository stack, manifests, and entry points")
    rs.add_argument("path", nargs="?", default=".")
    rs.add_argument("--json", action="store_true")
    rs.set_defaults(fn=cmd_repo_scan)

    tp = sub.add_parser("task", help="task preparation intelligence")
    tsub = tp.add_subparsers(dest="cmd", required=True)
    ta = tsub.add_parser("analyze", help="rank relevant files and tests for a task")
    ta.add_argument("description")
    ta.add_argument("path", nargs="?", default=".")
    ta.add_argument("--json", action="store_true")
    ta.set_defaults(fn=cmd_task_analyze)

    cp = sub.add_parser("context", help="context planning intelligence")
    csub = cp.add_subparsers(dest="cmd", required=True)
    cpl = csub.add_parser("plan", help="plan relevant context and excluded bloat for a task")
    cpl.add_argument("description")
    cpl.add_argument("path", nargs="?", default=".")
    cpl.add_argument("--json", action="store_true")
    cpl.set_defaults(fn=cmd_task_analyze)

    ip = sub.add_parser("impact", help="change impact and risk analysis")
    isub = ip.add_subparsers(dest="cmd", required=True)
    ia = isub.add_parser("analyze", help="analyze working-tree changes for risk and missing tests")
    ia.add_argument("path", nargs="?", default=".")
    ia.add_argument("--json", action="store_true")
    ia.set_defaults(fn=cmd_impact_analyze)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError):
            pass
        sys.exit(0)
