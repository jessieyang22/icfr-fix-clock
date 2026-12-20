"""Compare parse.status() with hand labels in tests/fixtures. Usage: python -m icfr.evalkit"""
import csv
import json
import os

from . import parse
from .build import NINE_A, ROOT
from .labelkit import h, pool

FIX = os.path.join(ROOT, "tests", "fixtures")


def score(fn):
    keys = {h(a): a for a, _ in pool()}
    rows = list(csv.DictReader(open(os.path.join(FIX, fn))))
    miss = []
    for r in rows:
        seg = open(os.path.join(NINE_A, keys[r["key"]] + ".txt")).read()
        got = parse.status(seg)
        if got != r["label"]:
            miss.append((r["key"], r["label"], got))
    return len(rows) - len(miss), len(rows), miss


def main():
    out = {}
    for name, fn in [("tuning", "hand_labels.csv"), ("holdout", "holdout_labels.csv"), ("spotcheck", "spotcheck_labels.csv")]:
        if os.path.exists(os.path.join(FIX, fn)):
            ok, n, miss = score(fn)
            out[name] = {"correct": ok, "n": n}
            print(name, ok, "of", n, miss)
    with open(os.path.join(ROOT, "results", "eval.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
