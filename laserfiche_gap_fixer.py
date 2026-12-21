#!/usr/bin/env python3
"""
Laserfiche Gap-Fixer — Anthony DiMarcello / OsintNeoAi
Fixes document gaps when a Laserfiche (or any records) portal is down:
  1. Retry portal URL with exponential backoff
  2. Wayback Machine CDX fallback (exact URL + host/path variants)
  3. archive.org / Google Books / Google Scholar / WorldCat route links
  4. Download + SHA256 hash + metadata for anything retrieved
  5. WHEN-first gap ledger (WHEN, WHO, WHERE, WHAT, HOW, WHY) -> CSV + JSON

No contact, no payment, no login bypass. Public routes only.
Stdlib only — runs anywhere, including pasted into Google AI Studio's
code interpreter / a Colab cell.

Usage:
  python3 laserfiche_gap_fixer.py targets.csv [--out output] [--retries 4]
  python3 laserfiche_gap_fixer.py --url https://... --id 2024000239638 --title "Yamada affidavit"

targets.csv columns: id,url,title,who,where   (only url required)
"""
import argparse, csv, hashlib, json, os, re, sys, time
import urllib.request, urllib.error, urllib.parse
from datetime import datetime, timezone

UA = {"User-Agent": "OsintNeoAi-LaserficheGapFixer/1.0 (public records retrieval)"}

def now():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.headers.get_content_type(), r.read(), r.geturl()

def try_portal(url, retries, base_delay=2.0):
    """Retry with exponential backoff. Returns (ok, attempts_log, payload)."""
    log = []
    for i in range(retries):
        try:
            status, ctype, body, final = fetch(url)
            log.append({"when": now(), "attempt": i + 1, "result": f"HTTP {status}",
                        "bytes": len(body), "final_url": final})
            # Laserfiche down pages often return 200 with an error shell:
            shell = b"laserfiche" in body[:4000].lower() and len(body) < 3000
            if status == 200 and len(body) > 0 and not shell:
                return True, log, (ctype, body, final)
            log[-1]["result"] += " (empty/error-shell — treated as down)"
        except Exception as e:
            log.append({"when": now(), "attempt": i + 1, "result": f"{type(e).__name__}: {e}"})
        if i < retries - 1:
            time.sleep(base_delay * (2 ** i))
    return False, log, None

def wayback_cdx(url):
    """CDX lookup: exact URL, then host/path wildcard variant."""
    variants = [url]
    p = urllib.parse.urlparse(url)
    if p.query:
        variants.append(f"{p.scheme}://{p.netloc}{p.path}*")
    hits = []
    for v in variants:
        q = urllib.parse.urlencode({"url": v, "output": "json",
            "fl": "timestamp,original,statuscode,mimetype,digest",
            "filter": "statuscode:200", "collapse": "digest", "limit": "20"})
        try:
            _, _, body, _ = fetch(f"https://web.archive.org/cdx/search/cdx?{q}", timeout=45)
            rows = json.loads(body or b"[]")
            for row in rows[1:]:
                hits.append({"timestamp": row[0], "original": row[1],
                             "status": row[2], "mimetype": row[3], "digest": row[4],
                             "snapshot": f"https://web.archive.org/web/{row[0]}id_/{row[1]}"})
        except Exception as e:
            hits.append({"error": f"CDX {v}: {e}"})
    return hits

def standing_routes(title, doc_id):
    """The no-pay standing routes for a missing document."""
    q = urllib.parse.quote_plus(" ".join(x for x in [title, doc_id] if x))
    return {
        "archive_org": f"https://archive.org/search?query={q}",
        "google_books": f"https://www.google.com/search?tbm=bks&q={q}",
        "google_scholar": f"https://scholar.google.com/scholar?q={q}",
        "worldcat": f"https://search.worldcat.org/search?q={q}",
    }

