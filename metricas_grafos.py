#!/usr/bin/env python3
"""
metricas_grafos.py
==================

Calcula, por força bruta, métricas de grafos simples gerados pelo nauty (geng),
no formato graph6:

    Δ(G)   grau máximo
    δ(G)   grau mínimo
    is(G)  número de folhas do MAIOR subgrafo estrela induzido K_{1,k} de G

Definição usada para is(G)
--------------------------
Um K_{1,k} induzido com centro v é formado por v e k vizinhos de v que são
dois a dois NÃO adjacentes (senão a estrela não é induzida). Logo

    is(G) = max_{v ∈ V}  α( G[N(v)] )

onde α(G[N(v)]) é o tamanho do maior conjunto independente dentro da
vizinhança de v. Para G sem arestas, is(G) = 0.
Vale is(G) ≤ T(G) ≤ χ'(G) ≤ Δ(G) + 1 e também is(G) ≤ Δ(G).

Só usa a biblioteca padrão do Python (sem networkx).

Uso (no WSL, com o nauty instalado)
-----------------------------------
    # todos os grafos conexos com 9 vértices
    geng -c 9 | python3 metricas_grafos.py --saida grafos_n9.csv

    # ou a partir de um arquivo .g6 já gerado
    geng -c 9 g9c.g6
    python3 metricas_grafos.py --entrada g9c.g6 --saida grafos_n9.csv

    # uma fatia dos grafos de 10 vértices (parte 0 de 100 ≈ 117 mil grafos)
    geng -c 10 0/100 | python3 metricas_grafos.py --saida grafos_n10_p0.csv

    # usar vários núcleos
    geng -c 10 | python3 metricas_grafos.py --saida grafos_n10.csv --processos 8

    # auto-teste: compara as duas versões de força bruta e o leitor graph6
    python3 metricas_grafos.py --verificar
"""

import argparse
import csv
import itertools
import random
import sys
from collections import Counter
from multiprocessing import Pool


# ---------------------------------------------------------------------------
# Leitura do formato graph6 (https://users.cecs.anu.edu.au/~bdm/data/formats.txt)
# ---------------------------------------------------------------------------

