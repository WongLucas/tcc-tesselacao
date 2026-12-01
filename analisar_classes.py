"""
Análise das rodadas do SA nas classes de grafos (gerar_classes.py), com a métrica de descida.

Estrutura de pastas:  <raiz>/<classe>/<configuração>/seed_<s>/execucoes.csv
Uso:
  python3 analisar_classes.py --referencia dados_classes/referencia.csv \
      --rodadas resultados_classes/*/*/seed_*/execucoes.csv

Para cada (classe, configuração, n), sobre todas as execuções (todas as sementes):
- início ótimo:  % com k_inicial = is(G) (a coloração gulosa já é ótima; o SA não precisa andar);
- T_SA = is:     % com ótimo provado (inclui o início ótimo);
- nas demais execuções (k_inicial > is(G)), a descida:
    descida  = k_inicial - T_SA                       (tesselações eliminadas pelo SA)
    fração   = (k_inicial - T_SA) / (k_inicial - is)  (parte da distância até is(G) percorrida;
                                                       1 = chegou a is, 0 = não saiu do lugar)
- T_SA = T:      % de acerto do T(G) de referência (só bipartidos e threshold);
- tempo médio por execução.
Só leitura.
"""

import argparse
import csv
import os
import statistics
from collections import defaultdict


def ler_referencia(caminho):
    ref = {}
    if caminho and os.path.exists(caminho):
        with open(caminho, newline="", encoding="utf-8") as f:
            for ln in csv.DictReader(f):
                ref[ln["graph6"]] = int(ln["T"])
    return ref


def main(argv=None):
    ap = argparse.ArgumentParser(description="Análise do SA nas classes, com métrica de descida")
    ap.add_argument("--referencia", default="dados_classes/referencia.csv")
    ap.add_argument("--rodadas", nargs="+", required=True)
    args = ap.parse_args(argv)
    ref = ler_referencia(args.referencia)

    grupos = defaultdict(list)
    for c in args.rodadas:
        partes = os.path.normpath(os.path.abspath(c)).split(os.sep)
        classe, config = partes[-4], partes[-3]
        entradas = os.path.join(os.path.dirname(c), "entradas.txt")
        n_de = {}
        if os.path.exists(entradas):
            for arq in open(entradas, encoding="utf-8").read().split():
                with open(arq, newline="", encoding="utf-8") as f:
                    for ln in csv.DictReader(f):
                        n_de[ln["graph6"]] = int(ln["n"])
        with open(c, newline="", encoding="utf-8") as f:
            for ln in csv.DictReader(f):
                n = n_de.get(ln["graph6"], "?")
                grupos[(classe, config, n)].append(ln)

    cab = ["classe", "configuração", "n", "execuções", "início ótimo", "T_SA = is",
           "distância média", "descida média", "fração média", "com T", "T_SA = T", "tempo/exec (s)"]
    linhas = []
    for (classe, config, n) in sorted(grupos, key=lambda k: (k[0], k[1], str(k[2]).zfill(4))):
        rs = grupos[(classe, config, n)]
        e = len(rs)
        ini_ot = sum(int(r["k_inicial"]) == int(r["is"]) for r in rs)
        prov = sum(int(r["T_SA"]) == int(r["is"]) for r in rs)
        resto = [r for r in rs if int(r["k_inicial"]) > int(r["is"])]
        dist = [int(r["k_inicial"]) - int(r["is"]) for r in resto]
        desc = [int(r["k_inicial"]) - int(r["T_SA"]) for r in resto]
        frac = [d / t for d, t in zip(desc, dist)]
        com_ref = [r for r in rs if r["graph6"] in ref]
        acerto = (f"{100.0 * sum(int(r['T_SA']) == ref[r['graph6']] for r in com_ref) / len(com_ref):.2f}%"
                  if com_ref else "-")
        linhas.append([classe, config, n, e, f"{100.0 * ini_ot / e:.1f}%", f"{100.0 * prov / e:.1f}%",
                       f"{statistics.mean(dist):.2f}" if dist else "-",
                       f"{statistics.mean(desc):.2f}" if desc else "-",
                       f"{statistics.mean(frac):.3f}" if frac else "-",
                       f"{100.0 * len(com_ref) / e:.0f}%", acerto, f"{statistics.mean(float(r['tempo_cpu_s']) for r in rs):.3f}"])
    larg = [max(len(str(x)) for x in col) for col in zip(cab, *linhas)]
    for i, ln in enumerate([cab] + linhas):
        print("  ".join(str(c).ljust(larg[j]) if j < 2 else str(c).rjust(larg[j])
                        for j, c in enumerate(ln)))
        if i == 0:
            print("  ".join("-" * w for w in larg))
    print("\ninício ótimo    = % de execuções em que a coloração gulosa já usa is(G) tesselações")
    print("distância média = k_inicial - is(G), nas execuções sem início ótimo")
    print("descida média   = k_inicial - T_SA, nas mesmas execuções")
    print("fração média    = descida / distância (1 = chegou a is(G), 0 = não saiu do lugar)")
    print("com T           = % de execuções em grafos com T(G) de referência; T_SA = T é medido só nelas")


if __name__ == "__main__":
    main()
