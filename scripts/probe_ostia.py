#!/usr/bin/env python3
"""One-off check of Copernicus Marine's OSTIA products (changes nothing on the site): which datasets exist, how far
each runs, the newest day, and how long one year of the Nino 3.4 box takes. Run by .github/workflows/probe-ostia.yml."""
import time
import copernicusmarine as cm
import numpy as np

def describe(pid):
    cat = cm.describe(product_id=pid)
    for p in cat.products:
        for ds in p.datasets:
            for v in ds.versions:
                for part in v.parts:
                    for s in part.services:
                        if str(getattr(s.service_name, "value", s.service_name)) not in ("arco-time-series", "arco-geo-series"):
                            continue
                        for var in s.variables:
                            if var.short_name != "analysed_sst":
                                continue
                            for c in var.coordinates:
                                if c.coordinate_id == "time":
                                    lo, hi = c.minimum_value, c.maximum_value
                                    f = lambda x: np.datetime64(int(x), "ms") if isinstance(x, (int, float)) else x
                                    print(f"  {ds.dataset_id} [{v.label}] {getattr(s.service_name, "value", s.service_name)}: {f(lo)} to {f(hi)}", flush=True)

for pid in ("SST_GLO_SST_L4_REP_OBSERVATIONS_010_011", "SST_GLO_SST_L4_NRT_OBSERVATIONS_010_001"):
    print("==", pid, flush=True)
    try:
        describe(pid)
    except Exception as e:
        print("  describe failed:", repr(e)[:300], flush=True)


def box(ds_id, t0, t1):
    t = time.time()
    d = cm.open_dataset(dataset_id=ds_id, variables=["analysed_sst"], minimum_latitude=-5, maximum_latitude=5,
                        minimum_longitude=-170, maximum_longitude=-120, start_datetime=t0, end_datetime=t1)
    sst = d["analysed_sst"]
    m = sst.weighted(np.cos(np.deg2rad(sst["latitude"]))).mean(("latitude", "longitude")).load() - 273.15
    print(f"  {ds_id} {t0}..{t1}: {m.sizes['time']} days in {time.time()-t:.0f} s; last {str(m['time'].values[-1])[:10]} = {float(m[-1]):.3f} C", flush=True)
    return m

print("== Nino 3.4 test downloads", flush=True)
try:
    nrt = box("METOFFICE-GLO-SST-L4-NRT-OBS-SST-V2", "2026-11-01", "2026-12-31")
    print("  NRT last 5 days:", [(str(t)[:10], round(float(v), 2)) for t, v in zip(nrt["time"].values[-5:], nrt.values[-5:])])
except Exception as e:
    print("  NRT test failed:", repr(e)[:300])
try:
    box("METOFFICE-GLO-SST-L4-REP-OBS-SST", "2015-01-01", "2015-12-31")
except Exception as e:
    print("  REP test failed:", e)
