# Laserfiche Gap-Fixer

Fixes Laserfiche document gaps: portal retry with backoff → Wayback CDX
fallback in the same pull → archive.org / Google Books / Scholar / WorldCat
routes → download + SHA256 + metadata → WHEN-first gap ledger (CSV/JSON).

## Run in Google AI Studio (3 steps)
1. Open https://aistudio.google.com → Create prompt / Build app.
2. Paste the whole `AI_STUDIO_PROMPT.md` file, attach `laserfiche_gap_fixer.py`.
3. Run it, feed it your targets CSV (id,url,title,who,where), download the ledger.

## Run locally
```
python3 laserfiche_gap_fixer.py sample_targets.csv --out output
python3 laserfiche_gap_fixer.py --url <portal-url> --id 2024000239638 --title "Yamada affidavit"
```
For the full 12,370-URL signing list, export it to the same CSV shape and run;
already-downloaded files can be skipped by filtering the CSV first.

## Tested 2026-12-20
Sample run: 1/2 retrieved (HBPD 2024-07-16 PDF downloaded + hashed),
1 GAP correctly ledgered (dead portal URL → Wayback checked → standing
routes listed, graded GAP not "not found"). Output in `output/`.

Rules baked in: public routes only, no login bypass, no contact, no payment;
Wayback on every miss; WHEN, WHO, WHERE, WHAT, HOW, WHY order.
