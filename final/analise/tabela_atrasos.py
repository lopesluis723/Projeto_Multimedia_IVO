#!/usr/bin/env python3
# tabela_atrasos.py - tabela "atraso esperado vs medido" de cada no ate cada servidor
#
# Uso (na VM, FORA do CORE, dentro da pasta final/, com a underlay de 10 ms):
#   python3 analise/tabela_atrasos.py 3          -> compara com os valores esperados do cenario 3
#   python3 analise/tabela_atrasos.py 1 --md     -> em formato Markdown (para o relatorio)
#
# Le os ficheiros logs/<no>-metricas.csv e usa, para cada no e servidor, a media mais recente
# do melhor vizinho. Os valores esperados sao os da underlay30-10ms (10 ms por ligacao entre
# routers), somados ao longo do caminho do overlay.

import argparse
import csv
import glob
import os

PASTA_LOGS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")

# atraso esperado (ms) de cada no ate (O1 = S1, O12 = S2)
ESPERADO = {
    1: {"O1": (0, 30), "O5": (20, 10), "O7": (40, 30), "O11": (40, 30), "O12": (30, 0)},
    2: {"O1": (0, 30), "O2": (0, 30), "O5": (20, 10), "O6": (20, 30), "O7": (20, 30),
        "O4": (30, 20), "O12": (30, 0)},
    3: {"O1": (0, 30), "O2": (0, 30), "O3": (0, 30), "O4": (20, 50), "O5": (20, 10),
        "O6": (20, 10), "O7": (20, 10), "O8": (20, 10), "O9": (40, 30), "O10": (30, 0),
        "O11": (40, 30), "O12": (30, 0), "O13": (30, 0)},
}


def medido(ficheiro, janela=60):
    """servidor -> media mais recente do melhor vizinho (so medidas dos ultimos `janela` s)."""
    with open(ficheiro, newline="") as f:
        linhas = list(csv.DictReader(f))
    if not linhas:
        return {}
    t_fim = float(linhas[-1]["t"])
    ultimo = {}
    for r in linhas:
        if t_fim - float(r["t"]) <= janela:
            ultimo[(r["servidor"], r["vizinho"])] = float(r["media_ms"])
    melhor = {}
    for (s, _v), media in ultimo.items():
        melhor[s] = min(media, melhor.get(s, float("inf")))
    return melhor


def main():
    p = argparse.ArgumentParser(description="Atraso esperado vs medido (Fase 2)")
    p.add_argument("cenario", type=int, choices=[1, 2, 3])
    p.add_argument("--logs", default=PASTA_LOGS)
    p.add_argument("--md", action="store_true", help="tabela em Markdown")
    a = p.parse_args()

    medidas = {}
    for f in glob.glob(os.path.join(a.logs, "*-metricas.csv")):
        medidas[os.path.basename(f).split("-")[0]] = medido(f)
    esperado = ESPERADO[a.cenario]

    def fmt(v):
        return f"{v:.1f}" if v is not None else "-"

    cab = ["No", "esperado S1", "medido S1", "esperado S2", "medido S2"]
    linhas = []
    for no in sorted(esperado, key=lambda n: int(n[1:])):
        e1, e2 = esperado[no]
        m = medidas.get(no, {})
        m1 = 0.0 if no == "O1" else m.get("O1")
        m2 = 0.0 if no == "O12" else m.get("O12")
        linhas.append([no, str(e1), fmt(m1), str(e2), fmt(m2)])
    if a.md:
        print("| " + " | ".join(cab) + " |")
        print("|" + "---|" * len(cab))
        for l in linhas:
            print("| " + " | ".join(l) + " |")
    else:
        print("  ".join(f"{c:>12}" for c in cab))
        for l in linhas:
            print("  ".join(f"{c:>12}" for c in l))
    print("(ms; '-' = sem medidas desse no. Desvios de 1 a 2 ms sao o processamento em Python.)")


if __name__ == "__main__":
    main()
