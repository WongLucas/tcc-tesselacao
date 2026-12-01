"""
T(G) e is(G) exatos, por busca exaustiva pela definição (algoritmo do autor, adaptado).

T(G):
  1) gera TODAS as partições de {0, ..., n-1} (número de Bell; B(8) = 4.140, B(9) = 21.147).
     Isso não depende do grafo: é feito uma única vez para cada n;
  2) para cada grafo, fica com as partições que são tesselações (todo bloco é clique) e, entre
     elas, só com as MAXIMAIS (padrão; desligue com --puro);
  3) para k = max(is(G), 1), ..., Delta(G)+1, testa as combinações de k tesselações na ordem
     lexicográfica; a primeira cuja união cobre E(G) dá T(G). Para G sem arestas, T(G) = 0.
is(G):
  pela definição: para cada vértice v, testa os subconjuntos de N(v) do maior para o menor;
  o primeiro conjunto independente encontrado é a maior estrela induzida com centro v.

Tesselação maximal: nenhum par de blocos tem união que seja clique. O filtro não muda T(G):
  juntar dois blocos cuja união é clique gera outra tesselação, que cobre todas as arestas da
  anterior e mais algumas; repetindo isso, toda tesselação vira uma maximal que cobre pelo menos
  as mesmas arestas. Logo existe k-cobertura se e só se existe k-cobertura por tesselações
  maximais. (Basta testar pares: se a união de três ou mais blocos é clique, a de dois deles também é.)

Embasamento: is(G) <= T(G) <= chi'(G) <= Delta(G)+1 (Abreu et al., TCS 2020; Vizing, 1964),
por isso a busca começa em is(G) e sempre termina até Delta(G)+1.

Adaptações ao projeto (não mudam o resultado nem as combinações testadas):
- grafos lidos do mesmo CSV do SA (graph6), com adjacência em bitmask;
- cada partição é uma lista de blocos em bitmask; a cobertura de cada tesselação é um bitmask
  de arestas;
- as combinações são percorridas em profundidade, guardando a união parcial: são as mesmas
  combinações, na mesma ordem de itertools.combinations, sem refazer a união desde o início;
- execução em paralelo, gravação incremental e retomada (pula os graph6 já gravados).

Saídas (pasta --saida):
- exato.csv: indice, graph6, n, m, delta, is, is_confere_csv, T, bem_tesselavel, particoes,
  tesselacoes, combinacoes_testadas, tempo_cpu_s, cobertura (certificado);
- certificados.csv: o mesmo certificado no formato de execucoes.csv (T_SA = T), para conferir com
  python verificador.py <saida>/certificados.csv --grafos <csv de entrada>.
"""

import argparse
import csv
import os
import sys
import time
from itertools import combinations
from multiprocessing import Pool

from grafo import adj_de_graph6, bits, ler_linhas, lista_arestas
from sa import texto_cobertura

COLUNAS_EXATO = ["indice", "graph6", "n", "m", "delta", "is", "is_confere_csv", "T",
                 "bem_tesselavel", "filtro", "particoes", "tesselacoes", "tesselacoes_usadas",
                 "combinacoes_testadas", "tempo_cpu_s", "cobertura"]
COLUNAS_CERT = ["indice", "graph6", "m", "delta", "is", "k_inicial", "T_SA", "gap",
                "bem_tesselavel", "execucao", "semente", "tempo_cpu_s", "iteracoes_totais",
                "niveis_k_tentados", "falhou_no_inicio", "cobertura"]


# ------------------------------------------------------------------ partições (uma vez por n)

def todas_particoes(n):
    """Todas as partições de {0..n-1}; cada partição é uma lista de blocos em bitmask."""
    resultado = []
    blocos = []

    def rec(i):
        if i == n:
            resultado.append(list(blocos))
            return
        for j in range(len(blocos)):       # i entra num bloco existente...
            blocos[j] |= 1 << i
            rec(i + 1)
            blocos[j] &= ~(1 << i)
        blocos.append(1 << i)              # ...ou abre um bloco novo
        rec(i + 1)
        blocos.pop()

    rec(0)
    return resultado


_PARTICOES = {}


