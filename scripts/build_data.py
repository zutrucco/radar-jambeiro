#!/usr/bin/env python3
"""Consolida tudo em site/dados.json"""
import json, re, unicodedata, os, collections

import os as _os
BASE_DIR = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), ".."))
RAW = BASE_DIR + "/raw"
OUT = BASE_DIR + "/site"
os.makedirs(OUT, exist_ok=True)


def norm(s):
    s = unicodedata.normalize("NFKD", s)
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c)).lower())


VER = [  # id, nome de urna (SAPL), nome completo, partido
    ("nene", "Nenê Mendes", "Aldemar Machado Mendes Ribeiro", "PP", r"aldemar|nene"),
    ("alan", "Alan da Quitanda", "Alan Edson da Silva", "AVANTE", r"\balan\b"),
    ("neia", "Néia da Enfermagem", "Claudineia Santos de Paula", "PP", r"claud|\bneia\b"),
    ("henrique", "Henrique Alencar", "Henrique Garcia de Alencar", "REPUBLICANOS", r"henrique"),
    ("joao", "João Vitor", "João Vitor dos Santos", "REPUBLICANOS", r"joao vit"),
    ("jose", "José Paulo", "José Paulo Junio Silva", "PP", r"jose paulo"),
    ("luciana", "Professora Luciana Arantes", "Luciana Arantes Mendes Marcon", "AVANTE", r"luciana"),
    ("rodrigo", "Pastor Rodrigo", "Rodrigo Silvério Alves de Souza", "PSD", r"rodrigo"),
    ("eder", "Eder da Fazenda Brasil", "Eder Fernando Santos", "PSD", r"\beder\b"),
]
wp = json.load(open(RAW + "/wp.json"))
sess = json.load(open(RAW + "/sessoes.json"))

# ---------- proposições por vereador
TIPOS = {"ind": "Indicações", "req": "Requerimentos", "moc": "Moções", "proj": "Projetos", "ofi": "Ofícios"}
cnt = {v[0]: collections.Counter() for v in VER}
itens = []
unm = []
for k, nome in TIPOS.items():
    for r in wp[k]:
        t = norm(r["t"])
        who = [v[0] for v in VER if re.search(v[4], t.split("–")[-1] if "–" in t else t.split("-")[-1])]
        if k == "proj" or not who:
            who = [v[0] for v in VER if re.search(v[4], t)]
        if len(who) != 1:
            unm.append((k, r["t"], who))
            continue
        ano = re.search(r"/(20\d\d)", r["t"])
        m = re.search(r"n\S*\s?(\d+)\s*/\s*(20\d\d)", r["t"])
        cnt[who[0]][k] += 1
        itens.append(dict(tipo=k, v=who[0], t=re.sub(r"\s+", " ", r["t"]), d=r["d"], l=r["l"], ano=int(m.group(2)) if m else None))
print("não atribuídos:", len(unm))
for u in unm[:15]:
    print("  ", u)

# ---------- sessões e presença
sess_ok = [s for s in sess if s["status"] in ("ok", "incompleto")]
pres = {v[0]: dict(p=0, a=0, nd=0) for v in VER}
for s in sess_ok:
    for vid in s["presentes"]:
        pres[vid]["p"] += 1
    for vid in s["ausentes"]:
        pres[vid]["a"] += 1
    for vid in s.get("nd", []):
        pres[vid]["nd"] += 1
sessoes = []
for s in sorted(sess_ok, key=lambda x: (x["data"] or "9999", x["num"] or 0)):
    sessoes.append(dict(t=("Ordinária" if s["tipo"] == "ord" else "Extraordinária"), n=s["num"], sl=s["sl"], d=s["data"],
                        aus=s["ausentes"], nd=s.get("nd", []), pdf=s["pdf"], l=s["link"]))
n_sess = len(sess_ok)
print("sessões com chamada:", n_sess, "ord:", sum(1 for s in sess_ok if s["tipo"] == "ord"), "ext:", sum(1 for s in sess_ok if s["tipo"] == "ext"))

veread = []
for vid, nome, comp, part, _ in VER:
    p = pres[vid]
    tot = p["p"] + p["a"]
    veread.append(dict(id=vid, nome=nome, completo=comp, partido=part, pres=p["p"], aus=p["a"], nd=p["nd"],
                       pct=round(100 * p["p"] / tot, 1) if tot else None, props=dict(cnt[vid]),
                       total=sum(cnt[vid].values())))
    print(f'{nome:28s} {part:13s} pres {p["p"]:3d} aus {p["a"]:3d} nd {p["nd"]} pct {veread[-1]["pct"]}  props {dict(cnt[vid])}')

