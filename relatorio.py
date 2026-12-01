"""
Relatório dos experimentos (para o orientador), impresso no terminal.

Uso (de dentro de sa_tesselacao):
  python3 relatorio.py --exato resultados_exato_n1a8/exato.csv resultados_exato_n9/exato.csv \
      --rodadas resultados_grade_n1a8/*/execucoes.csv resultados_n9/*/execucoes.csv
  (para guardar num arquivo:  ... | tee relatorio.txt)

Partes:
 1. T(G) e is(G) exatos (exato.py): grafos por n e T(G); bem-tesseláveis por n; is(G) x T(G).
 2. Rodadas do SA (uma pasta por configuração): acerto em relação ao T(G) exato e tempo.
 3. O que aconteceria se só tivéssemos is(G) como referência: execuções com T_SA > is(G)
    pareceriam falhas; entre elas, as com T_SA = T(G) são ótimas (o grafo não é bem
    tesselável) e só as com T_SA > T(G) são erros reais do SA.

Cada execução é ligada ao T(G) exato pelo graph6. Só leitura: não altera nenhum arquivo.
"""

import argparse
import csv
import os
import statistics
import sys
from collections import Counter


def ler_exato(caminhos):
    exato = {}
    for c in caminhos:
        with open(c, newline="", encoding="utf-8") as f:
            for ln in csv.DictReader(f):
                exato[ln["graph6"]] = (int(ln["n"]), int(ln["is"]), int(ln["T"]))
    return exato


def tabela(cabecalho, linhas):
    """Imprime uma tabela alinhada (primeira coluna à esquerda, demais à direita)."""
    linhas = [[str(x) for x in ln] for ln in linhas]
    larg = [max(len(str(c)) for c in col) for col in zip(cabecalho, *linhas)]
    def fmt(ln):
        return "  ".join(c.ljust(larg[0]) if i == 0 else c.rjust(larg[i]) for i, c in enumerate(ln))
    print(fmt(cabecalho))
    print("  ".join("-" * w for w in larg))
    for ln in linhas:
        print(fmt(ln))
    print()


def pct(a, b):
    return f"{100.0 * a / b:.2f}%" if b else "-"


def num(x):
    return f"{x:,}".replace(",", ".")


# ------------------------------------------------------------------ parte 1

def parte1(exato):
    print("=" * 78)
    print("1. T(G) E is(G) EXATOS (busca exaustiva)")
    print("=" * 78 + "\n")
    ns = sorted({v[0] for v in exato.values()})
    Ts = sorted({v[2] for v in exato.values()})
    iss = sorted({v[1] for v in exato.values()})
    por_nT = Counter((n, T) for n, _, T in exato.values())
    por_n = Counter(n for n, _, _ in exato.values())

    print("1a. Número de grafos conexos por n e T(G)\n")
    linhas = [[n] + [num(por_nT[(n, T)]) if por_nT[(n, T)] else "-" for T in Ts] + [num(por_n[n])]
              for n in ns]
    linhas.append(["total"] + [num(sum(por_nT[(n, T)] for n in ns)) for T in Ts]
                  + [num(len(exato))])
    tabela(["n"] + [f"T={T}" for T in Ts] + ["total"], linhas)

    print("1b. Grafos bem-tesseláveis (T(G) = is(G)) por n\n")
    difs = sorted({T - i for _, i, T in exato.values()})
    por_nd = Counter((n, T - i) for n, i, T in exato.values())
    linhas = []
    for n in ns:
        linhas.append([n, num(por_n[n]), num(por_nd[(n, 0)]), pct(por_nd[(n, 0)], por_n[n])]
                      + [num(por_nd[(n, d)]) if por_nd[(n, d)] else "-" for d in difs if d > 0])
    tot_d = Counter(T - i for _, i, T in exato.values())
    linhas.append(["total", num(len(exato)), num(tot_d[0]), pct(tot_d[0], len(exato))]
                  + [num(tot_d[d]) for d in difs if d > 0])
    tabela(["n", "grafos", "T = is", "%"] + [f"T = is+{d}" for d in difs if d > 0], linhas)

    print("1c. is(G) x T(G) (todos os n)\n")
    por_iT = Counter((i, T) for _, i, T in exato.values())
    linhas = [[i] + [num(por_iT[(i, T)]) if por_iT[(i, T)] else "-" for T in Ts]
              + [num(sum(por_iT[(i, T)] for T in Ts))] for i in iss]
    tabela(["is"] + [f"T={T}" for T in Ts] + ["total"], linhas)


