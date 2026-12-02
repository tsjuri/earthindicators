#!/usr/bin/env python3
"""World sea-surface temperature (60S-60N) from Copernicus's ERA5, as published daily on Climate Pulse, converted to
the format the SST page reads (build_nino34.build_json: one row per year, one value per day of the year, plus a
1991-2020 normal from the same data). An alternative to NOAA OISST for the world series (the "Data" switch on sst.html).
Run from the repo root (by update-era5.yml, after the air temperature): python scripts/build_era5_sst.py
"""
import csv, io, json, os, sys, urllib.request
from datetime import date

URL = "https://sites.ecmwf.int/data/climatepulse/data/series/era5_daily_series_sst_60S-60N_ocean.csv"
OUT = "data/era5_sst_world_day.json"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_nino34 import build_json

req = urllib.request.Request(URL, headers={"User-Agent": "earthindicators.org data update"})
txt = urllib.request.urlopen(req, timeout=120).read().decode("utf-8")
rows = [l for l in txt.splitlines() if l and not l.startswith("#")]
daily = {}
for r in csv.DictReader(io.StringIO("\n".join(rows))):
    try:
        daily[date.fromisoformat(r["date"])] = float(r["sst"])
    except (ValueError, KeyError, TypeError):
        pass
if len(daily) < 15000:
    sys.exit(f"only {len(daily)} days in the ERA5 SST file; keeping the old one")
with open(OUT + ".part", "w") as fh:
    json.dump(build_json(daily), fh, separators=(",", ":"))
os.replace(OUT + ".part", OUT)
print(f"wrote {OUT}; {len(daily)} days, latest {max(daily)}")
