"""Testes do T(G) e do is(G) exatos por busca exaustiva (exato.py)."""

import random

import networkx as nx
import pytest

from exato import is_por_definicao, numero_tesselavel, resolver_linha, todas_particoes
from grafo import calcular_is, grafo_de_networkx
from sa import ParametrosSA, resolver
from verificador import verificar_execucao


def test_numeros_de_bell():
    bell = [1, 2, 5, 15, 52, 203, 877, 4140]
    assert [len(todas_particoes(n)) for n in range(1, 9)] == bell
    # cada partição cobre {0..n-1} sem repetir vértice
    for p in todas_particoes(6):
        uniao = 0
        for b in p:
            assert uniao & b == 0
            uniao |= b
        assert uniao == (1 << 6) - 1


def _hajos():
    return nx.Graph([(0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (1, 4), (2, 4), (0, 5), (2, 5)])


def _diamante():
    G = nx.complete_graph(4)
    G.remove_edge(0, 1)
    return G


CASOS = [
    ("K1", nx.empty_graph(1), 0, 0),
    ("K2", nx.complete_graph(2), 1, 1),
    ("K8", nx.complete_graph(8), 1, 1),
    ("K1,7", nx.star_graph(7), 7, 7),
    ("P8", nx.path_graph(8), 2, 2),
    ("C8", nx.cycle_graph(8), 2, 2),
    ("C5", nx.cycle_graph(5), 2, 3),
    ("diamante", _diamante(), 2, 2),
    ("K3,3", nx.complete_bipartite_graph(3, 3), 3, 3),
    ("Hajos", _hajos(), 2, 3),
]


def _linha(G, indice=0):
    g = grafo_de_networkx(G, indice)
    return {"indice": str(indice), "graph6": g.graph6, "is": str(g.is_), "n": str(g.n)}, g


@pytest.mark.parametrize("nome,G,is_esperado,T_esperado", CASOS, ids=[c[0] for c in CASOS])
def test_valores_conhecidos(nome, G, is_esperado, T_esperado):
    linha, g = _linha(G)
    exato, cert = resolver_linha(linha)
    assert exato[5] == is_esperado and exato[7] == T_esperado
    assert exato[9] == "maximais"
    assert exato[6] == 1                                # is confere com o CSV
    campos = ["indice", "graph6", "m", "delta", "is", "k_inicial", "T_SA", "gap",
              "bem_tesselavel", "execucao", "semente", "tempo_cpu_s", "iteracoes_totais",
              "niveis_k_tentados", "falhou_no_inicio", "cobertura"]
    assert verificar_execucao(dict(zip(campos, map(str, cert)))) == []


def _aleatorios(qtd, semente, nmax=7):
    rng = random.Random(semente)
    saida = []
    while len(saida) < qtd:
        n = rng.randint(2, nmax)
        G = nx.gnp_random_graph(n, rng.uniform(0.3, 0.9), seed=rng.randrange(10**9))
        if nx.is_connected(G):
            saida.append(G)
    return saida


def test_is_por_definicao_igual_a_forca_bruta_do_projeto():
    for G in _aleatorios(200, 1, nmax=8):
        g = grafo_de_networkx(G)
        assert is_por_definicao(g.adj, g.n)[0] == calcular_is(g.adj, g.n)[0]


def test_T_exato_entre_os_limites_e_abaixo_do_SA():
    p = ParametrosSA()
    for G in _aleatorios(40, 2):
        g = grafo_de_networkx(G)
        T, tess, _, _, _ = numero_tesselavel(g.adj, g.n, g.is_)
        assert g.is_ <= T <= g.delta + 1 and len(tess) == T
        # o filtro de maximais não muda T
        assert numero_tesselavel(g.adj, g.n, g.is_, maximais=False)[0] == T
        # o SA dá limite superior: nunca abaixo do exato
        assert resolver(g, 0, p)["T_SA"] >= T


def test_maximais():
    from exato import eh_maximal, eh_tesselacao, particoes_de
    G = nx.cycle_graph(4)                      # C4: maximais são os dois emparelhamentos perfeitos
    g = grafo_de_networkx(G)
    maximais = [p for p in particoes_de(4) if eh_tesselacao(g.adj, p) and eh_maximal(g.adj, p)]
    assert len(maximais) == 2
    assert all(len(p) == 2 for p in maximais)
