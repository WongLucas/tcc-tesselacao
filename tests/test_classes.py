"""Testes dos geradores de classes: pertinência, conexidade, is da classe x força bruta e,
para bipartidos e threshold pequenos, T teórico x T exato (busca exaustiva)."""

import random

import networkx as nx
import pytest

from exato import numero_tesselavel
from gerar_classes import CLASSES, GERADORES, T_referencia, is_da_classe, pertence
from grafo import calcular_is
from verificador import verificar_estrela


def _adj(G):
    n = G.number_of_nodes()
    adj = [0] * n
    for a, b in G.edges():
        adj[a] |= 1 << b
        adj[b] |= 1 << a
    return adj


@pytest.mark.parametrize("classe", CLASSES)
def test_gerador_e_is_da_classe(classe):
    rng = random.Random(1)
    for _ in range(60):
        n = rng.randint(3, 13)
        if classe.startswith("regular"):
            k = int(classe[-1])
            n = rng.randint(k + 1, 13)
            if (n * k) % 2:
                n += 1
        G = GERADORES[classe](n, rng)
        assert nx.is_connected(G) and pertence(G, classe)
        is_, c, folhas = is_da_classe(G, classe)
        assert is_ == calcular_is(_adj(G), n)[0]
        g6 = nx.to_graph6_bytes(G, header=False).decode().strip()
        linha = {"graph6": g6, "is": str(is_), "centro_estrela": str(c),
                 "folhas_estrela": " ".join(map(str, folhas))}
        assert verificar_estrela(linha) == []


@pytest.mark.parametrize("classe", ["bipartido", "threshold"])
def test_T_teorico_igual_ao_exato(classe):
    rng = random.Random(2)
    for _ in range(25):
        n = rng.randint(3, 8)
        G = GERADORES[classe](n, rng)
        is_ = is_da_classe(G, classe)[0]
        T = T_referencia(G, classe, is_)
        assert numero_tesselavel(_adj(G), n, is_)[0] == T == is_


def test_pertence_rejeita_outras_classes():
    assert not pertence(nx.cycle_graph(5), "bipartido")
    assert not pertence(nx.path_graph(4), "cografo")          # P4
    assert not pertence(nx.cycle_graph(4), "cordal")          # C4
    assert not pertence(nx.path_graph(4), "threshold")


@pytest.mark.parametrize("classe", ["regular3", "regular4"])
def test_regular_T_referencia_igual_ao_exato(classe):
    """Nos regulares sem triângulos pequenos, chi' por retrocesso = T da busca exata."""
    rng = random.Random(3)
    k = int(classe[-1])
    testados = 0
    for _ in range(200):
        n = rng.choice([x for x in range(k + 1, 10) if (x * k) % 2 == 0])
        G = GERADORES[classe](n, rng)
        is_ = is_da_classe(G, classe)[0]
        T = T_referencia(G, classe, is_)
        if T is None:
            continue
        testados += 1
        assert numero_tesselavel(_adj(G), n, is_)[0] == T
    # 4-regulares sem triângulos com n <= 9 são raros no sorteio: inclui K4,4 explicitamente
    if k == 4:
        G = nx.complete_bipartite_graph(4, 4)
        T = T_referencia(G, classe, is_da_classe(G, classe)[0])
        assert T == 4 == numero_tesselavel(_adj(G), 8, 4)[0]
        testados += 1
    assert testados > 0


def test_cubico_classe_2():
    """Petersen: 3-regular sem triângulos com chi' = 4, logo T = 4 > is = 3."""
    from gerar_classes import k_coloravel_arestas
    P = nx.petersen_graph()
    assert k_coloravel_arestas(P, 3) is False and k_coloravel_arestas(P, 4) is True
    assert T_referencia(P, "regular3", 3) == 4
