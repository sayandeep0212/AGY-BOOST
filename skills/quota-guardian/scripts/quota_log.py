#!/usr/bin/env python3
"""Local log of quota readings the USER provides. Never fetches or guesses quota.

Usage:
  python quota_log.py add --pool NAME --five-hour PCT --weekly PCT [--note TEXT]
  python quota_log.py status
  python quota_log.py report [--days N]
  python quota_log.py budget --pool NAME --days-left DAYS [--weekly PCT]
Data: $AGY_BOOST_HOME/quota.jsonl (default ~/.agy-boost/quota.jsonl). Standard library only.
"""
import argparse
import datetime
import json
import os
import sys

WARN_WEEKLY = 20.0
WARN_FIVE = 15.0


def data_path():
    home = os.environ.get("AGY_BOOST_HOME") or os.path.join(os.path.expanduser("~"), ".agy-boost")
    return home, os.path.join(home, "quota.jsonl")


def now():
    return datetime.datetime.now().replace(microsecond=0)


def load():
    _, path = data_path()
    rows = []
    if not os.path.isfile(path):
        return rows
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                r["_t"] = datetime.datetime.fromisoformat(r["time"])
                rows.append(r)
            except (ValueError, KeyError):
                continue  # skip corrupt lines
    rows.sort(key=lambda r: r["_t"])
    return rows


def pct(value):
    v = float(value)
    if not 0 <= v <= 100:
        raise argparse.ArgumentTypeError("percentage must be between 0 and 100")
    return v


def pos_float(value):
    v = float(value)
    if v <= 0:
        raise argparse.ArgumentTypeError("value must be greater than 0")
    return v


