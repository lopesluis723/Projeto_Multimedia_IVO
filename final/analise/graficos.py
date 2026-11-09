#!/usr/bin/env python3
# graficos.py - graficos de um teste, a partir dos CSV que os nos escrevem na pasta logs/
#
# Uso (na VM, FORA do CORE, dentro da pasta final/):
#   python3 analise/graficos.py O7                 -> analise/O7.png (todo o registo do cliente O7)
#   python3 analise/graficos.py O7 --ultimos 120   -> so os ultimos 120 s
#   python3 analise/graficos.py O7 --desde 14:06:00 --ate 14:08:00
# Precisa do matplotlib:  sudo apt install python3-matplotlib
#
# Desenha, para um cliente:
#   1) o custo medido ate cada servidor (melhor vizinho, ms);
#   2) de que servidor vem cada frame de video recebido;
#   3) frames de video novos por segundo.
# As linhas vermelhas tracejadas sao as marcas (tecla x no no); as cinzentas, as trocas de servidor.

import argparse
import csv
import os
import sys
import time
from collections import defaultdict

PASTA = os.path.dirname(os.path.abspath(__file__))
PASTA_LOGS = os.path.join(os.path.dirname(PASTA), "logs")


def ler(nome):
    if not os.path.exists(nome):
        return []
    with open(nome, newline="") as f:
        return list(csv.DictReader(f))


def para_segundos(texto, referencia):
    """'14:06:00' -> instante (epoch) nesse dia; usa o dia do primeiro registo."""
    h, m, s = (int(x) for x in texto.split(":"))
    dia = time.localtime(referencia)
    return time.mktime((dia.tm_year, dia.tm_mon, dia.tm_mday, h, m, s, 0, 0, -1))


def hora(t):
    return time.strftime("%H:%M:%S", time.localtime(t))


