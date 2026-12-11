#!/usr/bin/env python3
"""Lê os textos das proposições: assunto, tema e local."""
import json, re, glob, os, unicodedata, collections

import os as _os
BASE_DIR = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), ".."))
RAW = BASE_DIR + "/raw"
wp = json.load(open(RAW + "/wp.json"))
meta = {}
for k in ("ind", "req", "moc"):
    for r in wp[k]:
        meta[f'{k}_{r["id"]}'] = r


def norm(s):
    s = unicodedata.normalize("NFKD", s)
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c)).lower())


TEMAS = [
    ("Estradas e vias rurais", r"estrada|vicinal|ramal|ponte|mata-?burro|cascalh"),
    ("Asfalto, buracos e calçadas", r"asfalt|pavimenta|buraco|tapa|calcad|recapea|paraleleped|bloquete|sarjeta|guia"),
    ("Iluminação pública", r"ilumina|luminaria|poste|lampada|\bled\b"),
    ("Mato, limpeza e coleta", r"roca|mato|limpeza|capina|entulho|lixo|coleta|cacamba|terreno baldio"),
    ("Saúde", r"saude|ubs|posto de saude|medic|ambulancia|enferm|consulta|exame|vacina|odont|upa|hospital"),
    ("Educação e creche", r"escola|educa|creche|aluno|professor|merenda|transporte escolar|ensino"),
    ("Trânsito e segurança", r"sinaliza|placa|faixa|lombada|redutor|transito|seguranca|camera|videomonit|guarda|policia|radar"),
    ("Água, esgoto e drenagem", r"agua|esgoto|drenagem|bueiro|boca de lobo|galeria|saneamento|sabesp|encanamento|enchente|cheia"),
    ("Esporte, lazer e cultura", r"esporte|quadra|campo|praca|lazer|cultur|academia|parquinho|playground|evento|festa|turismo"),
    ("Meio ambiente", r"arvore|ambient|poda|nascente|queimada|animais|animal|castra|vet"),
    ("Servidores e administração", r"servidor|funcionari|concurso|contrata|salario|reajuste|cargo|gestao|lotacao|horas extras|garagem|veiculo|frota"),
    ("Transporte e ônibus", r"onibus|transporte publico|ponto de onibus|linha de onibus|van\b"),
    ("Assistência social e moradia", r"assistencia social|cras|cesta|moradia|habitac|idoso|pcd|deficien|bolsa"),
]


def tema(t):
    t = norm(t)
    for nome, rx in TEMAS:
        if re.search(rx, t):
            return nome
    return "Outros"


def limpa(a):
    m = re.search(r"(?:Prefeito Municipal(?: Aries Marioto| Ari[eê]s Marioto)?|Secretaria Municipal de [A-Za-zÀ-ú ]{3,40}|Secretaria competente)\s*[,.]?\s*(?:que|para que|solicitando que|solicitando|determinando que)?\s*[,:]?\s*", a[:360])
    if m and m.end() < 360 and re.match(r"(nos termos|o vereador|ao exc|excel|senhor|que )", a.strip(), re.I):
        a = a[m.end():]
    a = re.sub(r"^(?:que\s*,?\s*)?(?:atrav[eé]s d[ao]s? (?:setor|secretaria|departamento)[^,]{0,40},\s*)", "", a, flags=re.I)
    a = re.sub(r"^(?:que\s*)?(?:determine|providencie|determine ao setor competente)(?: ao setor competente| junto ao[^,]{0,40})?\s*,?\s*", "", a, flags=re.I)
    a = re.sub(r"^[\s:.,;-]+", "", a)
    a = re.sub(r"\s*O pedido.*$", "", a) if len(a) > 120 else a
    return (a[:1].upper() + a[1:])[:340]


LOC = re.compile(r"\b(estrada|rua|avenida|travessa|bairro|praca|ponte|rodovia|loteamento|vila|condominio|alameda|sitio|fazenda|ramal)\s+(?:d[aeo]s?\s+)?((?:[A-ZÀ-Ú][\wÀ-ú'\.]*|\d+)(?:\s+(?:d[aeo]s?\s+)?(?:[A-ZÀ-Ú][\wÀ-ú'\.]*|\d+)){0,3})")

out = []
for f in sorted(glob.glob(RAW + "/props/*.txt")):
    key = os.path.basename(f)[:-4]
    r = meta[key]
    raw = re.sub(r"\s+", " ", open(f).read())
    k = key.split("_")[0]
    assunto = ""
    if k == "ind":
        m = re.search(r"Indico:?\s*(.+?)(?:Justificativa|Sala\s*[“\"]Major)", raw, re.I)
        assunto = m.group(1) if m else ""
    elif k == "req":
        m = re.search(r"(?:informa[cç][oõ]es|solicita[mn]?(?:os)?|requer[eo]\w*|que)[:,]?\s*(.+?)(?:Justificativa|Sala\s*[“\"]Major)", raw[200:], re.I)
        assunto = m.group(1) if m else ""
    else:
        m = re.search(r"apresento[^.]{0,80}?(?:MO[CÇ][AÃ]O[^.]*)", raw, re.I)
        assunto = m.group(0) if m else ""
    if not assunto or len(assunto) < 15:
        # fallback: trecho depois do cabeçalho
        m = re.search(r"(?:N[ºo°]\s*\d+\s*/\s*20\d\d)(.{40,600})", raw)
        assunto = m.group(1) if m else raw[:300]
    assunto = re.sub(r"^[\s:.,;-]+", "", assunto)[:520].strip()
    assunto = limpa(assunto)
    loc = []
    for mm in LOC.finditer(assunto):
        nome = mm.group(1).capitalize() + " " + mm.group(2).strip().rstrip(".")
        loc.append(re.sub(r"\s+(Justificativa|Sala|Tal|Os|O|A|Em|Na|No)$", "", nome))
    justificativa = ""
    mj = re.search(r"Justificativa:?\s*(.+?)(?:Sala\s*[“\"]Major)", raw, re.I)
    if mj:
        justificativa = mj.group(1)[:300].strip()
    out.append(dict(k=k, id=r["id"], t=r["t"], d=r["d"], l=r["l"], a=assunto, j=justificativa, tema=tema(assunto), loc=list(dict.fromkeys(loc))[:3]))

json.dump(out, open(RAW + "/props.json", "w"), ensure_ascii=False)
print(len(out))
print(collections.Counter(o["tema"] for o in out).most_common())
rep = collections.Counter(l for o in out if o["k"] != "moc" for l in o["loc"])
print(rep.most_common(25))
import random
random.seed(3)
for o in random.sample(out, 8):
    print(o["k"], "|", o["tema"], "|", o["loc"], "|", o["a"][:160])
bad = [o for o in out if len(o["a"]) < 25]
print("curtos:", len(bad))
