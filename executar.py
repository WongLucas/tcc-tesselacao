"""
CLI principal: roda o SA (sa.py) sobre os grafos dos CSVs, em paralelo, com gravação
incremental e retomada.

Embasamento dos parâmetros padrão (T0, alpha, Tmin, L): ver docstring de sa.py
(Metropolis et al., 1953; Kirkpatrick, Gelatt e Vecchi, 1983; Dowsland, 1993; TCC SA/AG no PRC).

Semente de cada execução: semente_base + indice * 1000 + execucao (random.Random local).
"""

import argparse
import csv
import math
import os
import random
import sys
import time
from multiprocessing import Pool

from grafo import grafo_da_linha, ler_linhas
from sa import ParametrosSA, resolver

TOTAL_N9 = 261_080

COLUNAS_EXECUCOES = ["indice", "graph6", "m", "delta", "is", "k_inicial", "T_SA", "gap",
                     "bem_tesselavel", "execucao", "semente", "tempo_cpu_s",
                     "iteracoes_totais", "niveis_k_tentados", "falhou_no_inicio", "cobertura"]


def semente_de(semente_base, indice, execucao):
    return semente_base + indice * 1000 + execucao


# ---------------------------------------------------------------- trabalho de um grafo

_PARAMS = None
_SEMENTE_BASE = 0


def _inicializar(params, semente_base):
    global _PARAMS, _SEMENTE_BASE
    _PARAMS = params
    _SEMENTE_BASE = semente_base


def rodar_grafo(tarefa):
    """tarefa = (linha_csv, [execuções pendentes]). Devolve as linhas de saída."""
    linha, execucoes = tarefa
    g = grafo_da_linha(linha)
    saida = []
    for ex in execucoes:
        semente = semente_de(_SEMENTE_BASE, g.indice, ex)
        r = resolver(g, semente, _PARAMS)
        saida.append([g.indice, g.graph6, g.m, g.delta, g.is_, r["k_inicial"], r["T_SA"],
                      r["gap"], int(r["bem_tesselavel"]), ex, semente,
                      f"{r['tempo_cpu_s']:.6f}", r["iteracoes_totais"],
                      r["niveis_k_tentados"], int(r["falhou_no_inicio"]), r["cobertura"]])
    return saida


# ---------------------------------------------------------------- seleção dos grafos

def amostra_estratificada(linhas, tamanho, semente):
    """Amostra estratificada por is: alocação proporcional, pelo menos 1 por estrato."""
    rng = random.Random(semente)
    estratos = {}
    for ln in linhas:
        estratos.setdefault(int(ln["is"]), []).append(ln)
    total = len(linhas)
    escolhidas = []
    for valor in sorted(estratos):
        grupo = estratos[valor]
        q = max(1, round(tamanho * len(grupo) / total))
        escolhidas.extend(rng.sample(grupo, min(q, len(grupo))))
    escolhidas.sort(key=lambda ln: int(ln["indice"]))
    return escolhidas


def selecionar(args):
    linhas = list(ler_linhas(args.entradas))
    # Decisão: --inicio/--fim são posições (0-based, fim exclusivo) na ordem das linhas
    # dos CSVs, assim "--inicio 0 --fim 2000" são exatamente os 2.000 primeiros grafos.
    fim = len(linhas) if args.fim is None else args.fim
    linhas = linhas[args.inicio:fim]
    if args.amostra:
        linhas = amostra_estratificada(linhas, args.amostra, args.semente_base)
    return linhas


# ---------------------------------------------------------------- retomada

def ja_gravados(caminho):
    """Lê (indice, execucao) já gravados. Se a última linha ficou pela metade
    (interrupção), ela é cortada do arquivo antes de continuar."""
    feitos = set()
    if not os.path.exists(caminho) or os.path.getsize(caminho) == 0:
        return feitos
    with open(caminho, "rb+") as f:
        f.seek(0, os.SEEK_END)
        tamanho = f.tell()
        f.seek(max(0, tamanho - 1))
        if f.read(1) != b"\n":
            dados_fim = min(tamanho, 1 << 16)
            f.seek(tamanho - dados_fim)
            bloco = f.read(dados_fim)
            corte = bloco.rfind(b"\n")
            novo_tamanho = (tamanho - dados_fim + corte + 1) if corte >= 0 else 0
            f.truncate(novo_tamanho)
    with open(caminho, newline="", encoding="utf-8") as f:
        leitor = csv.reader(f)
        cabecalho = next(leitor, None)
        if cabecalho != COLUNAS_EXECUCOES:
            raise SystemExit(f"{caminho}: cabeçalho diferente do esperado; use outro --saida")
        for ln in leitor:
            if len(ln) == len(COLUNAS_EXECUCOES):
                feitos.add((int(ln[0]), int(ln[9])))
    return feitos


# ---------------------------------------------------------------- progresso

class Progresso:
    def __init__(self, total):
        self.total = total
        self.feitos = 0
        self.inicio = time.time()
        try:
            from tqdm import tqdm  # só se já estiver instalado
            self.barra = tqdm(total=total, unit="grafo")
        except ImportError:
            self.barra = None

    def avancar(self, q=1):
        self.feitos += q
        if self.barra is not None:
            self.barra.update(q)
            return
        agora = time.time()
        if self.feitos < self.total and agora - getattr(self, "_ultimo", 0) < 1.0:
            return                     # atualiza no máximo 1 vez por segundo
        self._ultimo = agora
        dec = agora - self.inicio
        eta = dec / self.feitos * (self.total - self.feitos) if self.feitos else 0
        sys.stderr.write(f"\r{self.feitos}/{self.total} grafos | "
                         f"{dec:7.1f}s decorridos | ETA {formatar(eta)}   ")
        sys.stderr.flush()

    def fechar(self):
        if self.barra is not None:
            self.barra.close()
        else:
            sys.stderr.write("\n")


