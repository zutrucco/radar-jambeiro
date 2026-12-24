#!/usr/bin/env python3
"""Atualiza jacarei/index.html com o que a Câmara de Jacareí publicou de novo.

Fontes: atas (.docx) e boletins de votação (PDF, por OCR) pela API do WordPress da Câmara,
e o painel público de despesas (PDF). Só acrescenta sessões e votações que
ainda não estão na página. Item que não passa na conferência fica de fora, com aviso no log.
"""
import collections, datetime, html, io, json, pathlib, re, subprocess, sys, tempfile, time
import unicodedata, urllib.parse, urllib.request, zipfile

import cv2
import numpy as np

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PAGINA = RAIZ / "jacarei" / "index.html"
API = "https://www.jacarei.sp.leg.br/wp-json/wp/v2/media"
PAINEL = "https://public.tableau.com/views/GastosVereadoresMensalmente/GastosVereadoresMensal.pdf"
BLOCO = re.compile(r'(<script type="application/json" id="dd">)(.*?)(</script>)', re.S)
MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto",
         "Setembro", "Outubro", "Novembro", "Dezembro"]
NOMES = {
    "daniel": "DANIEL MARIANO", "gabriel": "GABRIEL BELEM", "jean": "JEAN ARAUJO", "juex": "JUEX ALMEIDA",
    "flavinho": "LUIS FLAVIO", "marcelo": "MARCELO DANTAS", "maria": "MARIA AMELIA", "netho": "NETHO ALVES",
    "paulinho": "PAULINHO DO ESPORTE", "condutores": "PAULINHO DOS CONDUTORES", "rogerio": "ROGERIO TIMOTE",
    "siufarne": "SIUFARNE", "valmir": "VALMIR", "rafael": "RAFAEL JULIO",
}
avisos = []


def aviso(msg):
    avisos.append(msg)
    print("::warning::" + msg)


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.upper()) if not unicodedata.combining(c))


def baixar(url):
    url = urllib.parse.quote(url, safe=":/?&=%.+")
    req = urllib.request.Request(url, headers={"User-Agent": "radar-jacarei/1.0 (+https://github.com/zutrucco/radar-jambeiro; coleta semanal de dados publicos)"})
    for tentativa in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read(), r.headers
        except Exception as e:
            erro = e
            time.sleep(3 * (tentativa + 1))
    raise RuntimeError(f"falha ao baixar {url}: {erro}")


def midias(busca, desde):
    """Arquivos enviados ao site da Câmara a partir de `desde` (AAAA-MM-DD)."""
    pagina, saida = 1, []
    while True:
        q = urllib.parse.urlencode({"search": busca, "per_page": 100, "page": pagina,
                                    "after": desde + "T00:00:00", "_fields": "source_url,date"})
        corpo, cab = baixar(API + "?" + q)
        saida += json.loads(corpo)
        if pagina >= int(cab.get("X-WP-TotalPages") or 1):
            return saida
        pagina += 1


# ---------------- atas: presença e pedidos ----------------

def texto_docx(dados):
    x = zipfile.ZipFile(io.BytesIO(dados)).read("word/document.xml").decode()
    x = re.sub(r"<w:p[ />]", "\n<w:p ", x)
    return html.unescape(re.sub(r"<[^>]+>", "", x))


CABECA = re.compile(r"^\s*(" + "|".join(NOMES.values()) + r")[A-Z ()]{0,30}?\s*[-–—:]\s*(?=(INDICAC|MOC|REQUERIMENT|PEDIDO))", re.M)
SECAO = re.compile(r"(INDICAC(?:AO|OES)|MOC(?:AO|OES)|REQUERIMENTOS?|PEDIDOS? DE INFORMAC(?:AO|OES))\s*:")


def id_de(nome):
    return next(k for k, v in NOMES.items() if v == nome)


