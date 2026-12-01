"""
Resumo das rodadas com várias sementes: para cada conjunto de grafos e configuração, média,
desvio, mínimo e máximo (entre as sementes) da porcentagem de execuções com T_SA = T(G).

Estrutura de pastas esperada:  <raiz>/<conjunto>/<configuração>/seed_<s>/execucoes.csv
  ex.: resultados_grade_seeds/n9/T0_1_alpha_0.95/seed_2/execucoes.csv

Uso:
  python3 resumo_seeds.py --exato resultados_exato_n1a8/exato.csv resultados_exato_n9/exato.csv \
      --rodadas resultados_grade_seeds/*/*/seed_*/execucoes.csv
Só leitura. Cada execução é ligada ao T(G) exato pelo graph6.
"""

import argparse
import csv
import os
import statistics
import sys
from collections import defaultdict


def ler_exato(caminhos):
    exato = {}
    for c in caminhos:
        with open(c, newline="", encoding="utf-8") as f:
            for ln in csv.DictReader(f):
                exato[ln["graph6"]] = (int(ln["is"]), int(ln["T"]))
    return exato


def avaliar(caminho, exato):
    execs = acertos = reais = aparentes = abaixo = sem = 0
    tempos = []
    with open(caminho, newline="", encoding="utf-8") as f:
        for ln in csv.DictReader(f):
            if ln["graph6"] not in exato:
                sem += 1
                continue
            is_, T = exato[ln["graph6"]]
            t = int(ln["T_SA"])
            execs += 1
            acertos += t == T
            abaixo += t < T
            aparentes += t > is_
            reais += t > T
            tempos.append(float(ln["tempo_cpu_s"]))
    return {"execs": execs, "acerto": 100.0 * acertos / execs if execs else 0.0,
            "erros": execs - acertos, "aparentes": aparentes, "reais": reais,
            "tempo": statistics.mean(tempos) if tempos else 0.0, "abaixo": abaixo, "sem": sem}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Resumo das rodadas com várias sementes")
    ap.add_argument("--exato", nargs="+", required=True)
    ap.add_argument("--rodadas", nargs="+", required=True)
    args = ap.parse_args(argv)
    exato = ler_exato(args.exato)

    grupos = defaultdict(list)
    problemas = []
    for c in args.rodadas:
        partes = os.path.normpath(os.path.abspath(c)).split(os.sep)
        conjunto, config, semente = partes[-4], partes[-3], partes[-2]
        r = avaliar(c, exato)
        if r["abaixo"] or r["sem"]:
            problemas.append(f"{conjunto}/{config}/{semente}: {r['abaixo']} com T_SA < T, "
                             f"{r['sem']} sem T exato")
        grupos[(conjunto, config)].append(r)

    cab = ["conjunto", "configuração", "sementes", "grafos", "T_SA=T média", "desvio",
           "mín", "máx", "erros médios", "falsas falhas (is)", "tempo/exec (s)"]
    linhas = []
    for (conj, cfg) in sorted(grupos, key=lambda k: (k[0], -statistics.mean(
            r["acerto"] for r in grupos[k]))):
        rs = grupos[(conj, cfg)]
        ac = [r["acerto"] for r in rs]
        falsas = [100.0 * (r["aparentes"] - r["reais"]) / r["aparentes"]
                  for r in rs if r["aparentes"]]
        linhas.append([conj, cfg, len(rs), f"{rs[0]['execs']:,}".replace(",", "."),
                       f"{statistics.mean(ac):.3f}%",
                       f"{statistics.stdev(ac):.3f}" if len(ac) > 1 else "-",
                       f"{min(ac):.3f}%", f"{max(ac):.3f}%",
                       f"{statistics.mean(r['erros'] for r in rs):.1f}",
                       f"{statistics.mean(falsas):.2f}%" if falsas else "-",
                       f"{statistics.mean(r['tempo'] for r in rs):.4f}"])
    larg = [max(len(str(x)) for x in col) for col in zip(cab, *linhas)]
    for i, ln in enumerate([cab] + linhas):
        print("  ".join(str(c).ljust(larg[j]) if j < 2 else str(c).rjust(larg[j])
                        for j, c in enumerate(ln)))
        if i == 0:
            print("  ".join("-" * w for w in larg))
    print("\nfalsas falhas (is) = entre as execuções com T_SA > is(G), % em que T_SA = T(G)")
    for p in problemas:
        print("ATENÇÃO " + p, file=sys.stderr)
    sys.exit(1 if problemas else 0)


if __name__ == "__main__":
    main()
