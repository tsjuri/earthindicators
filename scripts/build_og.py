"""Draws the 1200x630 link-preview images (og/*.png) shown when a page is shared on X, Bluesky, etc.
Live pages use the numbers in og/og.json (made by scripts/og_data.js); the home and claims pages get a fixed card.
Run from the repo root: python scripts/build_og.py [--lang fr]
  --lang xx   draw the cards in that language (og/xx/*.png), with the text translated by the site's own dictionary
              (scripts/tr.js); text missing from the dictionary stays English and is listed at the end"""
import json, os, subprocess, sys, textwrap, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
font_manager.fontManager.addfont("fonts/PoiretOne-Regular.ttf")   # site-name typeface

W, H, DPI = 12, 6.3, 100            # 1200 x 630 px
METHOD = ("Datasets, method, code and checks", "earthindicators.org/methods.html")
INK, MUTED, ACC, LINE, UMBER = "#1c1c1c", "#5f6368", "#d00000", "#8fa9c4", "#332b19"
LANG, OUT = "en", "og"
_T, MISSING = {}, set()

def translate(lang, strings):
    """English text -> text in lang, through the site's dictionary (node scripts/tr.js)."""
    strings = sorted({x for x in strings if x})
    if lang == "en" or not strings:
        return {x: x for x in strings}
    run = lambda *a: json.loads(subprocess.run(["node", os.path.join(os.path.dirname(__file__), "tr.js"), lang, *a],
                                               input=json.dumps(strings), capture_output=True, text=True, check=True).stdout)
    MISSING.update(run("--missing"))      # as the dictionary writes them, e.g. "PDO index, {0} {1}"
    return dict(zip(strings, run()))

def T(x):
    """translated text (prepared by translate() for every text a card can show)"""
    return _T.get(x, x)

def colon(a, b):
    return a + ("\u202f: " if LANG == "fr" else ": ") + b

def rewrap(lines, width):
    """English keeps its own line breaks; a translation is rewrapped to about the same width"""
    return lines if LANG == "en" else "\n".join(textwrap.wrap(T(" ".join(lines.split("\n"))), width))

def frame():
    fig = plt.figure(figsize=(W, H), dpi=DPI, facecolor="white")
    logo = fig.add_axes([0.045, 0.835, 0.07, 0.13])          # logo top left (img/logo-240.png)
    logo.imshow(plt.imread("img/logo-240.png")); logo.axis("off")
    fig.text(0.125, 0.878, "Earth Indicators", fontsize=30, family="Poiret One", color=UMBER)
    fig.text(0.95, 0.885, "earthindicators.org", fontsize=17, color=MUTED, ha="right")
    return fig

def live(page, d):
    fig = frame()
    fig.text(0.05, 0.74, T(d["title"]), fontsize=34, weight="bold", color=INK)
    fig.text(0.05, 0.47, T(d["big"]), fontsize=76, weight="bold", color=INK)
    fig.text(0.05, 0.38, T(d["label"]), fontsize=19, color=MUTED, wrap=True)
    if len(d["spark"]) > 2:
        ax = fig.add_axes([0.63, 0.15, 0.32, 0.25])   # lower right, clear of the big number
        ys = d["spark"]
        ax.plot(range(len(ys)), ys, color=ACC, lw=3)
        ax.axis("off")
        fig.text(0.95, 0.10, T(d["sparkLabel"]), fontsize=14, color=MUTED, ha="right")
    fig.text(0.05, 0.08, colon(T("Latest"), T(d["through"])) + "   ·   " + colon(T("Data"), d["source"]), fontsize=15, color=MUTED)
    fig.text(0.05, 0.035, colon(T(METHOD[0]), METHOD[1]), fontsize=13, color=MUTED)
    fig.savefig(f"{OUT}/{page}.png", dpi=DPI, facecolor="white")
    plt.close(fig)