def particoes_de(n):
    if n not in _PARTICOES:
        _PARTICOES[n] = todas_particoes(n)
    return _PARTICOES[n]


# ------------------------------------------------------------------ is(G) pela definição

def is_por_definicao(adj, n):
    """Maior estrela induzida: para cada v, subconjuntos de N(v) do maior para o menor."""
    melhor, centro, folhas = 0, -1, []
    for v in range(n):
        viz = bits(adj[v])
        for tam in range(len(viz), melhor, -1):
            achou = None
            for comb in combinations(viz, tam):
                if all(not (adj[a] >> b) & 1 for a, b in combinations(comb, 2)):
                    achou = comb
                    break
            if achou is not None:
                melhor, centro, folhas = tam, v, list(achou)
                break
    return melhor, centro, folhas


# ------------------------------------------------------------------ T(G) pela definição

def eh_tesselacao(adj, particao):
    """Uma partição é tesselação se todo bloco é clique em G."""
    for bloco in particao:
        for v in bits(bloco):
            if bloco & ~(adj[v] | (1 << v)):
                return False
    return True


def eh_clique(mascara, adj):
    v = mascara
    while v:
        baixo = v & -v
        if mascara & ~(adj[baixo.bit_length() - 1] | baixo):
            return False
        v ^= baixo
    return True


def eh_maximal(adj, particao):
    """Tesselação maximal: nenhum par de blocos tem união que seja clique."""
    for i in range(len(particao)):
        for j in range(i + 1, len(particao)):
            if eh_clique(particao[i] | particao[j], adj):
                return False
    return True


def cobertura_da(particao, id_aresta):
    """Bitmask das arestas cobertas pela tesselação."""
    c = 0
    for bloco in particao:
        vs = bits(bloco)
        for i, u in enumerate(vs):
            for w in vs[i + 1:]:
                c |= 1 << id_aresta[u][w]
    return c


def numero_tesselavel(adj, n, is_g, maximais=True):
    """Devolve (T, tesselações da cobertura, nº de tesselações, nº de tesselações usadas na
    busca, nº de combinações testadas). Com maximais=True, a busca usa só as maximais."""
    arestas, id_aresta = lista_arestas(adj, n)
    if not arestas:
        return 0, [], 0, 0, 0
    todas = (1 << len(arestas)) - 1
    todas_tess = [p for p in particoes_de(n) if eh_tesselacao(adj, p)]
    tess = [p for p in todas_tess if eh_maximal(adj, p)] if maximais else todas_tess
    cob = [cobertura_da(p, id_aresta) for p in tess]
    N = len(tess)
    delta = max(bin(a).count("1") for a in adj)
    testadas = 0
    escolhidas = []

    def busca(inicio, falta, uniao):
        """Percorre as combinações de 'falta' tesselações a partir de 'inicio', em ordem
        lexicográfica; devolve True na primeira cuja união cobre todas as arestas."""
        nonlocal testadas
        if falta == 1:
            precisa = todas & ~uniao
            for i in range(inicio, N):
                testadas += 1
                if cob[i] & precisa == precisa:
                    escolhidas.append(i)
                    return True
            return False
        for i in range(inicio, N - falta + 1):
            escolhidas.append(i)
            if busca(i + 1, falta - 1, uniao | cob[i]):
                return True
            escolhidas.pop()
        return False

    for k in range(max(is_g, 1), delta + 2):
        escolhidas.clear()
        if busca(0, k, 0):
            return k, [tess[i] for i in escolhidas], len(todas_tess), N, testadas
    raise RuntimeError("impossível: Vizing garante T(G) <= Delta(G)+1")


# ------------------------------------------------------------------ um grafo

_MAXIMAIS = True


def _inicializar(maximais):
    global _MAXIMAIS
    _MAXIMAIS = maximais