def pedidos_da_ata(texto):
    t = sem_acento(texto)
    saida = collections.defaultdict(collections.Counter)
    achados = list(CABECA.finditer(t))
    for i, m in enumerate(achados):
        fim = achados[i + 1].start() if i + 1 < len(achados) else len(t)
        bloco = t[m.end():fim].split("\n")[0]
        secoes = list(SECAO.finditer(bloco))
        for j, s in enumerate(secoes):
            trecho = bloco[s.end():secoes[j + 1].start() if j + 1 < len(secoes) else len(bloco)]
            tipo = {"I": "ind", "M": "moc", "R": "req", "P": "info"}[s.group(1)[0]]
            if tipo == "ind":
                n = len(re.findall(r"\b\d{1,5}\b", re.split(r"\.(?!\s*\d{3,4}\b)(?:\s|$)", trecho, maxsplit=1)[0]))
            else:
                # só conta "0123 - APROVADO", "0123 - MOÇÃO..." etc.; número de endereço ou ano não é item
                depois = r"(?:MOCAO|REGISTRA|TAMBEM)" if tipo == "moc" else r"(?:APROVADO|REJEITADO|RETIRADO|PREJUDICADO|DEFERIDO|TAMBEM)"
                n = len(re.findall(r"(?<![\d./º°])\b\d{3,4}\s*[-–—]\s*" + depois, trecho))
            saida[id_de(m.group(1))][tipo] += n
    return saida


def chamada(texto, titulares):
    """(presentes, ausentes) entre os titulares, pela lista de abertura da ata."""
    t = sem_acento(texto)
    m = re.search(r"OS SEGUINTES VEREADORES\s*:(.*?)\n", t, re.S)
    if not m:
        return None
    lista = m.group(1).split("REGISTRAMOS")[0].split("REGISTRA-SE")[0]
    pres = sorted(k for k in titulares if NOMES[k] in lista)
    return pres, sorted(set(titulares) - set(pres))


NOME_ATA = re.compile(r"Ata-da-0*(\d+)[ªa%C2A]*-(SO|SE)-(?:de-)?(\d\d)\.(\d\d)\.(\d{4})[^/]*\.docx$", re.I)


def atualizar_sessoes(d):
    titulares = [v["id"] for v in d["vereadores"]]
    conhecidas = {(s["d"], s["t"]) for s in d["sessoes"]}
    novas = {}
    for m in midias("Ata-da", d["ate"][:4] + "-01-01"):
        nome = urllib.parse.unquote(m["source_url"])
        x = NOME_ATA.search(nome)
        if not x:
            continue
        n, sigla, dia, mes, ano = x.groups()
        data = f"{ano}-{mes}-{dia}"
        tipo = "Ordinária" if sigla.upper() == "SO" else "Extraordinária"
        # 2026 em diante, e só o que veio depois da última sessão já publicada
        if (data, tipo) not in conhecidas and data > max(s["d"] for s in d["sessoes"]):
            novas[(data, tipo)] = (int(n), nome)
    for (data, tipo), (n, url) in sorted(novas.items()):
        texto = texto_docx(baixar(url)[0])
        c = chamada(texto, titulares)
        pedidos = pedidos_da_ata(texto)
        if not c or len(c[0]) < 7:
            # parar aqui faz a etapa inteira ser tentada de novo, sem deixar buraco
            raise RuntimeError(f"ata de {data} ({tipo}) com chamada ilegível: {url}")
        d["sessoes"].append({"d": data, "t": tipo, "n": n, "pres": c[0], "aus": c[1], "pdf": url})
        for v in d["vereadores"]:
            for k, q in pedidos.get(v["id"], {}).items():
                v["props"][k] += q
        print(f"sessão nova: {data} {n}ª {tipo}, ausentes: {c[1] or 'nenhum'}")


# ---------------- boletins: votos ----------------

def tirar_linhas(arq):
    """Apaga as linhas das tabelas, que atrapalham o OCR dos totais."""
    g = cv2.imread(str(arq), 0)
    preto = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    linhas = (cv2.morphologyEx(preto, cv2.MORPH_OPEN, np.ones((1, 60), np.uint8))
              | cv2.morphologyEx(preto, cv2.MORPH_OPEN, np.ones((60, 1), np.uint8)))
    cv2.imwrite(str(arq), 255 - (preto & ~cv2.dilate(linhas, np.ones((3, 3), np.uint8))))