def main():
    p = argparse.ArgumentParser(description="Graficos de um cliente a partir de logs/")
    p.add_argument("cliente", help="id do cliente, ex.: O7")
    p.add_argument("--logs", default=PASTA_LOGS, help="pasta dos CSV (por omissao: ../logs)")
    p.add_argument("--ultimos", type=float, help="so os ultimos N segundos")
    p.add_argument("--desde", help="hora de inicio HH:MM:SS")
    p.add_argument("--ate", help="hora de fim HH:MM:SS")
    p.add_argument("--saida", help="ficheiro PNG (por omissao: analise/<cliente>.png)")
    a = p.parse_args()

    base = os.path.join(a.logs, a.cliente)
    metricas = ler(base + "-metricas.csv")
    rececao = ler(base + "-rececao.csv")
    eventos = ler(base + "-eventos.csv")
    if not (metricas or rececao):
        sys.exit(f"Nao ha registos de {a.cliente} em {a.logs} (o no correu com --cliente?)")

    tempos = [float(r["t"]) for r in metricas + rececao + eventos]
    t_min, t_max = min(tempos), max(tempos)
    if a.ultimos:
        t_min = max(t_min, t_max - a.ultimos)
    if a.desde:
        t_min = para_segundos(a.desde, t_min)
    if a.ate:
        t_max = para_segundos(a.ate, t_min)

    def dentro(r):
        return t_min <= float(r["t"]) <= t_max

    metricas = [r for r in metricas if dentro(r)]
    rececao = [r for r in rececao if dentro(r)]
    eventos = [r for r in eventos if dentro(r)]

    # 1) custo ate cada servidor: em cada medida, o melhor vizinho com medida recente (15 s)
    ultimo_por_vizinho = defaultdict(dict)       # servidor -> vizinho -> (t, custo)
    custo = defaultdict(lambda: ([], []))        # servidor -> (tempos, custos)
    for r in metricas:
        t, s = float(r["t"]), r["servidor"]
        ultimo_por_vizinho[s][r["vizinho"]] = (t, float(r["custo_ms"]))
        validos = [c for (tv, c) in ultimo_por_vizinho[s].values() if t - tv <= 15]
        custo[s][0].append(t - t_min)
        custo[s][1].append(min(validos))

    # 2) e 3) frames novos (como a janela os mostra: descarta repetidos e atrasados)
    frames = defaultdict(lambda: [])             # servidor -> tempos dos frames novos
    ultimo_seq, t_ultimo, maior_pausa = None, None, (0.0, None)
    for r in rececao:
        t, seq, s = float(r["t"]), int(r["seq"]), r["servidor"]
        if ultimo_seq is not None and not (0 < (seq - ultimo_seq) % 65536 < 32768) and t - t_ultimo < 2:
            continue
        if t_ultimo is not None and t - t_ultimo > maior_pausa[0]:
            maior_pausa = (t - t_ultimo, t)
        frames[s].append(t - t_min)
        ultimo_seq, t_ultimo = seq, t

    marcas = [float(e["t"]) - t_min for e in eventos if e["tipo"] == "MARCA"]
    trocas = [(float(e["t"]) - t_min, e["detalhe"]) for e in eventos
              if e["tipo"] == "SERVIDOR" and "->" in e["detalhe"]]

    # ---------- resumo no terminal ----------
    total = sum(len(v) for v in frames.values())
    duracao = t_max - t_min
    print(f"Cliente {a.cliente}: {hora(t_min)} a {hora(t_max)} ({duracao:.0f} s)")
    if total:
        print(f"  frames de video novos: {total} ({total / max(duracao, 1):.1f} por segundo)")
        print(f"  maior pausa entre frames: {maior_pausa[0] * 1000:.0f} ms (as {hora(maior_pausa[1])})")
    for t, d in trocas:
        print(f"  troca de servidor as {hora(t + t_min)}: {d}")
    for t in marcas:
        print(f"  marca (x) as {hora(t + t_min)}")
    for s, (ts, cs) in sorted(custo.items()):
        print(f"  custo ate {s}: min {min(cs):.1f} ms, medio {sum(cs) / len(cs):.1f} ms, max {max(cs):.1f} ms")

    # ---------- graficos ----------
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        sys.exit("Falta o matplotlib:  sudo apt install python3-matplotlib")

    servidores = sorted(set(custo) | set(frames), key=lambda s: (len(s), s))
    cores = {s: c for s, c in zip(servidores, ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd"])}
    fig, (g1, g2, g3) = plt.subplots(3, 1, sharex=True, figsize=(11, 8.5),
                                     gridspec_kw={"height_ratios": [3, 1.2, 2]})
    for s in servidores:
        if s in custo:
            g1.plot(custo[s][0], custo[s][1], "-o", ms=2.5, lw=1.4, color=cores[s], label=f"custo ate {s}")
    g1.set_ylabel("custo (ms)")
    g1.set_title(f"Cliente {a.cliente}: custo medido, servidor ativo e frames recebidos")
    g1.grid(alpha=0.3)
    g1.legend(loc="upper left")

    for i, s in enumerate(servidores):
        if frames.get(s):
            g2.plot(frames[s], [i] * len(frames[s]), "|", ms=10, color=cores[s])
    g2.set_yticks(range(len(servidores)))
    g2.set_yticklabels(servidores)
    g2.set_ylim(-0.6, len(servidores) - 0.4)
    g2.set_ylabel("servidor")
    g2.grid(alpha=0.3, axis="x")

    if total:
        fim = int(duracao) + 1
        base_barras = [0] * fim
        for s in servidores:
            contagem = [0] * fim
            for t in frames.get(s, []):
                if 0 <= int(t) < fim:
                    contagem[int(t)] += 1
            g3.bar(range(fim), contagem, width=1.0, bottom=base_barras, align="edge",
                   color=cores[s], label=f"de {s}")
            base_barras = [b + c for b, c in zip(base_barras, contagem)]
        g3.axhline(20, color="gray", lw=0.8, ls=":")
        g3.legend(loc="lower left")
    g3.set_ylabel("frames por segundo")
    g3.set_xlabel(f"tempo (s) desde as {hora(t_min)}")
    g3.grid(alpha=0.3)

    for g in (g1, g2, g3):
        for t in marcas:
            g.axvline(t, color="red", ls="--", lw=1.2)
        for t, _ in trocas:
            g.axvline(t, color="gray", ls=":", lw=1.2)
    for t in marcas:
        g1.text(t, g1.get_ylim()[1], " marca", color="red", va="top", fontsize=9)
    for t, d in trocas:
        g1.text(t, g1.get_ylim()[1] * 0.92, " " + d.split(" (")[0], color="dimgray", va="top", fontsize=8)

    fig.tight_layout()
    saida = a.saida or os.path.join(PASTA, f"{a.cliente}.png")
    fig.savefig(saida, dpi=120)
    print(f"Grafico guardado em {saida}")


if __name__ == "__main__":
    main()
