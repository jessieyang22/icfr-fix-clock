"""Small cached client for public SEC endpoints (EDGAR full-text search, XBRL frames,
submissions, and filing documents). Everything is cached under data/cache so reruns
do not refetch. SEC asks for a contact-style User-Agent and at most 10 requests/second."""
import hashlib
import json
import os
import threading
import time

import requests

UA = "icfr-fix-clock research contact@example.com"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "data", "cache")
_last = [0.0]
_lock = threading.Lock()
_session = requests.Session()
_session.headers.update({"User-Agent": UA, "Accept-Encoding": "gzip, deflate"})


def _path(url):
    return os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest()[:20])


def get(url, as_json=False, tries=4):
    p = _path(url)
    if os.path.exists(p):
        with open(p, "rb") as f:
            raw = f.read()
    else:
        os.makedirs(CACHE, exist_ok=True)
        for i in range(tries):
            with _lock:
                wait = 0.15 - (time.time() - _last[0])
                if wait > 0:
                    time.sleep(wait)
                _last[0] = time.time()
            r = _session.get(url, timeout=60)
            if r.status_code == 200:
                raw = r.content
                break
            if r.status_code == 404:
                raw = b""
                break
            time.sleep(2 * (i + 1))
        else:
            raise RuntimeError(f"failed {url} {r.status_code}")
        with open(p, "wb") as f:
            f.write(raw)
    if as_json:
        return json.loads(raw) if raw else None
    return raw.decode("utf-8", errors="replace")


def efts(query, startdt, enddt, forms="10-K"):
    """All hits of an EDGAR full-text search (pages of 100, capped by SEC at 10,000)."""
    out, start = [], 0
    while True:
        q = requests.utils.quote(query)
        url = (f"https://efts.sec.gov/LATEST/search-index?q={q}&forms={forms}"
               f"&dateRange=custom&startdt={startdt}&enddt={enddt}&from={start}")
        js = get(url, as_json=True)
        hits = js["hits"]["hits"]
        out.extend(hits)
        total = js["hits"]["total"]["value"]
        start += 100
        if not hits or start >= min(total, 10000):
            return out


def frame(concept, unit, period, taxonomy="dei"):
    url = f"https://data.sec.gov/api/xbrl/frames/{taxonomy}/{concept}/{unit}/{period}.json"
    js = get(url, as_json=True)
    return js["data"] if js else []


def submissions(cik):
    return get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", as_json=True)


def doc(cik, adsh, name):
    return get(f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{adsh.replace('-', '')}/{name}")
