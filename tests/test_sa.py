"""Testes: grafos com T(G) conhecido, delta incremental, reprodutibilidade, is(G)."""

import csv
import glob
import os
import random

import networkx as nx
import pytest

from construtivo import coloracao_gulosa_por_vertice, ordem_dos_vertices, solucao_inicial
from grafo import (adj_de_graph6, calcular_is, eh_estrela_induzida, grafo_da_linha,
                   grafo_de_networkx, ler_linhas)
from sa import (Estado, ParametrosSA, cobertura_do_zero, desfazer, movimento_m1,
                movimento_m2, resolver)
from verificador import decodificar_graph6, verificar_estrela, verificar_execucao


def diamante():
    G = nx.complete_graph(4)
    G.remove_edge(0, 1)
    return G


def hajos():
    # triângulo central 0-1-2 com um triângulo em cada lado (3, 4, 5)
    return nx.Graph([(0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (1, 4), (2, 4), (0, 5), (2, 5)])


CASOS = [
    ("K9", nx.complete_graph(9), 1),
    ("K1,8", nx.star_graph(8), 8),
    ("P9", nx.path_graph(9), 2),
    ("C8", nx.cycle_graph(8), 2),
    ("C5", nx.cycle_graph(5), 3),          # T = chi' = 3 > is = 2
    ("diamante", diamante(), 2),
    ("K3,3", nx.complete_bipartite_graph(3, 3), 3),
    ("Hajos", hajos(), 3),
]


def linha_execucao(g, r, ex=0, semente=0):
    """Monta a linha no formato de execucoes.csv para o verificador."""
    return {"indice": str(g.indice), "graph6": g.graph6, "m": str(g.m), "delta": str(g.delta),
            "is": str(g.is_), "k_inicial": str(r["k_inicial"]), "T_SA": str(r["T_SA"]),
            "gap": str(r["gap"]), "bem_tesselavel": str(int(r["bem_tesselavel"])),
            "execucao": str(ex), "semente": str(semente), "cobertura": r["cobertura"]}


@pytest.mark.parametrize("nome,G,T", CASOS, ids=[c[0] for c in CASOS])
def test_valores_conhecidos(nome, G, T):
    g = grafo_de_networkx(G)
    p = ParametrosSA()
    for s in range(5):
        r = resolver(g, s, p)
        assert r["T_SA"] == T, f"{nome}, semente {s}: T_SA={r['T_SA']}, esperado {T}"
        assert verificar_execucao(linha_execucao(g, r, s, s)) == []


def test_verificador_rejeita_coberturas_invalidas():
    g = grafo_de_networkx(nx.cycle_graph(5))
    r = resolver(g, 0, ParametrosSA())
    base = linha_execucao(g, r)
    assert verificar_execucao(base) == []
    ruins = {
        "tile não clique": "0-1-2;" + base["cobertura"].split(";", 1)[1],
        "falta tesselação": base["cobertura"].rsplit(";", 1)[0],
        "vértice repetido": "0-1|1-2;" + base["cobertura"].split(";", 1)[1],
        "aresta descoberta": ";".join(["0-1"] * r["T_SA"]),
    }
    for nome, cob in ruins.items():
        assert verificar_execucao(dict(base, cobertura=cob)) != [], nome
    assert verificar_execucao(dict(base, T_SA="2", gap="0", bem_tesselavel="1")) != []
    estrela_ruim = {"graph6": g.graph6, "is": "2", "centro_estrela": "0",
                    "folhas_estrela": "1 2"}            # 1 e 2 adjacentes; 2 não vizinho de 0
    assert verificar_estrela(estrela_ruim) != []


def test_estrela_induzida_dos_casos():
    for nome, G, _ in CASOS:
        g = grafo_de_networkx(G)
        assert eh_estrela_induzida(g.adj, g.centro, g.folhas), nome
        assert len(g.folhas) == g.is_
        linha = {"graph6": g.graph6, "is": str(g.is_), "centro_estrela": str(g.centro),
                 "folhas_estrela": " ".join(map(str, g.folhas))}
        assert verificar_estrela(linha) == [], nome


def test_is_valores():
    assert calcular_is(*_adj(nx.complete_graph(9)))[0] == 1
    assert calcular_is(*_adj(nx.star_graph(8)))[0] == 8
    assert calcular_is(*_adj(nx.cycle_graph(5)))[0] == 2
    assert calcular_is(*_adj(nx.complete_bipartite_graph(3, 3)))[0] == 3
    assert calcular_is(*_adj(hajos()))[0] == 2


def _adj(G):
    g = grafo_de_networkx(G)
    return g.adj, g.n


def _grafos_aleatorios(qtd, semente):
    rng = random.Random(semente)
    saida = []
    while len(saida) < qtd:
        G = nx.gnp_random_graph(9, rng.uniform(0.25, 0.8), seed=rng.randrange(10**9))
        if nx.is_connected(G):
            saida.append(grafo_de_networkx(G, indice=len(saida)))
    return saida


def test_delta_incremental_10000_movimentos():
    rng = random.Random(123)
    for g in _grafos_aleatorios(5, 7):
        # tira duas cores da coloração gulosa, para começar com arestas descobertas
        est = Estado(g, solucao_inicial(g)[:-2])
        for i in range(10_000):
            # confere também a fórmula de delta_mover num movimento M1 qualquer
            t, v = rng.randrange(est.k), rng.randrange(est.n)
            B = est.rotulo[t][(v + 1) % est.n]
            if B != est.rotulo[t][v] and est.membros[t][B] & ~g.adj[v] == 0:
                previsto = est.delta_mover(t, v, B)
                antes = est.custo
                A = est.rotulo[t][v]
                est.mover(t, v, B)
                assert est.custo - antes == previsto
                est.mover(t, v, A)
                assert est.custo == antes

            antes_rot = [r[:] for r in est.rotulo]
            antes_memb = [m[:] for m in est.membros]
            antes_cob = est.cobertura[:]
            if est.custo > 0 and rng.random() < 0.7:
                lista = movimento_m2(est, rng)
            else:
                lista = movimento_m1(est, rng)
            if lista is None:
                continue
            if rng.random() < 0.4:             # rejeita: o desfazer tem de ser exato
                desfazer(est, lista)
                assert est.rotulo == antes_rot
                assert est.membros == antes_memb
                assert est.cobertura == antes_cob
        cob = cobertura_do_zero(g, est.membros)
        assert est.cobertura == cob
        assert est.custo == sum(1 for c in cob if c == 0)
        assert sorted(est.descobertas) == [e for e, c in enumerate(cob) if c == 0]
        # invariante: todo tile é clique e cada tesselação é partição
        for t in range(est.k):
            uniao = 0
            for i, m in enumerate(est.membros[t]):
                assert uniao & m == 0
                uniao |= m
                for v in range(g.n):
                    if (m >> v) & 1:
                        assert m & ~(g.adj[v] | (1 << v)) == 0
                        assert est.rotulo[t][v] == i
            assert uniao == (1 << g.n) - 1


def test_reprodutibilidade():
    p = ParametrosSA()
    for g in _grafos_aleatorios(5, 11):
        a = resolver(g, 42, p)
        b = resolver(g, 42, p)
        for chave in ("T_SA", "cobertura", "iteracoes_totais", "niveis_k_tentados"):
            assert a[chave] == b[chave]


def test_resultados_validos_em_grafos_aleatorios():
    p = ParametrosSA()
    for g in _grafos_aleatorios(30, 3):
        r = resolver(g, g.indice, p)
        assert g.is_ <= r["T_SA"] <= r["k_inicial"] <= 2 * g.delta - 1
        assert verificar_execucao(linha_execucao(g, r)) == []


def test_coloracao_gulosa_por_vertice():
    for g in _grafos_aleatorios(60, 13):
        cor, q = coloracao_gulosa_por_vertice(g.adj, g.n, g.id_aresta, g.m)
        # entre Delta e 2*Delta - 1 cores, todas usadas
        assert g.delta <= q <= 2 * g.delta - 1 and sorted(set(cor)) == list(range(q))
        # coloração própria: arestas com extremo em comum têm cores diferentes
        for e, (u, v) in enumerate(g.arestas):
            for f, (a, b) in enumerate(g.arestas):
                if e < f and {u, v} & {a, b}:
                    assert cor[e] != cor[f]
        # determinística
        assert coloracao_gulosa_por_vertice(g.adj, g.n, g.id_aresta, g.m) == (cor, q)


def test_ordem_maior_grau_primeiro():
    g = grafo_de_networkx(nx.star_graph(4))      # centro 0 com grau 4
    assert ordem_dos_vertices(g.adj, g.n)[0] == 0
    graus = [bin(g.adj[v]).count("1") for v in ordem_dos_vertices(g.adj, g.n)]
    assert graus == sorted(graus, reverse=True)


def test_solucao_inicial_cobre_tudo():
    for g in _grafos_aleatorios(30, 17):
        tess = solucao_inicial(g)
        for tiles in tess:
            uniao = 0
            for m in tiles:
                assert bin(m).count("1") == 2 and uniao & m == 0
                uniao |= m
        assert Estado(g, tess).custo == 0


def test_resultado_pode_ficar_acima_de_delta_mais_1_so_como_aviso():
    """Uma linha com T_SA = k_inicial > Delta+1 (válida) não é violação."""
    g = grafo_de_networkx(nx.star_graph(3))      # Delta = 3, is = 3; 5 tesselações > Delta+1
    linha = linha_execucao(g, {"k_inicial": 5, "T_SA": 5, "gap": 2, "bem_tesselavel": False,
                               "cobertura": "0-1;0-2;0-3;;"})
    assert verificar_execucao(linha) == []
    # mas acima do que a gulosa pode usar (2*Delta - 1 = 5) é violação
    linha_ruim = dict(linha, k_inicial="6")
    assert verificar_execucao(linha_ruim) != []


def test_graph6_do_verificador_igual_ao_networkx():
    for g in _grafos_aleatorios(20, 9):
        n, viz = decodificar_graph6(g.graph6)
        n2, adj = adj_de_graph6(g.graph6)
        assert n == n2
        for v in range(n):
            assert sum(1 << u for u in viz[v]) == adj[v]


def _csv_de_entrada():
    padrao = os.environ.get("TESSELACAO_CSV")
    if padrao:
        return padrao
    aqui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for p in (os.path.join(aqui, "..", "dados", "*.csv"), os.path.join(aqui, "..", "*.csv")):
        if glob.glob(p):
            return p
    return None


def test_coluna_is_do_csv_amostra():
    """Confere a coluna is (e a estrela) do CSV contra a força bruta, numa amostra.
    Procura o CSV em $TESSELACAO_CSV, ../dados/*.csv ou ../*.csv."""
    padrao = _csv_de_entrada()
    if not padrao:
        pytest.skip("CSV de entrada não encontrado (defina TESSELACAO_CSV)")
    rng = random.Random(0)
    amostra = []
    for i, ln in enumerate(ler_linhas([padrao])):
        # amostragem por reservatório de 500 linhas
        if len(amostra) < 500:
            amostra.append(ln)
        else:
            j = rng.randrange(i + 1)
            if j < 500:
                amostra[j] = ln
    for ln in amostra:
        g = grafo_da_linha(ln)
        assert calcular_is(g.adj, g.n)[0] == g.is_, f"indice {g.indice}"
        assert g.delta == int(ln["grau_max"])
        assert eh_estrela_induzida(g.adj, g.centro, g.folhas)
        assert len(g.folhas) == g.is_