def resolver_linha(linha):
    inicio = time.process_time()
    n, adj = adj_de_graph6(linha["graph6"])
    m = sum(bin(a).count("1") for a in adj) // 2
    delta = max((bin(a).count("1") for a in adj), default=0)
    is_g, _, _ = is_por_definicao(adj, n)
    T, tess, n_tess, n_usadas, testadas = numero_tesselavel(adj, n, is_g, _MAXIMAIS)
    tempo = time.process_time() - inicio
    nao_unitarios = [sorted(b for b in p if bin(b).count("1") >= 2) for p in tess]
    cobertura = texto_cobertura(nao_unitarios)
    g6 = linha["graph6"].strip()
    exato = [linha["indice"], g6, n, m, delta, is_g, int(is_g == int(linha["is"])), T,
             int(T == is_g), "maximais" if _MAXIMAIS else "puro", len(particoes_de(n)), n_tess,
             n_usadas, testadas, f"{tempo:.6f}", cobertura]
    cert = [linha["indice"], g6, m, delta, is_g, delta + 1, T, T - is_g, int(T == is_g), 0, "",
            f"{tempo:.6f}", testadas, 0, 0, cobertura]
    return exato, cert


# ------------------------------------------------------------------ main

def ja_feitos(caminho):
    feitos = set()
    if os.path.exists(caminho) and os.path.getsize(caminho) > 0:
        with open(caminho, "rb+") as f:            # descarta uma última linha incompleta
            dados = f.read()
            if not dados.endswith(b"\n"):
                f.truncate(dados.rfind(b"\n") + 1)
        with open(caminho, newline="", encoding="utf-8") as f:
            leitor = csv.DictReader(f)
            if leitor.fieldnames not in (COLUNAS_EXATO, COLUNAS_CERT):
                sys.exit(f"{caminho} foi gerado por outra versão; use outro --saida")
            for ln in leitor:
                if ln.get("cobertura") is not None:
                    feitos.add(ln["graph6"])
    return feitos


def main(argv=None):
    ap = argparse.ArgumentParser(description="T(G) e is(G) exatos por busca exaustiva")
    ap.add_argument("entradas", nargs="+", help="CSVs no formato de grafos_n9.csv")
    ap.add_argument("--saida", default="resultados_exato")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--nmax", type=int, default=9, help="ignora grafos com mais vértices")
    ap.add_argument("--puro", action="store_true",
                    help="usa todas as tesselações (sem o filtro de maximais)")
    args = ap.parse_args(argv)

    os.makedirs(args.saida, exist_ok=True)
    cam_exato = os.path.join(args.saida, "exato.csv")
    cam_cert = os.path.join(args.saida, "certificados.csv")
    feitos = ja_feitos(cam_exato)
    if feitos:
        ja_feitos(cam_cert)                         # corta linha incompleta, se houver
    linhas = [ln for ln in ler_linhas(args.entradas)
              if int(ln["n"]) <= args.nmax and ln["graph6"].strip() not in feitos]
    linhas.sort(key=lambda ln: int(ln["n"]))        # n crescente: partições geradas uma vez
    print(f"{len(feitos)} grafos já feitos; {len(linhas)} a rodar", file=sys.stderr)
    if not linhas:
        return

    novo = not feitos
    with open(cam_exato, "a", newline="", encoding="utf-8") as fe, \
            open(cam_cert, "a", newline="", encoding="utf-8") as fc:
        we, wc = csv.writer(fe), csv.writer(fc)
        if novo:
            we.writerow(COLUNAS_EXATO)
            wc.writerow(COLUNAS_CERT)
        inicio = time.time()
        if args.workers > 1:
            pool = Pool(args.workers, initializer=_inicializar, initargs=(not args.puro,))
            resultados = pool.imap_unordered(resolver_linha, linhas, chunksize=16)
        else:
            _inicializar(not args.puro)
            pool, resultados = None, map(resolver_linha, linhas)
        try:
            ultimo = 0
            for i, (ex, ce) in enumerate(resultados, 1):
                we.writerow(ex)
                wc.writerow(ce)
                if time.time() - ultimo > 1 or i == len(linhas):
                    fe.flush()
                    fc.flush()
                    ultimo = time.time()
                    print(f"\r{i}/{len(linhas)} grafos | {time.time() - inicio:7.1f}s",
                          end="", file=sys.stderr)
        finally:
            if pool is not None:
                pool.terminate()
                pool.join()
    print(f"\nConcluído em {time.time() - inicio:.1f}s. Saída em {args.saida}/", file=sys.stderr)


if __name__ == "__main__":
    main()
