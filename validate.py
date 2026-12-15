#!/usr/bin/env python3
"""Validate every skill in skills/ (and plugin.json if present) against the Agent Skills layout.

Exit 1 on any hard error. Pass --lint for soft advisories (body length, description length/overlap).
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.join(ROOT, "skills")
MANIFEST = os.path.join(ROOT, "plugin.json")
NAME_RX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_BODY_LINES = 500
TARGET_BODY_LINES = 150
MAX_DESC = 1024
TARGET_DESC = 350
ALLOWED_PLUGIN_KEYS = {
    "name", "displayName", "description", "version", "logo",
    "suggestedPrompts", "author", "homepage", "repository", "disabled",
}
STOPWORDS = {
    "a", "an", "and", "any", "are", "as", "at", "be", "before", "but", "by", "can", "do",
    "does", "for", "from", "has", "if", "in", "into", "is", "it", "its", "not", "of",
    "on", "or", "out", "says", "the", "their", "this", "to", "use", "user", "wants",
    "when", "whenever", "with", "without", "your",
}


def parse_frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None, text
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip()
    return fm, text[m.end():]


def check_skill(name):
    errs, warns, desc = [], [], ""
    d = os.path.join(SKILLS, name)
    if not NAME_RX.match(name) or len(name) > 64:
        errs.append("folder name must be kebab-case (<=64 chars)")
    md = os.path.join(d, "SKILL.md")
    if not os.path.isfile(md):
        return ["missing SKILL.md (case-sensitive)"], warns, desc
    with open(md, encoding="utf-8") as f:
        text = f.read()
    fm, body = parse_frontmatter(text)
    if fm is None:
        return errs + ["SKILL.md has no YAML frontmatter"], warns, desc
    if fm.get("name") != name:
        errs.append("frontmatter name %r must equal folder name %r" % (fm.get("name"), name))
    desc = fm.get("description", "")
    if not desc:
        errs.append("description is empty")
    elif len(desc) > MAX_DESC:
        errs.append("description is %d chars (max %d)" % (len(desc), MAX_DESC))
    elif len(desc) > TARGET_DESC:
        warns.append("description is %d chars (target <=%d)" % (len(desc), TARGET_DESC))
    body_lines = body.count("\n")
    if body_lines > MAX_BODY_LINES:
        errs.append("body exceeds %d lines" % MAX_BODY_LINES)
    elif body_lines > TARGET_BODY_LINES:
        warns.append("body is %d lines (target <=%d)" % (body_lines, TARGET_BODY_LINES))
    # relative references must exist
    for ref in set(re.findall(r"\b((?:scripts|references|assets)/[\w./\-]+\.\w+)", body)):
        if not os.path.exists(os.path.join(d, ref)):
            errs.append("referenced file not found: " + ref)
    # scripts must compile
    sd = os.path.join(d, "scripts")
    if os.path.isdir(sd):
        for f in sorted(os.listdir(sd)):
            if f.endswith(".py"):
                path = os.path.join(sd, f)
                try:
                    with open(path, encoding="utf-8") as fh:
                        compile(fh.read(), path, "exec")
                except SyntaxError as e:
                    errs.append("script does not compile: %s (%s)" % (f, e))
    return errs, warns, desc


def check_plugin_manifest(path=MANIFEST):
    errs = []
    if not os.path.isfile(path):
        return errs
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        return ["plugin.json is invalid JSON: %s" % e]
    if not isinstance(data, dict):
        return ["plugin.json root must be a JSON object"]
    unknown = sorted(set(data) - ALLOWED_PLUGIN_KEYS)
    if unknown:
        errs.append("plugin.json has unknown top-level field(s): %s" % ", ".join(unknown))
    name = data.get("name", "")
    if not isinstance(name, str) or not NAME_RX.match(name) or len(name) > 64:
        errs.append("plugin.json name must be kebab-case (<=64 chars)")
    desc = data.get("description", "")
    if not isinstance(desc, str) or not desc.strip():
        errs.append("plugin.json description must be a non-empty string")
    prompts = data.get("suggestedPrompts")
    if prompts is not None:
        if not isinstance(prompts, list) or len(prompts) > 3 or any(not isinstance(x, str) or not x.strip() for x in prompts):
            errs.append("plugin.json suggestedPrompts must be a list of at most 3 non-empty strings")
    return errs


def description_overlaps(descs, threshold=0.35):
    tokens = {}
    for name, text in descs.items():
        words = {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in STOPWORDS}
        tokens[name] = words
    names = sorted(tokens)
    overlaps = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            wa, wb = tokens[a], tokens[b]
            if not wa or not wb:
                continue
            shared = wa & wb
            score = len(shared) / float(min(len(wa), len(wb)))
            if score >= threshold:
                overlaps.append((a, b, score, sorted(shared)))
    return overlaps


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--lint", action="store_true", help="print soft advisories (length & description overlap)")
    a = p.parse_args(argv)

    if not os.path.isdir(SKILLS):
        print("skills/ directory not found")
        return 1
    names = sorted(n for n in os.listdir(SKILLS) if os.path.isdir(os.path.join(SKILLS, n)))
    bad = 0
    descs = {}
    all_warns = []
    for n in names:
        errs, warns, desc = check_skill(n)
        descs[n] = desc
        print(("FAIL " if errs else "ok   ") + n)
        for e in errs:
            print("       - " + e)
        if a.lint:
            for w in warns:
                print("  warn - " + w)
                all_warns.append((n, w))
        bad += bool(errs)

    if os.path.isfile(MANIFEST):
        perrs = check_plugin_manifest(MANIFEST)
        print(("FAIL " if perrs else "ok   ") + "plugin.json")
        for e in perrs:
            print("       - " + e)
        bad += bool(perrs)

    if a.lint:
        overlaps = description_overlaps(descs)
        if overlaps:
            print("\nLint: description keyword overlap (>=35%):")
            for x, y, sc, shared in overlaps:
                print("  %s <-> %s (%.0f%%): %s" % (x, y, sc * 100, ", ".join(shared)))
        elif not all_warns:
            print("\nLint: clean (no advisories).")

    print("\n%d skill(s), %d failing" % (len(names), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
