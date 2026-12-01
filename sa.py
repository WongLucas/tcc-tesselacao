"""
Simulated Annealing para a cobertura por tesselação (versão de decisão, k decrescente).

Embasamento:
- SA e critério de aceitação: Metropolis et al. (1953); Kirkpatrick, Gelatt e Vecchi (1983).
- Iterações por isoterma proporcionais ao tamanho da instância (L = fator_L * n * k): Dowsland (1993).
- Resfriamento geométrico com alpha próximo de 1 e calibração empírica de T0, Tmin e alpha:
  TCC "Heurísticas SA e AG aplicadas ao Problema de Rotação de Culturas".
- Início em k = nº de cores da coloração gulosa de arestas (construtivo.py), que já é uma
  k-cobertura válida (T(G) <= chi'(G), Abreu et al., TCS 2020); parada em k = is(G), limite
  inferior (is(G) <= T(G)); bem tesselável quando T(G) = is(G) (Abreu et al., 2019).

Invariante: todo tile é clique. Um vértice v só entra num tile B se B está contido em N(v)
(membros[t][B] & ~adj[v] == 0), ou num tile novo unitário.
"""

import math
import random
import time
from dataclasses import dataclass

from construtivo import solucao_inicial
from grafo import bits, popcount


@dataclass
class ParametrosSA:
    T0: float = 1.0
    alpha: float = 0.95
    Tmin: float = 1e-3
    fator_L: float = 1.0
    p_m2: float = 0.7


# ====================================================================== estado

class Estado:
    """Solução com k tesselações.
    rotulo[t][v]  : id do tile de v na tesselação t
    membros[t][i] : bitmask do tile i da tesselação t (0 = id livre; há n ids por tesselação)
    cobertura[e]  : quantas tesselações cobrem a aresta e
    descobertas   : lista das arestas com cobertura 0 (pos[e] = posição nela, ou -1)
    """

    __slots__ = ("g", "n", "k", "rotulo", "membros", "cobertura", "descobertas", "pos")

    def __init__(self, g, tesselacoes):
        self.g = g
        n = self.n = g.n
        self.k = len(tesselacoes)
        self.rotulo = [[-1] * n for _ in range(self.k)]
        self.membros = [[0] * n for _ in range(self.k)]
        for t, tiles in enumerate(tesselacoes):
            prox = 0
            for mascara in tiles:
                for v in bits(mascara):
                    self.rotulo[t][v] = prox
                self.membros[t][prox] = mascara
                prox += 1
            for v in range(n):
                if self.rotulo[t][v] == -1:
                    self.rotulo[t][v] = prox
                    self.membros[t][prox] = 1 << v
                    prox += 1
        self.cobertura = cobertura_do_zero(g, self.membros)
        self.descobertas = []
        self.pos = [-1] * g.m
        for e, c in enumerate(self.cobertura):
            if c == 0:
                self._marcar_descoberta(e)

    # ---------------------------------------------------- lista de descobertas
    def _marcar_descoberta(self, e):
        self.pos[e] = len(self.descobertas)
        self.descobertas.append(e)

    def _desmarcar_descoberta(self, e):
        i = self.pos[e]
        ultimo = self.descobertas.pop()
        if ultimo != e:
            self.descobertas[i] = ultimo
            self.pos[ultimo] = i
        self.pos[e] = -1

    @property
    def custo(self):
        return len(self.descobertas)

    # ---------------------------------------------------- movimento elementar
    def delta_mover(self, t, v, B):
        """Delta do custo se v for para o tile B de t, sem aplicar:
        (nº de u em A com cobertura==1) - (nº de u em B com cobertura==0)."""
        ida = self.g.id_aresta[v]
        cob = self.cobertura
        A = self.rotulo[t][v]
        perde = sum(1 for u in bits(self.membros[t][A] & ~(1 << v)) if cob[ida[u]] == 1)
        ganha = sum(1 for u in bits(self.membros[t][B]) if cob[ida[u]] == 0)
        return perde - ganha

    def mover(self, t, v, B):
        """Tira v do seu tile A em t e coloca no tile B (id livre = tile novo unitário).
        Atualiza cobertura e descobertas em O(n). O desfazer é mover(t, v, A)."""
        ida = self.g.id_aresta[v]
        cob = self.cobertura
        memb = self.membros[t]
        A = self.rotulo[t][v]
        bit_v = 1 << v
        resto = memb[A] & ~bit_v
        memb[A] = resto
        while resto:
            baixo = resto & -resto
            e = ida[baixo.bit_length() - 1]
            cob[e] -= 1
            if cob[e] == 0:
                self._marcar_descoberta(e)
            resto ^= baixo
        alvo = memb[B]
        while alvo:
            baixo = alvo & -alvo
            e = ida[baixo.bit_length() - 1]
            if cob[e] == 0:
                self._desmarcar_descoberta(e)
            cob[e] += 1
            alvo ^= baixo
        memb[B] |= bit_v
        self.rotulo[t][v] = B

    def slot_livre(self, t):
        """Primeiro id de tile vazio em t. Existe sempre que algum tile tem >= 2 vértices."""
        memb = self.membros[t]
        for i in range(self.n):
            if memb[i] == 0:
                return i
        raise RuntimeError("sem id livre (não deveria acontecer)")

    # ---------------------------------------------------- cópia e saída
    def copiar(self):
        novo = Estado.__new__(Estado)
        novo.g = self.g
        novo.n = self.n
        novo.k = self.k
        novo.rotulo = [r[:] for r in self.rotulo]
        novo.membros = [m[:] for m in self.membros]
        novo.cobertura = self.cobertura[:]
        novo.descobertas = self.descobertas[:]
        novo.pos = self.pos[:]
        return novo

    def tesselacoes(self):
        """Lista de tesselações, cada uma com os bitmasks dos tiles não unitários."""
        return [sorted(m for m in memb if popcount(m) >= 2) for memb in self.membros]


