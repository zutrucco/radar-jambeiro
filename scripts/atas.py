#!/usr/bin/env python3
"""Extrai data, presença e ausência por sessão a partir do texto das atas (v2)."""
import re, glob, json, unicodedata, os
from collections import Counter

import os as _os
BASE_DIR = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), ".."))
RAW = BASE_DIR + "/raw"
V = {
    "nene": r"\baldemar\b", "alan": r"\balan\b", "neia": r"audin", "henrique": r"\bhenrique\b",
    "joao": r"\bjoao vitor\b", "jose": r"\bjose paulo\b", "luciana": r"\bluciana\b",
    "rodrigo": r"\brodrigo\b", "eder": r"\beder\b",
}
UN = {"um": 1, "uma": 1, "primeiro": 1, "dois": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8,
      "nove": 9, "dez": 10, "onze": 11, "doze": 12, "treze": 13, "catorze": 14, "quatorze": 14, "quinze": 15,
      "dezesseis": 16, "dezessete": 17, "dezoito": 18, "dezenoves": 19, "dezesseis": 16, "vinte e um": 21, "dezenove": 19, "vinte": 20, "trinta": 30}
MES = {m: i + 1 for i, m in enumerate("janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro".split())}


def norm(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", s)


def num(words):
    n = 0
    for w in re.split(r"\s+e\s+|\s+", words.strip()):
        n += UN.get(w, 0)
    return n


def parse_date(t):
    t = re.sub(r"\(\d+\)", "", t)
    m = re.search(r"aos? ([a-z ]{3,30}?) dias? do mes de ([a-z]+) (?:do ano )?de ([a-z ]{5,40}?)[,.]", t)
    if not m:
        return None
    d = num(m.group(1))
    mo = MES.get(m.group(2))
    y = m.group(3)
    yr = 2025 if "cinco" in y else 2026 if "seis" in y else 2027 if "sete" in y else None
    if d and mo and yr:
        return f"{yr}-{mo:02d}-{d:02d}"
    return None


wp = json.load(open(RAW + "/wp.json"))
meta = {f'{k}_{r["id"]}': r for k in ("ataO", "ataE") for r in wp[k]}

rows = []
for f in sorted(glob.glob(RAW + "/atas/*.txt")):
    key = os.path.basename(f)[:-4]
    t = norm(open(f).read())
    r = meta[key]
    m = re.search(r"ata da (\d+)\S* sessao (ordinaria|extraordinaria) da (\d)\S* sessao", t)
    if not m:
        m2 = re.search(r"(\d+)\S* sessao (ordinaria|extraordinaria) da (\d)", norm(r["t"]))
        m = m2
    s = dict(key=key, tipo="ord" if (m.group(2) == "ordinaria" if m else key.startswith("ataO")) else "ext",
             num=int(m.group(1)) if m else None, sl=int(m.group(3)) if m else None,
             titulo=r["t"], link=r["l"], pdf=r["pdf"], pub=r["d"], data=parse_date(t),
             presentes=[], ausentes=[], status="")
    if re.search(r"nao houve sessao|foi cancelada|cancelamento da sessao|resolveram adiantar", t) or not re.search(r"chama(da)? regimental|chamada", t):
        s["status"] = "sem_sessao"
        rows.append(s)
        continue
    i = t.find("chamada") if "chamada" in t else t.find("chama ")
    t = t.replace("srs.", "srs").replace("sr.", "sr")
    seg = t[i:i + 1600]
    cut = re.search(r"(havendo (?:numero|quorum)|declarou aberta|declarou aberto|numero legal)", seg)
    if cut:
        seg = seg[:cut.start()]
    pi = re.search(r"(presen[cç]a dos seguintes|registrados presentes|presentes os (?:senhores|srs\.?) vereadores|presentes:|presentes os vereadores|presentes)", seg)
    ai = re.search(r"\bausent\w*|\bjustific\w*", seg)
    if not pi:
        s["status"] = "formato_desconhecido"
        rows.append(s)
        continue
    start = pi.start()
    if ai and ai.start() > start:
        pres_txt = seg[start:ai.start()]
        aus_txt = seg[ai.start():]
        aus_txt = re.split(r"\.\s", aus_txt, maxsplit=1)[0]  # até o primeiro ponto final
    elif ai and ai.start() < start:  # ausentes antes dos presentes
        aus_txt = seg[ai.start():start]
        pres_txt = seg[start:]
    else:
        pres_txt, aus_txt = seg[start:], ""
    for vid, rx in V.items():
        if re.search(rx, pres_txt):
            s["presentes"].append(vid)
        elif re.search(rx, aus_txt):
            s["ausentes"].append(vid)
    for vid, rx in V.items():
        if vid not in s["presentes"] and vid not in s["ausentes"]:
            near = re.search(r"secretari\w*[ -]*(?:geral)?,? (?:sr|senhor|vereador)?\.? ?(?:vereador )?" + rx[2:-2], t[max(0,i-300):i+100])
            if near:
                s["presentes"].append(vid)
                s.setdefault("nota", []).append(vid + ":presente_pela_chamada")
            else:
                s.setdefault("nd", []).append(vid)
    tot = len(s["presentes"]) + len(s["ausentes"])
    s["status"] = "ok" if tot == 9 else "incompleto"
    s["aus_txt"] = aus_txt[:160]
    rows.append(s)

json.dump(rows, open(RAW + "/sessoes.json", "w"), ensure_ascii=False, indent=1)
print(Counter(r["status"] for r in rows))
for r in rows:
    if r["status"] not in ("ok",):
        print("!!", r["key"], r["status"], r["titulo"][:50], r["presentes"], r["ausentes"])
print("sem data:", [r["key"] for r in rows if not r["data"] and r["status"] == "ok"])