def fixed(page, title, lines):
    fig = frame()
    fig.text(0.05, 0.64, rewrap(title, 36), fontsize=44, weight="bold", color=INK, va="center")
    fig.text(0.05, 0.34, rewrap(lines, 56), fontsize=24, color=MUTED, va="center", linespacing=1.5)
    fig.text(0.05, 0.08, T("Live data from NOAA, NASA, NSIDC and Copernicus"), fontsize=15, color=MUTED)
    fig.text(0.05, 0.035, colon(T(METHOD[0]), METHOD[1]), fontsize=13, color=MUTED)
    fig.savefig(f"{OUT}/{page}.png", dpi=DPI, facecolor="white")
    plt.close(fig)

def slow(d):
    """Slow signals: a 3 x 2 grid of yearly numbers instead of one number and a sparkline."""
    fig = frame()
    fig.text(0.05, 0.725, T(d["title"]), fontsize=40, weight="bold", color=INK)
    fig.text(0.05, 0.655, T("Measured once a year or less often; each figure gives its year"), fontsize=19, color=MUTED)
    for i, it in enumerate(d["items"][:6]):
        x, y = 0.05 + (i % 3) * 0.31, 0.51 - (i // 3) * 0.225
        fig.text(x, y, T(it["big"]), fontsize=38, weight="bold", color=ACC if i == 0 else INK)
        wide = LANG != "en"   # translations run longer: a little smaller, so each label keeps to two lines
        fig.text(x, y - 0.025, "\n".join(textwrap.wrap(T(it["label"]), 42 if wide else 30)), fontsize=13 if wide else 15,
                 color=MUTED, va="top", linespacing=1.3)
    fig.text(0.05, 0.08, colon(T("Data"), "Global Carbon Project, Hawaii Ocean Time-series, RAPID, IUCN, Global Forest Watch, Aono"), fontsize=15, color=MUTED)
    fig.text(0.05, 0.035, colon(T(METHOD[0]), METHOD[1]), fontsize=13, color=MUTED)
    fig.savefig(f"{OUT}/slow.png", dpi=DPI, facecolor="white")
    return fig

FIXED = [
    ("index", "Is the climate changing?", "Every major indicator, updated automatically,\nin plain words."),
    ("claims", "Common climate claims,\nanswered with the latest data", "From \u201cit's cooling\u201d to \u201cit's too late\u201d:\nshort answers, live numbers, one link per answer."),
    ("models", "Climate models", "Warming projections since 1970, checked.\nToday's models vs measurements, and what comes next."),
    ("boundaries", "Planetary boundaries", "Seven of nine crossed (Planetary Health Check 2026).\nHow far each of the 13 measures is past its safe level."),
]
UI = ["Latest", "Data", METHOD[0], "Live data from NOAA, NASA, NSIDC and Copernicus",
      "Measured once a year or less often; each figure gives its year"]

def card_texts(data):
    """every text the cards can show, in English"""
    out = list(UI)
    for d in data.values():
        out += [d.get(k, "") for k in ("title", "big", "label", "sparkLabel", "through")]   # sources are names
        out += [x for it in d.get("items", []) for x in (it["big"], it["label"])]
    for _, title, lines in FIXED:
        out += [" ".join(title.split("\n")), " ".join(lines.split("\n"))]
    return out

if __name__ == "__main__":
    if "--lang" in sys.argv:
        LANG = sys.argv[sys.argv.index("--lang") + 1]
    OUT = "og" if LANG == "en" else f"og/{LANG}"
    os.makedirs(OUT, exist_ok=True)
    data = json.load(open("og/og.json"))
    _T.update(translate(LANG, card_texts(data)))
    has_slow = "slow" in data
    if has_slow:
        plt.close(slow(data.pop("slow")))
    for page, d in data.items():
        live(page, d)
    for page, title, lines in FIXED:
        fixed(page, title, lines)
    print(f"drew the images ({LANG}):", ", ".join(list(data) + [f[0] for f in FIXED] + (["slow"] if has_slow else [])))
    if MISSING:
        print(f"not in the {LANG} dictionary (i18n/{LANG}.js), so still in English ({len(MISSING)}):")
        for x in sorted(MISSING):
            print("  " + x)
