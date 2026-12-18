"""Download the open inputs (only if missing) and record where they came from.

Writes output/data_sources.csv with the URL, licence, download date and
SHA-256 of every raw file used.
"""
import csv
import datetime as dt
import gzip
import hashlib
import shutil
import time
import urllib.parse
import urllib.request

from config import OUT, OVERPASS, SOURCES, USER_AGENT


def _get(url, data=None, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=600) as r:
                return r.read()
        except Exception as exc:  # network hiccups and busy Overpass servers
            if i == tries - 1:
                raise
            print(f"  retry {i + 1} after error: {exc}")
            time.sleep(20 * (i + 1))


def _overpass(query):
    body = urllib.parse.urlencode({"data": query}).encode()
    last = None
    for endpoint in OVERPASS:
        try:
            raw = _get(endpoint, data=body)
            if raw.lstrip().startswith(b"{"):
                return raw
            last = raw[:200]
        except Exception as exc:
            last = exc
    raise RuntimeError(f"Overpass failed: {last}")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_all():
    rows = []
    for key, src in SOURCES.items():
        path = src["file"]
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            print(f"downloading {key}")
            if src["url"].startswith("Overpass"):
                rel = src["url"].split("rel(")[1].split(")")[0]
                content = _overpass(f"[out:json][timeout:200];rel({rel});out geom;")
            else:
                content = _get(src["url"])
            path.write_bytes(content)
        if path.suffix == ".gz":
            plain = path.with_suffix("")
            if not plain.exists():
                with gzip.open(path, "rb") as fi, open(plain, "wb") as fo:
                    shutil.copyfileobj(fi, fo)
        downloaded = dt.datetime.fromtimestamp(path.stat().st_mtime).date().isoformat()
        rows.append({
            "source_id": key,
            "name": src["name"],
            "publisher": src["publisher"],
            "url": src["url"],
            "licence": src["licence"],
            "downloaded_on": downloaded,
            "file": path.name,
            "sha256": sha256(path),
        })
    OUT.mkdir(exist_ok=True)
    with open(OUT / "data_sources.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return rows


if __name__ == "__main__":
    for r in fetch_all():
        print(r["source_id"], r["downloaded_on"], r["sha256"][:12])