def save_payload(outdir, doc_id, ctype, body, source_url):
    ext = {"application/pdf": ".pdf", "text/html": ".html",
           "image/tiff": ".tif", "image/png": ".png"}.get(ctype, ".bin")
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", doc_id or "doc")
    path = os.path.join(outdir, "downloads", safe + ext)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(body)
    return {"file": path, "bytes": len(body),
            "sha256": hashlib.sha256(body).hexdigest(),
            "content_type": ctype, "source_url": source_url, "retrieved_when": now()}

def process(target, outdir, retries):
    doc_id, url = target.get("id", ""), target["url"]
    title, who, where = target.get("title", ""), target.get("who", ""), target.get("where", "")
    entry = {"when_first_attempt": now(), "who": who, "where": where or url,
             "what": title or doc_id or url, "doc_id": doc_id, "url": url,
             "how": "", "why": "", "grade": "", "attempts": [],
             "wayback": [], "routes": standing_routes(title, doc_id), "download": None}

    ok, log, payload = try_portal(url, retries)
    entry["attempts"] += log
    if ok:
        ctype, body, final = payload
        entry["download"] = save_payload(outdir, doc_id, ctype, body, final)
        entry.update(how="portal direct", grade="DOCUMENTED — retrieved from portal")
        return entry

    # Portal down -> Wayback in the SAME pull, every time.
    entry["wayback"] = wayback_cdx(url)
    snaps = [h for h in entry["wayback"] if "snapshot" in h]
    if snaps:
        latest = max(snaps, key=lambda h: h["timestamp"])
        try:
            status, ctype, body, final = fetch(latest["snapshot"], timeout=60)
            entry["download"] = save_payload(outdir, doc_id, ctype, body, final)
            entry.update(how=f"Wayback snapshot {latest['timestamp']}",
                         grade="DOCUMENTED — retrieved via Wayback")
            return entry
        except Exception as e:
            entry["attempts"].append({"when": now(), "attempt": "wayback-download",
                                      "result": f"{type(e).__name__}: {e}"})
    entry.update(how="portal down; Wayback no usable snapshot; standing routes listed",
                 grade="GAP — not retrieved; portal outage is not NOT FOUND")
    return entry

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("targets", nargs="?", help="CSV: id,url,title,who,where")
    ap.add_argument("--url"); ap.add_argument("--id", default="")
    ap.add_argument("--title", default=""); ap.add_argument("--who", default="")
    ap.add_argument("--where", default=""); ap.add_argument("--out", default="output")
    ap.add_argument("--retries", type=int, default=4)
    a = ap.parse_args()

    if a.url:
        targets = [{"id": a.id, "url": a.url, "title": a.title,
                    "who": a.who, "where": a.where}]
    elif a.targets:
        with open(a.targets, newline="", encoding="utf-8-sig") as f:
            targets = [r for r in csv.DictReader(f) if (r.get("url") or "").strip()]
    else:
        ap.error("give a targets CSV or --url")

    os.makedirs(a.out, exist_ok=True)
    ledger = []
    for i, t in enumerate(targets, 1):
        print(f"[{i}/{len(targets)}] {t.get('id') or t['url']}")
        e = process(t, a.out, a.retries)
        ledger.append(e)
        print(f"    -> {e['grade']}")

    with open(os.path.join(a.out, "gap_ledger.json"), "w") as f:
        json.dump(ledger, f, indent=2)
    cols = ["when_first_attempt", "who", "where", "what", "how", "why",
            "doc_id", "url", "grade"]
    with open(os.path.join(a.out, "gap_ledger.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader(); w.writerows(ledger)

    got = sum(1 for e in ledger if e["grade"].startswith("DOCUMENTED"))
    print(f"\nDONE {now()}: {got}/{len(ledger)} retrieved, "
          f"{len(ledger) - got} GAP. Ledger: {a.out}/gap_ledger.csv + .json")

if __name__ == "__main__":
    main()
