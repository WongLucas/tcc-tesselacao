"""
Gera grafos conexos de quatro classes, com is(G) calculado por algoritmos polinomiais da classe
e, quando conhecido pela teoria, o T(G) de referência.

Classes, is(G) e referência (is(G) = max_v alfa(G[N(v)]), Lema 3.2.1 do TCC):
- bipartido: is(G) = Delta(G) (a vizinhança de qualquer vértice é independente) e
  T(G) = Delta(G) (sem triângulos T = chi'; Teorema de König). Referência exata.
- threshold: construído adicionando vértices isolados ou universais, terminando com um universal
  (conexo). T(G) = chi(K(G)) = |S| + 1 = is(G) (Abreu et al., TCS 2020, Teorema 6); aqui T = nº de
  cliques maximais. Referência exata.
- cografo: coárvore aleatória com raiz de junção (conexo). alfa por recursão:
  alfa(G1 u G2) = alfa(G1) + alfa(G2) e alfa(G1 v G2) = max(alfa(G1), alfa(G2)); a vizinhança de
  um vértice é cografo (classe hereditária). T(G) desconhecido (complexidade em aberto).
- cordal: cada vértice novo é ligado a uma clique já existente (entra como vértice simplicial).
  alfa pelo guloso de Gavril (1972): escolhe um vértice simplicial (existe pelo teorema de Dirac,
  1961), põe no conjunto e remove a vizinhança fechada; a vizinhança de um vértice é cordal.
  T(G) desconhecido (t-tesselabilidade é NP-completo em cordais, Abreu et al., TCS 2020).

- regular3 / regular4 (k-regular conexo, k = 3 ou 4): sorteados pelo gerador de regulares
  aleatórios do networkx (aproximadamente uniforme entre os rotulados). is(G) por força bruta na
  vizinhança, que tem só k vértices: O(n * 2^k), polinomial para k fixo. Referência só quando o
  grafo não tem triângulos: aí is(G) = k e T(G) = chi'(G) em {k, k+1} (Teorema 3.4.1 do TCC),
  com chi' calculado exatamente por retrocesso; com triângulos, T(G) é desconhecido.
  3-regulares só existem com n par.

Os geradores de cografos e cordais NÃO sorteiam uniformemente entre todos os grafos da classe.

Saídas (pasta --saida):
- <classe>.csv: formato de grafos_n9.csv (entrada do executar.py), com a estrela induzida máxima;
- referencia.csv: indice, graph6, n, is, T, classe — só bipartidos e threshold (T conhecido).
Conferências: classe e conexidade por networkx; para n <= --nmax-forca-bruta, o is da classe é
comparado com a força bruta de grafo.py.
"""

import argparse
import csv
import os
import random
import sys

import networkx as nx
from networkx.algorithms.threshold import is_threshold_graph

from grafo import calcular_is

CLASSES = ["bipartido", "threshold", "cografo", "cordal", "regular3", "regular4"]


# ------------------------------------------------------------------ geradores (conexos)

def gerar_bipartido(n, rng):
    while True:
        a = rng.randint(1, n - 1)
        p = rng.uniform(0.15, 0.6)
        G = nx.Graph()
        G.add_nodes_from(range(n))
        for u in range(a):
            for v in range(a, n):
                if rng.random() < p:
                    G.add_edge(u, v)
        if nx.is_connected(G):
            return G


def gerar_threshold(n, rng):
    """Sequência de isolados (i) e universais (u); o último é universal (grafo conexo)."""
    G = nx.Graph()
    G.add_node(0)
    for v in range(1, n):
        G.add_node(v)
        if v == n - 1 or rng.random() < 0.5:
            for u in range(v):
                G.add_edge(u, v)
    return G


def gerar_cografo(n, rng):
    """Coárvore aleatória: divide os vértices em duas partes e aplica união ou junção;
    a raiz é sempre junção (grafo conexo)."""
    G = nx.Graph()
    G.add_nodes_from(range(n))

    def rec(vs, raiz):
        if len(vs) == 1:
            return
        k = rng.randint(1, len(vs) - 1)
        a, b = vs[:k], vs[k:]
        if raiz or rng.random() < 0.5:
            for u in a:
                for v in b:
                    G.add_edge(u, v)
        rec(a, False)
        rec(b, False)

    vs = list(range(n))
    rng.shuffle(vs)
    rec(vs, True)
    return G


