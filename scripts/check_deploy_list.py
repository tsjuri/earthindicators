#!/usr/bin/env python3
"""Warns (in the Actions log) about workflows that push but are missing from deploy.yml's workflow_run list:
their updates would only be published with the next push or listed run."""
import glob, re, sys
dep = open(".github/workflows/deploy.yml").read()
listed = set(re.findall(r'^      - "(.+)"$', dep, re.M))
bad = []
for f in sorted(glob.glob(".github/workflows/*.yml")):
    s = open(f).read()
    if ("git push" in s or "cards.sh push" in s) and "cleanup-preview" not in f:
        n = re.search(r"^name: *(.+)$", s, re.M).group(1).strip()
        if n not in listed:
            bad.append(n)
for n in bad:
    print(f"::warning::workflow \"{n}\" pushes but is not in deploy.yml's list")
sys.exit(1 if bad else 0)
