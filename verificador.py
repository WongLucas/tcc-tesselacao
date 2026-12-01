"""
Verificador independente das coberturas produzidas pelo SA.

Não importa nada de grafo.py, construtivo.py nem sa.py: tem o próprio decodificador de
graph6 e trabalha com conjuntos de adjacência.

Checa, para cada linha de execucoes.csv:
- cada tesselação é partição de V (tiles não unitários disjuntos; o resto são unitários);
- todo tile é clique em G;
- a união das tesselações cobre todas as arestas;
- nº de tesselações == T_SA e is <= T_SA <= k_inicial;
- k_inicial entre Delta e max(2*Delta - 1, Delta + 1) (coloração gulosa; ou Delta+1 nos
  certificados de exato.py e gerar_reducao.py);
- m, delta, gap e bem_tesselavel coerentes com o grafo.
AVISO (não é violação): T_SA > Delta+1. A cobertura continua válida, mas o SA não chegou ao
limite T(G) <= chi'(G) <= Delta+1 (Abreu et al., TCS 2020; Vizing, 1964).
E, para cada grafo usado, no CSV de entrada:
- (centro_estrela, folhas_estrela) é estrela induzida com is folhas;
- não existe estrela induzida maior (is é de fato o máximo; força bruta).

Uso: python verificador.py resultados/execucoes.csv [--grafos dados/grafos_n9*.csv]
Sem --grafos, usa os CSVs listados em entradas.txt (gravado por executar.py).
"""

import argparse
import csv
import glob
import os
import sys
from itertools import combinations


# ---------------------------------------------------------------- graph6 (independente)

def decodificar_graph6(s):
    """Devolve (n, lista de conjuntos de vizinhos)."""
    s = s.strip()
    if s.startswith(">>graph6<<"):
        s = s[10:]
    dados = [ord(c) - 63 for c in s]
    if any(x < 0 or x > 63 for x in dados):
        raise ValueError("caractere inválido em graph6")
    if dados[0] != 63:
        n, resto = dados[0], dados[1:]
    elif dados[1] != 63:
        n = (dados[1] << 12) | (dados[2] << 6) | dados[3]
        resto = dados[4:]
    else:
        n = 0
        for x in dados[2:8]:
            n = (n << 6) | x
        resto = dados[8:]
    bitstream = []
    for x in resto:
        for b in range(5, -1, -1):
            bitstream.append((x >> b) & 1)
    viz = [set() for _ in range(n)]
    pos = 0
    for j in range(1, n):
        for i in range(j):
            if bitstream[pos]:
                viz[i].add(j)
                viz[j].add(i)
            pos += 1
    return n, viz


def maior_independente(conjunto, viz):
    """Tamanho do maior conjunto independente em 'conjunto' (força bruta por tamanho)."""
    lista = sorted(conjunto)
    for tam in range(len(lista), 0, -1):
        for comb in combinations(lista, tam):
            if all(b not in viz[a] for a, b in combinations(comb, 2)):
                return tam
    return 0


# ---------------------------------------------------------------- checagens

def verificar_execucao(ln):
    """Devolve a lista de violações (texto) de uma linha de execucoes.csv."""
    erros = []
    try:
        n, viz = decodificar_graph6(ln["graph6"])
    except Exception as ex:  # noqa: BLE001
        return [f"graph6 inválido: {ex}"]
    arestas = {(u, v) for u in range(n) for v in viz[u] if u < v}
    delta = max((len(x) for x in viz), default=0)
    is_ = int(ln["is"])
    T = int(ln["T_SA"])

    if int(ln["m"]) != len(arestas):
        erros.append(f"m={ln['m']} mas o grafo tem {len(arestas)} arestas")
    if int(ln["delta"]) != delta:
        erros.append(f"delta={ln['delta']} mas o grau máximo é {delta}")
    k_ini = int(ln["k_inicial"])
    if arestas and not (delta <= k_ini <= max(2 * delta - 1, delta + 1)):
        erros.append(f"k_inicial={k_ini} fora de [Delta, max(2*Delta-1, Delta+1)]")
    if int(ln["gap"]) != T - is_:
        erros.append("gap != T_SA - is")
    if int(ln["bem_tesselavel"]) != int(T == is_):
        erros.append("bem_tesselavel incoerente com T_SA == is")
    if not (is_ <= T <= k_ini):
        erros.append(f"limites violados: is={is_}, T_SA={T}, k_inicial={k_ini}")

    # T_SA = 0 só ocorre em grafo sem arestas (ex.: n = 1): cobertura vazia, zero tesselações
    partes = ln["cobertura"].split(";") if (ln["cobertura"] != "" or T > 0) else []
    if len(partes) != T:
        erros.append(f"{len(partes)} tesselações, mas T_SA={T}")
    cobertas = set()
    for t, parte in enumerate(partes):
        vistos = set()
        if parte == "":
            continue
        for tile_txt in parte.split("|"):
            try:
                tile = [int(x) for x in tile_txt.split("-")]
            except ValueError:
                erros.append(f"tesselação {t}: tile mal formado '{tile_txt}'")
                continue
            if len(tile) < 2:
                erros.append(f"tesselação {t}: tile unitário listado '{tile_txt}'")
            for v in tile:
                if not 0 <= v < n:
                    erros.append(f"tesselação {t}: vértice {v} fora de V")
                elif v in vistos:
                    erros.append(f"tesselação {t}: vértice {v} em dois tiles (não é partição)")
                vistos.add(v)
            for a, b in combinations(tile, 2):
                if 0 <= a < n and 0 <= b < n:
                    if b not in viz[a]:
                        erros.append(f"tesselação {t}: tile {tile_txt} não é clique ({a},{b})")
                    else:
                        cobertas.add((min(a, b), max(a, b)))
    faltam = arestas - cobertas
    if faltam:
        erros.append(f"arestas descobertas: {sorted(faltam)}")
    return erros


