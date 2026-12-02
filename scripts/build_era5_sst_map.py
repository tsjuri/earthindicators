#!/usr/bin/env python3
"""ERA5 sea-surface temperature maps for the SST page, shown when a visitor picks ERA5 instead of NOAA OISST.

Source: ERA5 from the Copernicus Climate Data Store (needs ~/.cdsapirc with the CDS key, written by the workflow).
Same 1 degree map and the same coding as the NOAA maps (scripts/build_sst_map.py), so sstmap.js draws them unchanged.

Files in data/sst_map/:
  era5_day.json    the newest ERA5 day available (the early release ERA5T, about 5-6 days behind real time):
                   the mean of 00, 06, 12 and 18 UTC
  era5_month.json  the newest complete month in ERA5's monthly averages (published about 5 days after the month)
  era5_clim.npz    ERA5's own 1991-2020 average for each calendar month (downloaded once), in hundredths of a degC
Normals: "compared with normal" uses ERA5's own 1991-2020 monthly averages. For the daily map the normal for the
date is blended linearly from the two nearest months (each month's average placed on the 15th), because ERA5 has
no ready-made daily normal; NOAA's daily normal is smoothed differently, so the daily anomalies of the two can
differ a little for that reason too.
Sea ice: ERA5's sea-ice cover; a grid point with at least 15% ice is shown as sea ice, as on the NOAA map.
"""
import json, os, shutil, sys, tempfile, time, zipfile
from datetime import date, timedelta

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_sst_map import enc, check, write, ALO, OUT, note   # same coding and checks as the NOAA maps

HOURLY = "reanalysis-era5-single-levels"
MONTHLY = "reanalysis-era5-single-levels-monthly-means"
VARS = ["sea_surface_temperature", "sea_ice_cover"]
CLIM = os.path.join(OUT, "era5_clim.npz")
GONE = ("not available", "no data", "none of the data", "invalid", "outside")


def retrieve(client, ds, req, what):
    """download one request; returns (sst degC, ice fraction, times) with lat south->north on a 1 degree grid,
    or None when the data is not there (yet). Asks for 1 degree first; if the server refuses that, takes the
    0.25 degree grid and keeps every 4th point (the same points)."""
    import xarray as xr
    tmp = tempfile.mkdtemp()
    try:
        for grid in (True, False):
            r = dict(req, data_format="netcdf", download_format="unarchived")
            if grid:
                r["grid"] = ["1.0", "1.0"]
            path = os.path.join(tmp, "f")
            for attempt in range(3):
                try:
                    client.retrieve(ds, r).download(path)
                    break
                except Exception as e:
                    msg = str(e).lower()
                    print(f"  {what}: request failed ({str(e)[:200]})", flush=True)
                    if grid and "grid" in msg:        # 1 degree refused: take the full grid instead
                        path = None
                        break
                    if any(k in msg for k in GONE):
                        return None
                    if attempt == 2:
                        path = None
                        break
                    time.sleep(60 * (attempt + 1))
            if path and os.path.exists(path):
                break
        else:
            return None
        if not path or not os.path.exists(path):
            return None
        if zipfile.is_zipfile(path):
            z = zipfile.ZipFile(path)
            for n in z.namelist():
                if n.endswith(".nc"):
                    z.extract(n, tmp)
            files = [os.path.join(tmp, n) for n in z.namelist() if n.endswith(".nc")]
            ds_ = xr.merge([xr.open_dataset(f) for f in files], compat="override")
        else:
            ds_ = xr.open_dataset(path)
        ds_ = ds_.load()
        tdim = next(d for d in ds_["sst"].dims if d in ("valid_time", "time", "date"))
        latn = next(d for d in ds_["sst"].dims if d.startswith("lat"))
        lonn = next(d for d in ds_["sst"].dims if d.startswith("lon"))
        lat, lon = ds_[latn].values, ds_[lonn].values
        step = abs(float(lat[1] - lat[0]))
        sst, ice = ds_["sst"].values.astype(float), ds_["siconc"].values.astype(float)
        if step < 0.5:                       # 0.25 degree: every 4th point
            k = int(round(1 / step))
            sst, ice, lat, lon = sst[:, ::k, ::k], ice[:, ::k, ::k], lat[::k], lon[::k]
        if lat[0] > lat[-1]:
            sst, ice, lat = sst[:, ::-1, :], ice[:, ::-1, :], lat[::-1]
        lon = np.where(lon < 0, lon + 360, lon)
        o = np.argsort(lon)
        sst, ice, lon = sst[:, :, o], ice[:, :, o], lon[o]
        if np.nanmean(sst) > 150:
            sst = sst - 273.15
        grid = {"lat0": round(float(lat[0]), 3), "lon0": round(float(lon[0]), 3), "step": round(float(lon[1] - lon[0]), 3),
                "nlat": int(len(lat)), "nlon": int(len(lon))}
        times = [str(t)[:10] for t in ds_[tdim].values.astype("datetime64[D]")]
        return sst, ice, times, grid
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def climatology(client):
    """ERA5's 1991-2020 average per calendar month (12, lat, lon) in degC; downloaded once, five years at a time."""
    if os.path.exists(CLIM):
        z = np.load(CLIM)
        c = z["c"].astype(float) / 100
        c[z["c"] == -32768] = np.nan
        return c, json.loads(str(z["grid"]))
    total, count, grid = None, None, None
    for y0 in range(1991, 2021, 5):
        ys = [str(y) for y in range(y0, y0 + 5)]
        note(f"ERA5 normals: downloading {ys[0]}-{ys[-1]}")
        got = retrieve(client, MONTHLY, {"product_type": ["monthly_averaged_reanalysis"], "variable": VARS,
                                         "year": ys, "month": [f"{m:02d}" for m in range(1, 13)], "time": ["00:00"]},
                       f"normals {ys[0]}-{ys[-1]}")
        if got is None:
            sys.exit(f"could not download the ERA5 monthly averages for {ys[0]}-{ys[-1]}")
        sst, _, times, grid = got
        if total is None:
            total, count = np.zeros((12,) + sst.shape[1:]), np.zeros((12,) + sst.shape[1:])
        for t, a in zip(times, sst):
            m = int(t[5:7]) - 1
            ok = np.isfinite(a)
            total[m][ok] += a[ok]; count[m][ok] += 1
    if count.max() != 30:
        sys.exit(f"normals: expected 30 years per month, got at most {count.max():.0f}")
    c = np.where(count >= 25, total / np.maximum(count, 1), np.nan)
    os.makedirs(OUT, exist_ok=True)
    np.savez_compressed(CLIM, c=np.where(np.isfinite(c), np.round(c * 100), -32768).astype(np.int16), grid=json.dumps(grid))
    note(f"ERA5 normals saved ({os.path.getsize(CLIM)} bytes)")
    return c, grid