def ocr_paginas(pdf):
    with tempfile.TemporaryDirectory() as tmp:
        arq = pathlib.Path(tmp) / "b.pdf"
        arq.write_bytes(pdf)
        subprocess.run(["pdftoppm", "-r", "250", "-gray", "-png", str(arq), tmp + "/p"], check=True)
        for p in sorted(pathlib.Path(tmp).glob("p*.png")):
            tirar_linhas(p)
            yield subprocess.run(["tesseract", str(p), "-", "-l", "por", "--psm", "6"],
                                 capture_output=True, text=True, check=True).stdout


def ler_voto(linha):
    fim = sem_acento(linha)
    fim = re.sub(r"\d\d:\d\d(:\d\d)?", " ", fim)
    for rx, v in ((r"\bNAO VOTA\b", "NAOVOTA"), (r"\bAUSENTE\b", "AUS"), (r"\bABST\w*", "ABST"),
                  (r"\bSIM\b|\bS[I1l']M\b", "SIM"), (r"\bNAO\b", "NAO")):
        if re.search(rx, fim):
            return v
    return None


def ler_pagina(texto):
    """Uma votação por página. Devolve None se a soma dos votos não fechar com o total impresso."""
    t = sem_acento(texto)
    votos = {}
    for linha in t.split("\n"):
        for vid, nome in sorted(NOMES.items(), key=lambda kv: -len(kv[1])):
            if linha.strip().startswith(nome):
                v = ler_voto(linha.strip()[len(nome):])
                if v:
                    votos[vid] = v
                break
    # na linha dos totais o zero costuma sair como "O)", "(0)" ou "[O]"
    linha = next((x for x in t.split("\n") if x.strip().startswith("AUSENTES")), "")
    linha = re.sub(r"[\[(]?\b[O0]\b[\])]?|\(\)", " 0 ", linha.replace("O)", " 0 ").replace("(O", " 0 "))
    tot = re.search(r"AUSENTES\s*:\s*\d+\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)", re.sub(r"\s+", " ", linha))
    if not tot or len(votos) < 12:
        return None
    sim, nao, abst, _ = map(int, tot.groups())
    c = collections.Counter(votos.values())
    if (c["SIM"], c["NAO"], c["ABST"]) != (sim, nao, abst):
        return None
    ementa = re.search(r"EMENTA\s*:\s*(.*?)\n\s*\n", texto, re.S)
    res = "APROVADO" if re.search(r"\bAPROVADO\b", t) else "REJEITADO" if re.search(r"\bREJEITADO\b", t) else None
    return {"e": " ".join(ementa.group(1).split()) if ementa else "", "res": res, "v": votos,
            "s": sim, "n": nao, "ab": abst}


def projeto_do_nome(url):
    m = re.search(r"Boletim-(PL[A-Z]*|PDL|PR|PELOM)-(?:n[oº]-)?(\d+)\.(\d{4})", url)
    return f"{m.group(1)} nº {int(m.group(2))}/{m.group(3)}" if m else "Projeto (número não lido)"


def atualizar_votos(d):
    conhecidos = {x["pdf"] for x in d["votacoes"]}
    corte = max(x["d"] for x in d["votacoes"])
    novas = []
    for m in midias("Boletim", corte):
        url = urllib.parse.unquote(m["source_url"])
        x = re.search(r"-(?:SO|SE)-(\d\d)\.(\d\d)\.(\d{4})-Boletim", url)
        if not x or url in conhecidos:
            continue
        data = f"{x.group(3)}-{x.group(2)}-{x.group(1)}"
        if data <= corte:
            continue
        for i, pagina in enumerate(ocr_paginas(baixar(url)[0])):
            r = ler_pagina(pagina)
            if not r:
                aviso(f"votação de {data}, página {i + 1} de {url.rsplit('/', 1)[-1]}: não fechou a conta; ficou de fora")
                continue
            novas.append({"d": data, "p": projeto_do_nome(url), "e": r["e"], "res": r["res"], "s": r["s"],
                          "n": r["n"], "ab": r["ab"], "nao": [k for k, v in r["v"].items() if v == "NAO"],
                          "abst": [k for k, v in r["v"].items() if v == "ABST"], "pdf": url, "v": r["v"]})
    for x in novas:
        maioria = "SIM" if x["s"] >= x["n"] else "NAO"
        for v in d["vereadores"]:
            voto = x["v"].get(v["id"])
            if voto is None:  # fora da lista: licenciado, com suplente na cadeira; não é falta
                continue
            if voto == "NAOVOTA":
                v["nv"] += 1
                continue
            v["votos"][voto] += 1
            if voto in ("SIM", "NAO"):
                v["maioria"][1] += 1
                v["maioria"][0] += voto == maioria
        sup = x["v"].get("rafael")
        if sup in ("SIM", "NAO", "ABST"):
            d["suplente"]["votos"][sup] += 1
            d["suplente"]["n"] += 1
    d["votacoes"] = sorted(novas, key=lambda x: x["d"], reverse=True) + d["votacoes"]
    if novas:
        print(f"votações novas: {len(novas)}")


