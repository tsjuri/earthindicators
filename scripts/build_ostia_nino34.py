#!/usr/bin/env python3
"""Nino 3.4 (5S-5N, 170W-120W) daily sea-surface temperature from OSTIA (UK Met Office, via Copernicus Marine),
as an alternative to NOAA OISST v2.1, and a comparison of the two.

Sources (Copernicus Marine, login in COPERNICUSMARINE_SERVICE_USERNAME / _PASSWORD):
  history:  SST_GLO_SST_L4_REP_OBSERVATIONS_010_011, dataset METOFFICE-GLO-SST-L4-REP-OBS-SST (from Oct 1981; runs some
            months behind)
  newest:   SST_GLO_SST_L4_NRT_OBSERVATIONS_010_001, dataset METOFFICE-GLO-SST-L4-NRT-OBS-SST-V2 (from Jan 2024; about
            one day behind)
OSTIA gives the foundation temperature (below the layer the sun warms during the day), on a 0.05 degree grid.
Box mean weighted by cos(latitude), in degrees C.

Output: data/ostia_nino34_daily.csv (date, rep, nrt: both versions where they overlap), data/ostia_nino3.4_sst_day.json
(for the El Nino page: the reprocessed version where it exists, then the near-real-time one) and data/ostia_compare.txt
(the seam between the two versions, and the differences with OISST in data/nino34_daily_sst.csv).
Only missing days are downloaded; the last 10 days of the near-real-time version are fetched again each run.
Run from the repo root: python scripts/build_ostia_nino34.py [--box nino34|nino4|nino3|nino12] (default nino34);
the file names per box are in FILES below.
"""
import csv, json, os, sys, time
from datetime import date, timedelta

import numpy as np

REP, NRT = "METOFFICE-GLO-SST-L4-REP-OBS-SST", "METOFFICE-GLO-SST-L4-NRT-OBS-SST-V2"
# NOAA's El Nino boxes: (lat min, lat max), [longitude pieces in -180..180] (Nino 4 crosses the date line: two pieces)
BOXES = {
    "nino34": ((-5, 5), [(-170, -120)]),
    "nino4": ((-5, 5), [(160, 180), (-180, -150)]),
    "nino3": ((-5, 5), [(-150, -90)]),
    "nino12": ((-10, 0), [(-90, -80)]),
}
# files: the cache (both OSTIA versions), the El Nino page's file (same format as OISST's, build_nino34.build_json),
# the comparison report, and the OISST cache it is compared with
FILES = {
    "nino34": ("data/ostia_nino34_daily.csv", "data/ostia_nino3.4_sst_day.json", "data/ostia_compare.txt", "data/nino34_daily_sst.csv"),
    "nino4": ("data/ostia_nino4_daily.csv", "data/ostia_nino4_sst_day.json", "data/ostia_compare_nino4.txt", "data/nino4_daily_sst.csv"),
    "nino3": ("data/ostia_nino3_daily.csv", "data/ostia_nino3_sst_day.json", "data/ostia_compare_nino3.txt", "data/nino3_daily_sst.csv"),
    "nino12": ("data/ostia_nino12_daily.csv", "data/ostia_nino12_sst_day.json", "data/ostia_compare_nino12.txt", "data/nino12_daily_sst.csv"),
}
KEY = sys.argv[sys.argv.index("--box") + 1] if "--box" in sys.argv else "nino34"
OUT, JSON_OUT, REPORT, OISST = FILES[KEY]
LAT, LONS = BOXES[KEY]


def fetch(ds_id, t0, t1, tries=3):
    """{date: box mean in C} for t0..t1 (inclusive)"""
    import copernicusmarine as cm
    for attempt in range(tries):
        try:
            num = den = None
            for lo0, lo1 in LONS:   # sum over the pieces, weighted by cos(latitude), then divide once
                d = cm.open_dataset(dataset_id=ds_id, variables=["analysed_sst"], start_datetime=str(t0), end_datetime=str(t1),
                                    minimum_latitude=LAT[0], maximum_latitude=LAT[1], minimum_longitude=lo0, maximum_longitude=lo1)
                s = d["analysed_sst"]
                w = np.cos(np.deg2rad(s["latitude"])) * s.notnull()
                n_, d_ = (s.fillna(0) * w).sum(("latitude", "longitude")).load(), w.sum(("latitude", "longitude")).load()
                num, den = (n_, d_) if num is None else (num + n_, den + d_)
            m = num / den - 273.15
            return {date.fromisoformat(str(t)[:10]): round(float(v), 4) for t, v in zip(m["time"].values, m.values) if np.isfinite(v)}
        except Exception as e:
            if "out of" in str(e).lower() or "no data" in str(e).lower():
                return {}
            if attempt == tries - 1:
                break
            print(f"  {ds_id} {t0}..{t1}: {str(e)[:200]}; retry {attempt + 1}", flush=True)
            time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"could not fetch {ds_id} {t0}..{t1}")


