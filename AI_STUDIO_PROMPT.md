# Laserfiche Gap-Fixer — paste this whole file into Google AI Studio

You are building/running my Laserfiche Gap-Fixer. Problem it fixes: the
Huntington Beach Laserfiche portal goes down for days (Dec 16–19, 2026 it was
unreachable), Yamada/Speer documents sit unread, and of 12,370 signing-sheet
URLs only 43 ever downloaded. A portal outage is a GAP, never "not found."

Build me a working app (single-page, with a Python backend cell if needed)
that does exactly this:

1. INPUT: paste or upload a CSV/list of targets — columns id,url,title,who,where
   (only url required). Seed it with: Yamada affidavits 2024000239638,
   2024000239639, 2024000239640.
2. RETRY ENGINE: fetch each portal URL with exponential backoff
   (2s, 4s, 8s, 16s; configurable retries). Detect Laserfiche error-shell
   pages (HTTP 200 but tiny body) and treat them as DOWN, not success.
3. WAYBACK FALLBACK IN THE SAME PULL: on any portal failure, immediately
   query Wayback CDX (https://web.archive.org/cdx/search/cdx) for the exact
   URL AND the host/path wildcard variant, filter statuscode:200, collapse
   by digest, download the latest snapshot (web.archive.org/web/<ts>id_/<url>).
4. STANDING ROUTES: for every still-missing document, generate search links
   for archive.org, Google Books, Google Scholar, and WorldCat (ILL route).
5. DOWNLOAD + HASH + METADATA: save every retrieved file, record bytes,
   SHA256, content type, source URL, retrieval timestamp.
6. WHEN-FIRST GAP LEDGER: every row leads with WHEN (full date + clock time),
   then WHO, WHERE, WHAT, HOW, WHY (WHY blank unless the paper states it).
   Grade each: DOCUMENTED (retrieved, source named) or GAP (not retrieved,
   settling pull named). Export ledger as CSV and JSON download.
7. RULES: public routes only — no login bypass, no contact, no payment.
   Never report "not found" without the Wayback line. Show live progress
   per document and a final count: X retrieved / Y GAP.

Working reference implementation (stdlib Python, tested 2026-12-20):
laserfiche_gap_fixer.py in this folder — port its logic exactly, then
improve the UI around it. Run it first on the sample targets and show me
the ledger before adding features.
