#!/usr/bin/env python3

import argparse
import json
import os
import random
import re
from datetime import datetime

from termcolor import colored, cprint

BRACKET = re.compile(r" ?\([^(]*\) ?")
SPACES = re.compile("  *")

STATS_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), ".vocab_stats.json")
RECENCY_CAP_DAYS = 30
NEVER_SEEN_WEIGHT = 2.0


def load_stats(path):
    if not os.path.exists(path):
        return {}
    with open(path) as f_stats:
        try:
            return json.load(f_stats)
        except json.JSONDecodeError:
            return {}


def save_stats(stats, path):
    with open(path, "w") as f_stats:
        json.dump(stats, f_stats, ensure_ascii=False, indent=1, sort_keys=True)


def record_result(stats, src, tgt, correct, now):
    entry = stats.setdefault(src, {}).setdefault(
        tgt, {"seen": 0, "correct": 0, "last_seen": None})
    entry["seen"] += 1
    if correct:
        entry["correct"] += 1
    entry["last_seen"] = now.isoformat()


def item_weight(stats, src, tgt, now):
    entry = stats.get(src, {}).get(tgt)
    if entry is None:
        return NEVER_SEEN_WEIGHT

    seen = entry["seen"]
    errors = seen - entry["correct"]
    error_rate = (errors + 1) / (seen + 1)

    last_seen = datetime.fromisoformat(entry["last_seen"])
    days_since = min(
        (now - last_seen).total_seconds() / 86400, RECENCY_CAP_DAYS)
    recency = 1 + days_since / RECENCY_CAP_DAYS

    return error_rate * recency


def weighted_sample(pairs, stats, k, now):
    """Weighted random sample without replacement (Efraimidis-Spirakis)."""
    weights = [item_weight(stats, src, tgt, now) for src, tgt in pairs]
    keys = [random.random() ** (1.0 / w) for w in weights]
    order = sorted(range(len(pairs)), key=lambda i: keys[i], reverse=True)
    return [pairs[i] for i in order[:k]]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("data", type=argparse.FileType("r"), nargs="+")
    parser.add_argument(
        "-b", "--both", dest="both", action="store_true", default=False,
        help="Test in both directions.")
    parser.add_argument(
        "-r", "--reverse", dest="reverse", action="store_true", default=False,
        help="Test in reverse direction than the source file.")
    parser.add_argument(
        "-s", "--sample", dest="sample", type=int, default=None,
        help="Number randomly sampled pairs to test.")
    args = parser.parse_args()

    pairs = []
    for handle in args.data:
        for line in handle:
            src, tgt = line.strip().split("\t")
            if not args.reverse:
                pairs.append((src, tgt))
            if args.both or args.reverse:
                pairs.append((tgt, src))
        handle.close()

    stats = load_stats(STATS_PATH)
    now = datetime.now()
    pairs = weighted_sample(
        pairs, stats, min(args.sample or len(pairs), len(pairs)), now)

    total = 0
    correct = 0
    learn_round = 0

    try:
        while pairs:
            learn_round += 1
            missed_pairs = set()
            for i, (src, tgt) in enumerate(pairs):
                total += 1
                cprint(f"{i + 1}/{len(pairs)}", 'white', attrs=['bold'], end='')
                if missed_pairs:
                    cprint(f" + {len(missed_pairs)}", 'yellow', end='')
                print(f": {tgt}")
                possible_answers = (
                    SPACES.sub(" ", BRACKET.sub(" ", src)).strip().split(", "))
                answer = input()
                is_correct = answer.strip() in possible_answers
                record_result(stats, src, tgt, is_correct, datetime.now())
                if is_correct:
                    print(colored("CORRECT: ", 'green') + src)
                    correct += 1
                else:
                    print(f"{colored('WRONG', 'red')}: '{src}'")
                    missed_pairs.add((src, tgt))
                print()

            pairs = []
            if missed_pairs:
                print(
                    f"Round {learn_round} finished, "
                    f"{len(missed_pairs)} errors to resolve.")
                for _ in range(min(3, learn_round)):
                    pairs.extend(missed_pairs)
                random.shuffle(pairs)
    finally:
        save_stats(stats, STATS_PATH)

    print(f"Done, accuracy {100 * correct / total:.2f}%.")


if __name__ == "__main__":
    main()