def cobertura_do_zero(g, membros):
    """Recalcula a cobertura a partir dos tiles (usado na construção e nos testes)."""
    cob = [0] * g.m
    for memb in membros:
        for mascara in memb:
            if popcount(mascara) < 2:
                continue
            vs = bits(mascara)
            for i, u in enumerate(vs):
                for w in vs[i + 1:]:
                    cob[g.id_aresta[u][w]] += 1
    return cob


def texto_cobertura(tesselacoes):
    """Formato compacto: tesselações por ';', tiles não unitários por '|', vértices por '-'."""
    partes = []
    for tiles in tesselacoes:
        tiles_ord = sorted(tiles, key=lambda m: bits(m))
        partes.append("|".join("-".join(str(v) for v in bits(m)) for m in tiles_ord))
    return ";".join(partes)


# ====================================================================== vizinhança

def movimento_m1(est, rng):
    """M1 (realocar vértice): sorteia t e v; destino sorteado entre os tiles de t contidos
    em N(v) (exceto o atual) e a opção 'tile novo unitário'. Devolve a lista de desfazer."""
    g = est.g
    t = rng.randrange(est.k)
    v = rng.randrange(est.n)
    rot = est.rotulo[t]
    memb = est.membros[t]
    adj_v = g.adj[v]
    A = rot[v]
    candidatos = []
    vistos = 0
    viz = adj_v
    while viz:                         # só tiles com algum vizinho de v podem ser destino
        baixo = viz & -viz
        B = rot[baixo.bit_length() - 1]
        viz ^= baixo
        if B == A or (vistos >> B) & 1:
            continue
        vistos |= 1 << B
        if memb[B] & ~adj_v == 0:
            candidatos.append(B)
    if memb[A] != (1 << v):            # se v já está sozinho, "tile novo" não muda nada
        candidatos.append(-1)
    if not candidatos:
        return None
    B = candidatos[rng.randrange(len(candidatos))]
    if B == -1:
        B = est.slot_livre(t)
    est.mover(t, v, B)
    return [(t, v, A)]


def movimento_m2(est, rng):
    """M2 (cobrir aresta descoberta): sorteia uma aresta descoberta uv e uma tesselação t.
    Tenta: v -> tile de u; senão u -> tile de v; senão cria o tile {u, v}.
    Decisão: a orientação (quem é u e quem é v) é sorteada, para não favorecer o
    vértice de maior índice."""
    g = est.g
    e = est.descobertas[rng.randrange(len(est.descobertas))]
    u, v = g.arestas[e]
    if rng.random() < 0.5:
        u, v = v, u
    t = rng.randrange(est.k)
    rot = est.rotulo[t]
    memb = est.membros[t]
    Au = rot[u]
    Av = rot[v]
    if memb[Au] & ~g.adj[v] == 0:
        est.mover(t, v, Au)
        return [(t, v, Av)]
    if memb[Av] & ~g.adj[u] == 0:
        est.mover(t, u, Av)
        return [(t, u, Au)]
    # Au tem >= 2 vértices (tem um não vizinho de v além de u), logo há id livre
    C = est.slot_livre(t)
    est.mover(t, u, C)
    est.mover(t, v, C)
    return [(t, v, Av), (t, u, Au)]    # desfazer na ordem inversa


