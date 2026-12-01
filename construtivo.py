"""
Solução inicial: coloração gulosa de arestas percorrendo os vértices.

Embasamento:
- Cada classe de cor de uma coloração própria de arestas é uma tesselação com tiles de
  tamanho 2, logo qualquer coloração com q cores é uma q-cobertura por tesselações
  (T(G) <= chi'(G): Abreu et al., "The graph tessellation cover number: chromatic bounds,
  efficient algorithms and hardness", TCS, 2020).
- A coloração gulosa usa no mínimo Delta(G) cores (as arestas de um vértice de grau máximo
  têm cores distintas) e no máximo 2*Delta(G) - 1 (cada aresta uv vê no máximo
  (grau(u) - 1) + (grau(v) - 1) <= 2*Delta(G) - 2 cores já usadas nos seus extremos).
  Não se exige Delta(G)+1 cores: o SA começa com o número de cores que a gulosa usar.

Algoritmo (determinístico):
  percorre os vértices do maior grau para o menor (empate: menor índice); para cada vértice v,
  percorre os vizinhos u em ordem crescente de índice e, se a aresta vu ainda não tem cor,
  dá a ela a menor cor livre em v e em u.

Formato devolvido: lista com q tesselações; cada tesselação é a lista dos bitmasks dos tiles
NÃO unitários (as arestas daquela cor). Vértices fora desses tiles são tiles unitários.
"""

from grafo import bits, popcount


def ordem_dos_vertices(adj, n):
    """Maior grau primeiro; empate pelo menor índice."""
    return sorted(range(n), key=lambda v: (-popcount(adj[v]), v))


def coloracao_gulosa_por_vertice(adj, n, id_aresta, m):
    """Devolve (cor de cada aresta, nº de cores usadas)."""
    usadas = [0] * n                      # usadas[v] = bitmask das cores já em v
    cor = [-1] * m
    q = 0
    for v in ordem_dos_vertices(adj, n):
        for u in bits(adj[v]):
            e = id_aresta[v][u]
            if cor[e] != -1:
                continue
            ocupadas = usadas[u] | usadas[v]
            c = (~ocupadas & (ocupadas + 1)).bit_length() - 1   # menor cor livre
            cor[e] = c
            usadas[u] |= 1 << c
            usadas[v] |= 1 << c
            q = max(q, c + 1)
    return cor, q


def solucao_inicial(g):
    """Tesselações da coloração gulosa: uma por cor. Devolve a lista (tamanho = nº de cores)."""
    cor, q = coloracao_gulosa_por_vertice(g.adj, g.n, g.id_aresta, g.m)
    tesselacoes = [[] for _ in range(q)]
    for e, (u, v) in enumerate(g.arestas):
        tesselacoes[cor[e]].append((1 << u) | (1 << v))
    return tesselacoes
