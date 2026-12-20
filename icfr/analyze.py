"""Aggregate data/filings.csv into results/ (aggregates only, no company names or CIKs)."""
import csv
import json
import os
from collections import Counter

from .build import DATA, ROOT
from .parse import TAGS

RESULTS = os.path.join(ROOT, "results")
MIN_N = 15  # smallest group shown in by_tag.csv


def size(r):
    if r["float_usd"] in ("", None):
        return "unknown"
    return "float_75m_plus" if float(r["float_usd"]) >= 75e6 else "float_under_75m"


def pct(a, b):
    return round(100 * a / b, 1) if b else None


def persistence(rows):
    """Share still reporting a material weakness among companies whose next 10-K has a readable
    ICFR conclusion (mw or clean)."""
    mw = sum(r["status_y1"] == "mw" for r in rows)
    clean = sum(r["status_y1"] == "clean" for r in rows)
    return mw, clean, pct(mw, mw + clean)


def fisher_two_sided(a, b, c, d):
    """Exact two-sided Fisher test for the 2x2 table [[a, b], [c, d]]."""
    from math import comb
    r1, c1, n = a + b, a + c, a + b + c + d
    def p(x):
        return comb(c1, x) * comb(n - c1, r1 - x) / comb(n, r1)
    obs = p(a)
    lo, hi = max(0, r1 - (n - c1)), min(r1, c1)
    return sum(p(x) for x in range(lo, hi + 1) if p(x) <= obs * (1 + 1e-9))


def load():
    with open(os.path.join(DATA, "filings.csv")) as f:
        return list(csv.DictReader(f))


def main():
    rows = load()
    os.makedirs(RESULTS, exist_ok=True)
    y0 = Counter(r["status_y0"] for r in rows)
    mw = [r for r in rows if r["status_y0"] == "mw"]
    y1 = Counter(r["status_y1"] for r in mw)
    s = {
        "candidates": len(rows),
        "confirmed_mw": y0["mw"],
        "candidate_clean": y0["clean"],
        "candidate_no_conclusion": y0["none"],
        "next_10k_mw": y1["mw"],
        "next_10k_clean": y1["clean"],
        "next_10k_no_conclusion": y1["none"],
        "no_next_10k": y1["no_next_10k"],
        "no_next_10k_pct": pct(y1["no_next_10k"], len(mw)),
    }
    m, c, p = persistence(mw)
    s["persistence_pct_all"] = p
    by_size = []
    for b in ["float_75m_plus", "float_under_75m", "unknown"]:
        g = [r for r in mw if size(r) == b]
        gm, gc, gp = persistence(g)
        nn = sum(r["status_y1"] == "no_next_10k" for r in g)
        by_size.append(dict(size=b, confirmed_mw=len(g), next_mw=gm, next_clean=gc,
                            persistence_pct=gp, no_next_10k=nn, no_next_10k_pct=pct(nn, len(g))))
        s[f"confirmed_mw_{b}"] = len(g)
        s[f"persistence_pct_{b}"] = gp
        s[f"no_next_10k_pct_{b}"] = pct(nn, len(g))
        s[f"next_mw_{b}"] = gm
        s[f"next_clean_{b}"] = gc
    remed = [r for r in mw if r["status_y1"] == "clean"]
    big = [r for r in mw if size(r) == "float_75m_plus"]
    s["remediation_claim_in_clean_next_pct"] = pct(sum(r["remediation_claimed_y1"] == "1" for r in remed), len(remed))

    # root causes (multi-label), for all confirmed and for the 75M+ slice
    by_tag = []
    for t in list(TAGS) + ["(no tag)"]:
        def has(r):
            tg = r["tags_y0"].split("|") if r["tags_y0"] else []
            return (not tg) if t == "(no tag)" else (t in tg)
        g = [r for r in mw if has(r)]
        gb = [r for r in big if has(r)]
        gm, gc, gp = persistence(g)
        bm, bc, bp = persistence(gb)
        by_tag.append(dict(tag=t, mw_all=len(g), share_all_pct=pct(len(g), len(mw)),
                           persistence_all_pct=gp if gm + gc >= MIN_N else None,
                           mw_75m_plus=len(gb), share_75m_plus_pct=pct(len(gb), len(big)),
                           next_mw_75m_plus=bm, next_clean_75m_plus=bc,
                           persistence_75m_plus_pct=bp if bm + bc >= MIN_N else None))
    for d in by_tag:
        s[f"share_75m_plus_pct_{d['tag']}"] = d["share_75m_plus_pct"]
        s[f"persistence_all_pct_{d['tag']}"] = d["persistence_all_pct"]
        s[f"persistence_75m_plus_pct_{d['tag']}"] = d["persistence_75m_plus_pct"]
        s[f"next_mw_75m_plus_{d['tag']}"] = d["next_mw_75m_plus"]
        s[f"next_clean_75m_plus_{d['tag']}"] = d["next_clean_75m_plus"]

    # ITGC vs every other 75M+ weakness: still open next year?
    it = [r for r in big if "itgc" in r["tags_y0"].split("|")]
    rest = [r for r in big if "itgc" not in r["tags_y0"].split("|")]
    im, ic, ip = persistence(it)
    rm, rc, rp = persistence(rest)
    s["itgc_vs_rest_75m_plus"] = dict(itgc_open=im, itgc_fixed=ic, itgc_pct=ip, rest_open=rm, rest_fixed=rc,
                                      rest_pct=rp, fisher_p=round(fisher_two_sided(im, ic, rm, rc), 3))

    # number of distinct root-cause buckets vs persistence
    by_ntags = []
    for lo, hi, lab in [(0, 1, "0-1"), (2, 2, "2"), (3, 99, "3+")]:
        g = [r for r in mw if lo <= (len(r["tags_y0"].split("|")) if r["tags_y0"] else 0) <= hi]
        gm, gc, gp = persistence(g)
        by_ntags.append(dict(buckets=lab, mw=len(g), next_mw=gm, next_clean=gc, persistence_pct=gp))
        s[f"persistence_pct_buckets_{lab}"] = gp
        s[f"n_buckets_{lab}"] = len(g)

    # for persistent cases, does the same bucket show up again next year
    pers = [r for r in mw if r["status_y1"] == "mw" and r["tags_y0"]]
    same = sum(bool(set(r["tags_y0"].split("|")) & set((r.get("tags_y1") or "").split("|")) - {""}) for r in pers)
    s["persistent_with_repeat_bucket_pct"] = pct(same, len(pers))
    # baseline: pair each company's year-0 buckets with a random other still-open company's year-1 buckets
    import random
    rng = random.Random(0)
    def overlap(a, b):
        return bool(set(a.split("|")) & (set((b or "").split("|")) - {""}))
    shares = []
    for _ in range(200):
        y1 = [r.get("tags_y1") for r in pers]
        rng.shuffle(y1)
        shares.append(sum(overlap(r["tags_y0"], b) for r, b in zip(pers, y1)) / len(pers))
    s["repeat_bucket_shuffled_baseline_pct"] = round(100 * sum(shares) / len(shares), 1)

    with open(os.path.join(RESULTS, "summary.json"), "w") as f:
        json.dump(s, f, indent=1)
    for name, data in [("by_size.csv", by_size), ("by_tag.csv", by_tag), ("by_bucket_count.csv", by_ntags)]:
        with open(os.path.join(RESULTS, name), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
