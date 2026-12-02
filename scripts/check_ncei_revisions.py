#!/usr/bin/env python3
"""Find OISST days that NOAA reissued after our refetch window had closed.

NOAA posts each OISST v2.1 day as a preliminary file, replaces it with the final one about two weeks later,
and now and then reissues a day again later still (e.g. 6 March 2026, reissued on 8 April 2026). The update
job refetches only the last 30 days from PSL, and PSL's yearly files have been seen to keep the earlier
version of a reissued day, so such a day would otherwise stay wrong on the site for good.

This script reads only NCEI's monthly folder listings (small web pages that list every daily file with its
last-modified time), never the data files. A day counts as "late" when its file was modified more than
LATE_DAYS after the day itself, i.e. well after the normal final version. Months in which nearly every file is
late are a bulk re-release of the archive (same data, newly packaged) and are only reported, not flagged.

Each run checks the last RECENT_MONTHS months; once every FULL_EVERY_DAYS days it checks every month since 1981.
Result: data/ncei_revisions.json, "late": {day: modified}. build_nino34.py then refetches each late day from
NCEI once per series, and refetches it again only if NOAA modifies that file again.
"""
import argparse, json, os, re, sys, time, urllib.request
from datetime import date, datetime, timedelta

NCEI = "https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/"
STATE = "data/ncei_revisions.json"
LATE_DAYS = 21          # finals normally appear ~14 days after the day
BULK_SHARE = 0.8        # a month with this share of late files is a bulk re-release
RECENT_MONTHS = 13
FULL_EVERY_DAYS = 30   # ~540 small pages; recent reissues are caught by the 13-month check meanwhile
FIRST = (1981, 9)

FN = r'oisst-avhrr-v02r01\.(\d{8})(_preliminary)?\.nc'
# date formats seen in Apache/nginx-style listings: 2026-04-08 23:15, 08-Apr-2026 23:15
STAMP = re.compile(r'(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2})|(\d{2}-[A-Z][a-z]{2}-\d{4} \d{2}:\d{2})')


def get(url, tries=4):
    req = urllib.request.Request(url, headers={"User-Agent": "earthindicators.org data update"})
    for k in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            if k == tries - 1 or getattr(e, "code", None) == 404:   # 404: the folder doesn't exist (yet); no point retrying
                raise
            print(f"  {url.rsplit('/', 2)[-2]}: {e}; retry in {10 * (k + 1)} s", flush=True)
            time.sleep(10 * (k + 1))


def parse_month(html):
    """{day: modified datetime} for the final files of one month folder (preliminary files are skipped)."""
    out = {}
    for m in re.finditer(r'href="' + FN + '"', html):
        if m.group(2):
            continue
        s = STAMP.search(html, m.end(), m.end() + 400)
        if not s:
            continue
        t = s.group(1) or s.group(2)
        t = datetime.strptime(t.replace("T", " "), "%Y-%m-%d %H:%M" if s.group(1) else "%d-%b-%Y %H:%M")
        d = m.group(1)
        out[date(int(d[:4]), int(d[4:6]), int(d[6:]))] = t
    return out


def months(first, last):
    y, m = first
    while (y, m) <= last:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="check every month since 1981 now")
    a = ap.parse_args()
    try:
        st = json.load(open(STATE))
    except (OSError, ValueError):
        st = {}
    late = st.get("late", {})
    today = date.today()
    last_full = st.get("last_full_scan")
    full = a.full or not last_full or (today - date.fromisoformat(last_full)).days >= FULL_EVERY_DAYS
    start = FIRST if full else ((today.year * 12 + today.month - RECENT_MONTHS) // 12,
                                (today.year * 12 + today.month - RECENT_MONTHS) % 12 + 1)
    print(f"Checking NCEI listings {start[0]}-{start[1]:02d} to {today:%Y-%m}" + (" (full scan)" if full else ""), flush=True)
    found, bulk, read, unreadable = 0, [], 0, []
    for y, m in months(start, (today.year, today.month)):
        ym = f"{y}{m:02d}"
        try:
            files = parse_month(get(NCEI + ym + "/"))
        except Exception as e:
            if getattr(e, "code", None) == 404 and (y, m) == (today.year, today.month):
                print(f"  {ym}: no folder yet (normal in a month's first days)", flush=True)
            else:
                print(f"::warning::NCEI listing {ym} not read ({e}); keeping what was found before", flush=True)
            continue
        read += 1
        if not files:
            unreadable.append(ym)
            continue
        is_late = {d: t for d, t in files.items() if t.date() > d + timedelta(days=LATE_DAYS)}
        for d in [d for d in late if d.startswith(f"{y}-{m:02d}")]:
            del late[d]   # this month is re-read: replace what it had
        done = (date(y, m + 1, 1) if m < 12 else date(y + 1, 1, 1)) <= today - timedelta(days=LATE_DAYS)
        if done and len(is_late) >= BULK_SHARE * len(files):
            bulk.append(f"{ym} ({sorted(files.values())[len(files) // 2]:%Y-%m-%d})")
            continue
        for d, t in is_late.items():
            late[d.isoformat()] = t.strftime("%Y-%m-%dT%H:%M")
            found += 1
    if read and len(unreadable) == read:
        sys.exit("::error::NCEI listings were read but no modified dates were recognised; the page format "
                 "may have changed. Nothing was updated.")
    if unreadable:
        print(f"::warning::no modified dates recognised in {len(unreadable)} month listing(s): "
              f"{', '.join(unreadable[:6])}{' ...' if len(unreadable) > 6 else ''}", flush=True)
    if bulk:
        rel = {}
        for b in bulk:
            ym, d = b.split(" (")
            rel.setdefault(d.rstrip(")"), []).append(ym)
        print("Bulk re-releases (not flagged): " + "; ".join(
            f"{len(v)} month(s) {v[0]}-{v[-1]} released {d}" for d, v in sorted(rel.items())), flush=True)
    print(f"{found} late-reissued day(s) in the months checked; {len(late)} in total", flush=True)
    for d in sorted(late)[-15:]:
        print(f"  {d}: modified {late[d]}", flush=True)
    st["late"] = dict(sorted(late.items()))
    if full:
        st["last_full_scan"] = today.isoformat()
    st.setdefault("applied", {})
    with open(STATE + ".part", "w") as fh:
        json.dump(st, fh, indent=1, sort_keys=True)
    os.replace(STATE + ".part", STATE)


if __name__ == "__main__":
    main()
