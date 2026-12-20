"""Print hand-labeling packets. Usage: python -m icfr.labelkit <seed> <n>

Draws n random filings (cohort-year and follow-up-year Item 9A sections mixed) and prints the
sentences a person needs to decide management's ICFR conclusion. Labels are typed into
tests/fixtures/*.csv by hand, keyed by a short hash of the accession number."""
import csv
import hashlib
import os
import random
import re
import sys

from .build import DATA, NINE_A

KEY = re.compile(r"effective|material weakness|remediat", re.I)


def h(adsh):
    return hashlib.sha1(adsh.encode()).hexdigest()[:10]


def pool():
    with open(os.path.join(DATA, "filings.csv")) as f:
        rows = list(csv.DictReader(f))
    out = [(r["adsh"], "y0") for r in rows]
    out += [(r["adsh_y1"], "y1") for r in rows if r.get("adsh_y1")]
    return sorted(out)


def main(seed, n, exclude=()):
    rng = random.Random(seed)
    items = [x for x in pool() if h(x[0]) not in exclude]
    for adsh, which in rng.sample(items, n):
        with open(os.path.join(NINE_A, adsh + ".txt")) as f:
            seg = f.read()
        sents = [s for s in re.split(r"(?<=[.;])\s+", seg) if KEY.search(s)]
        print(f"#### {h(adsh)} {which} len={len(seg)}")
        print(" | ".join(s[:400] for s in sents[:14]) or "(no Item 9A text found)")
        print()


if __name__ == "__main__":
    ex = set()
    for fn in ("hand_labels.csv", "holdout_labels.csv", "spotcheck_labels.csv"):
        p = os.path.join(os.path.dirname(DATA), "tests", "fixtures", fn)
        if os.path.exists(p):
            ex |= {r["key"] for r in csv.DictReader(open(p))}
    main(int(sys.argv[1]), int(sys.argv[2]), ex)
