# Earth Indicators

Live climate indicators in plain words, at **[earthindicators.org](https://earthindicators.org)**.

Each page shows one of Earth's vital signs, updated automatically from the agencies that measure it:

| Page | Data |
|---|---|
| Global air temperature | Copernicus ERA5 |
| Sea surface temperature | NOAA OISST |
| Coral reef heat stress, on the sea surface page | NOAA Coral Reef Watch |
| El Niño (Niño 3.4) | NOAA OISST |
| Hurricane season energy (ACE), on the El Niño page | NOAA NCEI IBTrACS |
| Pacific Decadal Oscillation | NOAA NCEI |
| Solar cycle (sunspots) | WDC-SILSO, Royal Observatory of Belgium |
| Ocean heat content | NOAA NCEI |
| Sea level | NASA |
| Sea ice extent | NSIDC Sea Ice Index |
| Land ice (Greenland, Antarctica) | NASA JPL GRACE/GRACE-FO |
| Glaciers | WGMS via Copernicus Climate Data Store |
| Sea ice volume | Copernicus Marine (Mercator GLORYS12; CryoSat-2 + SMOS) |
| Northern Hemisphere snow cover, on the sea ice page | NOAA snow cover record (Rutgers Global Snow Lab) |
| Wildfires (CO₂ from fires) | Copernicus / JRC Global Wildfire Information System |
| CO₂ (Mauna Loa) | NOAA Global Monitoring Laboratory |
| Methane | NOAA Global Monitoring Laboratory |
| Earth's energy imbalance | NASA CERES |
| Water cycle (water vapor in the air) | Copernicus ERA5 |
| World temperature, four more records (air page) | NASA GISTEMP, NOAAGlobalTemp, HadCRUT5, Berkeley Earth |
| Land and ocean carbon sinks, on the slow signals page | Global Carbon Budget |

**[Common claims, answered](https://earthindicators.org/claims.html)**: short answers to the claims people run into most, using live numbers from the data pages. Every answer has its own link.

## How it works

- Plain HTML, CSS and JavaScript. No build step; GitHub Pages serves the files as they are.
- GitHub Actions workflows (`.github/workflows/`) download fresh data from each agency on a schedule and commit it to `data/`.
- `indicators.js` calculates every live number shown outside the charts, so the front page, the claims page and the "In short" boxes always agree.
- One value is entered by hand once a year: `data/gcb_projection.json`, the Global Carbon Budget's projection of fossil CO₂ emissions for the current year (published each November, not in its dataset). The slow signals page shows it until the dataset has that year; update it when the new budget comes out.

### Two sources for Niño 3.4: NOAA OISST and OSTIA

The El Niño page has a "Data" switch (remembered per reader) between NOAA OISST v2.1 (all four boxes) and OSTIA (UK Met Office, via Copernicus Marine; Niño 3.4 only so far). OSTIA comes from its reprocessed version (from October 1981, running some months behind) and then its near-real-time version (about one day behind, against two to three for NOAA); `scripts/build_ostia_nino34.py` writes `data/ostia_nino3.4_sst_day.json` in the same format as the OISST file, with OSTIA's own 1991–2020 normal. The two are never mixed: they are made in different ways and differ by a few tenths of a degree on a given day (spread 0.23 °C), while agreeing on average over 1982–2026 (anomaly difference 0.00 °C); the full comparison is in `data/ostia_compare.txt`, rewritten each run.

The SST page has the same kind of "Data" switch for the world series (60°S–60°N): NOAA OISST or ERA5 from Copernicus, as published daily on Climate Pulse next to the air temperature (`scripts/build_era5_sst.py`, run by `update-era5.yml` after the air temperature; `data/era5_sst_world_day.json`, with ERA5's own 1991–2020 normal). The regions stay OISST only.

### Timed runs from outside (cron-job.org)

GitHub runs scheduled workflows only when it has room: in November 2026 it skipped about 90% of the hourly air-temperature runs and started the twice-daily sea-surface runs hours late or not at all. So the two that matter most are also started from outside, by cron-job.org, which calls GitHub's API at fixed times (UTC); runs started that way begin right away. The workflows' own schedules stay as a backup.

| Workflow | Times (UTC) | Request body |
|---|---|---|
| `update-era5.yml` (global air temperature) | 3:23, 12:23, 15:23, 18:23 | `{"ref":"main","inputs":{"check":"yes"}}` (stop early if Copernicus has nothing new) |
| `update-oisst.yml` (sea-surface temperature) | 9:07, 21:07 | `{"ref":"main"}` |
| `update-ostia.yml` (OSTIA Niño 3.4) | 6:43, 18:43 | `{"ref":"main"}` |

Each job is a POST to `https://api.github.com/repos/tsjuri/earthindicators/actions/workflows/<file>/dispatches` with the headers `Authorization: Bearer <token>`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2022-11-28` and `Content-Type: application/json`; a good call returns 204.

To renew:
- **The token** (fine-grained, only this repository, Actions: read and write) **does not expire** (chosen December 2026: it can only start, rerun or cancel workflows here, not change code or data). If it is ever deleted or leaked, make a new one and paste it into both cron-job.org jobs; without it, the calls fail quietly and only the GitHub schedules remain.
- **API version `2022-11-28`** is retired on **10 March 2028** (GitHub's `Sunset` header). Before then, change the `X-GitHub-Api-Version` header in both jobs to the current version.

## Translations

Pages are written in English. `i18n.js` swaps the text for another language in the browser, using a dictionary per language (`i18n/nl.js`, `i18n/es.js`, `i18n/fr.js`): every paragraph, heading, button, chart label and tooltip is looked up whole, with numbers, dates and month names as placeholders, so a translation keeps working when the numbers change. Numbers get the local decimal sign (comma in Dutch and French, point in Spanish). Anything without a translation stays English; open a page with `?lang=nl&i18n=missing` and check `EI_MISSING` in the browser console for what is still missing. The language follows the browser's language setting (a Dutch browser gets Dutch, a Spanish one Spanish, a French one French) until the reader picks one with the language menu in the header or opens a link with `?lang=nl`, `?lang=es`, `?lang=fr` or `?lang=en`; that choice is remembered. Dutch, Spanish (neutral Latin American) and French (standard French) cover every page.

### Sharing in another language

X, Bluesky, WhatsApp and others read a link's preview card from the page's HTML without running its scripts, so a `?lang=fr` link still shows the English card. Each language therefore has its own share links, with the title, description and card in that language; whoever opens one is sent straight on to the page in that language:

- a page: `earthindicators.org/fr/` (home), `earthindicators.org/fr/co2.html`, … (`scripts/build_lang_links.py`)
- a chart: `s/fr/<page>-<chart>.html` (`scripts/build_chart_cards.py --lang fr`)
- a claim: `c/fr/<id>.html` (`scripts/build_claim_cards.py --lang fr`)

The "Copy link" buttons on charts and claims give the link in the language the reader is using. The card texts are translated with the same dictionaries (`scripts/tr.js` runs `i18n.js` outside the browser); each script lists, in its log, any text still missing from a dictionary. A new language in `READY` (i18n.js) gets its cards and links automatically.

### Where the cards live

The share links and preview images (`og/`, `s/`, `c/` and `fr/`, `es/`, `nl/` …) are made by three workflows (link-preview images, chart share links, claim share links) and kept on their own branch, `cards`, which always holds exactly one commit: each update replaces it (`scripts/cards.sh`). Old images therefore never pile up in the repository's history. The site is published by `.github/workflows/deploy.yml` from main plus the cards branch (Settings › Pages › Source: GitHub Actions), after every push to main and after each listed workflow; a new workflow that pushes must be added to its list (the run's log warns when one is missing).

## Where the numbers come from

**[How the numbers are made](https://earthindicators.org/methods.html)** gives, for every chart, the exact dataset and version (with DOI), the files downloaded, the processing steps, the code and the checks.

The files in `data/` are of two kinds:

- **Agency files, unchanged**: CO₂ and methane (NOAA GML), ocean heat content (`h22-*.dat`, NOAA NCEI), sea level (NASA-SSH, NOAA LSA), sea ice extent (NSIDC Sea Ice Index v4), PDO (NOAA NCEI), sunspot numbers (WDC-SILSO), Greenland and Antarctica ice mass (`grace_*.txt`, NASA JPL). Derived numbers (trends, running means, growth rates) are calculated in the browser by each page's own script.
- **Series calculated here** from gridded agency data:
  - `scripts/build_nino34.py`: El Niño and sea surface temperature, area-weighted averages of NOAA OISST v2.1 (`*_daily_sst.csv`, `oisst2.1_*_sst_day.json`).
  - `scripts/build_era5.py` and `build_era5_regions.py`: air temperature from Copernicus ERA5 (`era5_*`). In `era5_t2_global_daily.csv` the `source` column marks each day as Copernicus's published value (`c3s`, final, or `c3s-prelim`, from Copernicus's live series, about 2 days behind real time) or calculated here (`cds`, only if the live series can't be read).
  - `scripts/build_glaciers.py`: world glacier mass change per year (`glaciers_global.csv`), added up from the WGMS/Copernicus grid.
  - `scripts/build_seaice_volume.py`: sea ice volume for both poles from Copernicus Marine thickness and concentration grids, model (`seaice_volume_glorys.csv`) and satellite (`seaice_volume_cs2smos.csv`).
  - `scripts/build_ace.py`: hurricane season energy (ACE) for the North Atlantic and Northeast Pacific, added up from every 6-hourly storm position in NOAA IBTrACS (`ace_daily.csv`, one row per storm per day).
  - `scripts/build_era5_tcwv.py`: global water vapor in the air (total column water vapor), monthly since 1940, from Copernicus ERA5 monthly averages (`era5_tcwv_monthly.csv`).
  - `scripts/build_snow.py`: Northern Hemisphere snow-covered land per week from NOAA's snow cover record (`snow_nh_weekly.csv`); identical to Rutgers' published tables.
  - `scripts/build_coral.py`: daily count of coral reef regions at each bleaching alert level, from NOAA Coral Reef Watch's ~210 virtual stations (`coral_alert_daily.csv`, `coral_baa.csv`).
  - `scripts/build_fires.py`: weekly CO₂ from fires per region from the GWIS API (`fires_weekly.csv`; GWIS's values, saved as published).
  - `scripts/build_temp_records.py`: four monthly world temperature records as published (`temp_records_monthly.csv`).
  - `scripts/build_ceres.py`: NASA CERES EBAF-TOA Ed4.2.1 global monthly means (`ceres_ebaf_global.csv`), taken from the file's own global-mean variables.

Calculated series are checked against independently published ones; the results are saved as `data/nino34_check.txt`, `data/era5_seam_check.txt` and `data/era5_overlap_check.txt` and shown on the methods page.

## ERA5 sea-surface temperature map

When a visitor picks ERA5 with the Data switch on the SST page, the map follows that choice. The job
`update-era5-sst-map.yml` (twice a day, uses the `CDS_API_KEY` secret) runs `scripts/build_era5_sst_map.py`, which writes
`data/sst_map/era5_day.json` (the newest ERA5 day, about 5–6 days behind) and `era5_month.json` (the newest complete
month). On its first run it also downloads ERA5's 1991–2020 monthly averages once (`era5_clim.npz`); delete that file
to download them again. Until an ERA5 file exists, the map stays on NOAA OISST and says so in its "Data through" line.
