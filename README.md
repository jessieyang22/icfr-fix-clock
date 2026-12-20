# icfr-fix-clock

When a US public company says its internal control over financial reporting has a material weakness, how often is it still saying that a year later?

This repo finds every company whose original 10-K filed in 2025 says management's ICFR conclusion was "not effective," confirms each one by reading the filing's own Item 9A, then reads Item 9A of the company's next 10-K to see whether the weakness was fixed. It also tags what each weakness was about (IT general controls, staffing, segregation of duties, close process, and others). Everything comes from public SEC EDGAR data, and every number below is checked against the results files by a test.

## Why this exists

[Denki](https://www.ycombinator.com/companies/denki) (YC Fall 2025, San Francisco) is building an AI audit firm for internal auditors at public companies. Per its [YC launch post](https://www.ycombinator.com/launches/OaU-denki-ai-for-auditors-at-public-companies), it works alongside tools like AuditBoard and Workiva, maps controls to COSO, runs walkthrough interviews and control tests, and produces working papers with full audit traces, mainly for SOX programs.

The people who feel material weaknesses most are the SOX teams that have to remediate them and then prove the fix held over enough quarters for management and the auditor to sign off. So the useful public question is how long weaknesses stay open, and which kinds stay open longest. Item 9A answers that, filing by filing.

## Headline

"75M+" means the company's latest reported public float (`dei:EntityPublicFloat`) was at least $75 million, the line between accelerated and non-accelerated filers. It is a proxy for "has a real SOX program." "Still open" means the next 10-K again says ICFR was not effective. Companies with no next 10-K are left out of the still-open share and counted separately.

| Metric | Value |
|---|---|
| Candidate companies from full-text search | 846 |
| Confirmed material weakness in Item 9A | 755 |
| Confirmed, 75M+ float | 192 |
| 75M+ still open next year | 83 of 172 (48.3%) |
| Under-75M still open next year | 372 of 427 (87.1%) |
| 75M+ with no next 10-K | 8.3% |
| Under-75M with no next 10-K | 21.2% |
| 75M+ ITGC weaknesses still open | 19 of 49 (38.8%) |
| 75M+ non-ITGC weaknesses still open | 64 of 123 (52.0%) |
| ITGC vs non-ITGC Fisher p-value | 0.131 |
| 75M+ staffing or resources weaknesses still open | 17 of 26 (65.4%) |
| Parser vs hand labels, tuning sample | 30 of 30 |
| Parser vs hand labels, holdout sample | 25 of 25 |
| Parser vs hand labels, spot check of clean and unreadable calls | 22 of 23 |

What stands out

- For companies with a real float, a material weakness is close to a coin flip to clear in one year. About half of the 75M+ companies fixed it by the next 10-K, and about half did not.
- Below $75M, weaknesses barely move. 87.1% were still open a year later, and another 21.2% of those companies never filed the next 10-K at all. In the samples I labeled, most of those were short statements about limited staff and no segregation of duties.
- Among the 75M+ group, IT general control weaknesses (user access, program change) were the most common specific bucket at 28.1% and looked the most fixable at 38.8% still open. Staffing or "insufficient complement of resources" weaknesses looked the stickiest at 65.4%. With 49 and 26 companies, the ITGC gap against everything else is not statistically clear (Fisher p = 0.131), so treat it as a lead and not a result.
- When a weakness stayed open, the next 10-K described it with at least one of the same buckets 92.1% of the time. If you shuffle next-year descriptions across companies, the overlap drops to 51.4%. So a repeat weakness is usually the same problem coming back.

## Root-cause buckets, 75M+ companies

A weakness can hit several buckets. Still-open share is blank when fewer than 15 companies have a readable next-year conclusion.

| Bucket | Companies | Share | Still open next year |
|---|---|---|---|
| `itgc` | 54 | 28.1% | 38.8% |
| `close_process` | 53 | 27.6% | 49.0% |
| `seg_duties` | 39 | 20.3% | 51.4% |
| `revenue` | 34 | 17.7% | 51.7% |
| `complex_nonroutine` | 34 | 17.7% | 36.4% |
| `staffing` | 32 | 16.7% | 65.4% |
| `risk_assessment_coso` | 88 | 45.8% | 41.0% |

The full table, including smaller buckets and all-company numbers, is in `results/by_tag.csv`. `risk_assessment_coso` is broad because many filings frame a specific failure as a COSO component failure (control environment, risk assessment, monitoring).

## How it works

1. `icfr/build.py` runs four EDGAR full-text searches for adverse ICFR conclusion phrases ("internal control over financial reporting was not effective" and three variants) over original 10-Ks filed in 2025. It keeps one filing per company, with fiscal periods ending on or before June 30, 2025, so the next 10-K was due by late September 2026.
2. For each filing it downloads the main document, cuts out Item 9A (the longest span from an "Item 9A Controls and Procedures" heading to "Item 9B", skipping table-of-contents lines and "see Item 9A" cross-references), and saves only that section.
3. `icfr/parse.py` reads management's conclusion. The first ICFR conclusion after the "Management's Report on Internal Control" heading decides. Hypothetical risk-factor wording ("if we fail to maintain effective...") is ignored. A filing that says the old weakness was remediated and ICFR is now effective counts as fixed.
4. For confirmed weaknesses, it finds the company's next original 10-K from the EDGAR submissions API and reads its Item 9A the same way.
5. Public float comes from the XBRL frames API (`dei:EntityPublicFloat`, 2023 Q3 to 2025 Q2 instants, latest wins).
6. `icfr/analyze.py` writes aggregates to `results/`. Per-company rows stay in `data/`, which is not committed.

## Checking the parser

Before writing the final rules I hand-labeled 30 random Item 9A sections (cohort year and follow-up year mixed) by reading management's conclusion. The parser matched all 30. I then labeled a fresh random holdout of 25 from each filing's own conclusion sentence, and it matched all 25. All 25 happened to be "not effective," so the holdout only tests adverse calls. Because random samples are mostly "not effective," I also pulled 15 filings the parser called clean and 8 it could not read. I labeled each one from management's conclusion sentence, and all 15 clean calls had an explicit "was effective" conclusion. That spot check caught 4 unreadable calls that were really "not effective," which led to one added fallback rule (weakness language with no explicit ICFR sentence counts as not effective). After that change it gets 22 of 23. One is still missed, and four are empty because the Item 9A cut failed. The spot check informed the fix, so it is not a clean holdout.

For the buckets, I read 10 random 75M+ filings tagged `itgc` and 10 tagged `staffing`. All 20 were on topic, but 3 of the 20 matched text about an older weakness that had already been remediated. So bucket counts run a little high. The labels are in `tests/fixtures/`, keyed by a short hash of the accession number, not company names.

## Run it

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m icfr.build      # about 2,100 SEC requests, roughly 25 minutes, cached in data/
.venv/bin/python -m icfr.analyze
.venv/bin/python -m icfr.evalkit    # needs data/ from the build step
.venv/bin/python -m pytest -q
```

The SEC asks for a contact-style User-Agent. `icfr/sec.py` uses a placeholder, so set your own before running at scale. Requests are spaced to stay under 10 per second.

`tests/test_readme_numbers.py` fails if any number in the tables above differs from `results/`.

## Limits

- The candidate list comes from four exact phrases. Filings that word the conclusion differently (for example "is not effective") are missed, so 755 is a floor on 2025 adverse conclusions.
- One year forward only. A weakness fixed in year two counts as still open here.
- "Still open" means management still says ICFR is not effective. That can be a new weakness, though the bucket overlap above says it is usually the same one.
- Public float is a proxy for filer status. Some companies with $75M+ float are still exempt from an auditor attestation (newly public or emerging growth companies), and float is measured once a year.
- Keyword buckets are blunt and multi-label, and the bucket share is computed on the whole Item 9A weakness text, which sometimes includes older weaknesses.
- Item 9A extraction failed on a few filings (10 of 617 follow-up filings), mostly filings that split the section across exhibits or wrap the heading in an unusual layout.
