"""Build the cohort and the follow-up year.

Cohort: companies whose original 10-K filed in calendar 2025 (fiscal period ending on or before
2025-06-30, so the next 10-K was due by the end of September 2026 at the latest) contains an
adverse ICFR conclusion phrase in EDGAR full-text search. Every candidate is then confirmed by
reading Item 9A of the filing itself.

Follow-up: the next original 10-K for the same company (from the EDGAR submissions API), with
its Item 9A read the same way.

Per-company rows go to data/ (gitignored). Only aggregates are committed (see analyze.py)."""
import csv
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from . import parse, sec

ROOT = sec.ROOT
DATA = os.path.join(ROOT, "data")
NINE_A = os.path.join(DATA, "item9a")

QUERIES = [
    '"internal control over financial reporting was not effective"',
    '"internal control over financial reporting were not effective"',
    '"did not maintain effective internal control over financial reporting"',
    '"internal control over financial reporting was ineffective"',
]
FLOAT_FRAMES = ["CY2023Q3I", "CY2023Q4I", "CY2024Q1I", "CY2024Q2I", "CY2024Q3I", "CY2024Q4I", "CY2025Q1I", "CY2025Q2I"]
COHORT_PERIOD_MAX = "2025-06-30"


def public_float():
    """CIK -> latest reported dei:EntityPublicFloat across the frames above (later frames overwrite)."""
    fl = {}
    for p in FLOAT_FRAMES:
        for r in sec.frame("EntityPublicFloat", "USD", p):
            fl[int(r["cik"])] = r["val"]
    return fl


def candidates():
    seen = {}
    for q in QUERIES:
        for h in sec.efts(q, "2025-01-01", "2025-12-31"):
            s = h["_source"]
            if s["form"] != "10-K" or not s.get("period_ending"):
                continue
            if s["period_ending"] > COHORT_PERIOD_MAX:
                continue
            cik = int(s["ciks"][0])
            row = dict(cik=cik, adsh=s["adsh"], doc=h["_id"].split(":", 1)[1],
                       period=s["period_ending"], filed=s["file_date"], sic=(s.get("sics") or [""])[0])
            # one cohort filing per company: the earliest one filed in 2025
            if cik not in seen or row["filed"] < seen[cik]["filed"]:
                seen[cik] = row
    return sorted(seen.values(), key=lambda r: r["cik"])


def read_9a(cik, adsh, docname):
    path = os.path.join(NINE_A, adsh + ".txt")
    if os.path.exists(path):
        with open(path) as f:
            return f.read()
    html = sec.doc(cik, adsh, docname)
    seg = parse.item9a(parse.html_to_text(html)) if html else ""
    os.makedirs(NINE_A, exist_ok=True)
    with open(path, "w") as f:
        f.write(seg)
    # the raw document is large; drop it from the cache once Item 9A is saved
    try:
        os.remove(sec._path(f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{adsh.replace('-', '')}/{docname}"))
    except FileNotFoundError:
        pass
    return seg


def next_10k(cik, period):
    sub = sec.submissions(cik)
    if not sub:
        return None
    r = sub["filings"]["recent"]
    best = None
    for form, rd, acc, doc, fd in zip(r["form"], r["reportDate"], r["accessionNumber"], r["primaryDocument"], r["filingDate"]):
        if form == "10-K" and rd and rd > period:
            if best is None or rd < best["period"]:
                best = dict(adsh=acc, doc=doc, period=rd, filed=fd)
    return best


def process(row):
    seg = read_9a(row["cik"], row["adsh"], row["doc"])
    row["status_y0"] = parse.status(seg)
    row["tags_y0"] = "|".join(parse.tags(seg)) if row["status_y0"] == "mw" else ""
    if row["status_y0"] != "mw":
        return row
    nx = next_10k(row["cik"], row["period"])
    if nx is None:
        row.update(status_y1="no_next_10k", adsh_y1="", period_y1="", filed_y1="", remediation_claimed_y1="")
        return row
    seg1 = read_9a(row["cik"], nx["adsh"], nx["doc"])
    row.update(adsh_y1=nx["adsh"], period_y1=nx["period"], filed_y1=nx["filed"],
               status_y1=parse.status(seg1), remediation_claimed_y1=int(parse.remediation_claimed(seg1)),
               tags_y1="|".join(parse.tags(seg1)))
    return row


FIELDS = ["cik", "adsh", "doc", "period", "filed", "sic", "float_usd", "status_y0", "tags_y0",
          "adsh_y1", "period_y1", "filed_y1", "status_y1", "remediation_claimed_y1", "tags_y1"]


def main():
    fl = public_float()
    rows = candidates()
    for r in rows:
        r["float_usd"] = fl.get(r["cik"], "")
    print(f"{len(rows)} candidate companies", file=sys.stderr)
    done = []
    with ThreadPoolExecutor(max_workers=3) as ex:
        for i, r in enumerate(ex.map(process, rows)):
            done.append(r)
            if i % 50 == 0:
                print(i, file=sys.stderr, flush=True)
    with open(os.path.join(DATA, "filings.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(done)


if __name__ == "__main__":
    main()