def gerar_cordal(n, rng):
    """Cada vértice novo v é ligado a uma clique C não vazia do grafo atual (v fica simplicial)."""
    G = nx.Graph()
    G.add_node(0)
    for v in range(1, n):
        u = rng.randrange(v)
        clique = [u]
        viz = list(G.neighbors(u))
        rng.shuffle(viz)
        q = rng.uniform(0.3, 0.9)               # chance de tentar crescer a clique
        for w in viz:
            if rng.random() > q:
                break
            if all(G.has_edge(w, x) for x in clique):
                clique.append(w)
        G.add_node(v)
        for x in clique:
            G.add_edge(v, x)
    return G


def gerar_regular(k):
    def gerar(n, rng):
        if (n * k) % 2:
            raise ValueError(f"não existe grafo {k}-regular com n = {n} (n*k ímpar)")
        while True:
            G = nx.random_regular_graph(k, n, seed=rng.randrange(2**31))
            if nx.is_connected(G):
                return nx.convert_node_labels_to_integers(G)
    return gerar


GERADORES = {"bipartido": gerar_bipartido, "threshold": gerar_threshold,
             "cografo": gerar_cografo, "cordal": gerar_cordal,
             "regular3": gerar_regular(3), "regular4": gerar_regular(4)}


def k_coloravel_arestas(G, k, limite=2_000_000):
    """Existe coloração própria das arestas com k cores? Retrocesso escolhendo sempre a aresta
    com menos cores livres. Devolve True, False ou None (estourou o limite de passos)."""
    arestas = [tuple(sorted(e)) for e in G.edges()]
    cor = {}
    usadas = {v: set() for v in G.nodes()}
    passos = [0]

    def livres(e):
        return [c for c in range(k) if c not in usadas[e[0]] and c not in usadas[e[1]]]

    def rec():
        passos[0] += 1
        if passos[0] > limite:
            raise TimeoutError
        pend = [e for e in arestas if e not in cor]
        if not pend:
            return True
        e = min(pend, key=lambda a: len(livres(a)))
        for c in livres(e):
            cor[e] = c
            usadas[e[0]].add(c)
            usadas[e[1]].add(c)
            if rec():
                return True
            del cor[e]
            usadas[e[0]].discard(c)
            usadas[e[1]].discard(c)
        return False

    import sys as _sys
    _sys.setrecursionlimit(max(10_000, 4 * len(arestas)))
    try:
        return rec()
    except TimeoutError:
        return None


# ------------------------------------------------------------------ alfa por classe (com testemunha)

def alfa_cografo(G, vs):
    """Maior conjunto independente de G[vs] (G[vs] cografo), por recursão na decomposição."""
    vs = list(vs)
    if len(vs) == 1:
        return vs
    H = G.subgraph(vs)
    comps = list(nx.connected_components(H))
    if len(comps) > 1:                          # união: soma
        saida = []
        for c in comps:
            saida += alfa_cografo(G, c)
        return saida
    compl = list(nx.connected_components(nx.complement(H)))
    if len(compl) == 1:
        raise ValueError("não é cografo (G e o complemento são conexos)")
    melhor = []                                 # junção: o maior dos lados
    for c in compl:
        s = alfa_cografo(G, c)
        if len(s) > len(melhor):
            melhor = s
    return melhor


def alfa_cordal(G, vs):
    """Guloso de Gavril em G[vs] (cordal): vértice simplicial entra; remove a vizinhança fechada."""
    H = G.subgraph(vs).copy()
    saida = []
    while H.number_of_nodes():
        simp = None
        for v in sorted(H.nodes()):
            viz = list(H.neighbors(v))
            if all(H.has_edge(a, b) for i, a in enumerate(viz) for b in viz[i + 1:]):
                simp = v
                break
        if simp is None:
            raise ValueError("sem vértice simplicial: não é cordal")
        saida.append(simp)
        H.remove_nodes_from([simp] + list(H.neighbors(simp)))
    return saida


