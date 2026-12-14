#!/usr/bin/env python3
"""Estimate for the next month NASA (GISTEMP) has not published yet, for the "Can 2026 beat 2024?" chart (models.html).

ESTIMATE, not a measurement. Method:
  1. ERA5 (Copernicus) global air temperature for the days of that month so far, as an anomaly vs 1991-2020
     (per calendar day), from data/era5_t2_global_daily.csv.
  2. Converted to NASA's 1880-1920 baseline by adding the average difference GISTEMP minus ERA5 over the last
     24 months both have (data/models_hansen_temp.csv).
Uncertainty (about 95%): 2 x the combined spread of (a) the month-to-month variation of that difference and
(b) how far the average of the first N days of a month has been from the whole month (2000 onward, same N).
Writes data/models_gistemp_next.json, or removes it when NASA has published every month ERA5 covers.
"""
import csv, json, os, statistics as S
from collections import defaultdict
from datetime import date

ERA = "data/era5_t2_global_daily.csv"
GIS = "data/models_hansen_temp.csv"
OUT = "data/models_gistemp_next.json"
MIN_DAYS = 5

d = {r["date"]: float(r["temp"]) for r in csv.DictReader(open(ERA))}
cl = defaultdict(list)
for k, v in d.items():
    if "1991" <= k[:4] <= "2020":
        cl[k[5:]].append(v)
cl = {k: S.mean(v) for k, v in cl.items()}
an = {k: v - cl[k[5:]] for k, v in d.items() if k[5:] in cl}
mon = defaultdict(list)
for k in sorted(an):
    mon[k[:7]].append(an[k])

g = {}
for l in open(GIS):
    if l[0].isdigit():
        m, v = l.strip().split(",")
        g[m] = float(v)

last = max(g)
y, mo = int(last[:4]), int(last[5:])
nxt = f"{y + (mo == 12)}-{mo % 12 + 1:02d}"
days = mon.get(nxt, [])
if len(days) < MIN_DAYS:
    if os.path.exists(OUT):
        os.remove(OUT)
    print(f"no estimate: NASA has {last}; ERA5 has {len(days)} days of {nxt}")
    raise SystemExit

both = [m for m in sorted(g) if m in mon and len(mon[m]) >= 28][-24:]
diffs = [g[m] - S.mean(mon[m]) for m in both]
off, off_sd = S.mean(diffs), S.stdev(diffs)
n = len(days)
part = [S.mean(v[:n]) - S.mean(v) for m, v in mon.items() if m >= "2000" and len(v) >= 28 and m != nxt]
part_sd = (sum(x * x for x in part) / len(part)) ** 0.5
unc = 2 * (off_sd ** 2 + part_sd ** 2) ** 0.5
era = S.mean(days)
through = max(k for k in an if k.startswith(nxt))
res = {"month": nxt, "through": through, "days": n, "era5_anom_1991_2020": round(era, 3),
       "offset": round(off, 3), "offset_months": len(both), "estimate": round(era + off, 3), "uncertainty": round(unc, 3),
       "note": "ESTIMATE: ERA5 days so far + average GISTEMP-minus-ERA5 difference over the last 24 months; about 95% range"}
json.dump(res, open(OUT, "w"), indent=1)
print(res)