# ------------------------------------------------------------------ partes 2 e 3

def rotulo(caminho):
    partes = os.path.normpath(os.path.abspath(caminho)).split(os.sep)
    return "/".join(partes[-3:-1])          # ex.: resultados_grade_n1a8/T0_1_alpha_0.95


def avaliar(caminho, exato):
    r = {"rodada": rotulo(caminho), "execs": 0, "acertos": 0, "soma_dif": 0, "tempos": [],
         "ns": set(), "sem_exato": 0, "abaixo": 0,
         "aparentes": 0, "falsos": 0, "reais": 0, "reais_T_maior_is": 0}
    with open(caminho, newline="", encoding="utf-8") as f:
        for ln in csv.DictReader(f):
            if ln["graph6"] not in exato:
                r["sem_exato"] += 1
                continue
            n, is_, T = exato[ln["graph6"]]
            t_sa = int(ln["T_SA"])
            r["execs"] += 1
            r["ns"].add(n)
            r["acertos"] += t_sa == T
            r["soma_dif"] += t_sa - T
            r["abaixo"] += t_sa < T
            r["tempos"].append(float(ln["tempo_cpu_s"]))
            if t_sa > is_:                  # pareceria falha se só soubéssemos is(G)
                r["aparentes"] += 1
                if t_sa == T:
                    r["falsos"] += 1        # ótimo; o grafo é que não é bem tesselável
                else:
                    r["reais"] += 1
                    r["reais_T_maior_is"] += T > is_
    return r


def faixa(ns):
    return f"{min(ns)}-{max(ns)}" if len(ns) > 1 else (str(min(ns)) if ns else "-")


def partes_2_e_3(rodadas):
    print("=" * 78)
    print("2. SA: ACERTO EM RELAÇÃO AO T(G) EXATO")
    print("=" * 78 + "\n")
    linhas = []
    for r in sorted(rodadas, key=lambda r: (r["rodada"].split("/")[0],
                                             -r["acertos"] / max(r["execs"], 1))):
        e = r["execs"]
        linhas.append([r["rodada"], faixa(r["ns"]), num(e), pct(r["acertos"], e),
                       num(e - r["acertos"]), f"{r['soma_dif'] / e:.4f}" if e else "-",
                       f"{statistics.mean(r['tempos']):.4f}" if e else "-",
                       f"{sum(r['tempos']):.0f}"])
    tabela(["rodada", "n", "execuções", "T_SA = T", "erros", "média T_SA-T",
            "tempo/exec (s)", "CPU (s)"], linhas)

    print("=" * 78)
    print("3. SE A REFERÊNCIA FOSSE SÓ is(G): FALHAS APARENTES x ERROS REAIS")
    print("=" * 78)
    print("   aparentes = execuções com T_SA > is(G)")
    print("   falsas    = aparentes com T_SA = T(G): resultado ótimo, mas T(G) > is(G)")
    print("   reais     = T_SA > T(G): o SA não achou o ótimo\n")
    linhas = []
    for r in sorted(rodadas, key=lambda r: r["rodada"]):
        linhas.append([r["rodada"], faixa(r["ns"]), num(r["aparentes"]), num(r["falsos"]),
                       num(r["reais"]), pct(r["falsos"], r["aparentes"])])
    tabela(["rodada", "n", "aparentes", "falsas", "reais", "% falsas"], linhas)

    problemas = [r for r in rodadas if r["abaixo"] or r["sem_exato"]]
    for r in problemas:
        print(f"ATENÇÃO {r['rodada']}: {r['abaixo']} execuções com T_SA < T(G); "
              f"{r['sem_exato']} execuções sem T(G) exato correspondente", file=sys.stderr)
    return not problemas


def main(argv=None):
    ap = argparse.ArgumentParser(description="Relatório dos experimentos")
    ap.add_argument("--exato", nargs="+", required=True, help="exato.csv de exato.py")
    ap.add_argument("--rodadas", nargs="*", default=[], help="execucoes.csv de cada rodada do SA")
    args = ap.parse_args(argv)

    exato = ler_exato(args.exato)
    parte1(exato)
    ok = True
    if args.rodadas:
        ok = partes_2_e_3([avaliar(c, exato) for c in args.rodadas])
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()