def g6_para_adj(linha):
    """Converte uma linha graph6 em (n, adj), onde adj[v] é a máscara de bits
    dos vizinhos de v (bit u ligado  <=>  uv ∈ E)."""
    s = linha.strip()
    if s.startswith(">>graph6<<"):
        s = s[10:]
    dados = [ord(c) - 63 for c in s]

    if dados[0] < 63:                      # n <= 62
        n, pos = dados[0], 1
    elif dados[1] < 63:                    # 63 <= n <= 258047
        n = (dados[1] << 12) | (dados[2] << 6) | dados[3]
        pos = 4
    else:                                  # n maior
        n = 0
        for b in dados[2:8]:
            n = (n << 6) | b
        pos = 8

    adj = [0] * n
    k = 0
    # triângulo superior, coluna a coluna: (0,1), (0,2), (1,2), (0,3), ...
    for j in range(1, n):
        for i in range(j):
            if (dados[pos + k // 6] >> (5 - k % 6)) & 1:
                adj[i] |= 1 << j
                adj[j] |= 1 << i
            k += 1
    return n, adj


def adj_para_g6(n, adj):
    """Inverso de g6_para_adj (só usado no auto-teste; n <= 62)."""
    bits = [(adj[i] >> j) & 1 for j in range(1, n) for i in range(j)]
    bits += [0] * (-len(bits) % 6)
    s = chr(n + 63)
    for t in range(0, len(bits), 6):
        v = 0
        for b in bits[t:t + 6]:
            v = (v << 1) | b
        s += chr(v + 63)
    return s


# ---------------------------------------------------------------------------
# Métricas
# ---------------------------------------------------------------------------

def popcount(x):
    return bin(x).count("1")


def graus(adj):
    return [popcount(a) for a in adj]


def maior_independente(mascara, adj):
    """Força bruta (árvore de decisão inclui/exclui) do maior conjunto
    independente dentro de `mascara`. Explora todas as escolhas, exceto
    quando o vértice não tem vizinhos na máscara (aí incluí-lo nunca piora).
    Retorna (tamanho, mascara_do_conjunto)."""
    if mascara == 0:
        return 0, 0
    bit = mascara & -mascara
    v = bit.bit_length() - 1
    resto = mascara ^ bit
    viz = adj[v] & resto

    t1, s1 = maior_independente(resto & ~viz, adj)    # v entra
    if viz == 0:
        return t1 + 1, s1 | bit
    t2, s2 = maior_independente(resto, adj)           # v fica de fora
    if t1 + 1 >= t2:
        return t1 + 1, s1 | bit
    return t2, s2


def is_estrela(n, adj):
    """is(G) e uma estrela induzida máxima que o realiza.
    Retorna (is, centro, mascara_das_folhas); centro = -1 se G não tem arestas.
    Testa todos os centros; pula um centro v quando deg(v) <= melhor atual,
    pois α(G[N(v)]) <= deg(v) e ele não poderia melhorar o resultado."""
    g = graus(adj)
    melhor, centro, folhas = 0, -1, 0
    for v in sorted(range(n), key=lambda x: -g[x]):
        if g[v] <= melhor:
            break
        t, s = maior_independente(adj[v], adj)
        if t > melhor:
            melhor, centro, folhas = t, v, s
    return melhor, centro, folhas


def is_forca_bruta_pura(n, adj):
    """Versão mais ingênua possível, só para conferência: para cada vértice v,
    testa TODOS os subconjuntos de N(v), do maior para o menor."""
    melhor = 0
    for v in range(n):
        viz = [u for u in range(n) if (adj[v] >> u) & 1]
        for k in range(len(viz), melhor, -1):
            achou = False
            for comb in itertools.combinations(viz, k):
                if all(not (adj[a] >> b) & 1 for a, b in itertools.combinations(comb, 2)):
                    achou = True
                    break
            if achou:
                melhor = k
                break
    return melhor


# ---------------------------------------------------------------------------
# Processamento de uma linha
# ---------------------------------------------------------------------------

CABECALHO = ["indice", "graph6", "n", "m", "grau_max", "grau_min",
             "is", "centro_estrela", "folhas_estrela"]


def processa(item):
    indice, linha = item
    s = linha.strip()
    n, adj = g6_para_adj(s)
    g = graus(adj)
    m = sum(g) // 2
    isg, centro, folhas = is_estrela(n, adj)
    folhas_txt = " ".join(str(u) for u in range(n) if (folhas >> u) & 1)
    return [indice, s, n, m,
            max(g) if n else 0, min(g) if n else 0,
            isg, centro, folhas_txt]


def linhas_g6(arquivo):
    for linha in arquivo:
        linha = linha.strip()
        if linha and not linha.startswith(":") and not linha.startswith("&"):
            yield linha


# ---------------------------------------------------------------------------
# Auto-teste
# ---------------------------------------------------------------------------

def verificar():
    erros = 0

    # 1) leitor graph6 em exemplos conhecidos
    n, adj = g6_para_adj("Bw")                       # K3
    erros += not (n == 3 and adj == [0b110, 0b101, 0b011])
    n, adj = g6_para_adj("DQc")                      # exemplo do formats.txt
    arestas = {(i, j) for i in range(n) for j in range(i + 1, n) if (adj[i] >> j) & 1}
    erros += arestas != {(0, 2), (0, 4), (1, 3), (3, 4)}

    # 2) famílias com is(G) conhecido
    def do_conj(n, E):
        a = [0] * n
        for u, v in E:
            a[u] |= 1 << v
            a[v] |= 1 << u
        return a

    for k in range(1, 9):                            # estrela K_{1,k}: is = k
        erros += is_estrela(k + 1, do_conj(k + 1, [(0, i) for i in range(1, k + 1)]))[0] != k
    for n in range(2, 11):                           # completo K_n: is = 1
        erros += is_estrela(n, do_conj(n, itertools.combinations(range(n), 2)))[0] != 1
    for n in range(4, 11):                           # ciclo C_n (n>=4): is = 2
        erros += is_estrela(n, do_conj(n, [(i, (i + 1) % n) for i in range(n)]))[0] != 2
    erros += is_estrela(5, [0] * 5)[0] != 0          # sem arestas: is = 0

    # 3) todos os grafos rotulados até n = 6 + grafos aleatórios até n = 10:
    #    compara as duas forças brutas, o ida-e-volta graph6 e a estrela-testemunha
    def confere(n, adj):
        nonlocal erros
        s = adj_para_g6(n, adj)
        n2, adj2 = g6_para_adj(s)
        isg, c, f = is_estrela(n2, adj2)
        ok = (n2, adj2) == (n, adj) and isg == is_forca_bruta_pura(n, adj)
        if isg:                                       # a testemunha é mesmo uma estrela induzida?
            folhas = [u for u in range(n) if (f >> u) & 1]
            ok &= len(folhas) == isg and all((adj[c] >> u) & 1 for u in folhas)
            ok &= all(not (adj[a] >> b) & 1 for a, b in itertools.combinations(folhas, 2))
        erros += not ok

    total = 0
    for n in range(1, 7):
        pares = list(itertools.combinations(range(n), 2))
        for mask in range(1 << len(pares)):
            confere(n, do_conj(n, [p for i, p in enumerate(pares) if (mask >> i) & 1]))
            total += 1
    rng = random.Random(42)
    for _ in range(20000):
        n = rng.randint(7, 10)
        p = rng.random()
        confere(n, do_conj(n, [e for e in itertools.combinations(range(n), 2) if rng.random() < p]))
        total += 1

    print(f"{total} grafos conferidos, {erros} erro(s).")
    return erros == 0


# ---------------------------------------------------------------------------
# Principal
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="Δ(G), δ(G) e is(G) por força bruta a partir de graph6.")
    ap.add_argument("--entrada", help="arquivo .g6 (padrão: entrada padrão, ex.: saída do geng)")
    ap.add_argument("--saida", help="arquivo CSV de saída (padrão: saída padrão)")
    ap.add_argument("--processos", type=int, default=1, help="número de processos (padrão: 1)")
    ap.add_argument("--progresso", type=int, default=100000,
                    help="avisa no stderr a cada N grafos (0 desliga)")
    ap.add_argument("--verificar", action="store_true", help="roda o auto-teste e sai")
    args = ap.parse_args()

    if args.verificar:
        sys.exit(0 if verificar() else 1)

    entrada = open(args.entrada) if args.entrada else sys.stdin
    saida = open(args.saida, "w", newline="") if args.saida else sys.stdout
    escritor = csv.writer(saida)
    escritor.writerow(CABECALHO)

    itens = enumerate(linhas_g6(entrada))
    resumo = Counter()
    total = 0

    if args.processos > 1:
        pool = Pool(args.processos)
        resultados = pool.imap(processa, itens, chunksize=2000)
    else:
        pool = None
        resultados = map(processa, itens)

    for linha in resultados:
        escritor.writerow(linha)
        resumo[(linha[4], linha[6])] += 1          # (Δ, is)
        total += 1
        if args.progresso and total % args.progresso == 0:
            print(f"  {total} grafos processados...", file=sys.stderr)

    if pool:
        pool.close()
        pool.join()
    if args.saida:
        saida.close()

    print(f"\n{total} grafos. Contagem por (Δ, is):", file=sys.stderr)
    for (d, i), c in sorted(resumo.items()):
        print(f"  Δ={d}  is={i}  ->  {c}", file=sys.stderr)


if __name__ == "__main__":
    main()