#!/usr/bin/env python3
"""Baixa listas do WordPress da Câmara de Jambeiro e os PDFs das atas."""
import json, re, subprocess, sys, os, html, urllib.request, time

BASE = "https://camarajambeiro.sp.gov.br/wp-json/wp/v2/posts"
import os as _os
BASE_DIR = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), ".."))
RAW = BASE_DIR + "/raw"
os.makedirs(RAW + "/atas", exist_ok=True)
CATS = {"ind": 15, "req": 17, "moc": 29, "proj": 28, "ataO": 40, "ataE": 39, "ofi": 51,
        "emi": 56, "cont": 38, "aud": 33, "dec": 20}


def get(url):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "radar-jambeiro/1.0 (+https://github.com/zutrucco/radar-jambeiro; coleta diaria de dados publicos)"}), timeout=40) as r:
                return r.read(), r.headers
        except Exception as e:
            time.sleep(2)
    raise SystemExit("falha " + url)


out = {}
for k, c in CATS.items():
    items, p = [], 1
    while True:
        b, h = get(f"{BASE}?categories={c}&per_page=100&page={p}&_fields=id,date,title,link,content")
        j = json.loads(b)
        items += j
        if p >= int(h.get("X-WP-TotalPages", 1)):
            break
        p += 1
    rows = []
    for x in items:
        pdfs = re.findall(r'(?:src|href|data)="([^"]+\.pdf)"', x["content"]["rendered"])
        rows.append({"id": x["id"], "d": x["date"][:10], "t": html.unescape(re.sub(r"<[^>]+>", "", x["title"]["rendered"])).replace("\xa0", " "),
                     "l": x["link"], "pdf": pdfs[0] if pdfs else None})
    out[k] = rows
    print(k, len(rows))
json.dump(out, open(RAW + "/wp.json", "w"), ensure_ascii=False)

# atas
n = 0
novas = []
for k in ("ataO", "ataE"):
    for r in out[k]:
        if not r["pdf"]:
            continue
        fn = f'{RAW}/atas/{k}_{r["id"]}.pdf'
        txt = fn[:-4] + ".txt"
        n += 1
        if os.path.exists(txt) and os.path.getsize(txt) > 200:
            continue  # já lida
        b, _ = get(r["pdf"])
        open(fn, "wb").write(b)
        subprocess.run(["pdftotext", "-layout", fn, txt], check=False)
        if len(re.sub(r"\s", "", open(txt, errors="ignore").read())) < 800:  # ata escaneada: OCR
            import glob
            subprocess.run(["pdftoppm", "-r", "170", "-png", fn, fn[:-4] + "_p"], check=False)
            t = ""
            for p in sorted(glob.glob(fn[:-4] + "_p-*.png")):
                t += subprocess.run(["tesseract", p, "-", "-l", "por"], capture_output=True, text=True).stdout
                os.remove(p)
            open(txt, "w").write(t)
        os.remove(fn)
        novas.append(f"{k}_{r['id']}")
print("atas", n, "novas:", novas)