# ---------- dinheiro
SUB_V, SUB_P = 3068.22, 3704.65
folha_mes = 8 * SUB_V + SUB_P
print("folha mensal vereadores:", round(folha_mes, 2))
LOA26 = {"Legislativa": 3165000, "Essencial à Justiça": 706000, "Administração": 6812250, "Defesa Nacional": 52900,
         "Segurança Pública": 175000, "Assistência Social": 1994484, "Previdência Social": 20000, "Saúde": 11015920,
         "Educação": 22892276, "Cultura": 916000, "Urbanismo": 5546200, "Habitação": 120000, "Saneamento": 100000,
         "Gestão Ambiental": 863000, "Agricultura": 791000, "Indústria": 79000, "Comércio e Serviços": 271000,
         "Energia": 571492, "Transporte": 2660492, "Desporto e Lazer": 1298492, "Encargos Especiais": 2141000,
         "Reserva de Contingência": 146144}
LOA27 = {"Legislativa": 3418200, "Essencial à Justiça": 762480, "Administração": 7357230, "Defesa Nacional": 57132,
         "Segurança Pública": 189000, "Assistência Social": 2021220, "Previdência Social": 21600, "Saúde": 11233080,
         "Educação": 24676155.36, "Cultura": 989280, "Urbanismo": 8504896, "Habitação": 129600, "Saneamento": 108000,
         "Gestão Ambiental": 968040, "Agricultura": 854280, "Indústria": 85320, "Comércio e Serviços": 292680,
         "Energia": 550800, "Transporte": 2806920, "Desporto e Lazer": 1335960, "Encargos Especiais": 2081280,
         "Reserva de Contingência": 1201508.64}
print("soma LOA26", sum(LOA26.values()), "(lei: 62337650)")
print("soma LOA27", round(sum(LOA27.values()), 2), "(PL: 69644662)")

props = json.load(open(RAW + "/props.json"))
byl = {i["l"]: i["v"] for i in itens}
P = []
for p in sorted(props, key=lambda x: x["d"], reverse=True):
    a = p["a"][:300]
    if re.search(r"C[âa]mara Municipal de Jambeiro|VEREADOR INFRAFIRMADO|[«‘]", a, re.I):
        a = ""  # texto ilegível (OCR ruim): o site mostra o link para o PDF original
    P.append(dict(k=p["k"], t=re.sub(r"\s+", " ", p["t"]), d=p["d"], l=p["l"], a=a, tema=p["tema"], v=byl.get(p["l"])))
print("props com vereador:", sum(1 for p in P if p["v"]), "de", len(P))
dados = dict(
    gerado=__import__("datetime").datetime.now(__import__("datetime").timezone(__import__("datetime").timedelta(hours=-3))).strftime("%Y-%m-%d"),
    pop=6397,
    vereadores=veread, sessoes=sessoes, n_sess=n_sess,
    sub=dict(v=SUB_V, p=SUB_P, ini="2026-01-01", folha=round(folha_mes, 2)),
    loa26=dict(total=62337650, exec=59172650, leg=3165000, f=LOA26),
    loa27=dict(total=69644662, exec=66226462, leg=3418200, f=LOA27),
    orgaos27={"Educação": 24676155.36, "Obras e Planejamento": 12530056, "Saúde": 11341080, "Administração": 5107590,
              "Câmara Municipal": 3418200, "Esportes, Cultura e Turismo": 2617920, "Finanças": 2393400,
              "Assistência Social": 1971540, "Gabinete do Prefeito": 1438452, "Jurídico, Segurança e Mobilidade": 1041120,
              "Agricultura, Indústria e Comércio": 975600, "Meio Ambiente": 932040, "Reserva de Contingência": 1201508.64},
    props=P,
    contagem={k: len(wp[k]) for k in TIPOS},
)
dados["exec"] = dict(
    prefeito=dict(nome="Aries Marioto Ferreira", partido="PP", mandato="2025–2028", votos=1853, pct=46.16, sub=20330.00, ini="2025-01-01"),
    vice=dict(nome="Vicente Coelho", partido="AVANTE", sub=5350.00, renuncia="2025-05-13"))
json.dump(dados, open(OUT + "/dados.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("dados.json", os.path.getsize(OUT + "/dados.json"), "bytes")