def formatar(seg):
    seg = int(seg)
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h}h{m:02d}m{s:02d}s"


# ---------------------------------------------------------------- main

def argumentos(argv=None):
    ap = argparse.ArgumentParser(description="SA para cobertura por tesselação")
    ap.add_argument("entradas", nargs="+", help="CSVs de entrada (caminhos ou globs)")
    ap.add_argument("--saida", default="resultados/execucoes.csv")
    ap.add_argument("--execucoes", type=int, default=5)
    ap.add_argument("--semente-base", type=int, default=0)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--chunksize", type=int, default=None,
                    help="grafos por lote do Pool (padrão: até 200, ajustado ao nº de tarefas)")
    ap.add_argument("--inicio", type=int, default=0)
    ap.add_argument("--fim", type=int, default=None)
    ap.add_argument("--amostra", type=int, default=None, help="amostra estratificada por is")
    ap.add_argument("--T0", type=float, default=1.0)
    ap.add_argument("--alpha", type=float, default=0.95)
    ap.add_argument("--Tmin", type=float, default=1e-3)
    ap.add_argument("--fator-L", type=float, default=1.0)
    ap.add_argument("--p-m2", type=float, default=0.7)
    ap.add_argument("--total", type=int, default=TOTAL_N9,
                    help="nº total de grafos usado na estimativa de tempo (padrão: 261080)")
    ap.add_argument("--bloco-flush", type=int, default=50, help="grafos entre flushes")
    return ap.parse_args(argv)


def main(argv=None):
    args = argumentos(argv)
    params = ParametrosSA(T0=args.T0, alpha=args.alpha, Tmin=args.Tmin,
                          fator_L=args.fator_L, p_m2=args.p_m2)
    linhas = selecionar(args)

    os.makedirs(os.path.dirname(args.saida) or ".", exist_ok=True)
    # Registra os CSVs de entrada ao lado da saída: o verificador os usa para checar
    # as estrelas (centro_estrela, folhas_estrela) sem precisar de outro argumento.
    from grafo import expandir_caminhos
    with open(os.path.join(os.path.dirname(args.saida) or ".", "entradas.txt"), "w",
              encoding="utf-8") as f:
        for c in expandir_caminhos(args.entradas):
            f.write(os.path.abspath(c) + "\n")
    feitos = ja_gravados(args.saida)
    tarefas = []
    for ln in linhas:
        idx = int(ln["indice"])
        pend = [e for e in range(args.execucoes) if (idx, e) not in feitos]
        if pend:
            tarefas.append((ln, pend))
    print(f"{len(linhas)} grafos selecionados; {len(linhas) - len(tarefas)} já completos; "
          f"{len(tarefas)} a rodar", file=sys.stderr)
    if not tarefas:
        return

    novo = not os.path.exists(args.saida) or os.path.getsize(args.saida) == 0
    workers = max(1, args.workers or 1)
    # Decisão: chunksize de até 200 grafos (5 execuções cada), reduzido quando há poucas
    # tarefas para não deixar workers ociosos no fim.
    chunk = args.chunksize or max(1, min(200, math.ceil(len(tarefas) / (workers * 8))))

    inicio_parede = time.time()
    cpu_total = 0.0
    prog = Progresso(len(tarefas))
    with open(args.saida, "a", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        if novo:
            escritor.writerow(COLUNAS_EXECUCOES)
            f.flush()
        if workers == 1:
            _inicializar(params, args.semente_base)
            resultados = map(rodar_grafo, tarefas)
            pool = None
        else:
            pool = Pool(workers, initializer=_inicializar, initargs=(params, args.semente_base))
            resultados = pool.imap_unordered(rodar_grafo, tarefas, chunksize=chunk)
        try:
            desde_flush = 0
            for linhas_saida in resultados:
                escritor.writerows(linhas_saida)
                cpu_total += sum(float(x[11]) for x in linhas_saida)
                desde_flush += 1
                if desde_flush >= args.bloco_flush:
                    f.flush()
                    desde_flush = 0
                prog.avancar()
            f.flush()
        finally:
            if pool is not None:
                pool.terminate()
                pool.join()
            prog.fechar()

    parede = time.time() - inicio_parede
    n_feitos = len(tarefas)
    print(f"\nConcluído: {n_feitos} grafos em {formatar(parede)} (parede, {workers} workers); "
          f"CPU somada do SA = {cpu_total:.1f}s "
          f"({cpu_total / n_feitos:.3f}s por grafo, {args.execucoes} execuções)")
    est_parede = parede / n_feitos * args.total
    est_cpu = cpu_total / n_feitos * args.total
    print(f"Estimativa para {args.total:,} grafos: ~{formatar(est_parede)} de parede com "
          f"{workers} workers (CPU total ~{formatar(est_cpu)}). Vale se a amostra for "
          f"representativa do arquivo.".replace(",", "."))


if __name__ == "__main__":
    main()
