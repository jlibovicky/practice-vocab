#!/usr/bin/env python3

import argparse
import json
import os

STATS_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), ".vocab_stats.json")


def load_stats(path):
    with open(path) as f_stats:
        return json.load(f_stats)


def lookup(stats, a, b):
    """A vocab pair may be recorded as a->b or b->a depending on which
    direction it was tested in, so try both."""
    return stats.get(a, {}).get(b) or stats.get(b, {}).get(a)


def collect_rows(handle, stats, min_seen):
    rows = []
    for line in handle:
        cols = line.rstrip("\n").split("\t")
        if len(cols) != 2:
            continue
        a, b = cols
        entry = lookup(stats, a, b)
        if entry is None or entry["seen"] < min_seen:
            continue
        seen = entry["seen"]
        correct = entry["correct"]
        errors = seen - correct
        rows.append({
            "a": a, "b": b, "seen": seen, "correct": correct,
            "errors": errors, "error_rate": errors / seen,
            "last_seen": entry["last_seen"],
        })
    return rows


def print_file_report(name, rows, top):
    print(f"=== {name} ===")
    if not rows:
        print("  (no stats yet)")
        print()
        return

    total_seen = sum(r["seen"] for r in rows)
    total_correct = sum(r["correct"] for r in rows)
    accuracy = 100 * total_correct / total_seen
    print(f"  {len(rows)} items with data, overall accuracy {accuracy:.1f}%")
    print()

    print(f"  {'item':<40} {'seen':>5} {'errors':>7} {'err%':>6}  last seen")
    for r in rows[:top]:
        item = f"{r['a']} -> {r['b']}"
        if len(item) > 40:
            item = item[:37] + "..."
        date = r["last_seen"].split("T")[0]
        print(
            f"  {item:<40} {r['seen']:>5} {r['errors']:>7} "
            f"{100 * r['error_rate']:>5.0f}%  {date}")
    print()


def main():
    parser = argparse.ArgumentParser(
        description="Show, per vocab file, the items you get wrong most "
                     "often according to .vocab_stats.json.")
    parser.add_argument("data", type=argparse.FileType("r"), nargs="+")
    parser.add_argument(
        "-n", "--top", type=int, default=15,
        help="Number of worst items to show per file (default: 15).")
    parser.add_argument(
        "--min-seen", type=int, default=1,
        help="Only include items seen at least this many times "
             "(default: 1).")
    parser.add_argument(
        "--sort-by", choices=["errors", "rate"], default="errors",
        help="Rank items by absolute number of errors (default) or by "
             "error rate.")
    args = parser.parse_args()

    stats = load_stats(STATS_PATH)

    sort_key = (
        (lambda r: (-r["errors"], -r["error_rate"]))
        if args.sort_by == "errors" else
        (lambda r: (-r["error_rate"], -r["errors"]))
    )

    for handle in args.data:
        rows = collect_rows(handle, stats, args.min_seen)
        handle.close()
        rows.sort(key=sort_key)
        print_file_report(handle.name, rows, args.top)


if __name__ == "__main__":
    main()