def desfazer(est, lista):
    for (t, v, A) in lista:
        est.mover(t, v, A)


# ====================================================================== SA

def simulated_annealing(est, p, rng, L):
    """Esquema do SA (Kirkpatrick et al., 1983) com aceitação de Metropolis (1953).
    Devolve (melhor_estado, melhor_custo, iterações)."""
    melhor = est.copiar()
    melhor_custo = est.custo
    iteracoes = 0
    T = p.T0
    exp = math.exp
    aleatorio = rng.random
    while T > p.Tmin and melhor_custo > 0:
        for _ in range(L):
            iteracoes += 1
            antes = len(est.descobertas)
            if antes > 0 and aleatorio() < p.p_m2:
                lista = movimento_m2(est, rng)
            else:
                lista = movimento_m1(est, rng)
            if lista is None:
                continue
            d = len(est.descobertas) - antes
            if d <= 0 or aleatorio() < exp(-d / T):
                if d < 0 and len(est.descobertas) < melhor_custo:
                    melhor_custo = len(est.descobertas)
                    melhor = est.copiar()
                    if melhor_custo == 0:
                        break
            else:
                desfazer(est, lista)
        T *= p.alpha
    return melhor, melhor_custo, iteracoes


def remover_tesselacao_menos_util(est, rng):
    """Remove a tesselação com menos arestas cobertas exclusivamente por ela
    (cobertura == 1), com desempate aleatório. Devolve as k-1 tesselações restantes."""
    g = est.g
    exclusivas = [0] * est.k
    for e, c in enumerate(est.cobertura):
        if c == 1:
            u, v = g.arestas[e]
            for t in range(est.k):
                if est.rotulo[t][u] == est.rotulo[t][v]:
                    exclusivas[t] += 1
                    break
    menor = min(exclusivas)
    candidatas = [t for t in range(est.k) if exclusivas[t] == menor]
    escolhida = candidatas[rng.randrange(len(candidatas))]
    tess = est.tesselacoes()
    return [tess[t] for t in range(est.k) if t != escolhida]


def calcular_L(p, n, k):
    return max(1, int(round(p.fator_L * n * k)))


def resolver(g, semente, p):
    """Laço de k decrescente (seção 3 do escopo). Devolve um dict com o resultado."""
    rng = random.Random(semente)
    inicio_cpu = time.process_time()

    # Solução inicial: coloração gulosa de arestas; com k = nº de cores ela já cobre tudo.
    est = Estado(g, solucao_inicial(g))
    k = est.k
    k_inicial = k
    assert est.custo == 0
    iteracoes = 0
    niveis = 0

    melhor_k, melhor_tess = k, est.tesselacoes()
    while k > g.is_:                   # parada: k == is(G) é ótimo provado
        restantes = remover_tesselacao_menos_util(est, rng)
        k -= 1
        est = Estado(g, restantes)     # recalcula cobertura e custo
        est, custo, it = simulated_annealing(est, p, rng, calcular_L(p, g.n, k))
        iteracoes += it
        niveis += 1
        if custo == 0:
            melhor_k, melhor_tess = k, est.tesselacoes()
        else:
            break                      # SA não achou k-cobertura -> resultado = k + 1

    tempo = time.process_time() - inicio_cpu
    return {
        "k_inicial": k_inicial,
        "T_SA": melhor_k,
        "gap": melhor_k - g.is_,
        "bem_tesselavel": melhor_k == g.is_,
        "tempo_cpu_s": tempo,
        "iteracoes_totais": iteracoes,
        "niveis_k_tentados": niveis,
        "falhou_no_inicio": False,     # obsoleto (não há mais exigência de Delta+1); sempre 0
        "tesselacoes": melhor_tess,
        "cobertura": texto_cobertura(melhor_tess),
    }