def verificar_estrela(ln_entrada, checar_maximo=True):
    erros = []
    n, viz = decodificar_graph6(ln_entrada["graph6"])
    is_ = int(ln_entrada["is"])
    c_txt = (ln_entrada.get("centro_estrela") or "").strip()
    f_txt = (ln_entrada.get("folhas_estrela") or "").strip()
    if not c_txt:
        return ["centro_estrela vazio"]
    c = int(c_txt)
    folhas = [int(x) for x in f_txt.split()] if f_txt else []
    if len(folhas) != is_:
        erros.append(f"estrela tem {len(folhas)} folhas, mas is={is_}")
    if len(set(folhas)) != len(folhas) or c in folhas:
        erros.append("folhas repetidas ou centro entre as folhas")
    for f in folhas:
        if not 0 <= f < n or f not in viz[c]:
            erros.append(f"folha {f} não é vizinha do centro {c}")
    for a, b in combinations(folhas, 2):
        if 0 <= a < n and b in viz[a]:
            erros.append(f"folhas {a} e {b} adjacentes (estrela não induzida)")
    if checar_maximo:
        verdadeiro = max(maior_independente(viz[v], viz) for v in range(n))
        if verdadeiro != is_:
            erros.append(f"is={is_}, mas a maior estrela induzida tem {verdadeiro} folhas")
    return erros


# ---------------------------------------------------------------- main

def main(argv=None):
    ap = argparse.ArgumentParser(description="Verificador independente")
    ap.add_argument("execucoes")
    ap.add_argument("--grafos", nargs="*", default=None,
                    help="CSVs de entrada (padrão: os de entradas.txt ao lado de execucoes.csv)")
    ap.add_argument("--sem-maximo", action="store_true",
                    help="não confere por força bruta que is é o máximo")
    ap.add_argument("--max-mostrar", type=int, default=50)
    args = ap.parse_args(argv)

    violacoes = []
    usados = {}
    linhas = 0
    acima_vizing = 0
    with open(args.execucoes, newline="", encoding="utf-8") as f:
        for ln in csv.DictReader(f):
            linhas += 1
            n_v, viz_v = decodificar_graph6(ln["graph6"])
            if int(ln["T_SA"]) > max((len(x) for x in viz_v), default=0) + 1:
                acima_vizing += 1
            for e in verificar_execucao(ln):
                violacoes.append(f"indice={ln['indice']} execucao={ln['execucao']}: {e}")
            usados.setdefault(int(ln["indice"]), (ln["graph6"], int(ln["is"])))

    entradas = args.grafos
    if entradas is None:
        lista = os.path.join(os.path.dirname(args.execucoes) or ".", "entradas.txt")
        if os.path.exists(lista):
            with open(lista, encoding="utf-8") as f:
                entradas = [x.strip() for x in f if x.strip()]
    arquivos = []
    for p in entradas or []:
        arquivos.extend(sorted(glob.glob(p)) or ([p] if os.path.exists(p) else []))

    estrelas = 0
    if arquivos:
        vistos = set()
        for arq in arquivos:
            with open(arq, newline="", encoding="utf-8") as f:
                for ln in csv.DictReader(f):
                    idx = int(ln["indice"])
                    if idx not in usados or idx in vistos:
                        continue
                    vistos.add(idx)
                    estrelas += 1
                    g6, is_ex = usados[idx]
                    if ln["graph6"].strip() != g6.strip():
                        violacoes.append(f"indice={idx}: graph6 difere do CSV de entrada")
                    if int(ln["is"]) != is_ex:
                        violacoes.append(f"indice={idx}: is difere do CSV de entrada")
                    for e in verificar_estrela(ln, not args.sem_maximo):
                        violacoes.append(f"indice={idx} (estrela): {e}")
        faltando = set(usados) - vistos
        if faltando:
            violacoes.append(f"{len(faltando)} índices de execucoes.csv não estão nos CSVs "
                             f"de entrada (ex.: {sorted(faltando)[:5]})")
    else:
        print("AVISO: CSVs de entrada não encontrados; estrelas não verificadas.",
              file=sys.stderr)

    print(f"{linhas} execuções verificadas; {len(usados)} grafos; {estrelas} estrelas conferidas.")
    if acima_vizing:
        print(f"AVISO: {acima_vizing} execuções com T_SA > Delta+1 (coberturas válidas, mas "
              f"acima do limite de Vizing).")
    if violacoes:
        print(f"{len(violacoes)} VIOLAÇÕES:")
        for v in violacoes[:args.max_mostrar]:
            print("  " + v)
        if len(violacoes) > args.max_mostrar:
            print(f"  ... e mais {len(violacoes) - args.max_mostrar}")
        sys.exit(1)
    print("Nenhuma violação.")


if __name__ == "__main__":
    main()
