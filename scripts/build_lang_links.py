#!/usr/bin/env python3
"""Share links per language: <lang>/<page>.html (and <lang>/ for the home page).

X, Bluesky, WhatsApp and others read a page's preview (og: tags) from its HTML without running any code, so
co2.html?lang=fr still shows the English card. Each page here carries the translated title and description and
the translated card (og/<lang>/<page>.png, made by build_og.py --lang); people who open it are sent straight on
to <page>.html?lang=<lang>, which also stores the language for the rest of their visit.
Run from the repo root, after build_og.py: python scripts/build_lang_links.py
"""
import html, json, os, re, subprocess, sys

SITE = "https://earthindicators.org"
LANGS = re.search(r"READY = \[([^\]]*)\]", open("i18n.js", encoding="utf-8").read()).group(1)
LANGS = [l for l in re.findall(r"'(\w+)'", LANGS) if l != "en"]
SEE = {"fr": "voir sur Earth Indicators", "es": "ver en Earth Indicators", "nl": "bekijk op Earth Indicators"}


def meta(s, prop):
    m = re.search(r'<meta (?:property|name)="' + re.escape(prop) + r'" content="([^"]*)"', s)
    return html.unescape(m.group(1)) if m else ""


def translate(lang, strings):
    run = lambda *a: json.loads(subprocess.run(["node", "scripts/tr.js", lang, *a], input=json.dumps(strings),
                                               capture_output=True, text=True, check=True).stdout)
    return dict(zip(strings, run())), run("--missing")


def page(lang, name, title, desc, alt, img):
    e = lambda x: html.escape(x, quote=True)
    target = "../" + ("" if name == "index" else name + ".html") + "?lang=" + lang
    url = f"{SITE}/{lang}/" + ("" if name == "index" else name + ".html")
    return f"""<!DOCTYPE html>
<html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="robots" content="noindex">
<link rel="canonical" href="{SITE}/{"" if name == "index" else name + ".html"}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Earth Indicators">
<meta property="og:locale" content="{ {"fr": "fr_FR", "es": "es_ES", "nl": "nl_NL"}.get(lang, lang) }">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e(alt)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="description" content="{e(desc)}">
<script>location.replace('{target}'+location.hash)</script>
<style>body{{font:17px/1.5 system-ui,sans-serif;max-width:640px;margin:40px auto;padding:0 16px}}</style>
</head><body>
<p><a href="{target}">{e(title)}{"\u202f: " if lang == "fr" else ": "}{SEE.get(lang, "Earth Indicators")}</a></p>
</body></html>
"""


def main():
    pages = []
    for f in sorted(os.listdir(".")):
        if f.endswith(".html"):
            s = open(f, encoding="utf-8").read()
            if 'property="og:title"' in s:
                pages.append((f[:-5], meta(s, "og:title"), meta(s, "og:description"), meta(s, "og:image:alt"), meta(s, "og:image")))
    texts = sorted({x for p in pages for x in p[1:3] if x})   # the image text: the translated title
    for lang in LANGS:
        tr, missing = translate(lang, texts)
        os.makedirs(lang, exist_ok=True)
        made = set()
        for name, title, desc, alt, img in pages:
            local = img.replace(SITE + "/og/", f"og/{lang}/")
            if os.path.exists(local.split("?")[0]):
                img = img.replace(SITE + "/og/", f"{SITE}/og/{lang}/")
            with open(f"{lang}/{name}.html", "w", encoding="utf-8") as fh:
                fh.write(page(lang, name, tr[title], tr.get(desc, desc), tr[title], img))
            made.add(name + ".html")
        for x in os.listdir(lang):            # pages that no longer exist
            if x.endswith(".html") and x not in made:
                os.remove(os.path.join(lang, x))
        print(f"{lang}: {len(made)} share links" + (f"; not in i18n/{lang}.js, so still in English: {missing}" if missing else ""))


if __name__ == "__main__":
    main()