# ---------------- despesas ----------------

CAMPOS = ["atend", "tel", "mono", "monoR", "col", "colR", "dia", "mat", "man", "lit", "gas"]
_R = r"\s+R\$\s*([\d.,]+)"
_N = r"\s+([\d.,]+)"
LINHA = re.compile(_N + _R + _N + _R + _N + _R + _R + _R + _R + _N + _R + r"\s*$")
PADROES = {"condutores": "CONDUTORES", "paulinho": "ESPORTE", "hernani": "HERNANI",
           **{k: v.split()[0] for k, v in NOMES.items() if k not in ("paulinho", "condutores")}}


def numero(s, inteiro=False):
    """O painel mistura vírgula e ponto como separador decimal."""
    if inteiro:
        return int(re.sub(r"\D", "", s))
    m = re.match(r"^(.*?)[.,](\d{1,3})$", s)
    if not m:
        return float(re.sub(r"\D", "", s))
    return float(re.sub(r"\D", "", m.group(1)) or 0) + int(m.group(2)) / 10 ** len(m.group(2))


def ler_painel(ano, mes):
    """{id: {coluna: texto}} de um mês, pelo PDF do painel; {} se o painel não tiver o mês."""
    pdf = baixar(PAINEL + "?" + urllib.parse.urlencode({":showVizHome": "no", "Ano": ano, "Mês": MESES[mes - 1]}))[0]
    t = subprocess.run(["pdftotext", "-layout", "-", "-"], input=pdf, capture_output=True, check=True).stdout.decode()
    topo = t.split("Vereador(a)")[0]
    if str(ano) not in topo or MESES[mes - 1] not in topo:
        return {}
    texto = [x for x in t.split("\n") if x.strip()]
    achadas = [(i, LINHA.search(x)) for i, x in enumerate(texto)]
    achadas = [(i, m) for i, m in achadas if m]
    linhas = {}
    for i, m in achadas:
        nome = texto[i][:m.start()].strip()
        if not nome:  # nome quebrado em duas linhas, uma acima e outra abaixo dos números
            nome = " ".join(texto[j].strip() for j in (i - 1, i + 1) if 0 <= j < len(texto) and not LINHA.search(texto[j]))
        nome = sem_acento(nome)
        vid = next((k for k, p in PADROES.items() if p in nome), None)
        if vid:
            linhas[vid] = dict(zip(CAMPOS, m.groups()))
    return linhas


def conferir_linha(c):
    """Converte e confere uma linha. Devolve (valores, observação) ou (None, motivo)."""
    x = {k: numero(c[k], k in ("atend", "mono", "col")) for k in CAMPOS}
    if abs(x["monoR"] - x["mono"] * 0.10) > 0.02:
        return None, f"impressão mono não confere ({x['mono']} x R$ 0,10 ≠ {x['monoR']})"
    if abs(x["colR"] - x["col"] * 1.14) > 0.02:
        return None, f"impressão colorida não confere ({x['col']} x R$ 1,14 ≠ {x['colR']})"
    obs = None
    if (x["lit"] == 0) != (x["gas"] == 0) or (x["lit"] and not 3 <= x["gas"] / x["lit"] <= 15):
        br = lambda n: f"{n:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")
        obs = (f"combustível de R$ {br(x['gas'])} no painel é incompatível com {br(x['lit'])} litros; "
               "ficou fora da soma")
        x["gas"] = 0.0
    x["total"] = round(sum(x[k] for k in ("tel", "monoR", "colR", "dia", "mat", "man", "gas")), 2)
    return x, obs