def load():
    rows = {}
    if os.path.exists(OUT):
        for r in csv.DictReader(open(OUT)):
            rows[date.fromisoformat(r["date"])] = [float(r["rep"]) if r["rep"] else None, float(r["nrt"]) if r["nrt"] else None]
    return rows


def save(rows):
    with open(OUT + ".part", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "rep", "nrt"])
        for d in sorted(rows):
            a, b = rows[d]
            w.writerow([d, "" if a is None else f"{a:.4f}", "" if b is None else f"{b:.4f}"])
    os.replace(OUT + ".part", OUT)


def rep_end():
    """the reprocessed version's last day, from Copernicus Marine's catalogue (it runs some months behind)"""
    import copernicusmarine as cm
    cat = cm.describe(product_id="SST_GLO_SST_L4_REP_OBSERVATIONS_010_011")
    ends = []
    for p in cat.products:
        for ds in p.datasets:
            if ds.dataset_id != REP:
                continue
            for v in ds.versions:
                for part in v.parts:
                    for sv in part.services:
                        for var in sv.variables:
                            for c in var.coordinates:
                                if c.coordinate_id == "time" and c.maximum_value is not None:
                                    mx = c.maximum_value
                                    ends.append(date.fromisoformat(str(np.datetime64(int(mx), "ms") if isinstance(mx, (int, float)) else mx)[:10]))
    if not ends:
        raise RuntimeError("reprocessed version: no end date in the catalogue")
    return max(ends)


def update(rows):
    today = date.today()
    # history, year by year up to the reprocessed version's last day (only what is missing), then the newest days
    last_rep = max((d for d, v in rows.items() if v[0] is not None), default=date(1981, 9, 30))
    try:
        end = rep_end()
    except Exception as e:
        print(f"  could not read the reprocessed version's end ({str(e)[:150]}); skipping it this run", flush=True)
        end = last_rep
    print(f"  reprocessed version runs to {end}; here up to {last_rep}", flush=True)
    t0 = last_rep + timedelta(days=1)
    while t0 <= end:
        t1 = min(date(t0.year, 12, 31), end)
        got = fetch(REP, t0, t1)
        print(f"  reprocessed {t0}..{t1}: {len(got)} days", flush=True)
        for d, v in got.items():
            rows.setdefault(d, [None, None])[0] = v
        save(rows)
        t0 = t1 + timedelta(days=1)
    last_nrt = max((d for d, v in rows.items() if v[1] is not None), default=date(2024, 1, 16))
    t0 = min(last_nrt - timedelta(days=10), today) if last_nrt > date(2024, 1, 16) else date(2024, 1, 17)
    while t0 <= today:
        t1 = min(date(t0.year, 12, 31), today)
        got = fetch(NRT, t0, t1)
        print(f"  near-real-time {t0}..{t1}: {len(got)} days", flush=True)
        for d, v in got.items():
            rows.setdefault(d, [None, None])[1] = v
        save(rows)
        t0 = t1 + timedelta(days=1)
    return rows


def clim(series):
    """1991-2020 mean per day of year (1-366), 5-day circular smoothing"""
    acc = np.zeros(367); n = np.zeros(367)
    for d, v in series.items():
        if 1991 <= d.year <= 2020:
            k = d.timetuple().tm_yday if not (d.month > 2 and d.year % 4) else d.timetuple().tm_yday + 1   # align to a leap year
            acc[k] += v; n[k] += 1
    c = np.where(n > 0, acc / np.maximum(n, 1), np.nan)[1:]
    return np.array([np.nanmean(np.take(c, range(i - 2, i + 3), mode="wrap")) for i in range(366)])


def anom(series, c):
    out = {}
    for d, v in series.items():
        k = d.timetuple().tm_yday if not (d.month > 2 and d.year % 4) else d.timetuple().tm_yday + 1
        out[d] = v - c[k - 1]
    return out