def day_normal(clim, d):
    """normal for date d: linear between the averages of the two nearest months, each placed on the 15th"""
    mid = date(d.year, d.month, 15)
    if d >= mid:
        a, b = mid, date(d.year + (d.month == 12), d.month % 12 + 1, 15)
    else:
        b, a = mid, date(d.year - (d.month == 1), (d.month - 2) % 12 + 1, 15)
    w = (d - a).days / (b - a).days
    return (1 - w) * clim[a.month - 1] + w * clim[b.month - 1]


def stored(name, key):
    p = os.path.join(OUT, name)
    if not os.path.exists(p):
        return None
    d = json.load(open(p))
    return d.get(key) if d.get("alo") == ALO else None


def main():
    import cdsapi
    client = cdsapi.Client(quiet=True, progress=False)
    clim, cgrid = climatology(client)
    today = date.today()

    # month: the newest complete month that should be published (about 5 days after it ends)
    last = date(today.year, today.month, 1) - timedelta(1)
    for _ in range(2):
        ym = f"{last:%Y-%m}"
        if stored("era5_month.json", "month") == ym:
            print(f"month {ym}: up to date", flush=True)
            break
        got = retrieve(client, MONTHLY, {"product_type": ["monthly_averaged_reanalysis"], "variable": VARS,
                                         "year": [ym[:4]], "month": [ym[5:]], "time": ["00:00"]}, f"month {ym}")
        if got is not None:
            sst, ice, _, grid = got
            if grid != cgrid:
                sys.exit(f"grid of the month {grid} differs from the normals {cgrid}")
            check(f"ERA5 month {ym}", sst[0])
            an, tp = enc(sst[0], clim[int(ym[5:]) - 1], np.nan_to_num(ice[0], nan=0.0))
            write("era5_month.json", {"month": ym, "alo": ALO, "grid": grid, "base": "1991-2020", "src": "era5", "anom": an, "temp": tp})
            break
        print(f"month {ym}: not available yet", flush=True)
        last = date(last.year, last.month, 1) - timedelta(1)

    # day: the newest available day, starting 4 days ago and going back at most 5 days
    have = stored("era5_day.json", "date")
    for back in range(4, 10):
        d = today - timedelta(back)
        if have and d.isoformat() <= have:
            print(f"day: {have} is the newest we have; nothing newer available", flush=True)
            break
        got = retrieve(client, HOURLY, {"product_type": ["reanalysis"], "variable": VARS, "year": [f"{d.year}"],
                                        "month": [f"{d.month:02d}"], "day": [f"{d.day:02d}"],
                                        "time": ["00:00", "06:00", "12:00", "18:00"]}, f"day {d}")
        if got is None:
            print(f"day {d}: not available yet", flush=True)
            continue
        sst, ice, times, grid = got
        if grid != cgrid:
            sys.exit(f"grid of the day {grid} differs from the normals {cgrid}")
        if len(times) < 4:
            print(f"day {d}: only {len(times)} of 4 times; trying the day before", flush=True)
            continue
        s, i = np.nanmean(sst, axis=0), np.nanmean(ice, axis=0)
        s[~np.isfinite(sst).all(axis=0)] = np.nan
        check(f"ERA5 day {d}", s)
        an, tp = enc(s, day_normal(clim, d), np.nan_to_num(i, nan=0.0))
        write("era5_day.json", {"date": d.isoformat(), "alo": ALO, "grid": grid, "base": "1991-2020", "src": "era5", "anom": an, "temp": tp})
        break


if __name__ == "__main__":
    main()
