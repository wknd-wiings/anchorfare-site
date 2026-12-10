#!/usr/bin/env python3
"""Regenerate the AnchorFare website (index.html) from deals.json.

Refresh flow for the every-two-day price re-check:
  1. Update deals.json with the new verified prices/deals (same shape:
     windows a/b/c, each with title, range, deals[], also[]).
  2. Run:  python3 build_site.py
  3. Commit + push index.html and deals.json — GitHub Pages rebuilds.

The page design lives in template.html; only the deal data is injected.

PAST-SAILING CUTOFF (Douglas's standing rule, Dec 10, 2026): once a
sailing date has passed, that sailing is no longer available on the
site. This build prunes every past sailing out of the injected data, and
template.html prunes again in the visitor's browser at view time — so a
sailing drops off the board the day its date passes, rebuild or not.
"""
import copy
import datetime
import json
import pathlib
import re
import sys
from zoneinfo import ZoneInfo

HERE = pathlib.Path(__file__).parent

MONTHS = {m: i + 1 for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}
ALSO_DATE_RE = re.compile(
    r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2})\b")


def _deal_date(text):
    return datetime.datetime.strptime(text, "%a, %b %d, %Y").date()


def _also_date(text, today):
    """An also-tracked blurb carries its date as 'Mon D' in the text;
    resolve the year so the date lands within +/-183 days of today.
    Returns None when the blurb names no date (kept as-is)."""
    m = ALSO_DATE_RE.search(text or "")
    if not m:
        return None
    month, day = MONTHS[m.group(1)], int(m.group(2))
    for year in (today.year, today.year + 1, today.year - 1):
        try:
            dt = datetime.date(year, month, day)
        except ValueError:
            continue
        if abs((dt - today).days) <= 183:
            return dt
    return None


def prune_past(windows, today):
    """Drop every sailing whose date is before today (America/New_York)."""
    pruned = copy.deepcopy(windows)
    dropped = 0
    for w in pruned.values():
        keep = []
        for deal in w.get("deals", []):
            try:
                if _deal_date(deal["date"]) >= today:
                    keep.append(deal)
                else:
                    dropped += 1
            except (KeyError, ValueError):
                keep.append(deal)
        w["deals"] = keep
        keep_also = []
        for a in w.get("also", []):
            ad = _also_date(a.get("text", ""), today)
            if ad is None or ad >= today:
                keep_also.append(a)
            else:
                dropped += 1
        w["also"] = keep_also
    return pruned, dropped


def main() -> int:
    deals = json.loads((HERE / "deals.json").read_text(encoding="utf-8"))
    today = datetime.datetime.now(ZoneInfo("America/New_York")).date()
    windows, dropped = prune_past(deals["windows"], today)
    template = (HERE / "template.html").read_text(encoding="utf-8")
    if "__DEALS_JSON__" not in template:
        print("ERROR: template.html is missing the __DEALS_JSON__ placeholder", file=sys.stderr)
        return 1
    injected = json.dumps(windows, ensure_ascii=False, indent=2)
    html = template.replace("__DEALS_JSON__", injected, 1)
    (HERE / "index.html").write_text(html, encoding="utf-8")
    total = sum(len(w["deals"]) for w in windows.values())
    also = sum(len(w.get("also", [])) for w in windows.values())
    print(f"index.html written: {len(html)} bytes | {total} featured deals, {also} also-tracked | "
          f"{dropped} past sailings pruned at build | data updated {deals.get('updated')}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