def age(t):
    mins = int((now() - t).total_seconds() // 60)
    if mins < 60:
        return "%d min ago" % max(mins, 0)
    if mins < 60 * 48:
        return "%d h ago" % (mins // 60)
    return "%d days ago" % (mins // 1440)


def latest_by_pool(rows):
    latest = {}
    for r in rows:
        latest[r["pool"]] = r
    return latest


def healthy_alternatives(latest, exclude_pool=None):
    alts = []
    for pool, r in sorted(latest.items()):
        if pool == exclude_pool:
            continue
        if r["weekly"] >= WARN_WEEKLY and r["five_hour"] >= WARN_FIVE:
            alts.append((pool, r["weekly"], r["five_hour"]))
    return alts


def cycle_readings(rs):
    """Return readings since the latest reset (weekly increase) for one pool."""
    if not rs:
        return []
    start = 0
    for i in range(1, len(rs)):
        if rs[i]["weekly"] > rs[i - 1]["weekly"]:
            start = i
    return rs[start:]


def burn_rate_per_hour(rs):
    """Return observed weekly % drop per hour across current cycle, or None if not measurable."""
    cyc = cycle_readings(rs)
    if len(cyc) < 2:
        return None
    hours = (cyc[-1]["_t"] - cyc[0]["_t"]).total_seconds() / 3600.0
    drop = cyc[0]["weekly"] - cyc[-1]["weekly"]
    if hours < 0.05 or drop <= 0:
        return None
    return drop / hours


def cmd_add(a):
    home, path = data_path()
    os.makedirs(home, exist_ok=True)
    rec = {"time": now().isoformat(), "pool": a.pool.strip().lower(),
           "five_hour": a.five_hour, "weekly": a.weekly, "note": a.note or ""}
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    print("Recorded %s: 5h=%g%% weekly=%g%%" % (rec["pool"], a.five_hour, a.weekly))
    return 0


def cmd_status(a):
    rows = load()
    if not rows:
        print("No readings yet. Add one with: quota_log.py add --pool gemini --five-hour 80 --weekly 55")
        return 0
    latest = latest_by_pool(rows)
    warned = []
    for pool, r in sorted(latest.items()):
        flags = []
        if r["weekly"] < WARN_WEEKLY:
            flags.append("weekly LOW")
        if r["five_hour"] < WARN_FIVE:
            flags.append("5-hour LOW")
        if flags:
            warned.append(pool)
        print("%-10s 5h=%5.1f%%  weekly=%5.1f%%  (%s)%s" % (
            pool, r["five_hour"], r["weekly"], age(r["_t"]),
            "  <-- " + ", ".join(flags) if flags else ""))
    if warned:
        print("\nWarning: keep tasks small, use a lighter model, or wait for the reset.")
        alts = [x for x in healthy_alternatives(latest) if x[0] not in warned]
        if alts:
            summary = ", ".join("%s (weekly %.1f%%, 5h %.1f%%)" % x for x in alts)
            print("Pool headroom: %s — consider switching in the model picker." % summary)
    print("\nReadings can be stale; confirm in the app before big tasks.")
    return 0


def cmd_report(a):
    cutoff = now() - datetime.timedelta(days=a.days)
    rows = [r for r in load() if r["_t"] >= cutoff]
    if not rows:
        print("No readings in the last %d days." % a.days)
        return 0
    pools = {}
    for r in rows:
        pools.setdefault(r["pool"], []).append(r)
    for pool, rs in sorted(pools.items()):
        drops, resets = [], 0
        for prev, cur in zip(rs, rs[1:]):
            d = prev["weekly"] - cur["weekly"]
            if d < 0:
                resets += 1  # weekly went up: treat as a reset, not usage
            else:
                drops.append(d)
        print("[%s] %d readings, weekly %.1f%% -> %.1f%%" % (pool, len(rs), rs[0]["weekly"], rs[-1]["weekly"]))
        if drops:
            print("  avg weekly drop per reading: %.1f%%, largest: %.1f%%" % (sum(drops) / len(drops), max(drops)))
        else:
            print("  not enough consecutive readings to measure burn")
        rate_h = burn_rate_per_hour(rs)
        if rate_h is not None:
            print("  observed burn pace (current cycle): %.2f%%/h (~%.1f%%/day)" % (rate_h, rate_h * 24.0))
        if resets:
            print("  %d reading(s) looked like resets (weekly increased) and were ignored" % resets)
    print("\nThese numbers come only from readings you entered.")
    return 0


def cmd_budget(a):
    pool = a.pool.strip().lower()
    rows = load()
    pool_rows = [r for r in rows if r["pool"] == pool]
    if a.weekly is not None:
        weekly = a.weekly
        src = "given"
    elif pool_rows:
        weekly = pool_rows[-1]["weekly"]
        src = "logged %s" % age(pool_rows[-1]["_t"])
    else:
        print("error: no logged readings for pool %r; pass --weekly PCT or run `add` first." % pool,
              file=sys.stderr)
        return 2

    daily_budget = weekly / a.days_left
    print("[%s] weekly remaining: %.1f%% (%s)" % (pool, weekly, src))
    print("  days until reset: %.2g" % a.days_left)
    print("  safe daily budget: %.1f%%/day (%.2f%%/hour)" % (daily_budget, daily_budget / 24.0))

    rate_h = burn_rate_per_hour(pool_rows)
    if rate_h is not None:
        rate_d = rate_h * 24.0
        hours_left = a.days_left * 24.0
        projected = weekly - rate_h * hours_left
        print("  observed burn pace: %.2f%%/h (~%.1f%%/day)" % (rate_h, rate_d))
        if projected <= 0:
            hours_to_zero = weekly / rate_h
            shortfall_h = max(0.0, hours_left - hours_to_zero)
            print("  projection: at current pace, hits 0%% in ~%.1f h (~%.1f h before reset)"
                  % (hours_to_zero, shortfall_h))
        else:
            print("  projection: ~%.1f%% left at reset if pace stays steady" % projected)
    else:
        print("  observed burn pace: not enough timed readings in current cycle to project")

    alts = healthy_alternatives(latest_by_pool(rows), exclude_pool=pool)
    if weekly < WARN_WEEKLY and alts:
        summary = ", ".join("%s (weekly %.1f%%, 5h %.1f%%)" % x for x in alts)
        print("  pool headroom: %s — consider switching in the model picker." % summary)
    print("\nBased only on readings you entered; confirm in the app.")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add")
    add.add_argument("--pool", required=True)
    add.add_argument("--five-hour", type=pct, required=True)
    add.add_argument("--weekly", type=pct, required=True)
    add.add_argument("--note", default="")
    add.set_defaults(fn=cmd_add)
    st = sub.add_parser("status")
    st.set_defaults(fn=cmd_status)
    rp = sub.add_parser("report")
    rp.add_argument("--days", type=int, default=7)
    rp.set_defaults(fn=cmd_report)
    bg = sub.add_parser("budget")
    bg.add_argument("--pool", required=True)
    bg.add_argument("--days-left", type=pos_float, required=True, help="days until weekly reset (>0)")
    bg.add_argument("--weekly", type=pct, default=None, help="override weekly %% remaining")
    bg.set_defaults(fn=cmd_budget)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:  # e.g. output piped to `head`
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError):
            pass
        sys.exit(0)
