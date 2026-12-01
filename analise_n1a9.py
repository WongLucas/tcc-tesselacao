"""
Análise conjunta das rodadas da grade nos grafos com 1 <= n <= 9 (n1a8 + n9 juntos).

Para cada configuração e cada semente que existe nos DOIS conjuntos (n1a8 e n9), junta as
execuções dos dois conjuntos e compara T_SA com o T(G) exato (ligado pelo graph6).

Imprime:
  1) por configuração: acerto médio em todos os grafos (média entre as sementes comuns),
     desvio, erros médios, e como os erros se dividem entre grafos bem tesseláveis (T = is)
     e não bem tesseláveis (T > is); falhas aparentes (T_SA > is) e % de falsas;
  2) erros médios por n, para cada configuração.

Uso:
  python3 analise_n1a9.py --exato <exato n1a8> <exato n9> --raiz resultados_grade_seeds
Estrutura esperada: <raiz>/<conjunto>/<configuração>/seed_<s>/execucoes.csv
Só leitura.
"""

import argparse
import csv
import glob
import os
import statistics
from collections import defaultdict


def ler_exato(caminhos):
    exato = {}
    for c in caminhos:
        with open(c, newline="", encoding="utf-8") as f:
            for ln in csv.DictReader(f):
                exato[ln["graph6"]] = (int(ln["n"]), int(ln["is"]), int(ln["T"]))
    return exato


def avaliar(caminhos, exato):
    """Junta as execuções dos arquivos (uma semente, todos os conjuntos)."""
    r = {"execs": 0, "erros": 0, "erros_bem": 0, "erros_nao_bem": 0, "aparentes": 0,
         "falsas": 0, "por_n": defaultdict(int), "grafos_n": defaultdict(int), "sem": 0}
    for c in caminhos:
        with open(c, newline="", encoding="utf-8") as f:
            for ln in csv.DictReader(f):
                if ln["graph6"] not in exato:
                    r["sem"] += 1
                    continue
                n, is_, T = exato[ln["graph6"]]
                t = int(ln["T_SA"])
                r["execs"] += 1
                r["grafos_n"][n] += 1
                if t != T:
                    r["erros"] += 1
                    r["por_n"][n] += 1
                    r["erros_bem" if T == is_ else "erros_nao_bem"] += 1
                if t > is_:
                    r["aparentes"] += 1
                    r["falsas"] += t == T
    return r


def tabela(cab, linhas):
    larg = [max(len(str(x)) for x in col) for col in zip(cab, *linhas)]
    print("  ".join(str(c).ljust(w) for c, w in zip(cab, larg)))
    print("  ".join("-" * w for w in larg))
    for ln in linhas:
        print("  ".join(str(c).rjust(w) if i else str(c).ljust(w)
                        for i, (c, w) in enumerate(zip(ln, larg))))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Análise conjunta n = 1..9 da grade com sementes")
    ap.add_argument("--exato", nargs="+", required=True)
    ap.add_argument("--raiz", default="resultados_grade_seeds")
    args = ap.parse_args(argv)
    exato = ler_exato(args.exato)

    # arquivos[config][semente] = [execucoes.csv de cada conjunto]
    arquivos = defaultdict(lambda: defaultdict(list))
    conjuntos_de = defaultdict(lambda: defaultdict(set))
    for c in glob.glob(os.path.join(args.raiz, "*", "*", "seed_*", "execucoes.csv")):
        partes = os.path.normpath(c).split(os.sep)
        conjunto, config, semente = partes[-4], partes[-3], partes[-2]
        arquivos[config][semente].append(c)
        conjuntos_de[config][semente].add(conjunto)
    if not arquivos:
        raise SystemExit(f"nenhum execucoes.csv em {args.raiz}/*/*/seed_*/")
    todos_conj = set().union(*(s for d in conjuntos_de.values() for s in d.values()))

    res = {}
    for config, por_sem in arquivos.items():
        comuns = sorted(s for s in por_sem if conjuntos_de[config][s] == todos_conj)
        if comuns:
            res[config] = (comuns, [avaliar(por_sem[s], exato) for s in comuns])

    print(f"Conjuntos juntados: {', '.join(sorted(todos_conj))}")
    sem = sum(r["sem"] for _, rs in res.values() for r in rs)
    if sem:
        print(f"AVISO: {sem} execuções sem T exato (graph6 não encontrado nos arquivos --exato)")

    def media(rs, chave):
        return statistics.mean(r[chave] for r in rs)

    ordem = sorted(res, key=lambda k: media(res[k][1], "erros"))
    print("\n1) Todos os grafos com 1 <= n <= 9, por configuração")
    linhas = []
    for cfg in ordem:
        comuns, rs = res[cfg]
        ac = [100.0 * (1 - r["erros"] / r["execs"]) for r in rs]
        ap_ = media(rs, "aparentes")
        linhas.append([cfg, len(comuns), rs[0]["execs"],
                       f"{statistics.mean(ac):.3f}%",
                       f"{statistics.stdev(ac):.3f}" if len(ac) > 1 else "-",
                       f"{media(rs, 'erros'):.1f}", f"{media(rs, 'erros_bem'):.1f}",
                       f"{media(rs, 'erros_nao_bem'):.1f}", f"{ap_:.1f}",
                       f"{100.0 * media(rs, 'falsas') / ap_:.2f}%" if ap_ else "-"])
    tabela(["configuração", "sementes", "grafos", "T_SA=T", "desvio", "erros",
            "erros (T=is)", "erros (T>is)", "aparentes", "% falsas"], linhas)

    print("\n2) Erros médios por n (média entre as sementes comuns)")
    ns = sorted({n for _, rs in res.values() for r in rs for n in r["grafos_n"]})
    linhas = []
    for cfg in ordem:
        rs = res[cfg][1]
        linhas.append([cfg] + [f"{statistics.mean(r['por_n'][n] for r in rs):.1f}" for n in ns])
    tabela(["configuração"] + [f"n={n}" for n in ns], linhas)

    print("\nerros (T=is)  = erros em grafos bem tesseláveis; erros (T>is) = nos demais")
    print("aparentes     = execuções com T_SA > is(G); % falsas = parte delas com T_SA = T(G)")


if __name__ == "__main__":
    main()
