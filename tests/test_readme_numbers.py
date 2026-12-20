"""Fails if a number in the README tables differs from what the code wrote to results/."""
import csv
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = json.load(open(os.path.join(ROOT, "results", "summary.json")))
E = json.load(open(os.path.join(ROOT, "results", "eval.json")))
README = open(os.path.join(ROOT, "README.md")).read()


def row(label):
    m = re.search(r"^\| " + re.escape(label) + r" \| (.+?) \|$", README, re.M)
    assert m, label
    return m.group(1)


def frac(a, b, p):
    return f"{a} of {a + b} ({p}%)"


def test_headline():
    it = S["itgc_vs_rest_75m_plus"]
    want = {
        "Candidate companies from full-text search": str(S["candidates"]),
        "Confirmed material weakness in Item 9A": str(S["confirmed_mw"]),
        "Confirmed, 75M+ float": str(S["confirmed_mw_float_75m_plus"]),
        "75M+ still open next year": frac(S["next_mw_float_75m_plus"], S["next_clean_float_75m_plus"], S["persistence_pct_float_75m_plus"]),
        "Under-75M still open next year": frac(S["next_mw_float_under_75m"], S["next_clean_float_under_75m"], S["persistence_pct_float_under_75m"]),
        "75M+ with no next 10-K": f"{S['no_next_10k_pct_float_75m_plus']}%",
        "Under-75M with no next 10-K": f"{S['no_next_10k_pct_float_under_75m']}%",
        "75M+ ITGC weaknesses still open": frac(it["itgc_open"], it["itgc_fixed"], it["itgc_pct"]),
        "75M+ non-ITGC weaknesses still open": frac(it["rest_open"], it["rest_fixed"], it["rest_pct"]),
        "ITGC vs non-ITGC Fisher p-value": str(it["fisher_p"]),
        "75M+ staffing or resources weaknesses still open": frac(S["next_mw_75m_plus_staffing"], S["next_clean_75m_plus_staffing"], S["persistence_75m_plus_pct_staffing"]),
        "Parser vs hand labels, tuning sample": f"{E['tuning']['correct']} of {E['tuning']['n']}",
        "Parser vs hand labels, holdout sample": f"{E['holdout']['correct']} of {E['holdout']['n']}",
        "Parser vs hand labels, spot check of clean and unreadable calls": f"{E['spotcheck']['correct']} of {E['spotcheck']['n']}",
    }
    for k, v in want.items():
        assert row(k) == v, (k, row(k), v)


def test_bucket_table():
    tags = {r["tag"]: r for r in csv.DictReader(open(os.path.join(ROOT, "results", "by_tag.csv")))}
    rows = re.findall(r"^\| `(\w+)` \| (\d+) \| ([\d.]+)% \| ([\d.]+)% \|$", README, re.M)
    assert len(rows) == 7
    for tag, n, share, pers in rows:
        t = tags[tag]
        assert (n, share, pers) == (t["mw_75m_plus"], t["share_75m_plus_pct"], t["persistence_75m_plus_pct"]), tag


def test_prose_numbers():
    for txt, val in [("28.1%", S["share_75m_plus_pct_itgc"]), ("92.1%", S["persistent_with_repeat_bucket_pct"]),
                     ("51.4%", S["repeat_bucket_shuffled_baseline_pct"]),
                     ("10 of 617", None)]:
        assert txt in README
        if val is not None:
            assert txt == f"{val}%"
    assert S["next_10k_no_conclusion"] == 10
    assert S["next_10k_mw"] + S["next_10k_clean"] + S["next_10k_no_conclusion"] == 617


def test_tag_spotcheck_counts():
    rows = list(csv.DictReader(open(os.path.join(ROOT, "tests", "fixtures", "tag_spotcheck.csv"))))
    assert len(rows) == 20 and sum(int(r["on_topic"]) for r in rows) == 20
    assert sum(int(r["about_older_remediated_weakness"]) for r in rows) == 3
