"""
Leitura dos grafos (CSV + graph6), representação por bitmask e utilidades.

Embasamento:
- Limites is(G) <= T(G) <= chi'(G) <= Delta(G) + 1: Abreu et al., "The graph tessellation
  cover number: chromatic bounds, efficient algorithms and hardness" (TCS, 2020); Vizing (1964).
- is(G) (maior estrela induzida) como limite inferior e "bem tesselável": Abreu et al.,
  "The tessellation cover number of good tessellable graphs" (2019).

Representação: adj[v] é um inteiro cujo bit u vale 1 se uv é aresta.
"""

import sys

if sys.version_info < (3, 8):
    sys.exit("Use Python 3.8 ou mais novo (ex.: python3), não o Python 2.")

import csv
import glob
import os
from dataclasses import dataclass, field

import networkx as nx

COLUNAS_ENTRADA = ["indice", "graph6", "n", "m", "grau_max", "grau_min",
                   "is", "centro_estrela", "folhas_estrela"]


@dataclass
class Grafo:
    indice: int
    graph6: str
    n: int
    m: int
    delta: int
    is_: int
    centro: object          # int ou None
    folhas: list = field(default_factory=list)
    adj: list = field(default_factory=list)            # adj[v] = bitmask dos vizinhos
    arestas: list = field(default_factory=list)        # lista de (u, v) com u < v
    id_aresta: list = field(default_factory=list)      # matriz n x n; -1 se não é aresta


# ---------------------------------------------------------------- bitmasks

# int.bit_count só existe a partir do Python 3.10; antes disso, usa bin().count.
if hasattr(int, "bit_count"):
    popcount = int.bit_count
else:
    def popcount(x):
        return bin(x).count("1")


def bits(mascara):
    """Lista dos índices dos bits ligados (vértices), em ordem crescente."""
    saida = []
    while mascara:
        baixo = mascara & -mascara
        saida.append(baixo.bit_length() - 1)
        mascara ^= baixo
    return saida


def mascara_de(vertices):
    m = 0
    for v in vertices:
        m |= 1 << v
    return m


# ---------------------------------------------------------------- construção

def adj_de_graph6(s):
    """graph6 -> (n, adj). O networkx é usado só para decodificar."""
    s = s.strip()
    if s.startswith(">>graph6<<"):
        s = s[len(">>graph6<<"):]
    G = nx.from_graph6_bytes(s.encode())
    n = G.number_of_nodes()
    adj = [0] * n
    for u, v in G.edges():
        adj[u] |= 1 << v
        adj[v] |= 1 << u
    return n, adj


def lista_arestas(adj, n):
    """Arestas (u < v) e matriz de ids n x n."""
    arestas = []
    id_aresta = [[-1] * n for _ in range(n)]
    for u in range(n):
        for v in range(u + 1, n):
            if (adj[u] >> v) & 1:
                id_aresta[u][v] = id_aresta[v][u] = len(arestas)
                arestas.append((u, v))
    return arestas, id_aresta


def montar_grafo(indice, graph6, n, adj, is_=None, centro=None, folhas=None):
    """Monta o objeto Grafo; se is_ não for dado, calcula por força bruta."""
    arestas, id_aresta = lista_arestas(adj, n)
    delta = max((popcount(a) for a in adj), default=0)
    if is_ is None:
        is_, centro, folhas = calcular_is(adj, n)
    return Grafo(indice=indice, graph6=graph6, n=n, m=len(arestas), delta=delta,
                 is_=is_, centro=centro, folhas=list(folhas or []), adj=adj,
                 arestas=arestas, id_aresta=id_aresta)


def grafo_de_networkx(G, indice=0):
    """Grafo de teste a partir de um nx.Graph (vértices renomeados para 0..n-1)."""
    G = nx.convert_node_labels_to_integers(G)
    g6 = nx.to_graph6_bytes(G, header=False).decode().strip()
    n, adj = adj_de_graph6(g6)
    return montar_grafo(indice, g6, n, adj)


def grafo_da_linha(linha):
    """Converte uma linha (dict) do CSV de entrada em Grafo."""
    n, adj = adj_de_graph6(linha["graph6"])
    centro_txt = (linha.get("centro_estrela") or "").strip()
    folhas_txt = (linha.get("folhas_estrela") or "").strip()
    centro = int(centro_txt) if centro_txt else None
    folhas = [int(x) for x in folhas_txt.split()] if folhas_txt else []
    g = montar_grafo(int(linha["indice"]), linha["graph6"].strip(), n, adj,
                     is_=int(linha["is"]), centro=centro, folhas=folhas)
    return g


# ---------------------------------------------------------------- leitura do CSV

def expandir_caminhos(padroes):
    """Aceita caminhos e globs; devolve a lista ordenada e sem repetição."""
    saida = []
    for p in padroes:
        achados = sorted(glob.glob(p))
        if not achados and os.path.exists(p):
            achados = [p]
        if not achados:
            raise FileNotFoundError(f"nenhum arquivo para: {p}")
        for a in achados:
            if a not in saida:
                saida.append(a)
    return saida


def ler_linhas(padroes):
    """Gera as linhas (dict) de todos os CSVs, na ordem dos arquivos.
    Usa só o módulo csv (sem pandas), como pedido."""
    for caminho in expandir_caminhos(padroes):
        with open(caminho, newline="", encoding="utf-8") as f:
            leitor = csv.DictReader(f)
            faltando = [c for c in ("indice", "graph6", "is") if c not in (leitor.fieldnames or [])]
            if faltando:
                raise ValueError(f"{caminho}: colunas ausentes {faltando}")
            for linha in leitor:
                yield linha


# ---------------------------------------------------------------- estrela induzida

def _max_independente(mascara, adj):
    """Maior conjunto independente dentro de 'mascara' (força bruta com ramificação).
    Devolve (tamanho, bitmask). n <= 9, então é instantâneo."""
    if mascara == 0:
        return 0, 0
    baixo = mascara & -mascara
    v = baixo.bit_length() - 1
    resto = mascara ^ baixo
    # ramo 1: v fora
    t1, s1 = _max_independente(resto, adj)
    # ramo 2: v dentro (remove os vizinhos de v)
    t2, s2 = _max_independente(resto & ~adj[v], adj)
    t2 += 1
    s2 |= baixo
    return (t2, s2) if t2 > t1 else (t1, s1)


def calcular_is(adj, n):
    """is(G): nº de arestas da maior estrela induzida = max_v alfa(G[N(v)]).
    Devolve (is, centro, folhas)."""
    melhor = (0, None, [])
    for v in range(n):
        t, s = _max_independente(adj[v], adj)
        if t > melhor[0]:
            melhor = (t, v, bits(s))
    return melhor


def eh_estrela_induzida(adj, centro, folhas):
    """Folhas distintas, adjacentes ao centro e duas a duas não adjacentes."""
    if centro is None or len(set(folhas)) != len(folhas) or centro in folhas:
        return False
    for i, a in enumerate(folhas):
        if not (adj[centro] >> a) & 1:
            return False
        for b in folhas[i + 1:]:
            if (adj[a] >> b) & 1:
                return False
    return True
