#!/usr/bin/env python3
"""Baixa os PDFs de indicações/requerimentos/moções e extrai o texto (OCR se preciso)."""
import json, os, subprocess, urllib.request, concurrent.futures as cf, re

import os as _os
BASE_DIR = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), ".."))
RAW = BASE_DIR + "/raw"
D = RAW + "/props"
os.makedirs(D, exist_ok=True)
wp = json.load(open(RAW + "/wp.json"))
jobs = [(k, r) for k in ("ind", "req", "moc") for r in wp[k] if r["pdf"]]
print("jobs", len(jobs), "sem pdf:", sum(1 for k in ("ind", "req", "moc") for r in wp[k] if not r["pdf"]))


def go(j):
    k, r = j
    base = f'{D}/{k}_{r["id"]}'
    if os.path.exists(base + ".txt") and os.path.getsize(base + ".txt") > 0:
        return base, "cache"
    if not os.path.exists(base + ".pdf"):
        for i in range(3):
            try:
                b = urllib.request.urlopen(urllib.request.Request(r["pdf"], headers={"User-Agent": "radar-jambeiro/1.0 (+https://github.com/zutrucco/radar-jambeiro; coleta diaria de dados publicos)"}), timeout=60).read()
                open(base + ".pdf", "wb").write(b)
                break
            except Exception:
                pass
        else:
            return base, "falha"
    subprocess.run(["pdftotext", "-layout", base + ".pdf", base + ".txt"])
    n = len(re.sub(r"\s", "", open(base + ".txt").read()))
    if n < 250:
        subprocess.run(["pdftoppm", "-r", "170", "-png", base + ".pdf", base + "_p"])
        txt = ""
        import glob
        for p in sorted(glob.glob(base + "_p-*.png")):
            txt += subprocess.run(["tesseract", p, "-", "-l", "por"], capture_output=True, text=True).stdout
            os.remove(p)
        open(base + ".txt", "w").write(txt)
        os.remove(base + ".pdf")
        return base, "ocr"
    os.remove(base + ".pdf")
    return base, "ok"


with cf.ThreadPoolExecutor(4) as ex:
    res = list(ex.map(go, jobs))
from collections import Counter
print(Counter(s for _, s in res))