def atualizar_despesas(d):
    hoje = datetime.date.today()
    ano, mes = 2025, 10
    obs = {}
    while (ano, mes) <= (hoje.year, hoje.month):
        chave = f"{ano}-{mes:02d}"
        linhas = ler_painel(ano, mes)
        publicado = chave in d["despesas"]["daniel"]
        lidas = {}
        for vid, c in linhas.items():
            if vid not in d["despesas"] and vid != "hernani":
                continue
            x, o = conferir_linha(c)
            if x is None:
                if not publicado:
                    aviso(f"despesa {chave} de {vid}: {o}")
                continue
            if vid != "hernani":
                lidas[vid] = x
                if o:
                    obs[(chave, vid)] = o
        completo = all(v["id"] in lidas for v in d["vereadores"])
        vazio = not lidas or sum(x["total"] for x in lidas.values()) == 0
        if not vazio and (completo or publicado):
            for vid, x in lidas.items():
                antes = d["despesas"][vid].get(chave)
                if antes and abs(antes["total"] - x["total"]) > 0.02:
                    print(f"despesa revisada {chave} {vid}: {antes['total']} -> {x['total']}")
                d["despesas"][vid][chave] = x
        elif not publicado and not vazio:
            aviso(f"despesas de {chave} incompletas ({len(lidas)} de {len(d['vereadores'])}); mês ficou de fora")
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    d["obs_despesas"] = [{"mes": m, "id": v, "texto": t} for (m, v), t in sorted(obs.items())]
    for o in d["obs_despesas"]:
        aviso(f"{o['mes']} {o['id']}: {o['texto']}")
    for v in d["vereadores"]:
        meses = d["despesas"][v["id"]]
        v["desp"] = {"total": round(sum(m["total"] for m in meses.values()), 2),
                     "atend": sum(m["atend"] for m in meses.values()), "meses": len(meses)}


# ---------------- principal ----------------

def main():
    pagina = PAGINA.read_text(encoding="utf-8")
    d = json.loads(BLOCO.search(pagina).group(2))
    antes = json.dumps(d, ensure_ascii=False, sort_keys=True)
    falhas = 0
    for nome, etapa in (("sessões", atualizar_sessoes), ("votos", atualizar_votos), ("despesas", atualizar_despesas)):
        copia = json.dumps(d)
        try:
            etapa(d)
        except Exception as e:  # uma fonte fora do ar não derruba as outras
            d.clear()
            d.update(json.loads(copia))
            falhas += 1
            aviso(f"etapa {nome} falhou, mantida a versão anterior: {e}")
    if json.dumps(d, ensure_ascii=False, sort_keys=True) == antes:
        print("sem novidade")
    else:
        d["gerado"] = datetime.date.today().isoformat()
        d["ate"] = max([d["ate"]] + [s["d"] for s in d["sessoes"]])
        conferir(json.loads(antes), d)
        novo = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        PAGINA.write_text(BLOCO.sub(lambda m: m.group(1) + novo + m.group(3), pagina), encoding="utf-8")
        print("página atualizada")
    return 1 if falhas else 0


def conferir(velho, novo):
    """Porta de segurança: se algo encolheu, não grava."""
    assert len(novo["vereadores"]) == 13, "número de vereadores mudou"
    assert len(novo["sessoes"]) >= len(velho["sessoes"]), "sessões sumiram"
    assert len(novo["votacoes"]) >= len(velho["votacoes"]), "votações sumiram"
    assert len(novo["sessoes"]) <= len(velho["sessoes"]) + 15, "sessões demais de uma vez"
    for a, b in zip(velho["vereadores"], novo["vereadores"]):
        assert all(b["props"][k] >= a["props"][k] for k in a["props"]), "pedidos diminuíram: " + a["nome"]
        assert b["desp"]["meses"] >= a["desp"]["meses"], "meses de despesa sumiram: " + a["nome"]
    for vid, meses in novo["despesas"].items():
        assert all(0 <= m["total"] < 15000 for m in meses.values()), "despesa fora do razoável: " + vid


if __name__ == "__main__":
    sys.exit(main())
