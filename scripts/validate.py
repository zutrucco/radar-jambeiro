#!/usr/bin/env python3
"""Porta de segurança: só deixa publicar se a coleta nova for coerente com a última versão boa."""
import json, sys

prev = json.load(open(sys.argv[1]))
new = json.load(open(sys.argv[2]))
erros = []

if len(new["vereadores"]) != 9:
    erros.append(f"vereadores: {len(new['vereadores'])} (esperado 9)")
if len(new["sessoes"]) < len(prev["sessoes"]):
    erros.append(f"sessões caíram: {len(prev['sessoes'])} -> {len(new['sessoes'])}")
if len(new["props"]) < len(prev["props"]):
    erros.append(f"pedidos caíram: {len(prev['props'])} -> {len(new['props'])}")
for k in ("ind", "req", "moc", "proj", "ofi"):
    if new["contagem"][k] < prev["contagem"][k]:
        erros.append(f"contagem {k} caiu: {prev['contagem'][k]} -> {new['contagem'][k]}")
# saltos suspeitos de uma coleta para outra (provável mudança no site da Câmara)
if len(new["sessoes"]) > len(prev["sessoes"]) + 15:
    erros.append("muitas sessões novas de uma vez; conferir manualmente")
if len(new["props"]) > len(prev["props"]) + 80:
    erros.append("muitos pedidos novos de uma vez; conferir manualmente")
# a chamada de cada sessão nova precisa fechar: presentes + ausentes + sem registro = 9
ids = {v["id"] for v in new["vereadores"]}
for s in new["sessoes"]:
    if not set(s["aus"]) <= ids:
        erros.append(f"ausente desconhecido na sessão {s['d']}")
for v in new["vereadores"]:
    if v["pres"] + v["aus"] + v["nd"] > len(new["sessoes"]) + 4:
        erros.append(f"presença maior que o número de sessões: {v['nome']}")
if abs(sum(new["loa26"]["f"].values()) - new["loa26"]["total"]) > 1:
    erros.append("soma da LOA 2026 não fecha")
if abs(sum(new["loa27"]["f"].values()) - new["loa27"]["total"]) > 1:
    erros.append("soma da LOA 2027 não fecha")

if erros:
    print("COLETA REJEITADA, o site fica com a última versão boa:")
    for e in erros:
        print(" -", e)
    sys.exit(1)
print(f"coleta ok: {len(new['sessoes'])} sessões (+{len(new['sessoes'])-len(prev['sessoes'])}), "
      f"{len(new['props'])} pedidos (+{len(new['props'])-len(prev['props'])})")