def is_da_classe(G, classe):
    """Devolve (is, centro, folhas)."""
    if classe.startswith("regular"):            # grau k fixo: força bruta em O(n * 2^k)
        n = G.number_of_nodes()
        adj = [0] * n
        for a, b in G.edges():
            adj[a] |= 1 << b
            adj[b] |= 1 << a
        is_, c, folhas = calcular_is(adj, n)
        return is_, c, sorted(folhas)
    if classe == "bipartido":
        c = max(G.nodes(), key=lambda v: (G.degree(v), -v))
        return G.degree(c), c, sorted(G.neighbors(c))
    alfa = alfa_cordal if classe == "cordal" else alfa_cografo   # threshold é cografo
    melhor = (0, None, [])
    for v in G.nodes():
        viz = list(G.neighbors(v))
        if not viz or len(viz) <= melhor[0]:
            continue
        s = alfa(G, viz)
        if len(s) > melhor[0]:
            melhor = (len(s), v, sorted(s))
    return melhor


def pertence(G, classe):
    if classe == "bipartido":
        return nx.is_bipartite(G)
    if classe == "threshold":
        return is_threshold_graph(G)
    if classe == "cordal":
        return nx.is_chordal(G)
    if classe.startswith("regular"):
        return {d for _, d in G.degree()} == {int(classe[-1])}
    try:
        alfa_cografo(G, G.nodes())
        for v in G.nodes():                     # P4-free é hereditário: confere cada vizinhança
            if list(G.neighbors(v)):
                alfa_cografo(G, G.neighbors(v))
        return True
    except ValueError:
        return False


def T_referencia(G, classe, is_):
    if classe == "bipartido":
        return max(d for _, d in G.degree())
    if classe == "threshold":
        T = sum(1 for _ in nx.find_cliques(G))  # chi(K(G)) = nº de cliques maximais
        assert T == is_, f"threshold com T={T} != is={is_}"
        return T
    if classe.startswith("regular"):
        k = int(classe[-1])
        if sum(nx.triangles(G).values()):
            return None                         # com triângulos: T desconhecido
        assert is_ == k
        ok = k_coloravel_arestas(G, k)
        return None if ok is None else (k if ok else k + 1)
    return None


# ------------------------------------------------------------------ main

def main(argv=None):
    ap = argparse.ArgumentParser(description="Gera grafos conexos de classes (bip., threshold, cografo, cordal)")
    ap.add_argument("--classes", nargs="+", default=CLASSES, choices=CLASSES)
    ap.add_argument("--ns", nargs="+", type=int, default=[15, 30, 50])
    ap.add_argument("--quantidade", type=int, default=100, help="grafos por classe e por n")
    ap.add_argument("--semente", type=int, default=0)
    ap.add_argument("--saida", default="dados_classes")
    ap.add_argument("--nmax-forca-bruta", type=int, default=16,
                    help="confere o is da classe com a força bruta até este n")
    args = ap.parse_args(argv)

    rng = random.Random(args.semente)
    os.makedirs(args.saida, exist_ok=True)
    ref = open(os.path.join(args.saida, "referencia.csv"), "w", newline="", encoding="utf-8")
    wr = csv.writer(ref)
    wr.writerow(["indice", "graph6", "n", "is", "T", "classe"])
    for classe in args.classes:
        caminho = os.path.join(args.saida, f"{classe}.csv")
        with open(caminho, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["indice", "graph6", "n", "m", "grau_max", "grau_min", "is",
                        "centro_estrela", "folhas_estrela"])
            idx = 0
            for n in args.ns:
                vistos = set()
                feitos = 0
                while feitos < args.quantidade:
                    G = GERADORES[classe](n, rng)
                    g6 = nx.to_graph6_bytes(G, header=False).decode().strip()
                    if g6 in vistos:
                        continue
                    vistos.add(g6)
                    assert nx.is_connected(G) and pertence(G, classe), (classe, g6)
                    is_, c, folhas = is_da_classe(G, classe)
                    if n <= args.nmax_forca_bruta:
                        adj = [0] * n
                        for a, b in G.edges():
                            adj[a] |= 1 << b
                            adj[b] |= 1 << a
                        assert calcular_is(adj, n)[0] == is_, (classe, g6)
                    graus = [d for _, d in G.degree()]
                    w.writerow([idx, g6, n, G.number_of_edges(), max(graus), min(graus), is_,
                                c, " ".join(map(str, folhas))])
                    T = T_referencia(G, classe, is_)
                    if T is not None:
                        wr.writerow([f"{classe}-{idx}", g6, n, is_, T, classe])
                    idx += 1
                    feitos += 1
                print(f"{classe}: n={n}, {feitos} grafos", file=sys.stderr)
        print(f"-> {caminho}", file=sys.stderr)
    ref.close()


if __name__ == "__main__":
    main()