def stats(diff):
    v = np.array(list(diff.values()))
    return f"mean {v.mean():+.3f}, spread (std) {v.std():.3f}, 95% of days between {np.percentile(v, 2.5):+.2f} and {np.percentile(v, 97.5):+.2f}, largest {v[np.argmax(abs(v))]:+.2f} degC (n={len(v)})"


def report(rows):
    L = []
    both = {d: v for d, v in rows.items() if v[0] is not None and v[1] is not None}
    if both:
        L.append(f"Seam between OSTIA's two versions (near-real-time minus reprocessed), {min(both)} to {max(both)}:")
        L.append("  " + stats({d: v[1] - v[0] for d, v in both.items()}))
    rep_end = max(d for d, v in rows.items() if v[0] is not None)
    ost = {d: (v[0] if v[0] is not None and d <= rep_end else v[1]) for d, v in rows.items()}
    ost = {d: v for d, v in ost.items() if v is not None}
    L.append(f"OSTIA series: reprocessed to {rep_end}, then near-real-time to {max(ost)}.")
    if not os.path.exists(OISST):
        return L
    ois = {date.fromisoformat(r["date"]): float(r["sst"]) for r in csv.DictReader(open(OISST))}
    common = sorted(set(ost) & set(ois))
    L.append(f"\nOSTIA minus OISST, {KEY}, {common[0]} to {common[-1]}:")
    L.append("Actual temperature: " + stats({d: ost[d] - ois[d] for d in common}))
    ao, ai = anom(ost, clim(ost)), anom(ois, clim(ois))
    da = {d: ao[d] - ai[d] for d in common}
    L.append("Anomaly (each against its own 1991-2020 normal): " + stats(da))
    L.append("\nBy month, mean difference (actual / anomaly):")
    for m in range(1, 13):
        ds = [d for d in common if d.month == m]
        L.append(f"  {date(2001, m, 1):%b}: {np.mean([ost[d] - ois[d] for d in ds]):+.3f} / {np.mean([da[d] for d in ds]):+.3f}")
    L.append("\nBy year, mean difference (actual / anomaly):")
    for y in sorted({d.year for d in common}):
        ds = [d for d in common if d.year == y]
        L.append(f"  {y}: {np.mean([ost[d] - ois[d] for d in ds]):+.3f} / {np.mean([da[d] for d in ds]):+.3f}  (n={len(ds)})")
    for lab, cond in (("El Nino (OISST anomaly above +1.0)", lambda d: ai[d] > 1), ("La Nina (below -1.0)", lambda d: ai[d] < -1),
                      ("neutral", lambda d: -1 <= ai[d] <= 1)):
        ds = [d for d in common if cond(d)]
        if ds:
            L.append(f"\n{lab}: actual {np.mean([ost[d] - ois[d] for d in ds]):+.3f}, anomaly {np.mean([da[d] for d in ds]):+.3f} (n={len(ds)})")
    L.append("\nLast 7 common days (OSTIA / OISST actual; OSTIA / OISST anomaly):")
    for d in common[-7:]:
        L.append(f"  {d}: {ost[d]:.2f} / {ois[d]:.2f};  {ao[d]:+.2f} / {ai[d]:+.2f}")
    newer = [d for d in ost if d > common[-1]]
    if newer:
        L.append("Newer days only in OSTIA: " + ", ".join(f"{d} ({ost[d]:.2f}, {ao[d]:+.2f})" for d in sorted(newer)))
    return L


def series(rows):
    """one value per day: the reprocessed version up to its last day, then the near-real-time version"""
    rep_end = max(d for d, v in rows.items() if v[0] is not None)
    out = {d: (v[0] if v[0] is not None and d <= rep_end else v[1]) for d, v in rows.items()}
    return {d: v for d, v in out.items() if v is not None}


def write_json(rows):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from build_nino34 import build_json
    with open(JSON_OUT + ".part", "w") as fh:
        json.dump(build_json(series(rows)), fh, separators=(",", ":"))
    os.replace(JSON_OUT + ".part", JSON_OUT)
    print(f"wrote {JSON_OUT}; latest day {max(series(rows))}", flush=True)


if __name__ == "__main__":
    rows = update(load())
    write_json(rows)
    L = report(rows)
    open(REPORT, "w").write("\n".join(L) + "\n")
    print("\n".join(L))
