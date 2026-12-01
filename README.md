# Simulated Annealing para a cobertura por tesselações

Código e instâncias do Trabalho de Conclusão de Curso de Lucas Wong Almeida (DCC/UFRRJ),
orientado pelo Prof. Daniel Fabio Domingues Posner. O programa procura coberturas por
tesselações com poucas tesselações usando *Simulated Annealing* (SA) e compara o resultado
com o valor exato T(G), nos grafos pequenos, e com o limite inferior is(G), nos maiores.

## Requisitos

- Python 3.8 ou mais novo (`python3`)
- `networkx` (usada só na geração das classes de grafos)
- `pytest` (só para os testes)
- nauty, apenas para gerar de novo os grafos com até 9 vértices (`sudo apt install nauty`)

```bash
pip install networkx pytest
```

## Estrutura

| Arquivo | Função |
|---|---|
| `grafo.py`, `construtivo.py`, `sa.py` | leitura dos grafos, solução inicial e o SA |
| `executar.py` | roda o SA em um CSV de grafos, em paralelo, com retomada |
| `verificador.py` | confere, de forma independente, cada cobertura devolvida |
| `exato.py` | T(G) e is(G) exatos por busca exaustiva (n <= 9) |
| `metricas_grafos.py` | converte a saída do `geng` (graph6) no CSV de entrada, com is(G) |
| `gerar_classes.py` | gera os grafos das classes, com is(G) calculado pela classe |
| `analise_n1a9.py`, `relatorio.py`, `analisar_classes.py` | tabelas do Capítulo 5 |
| `instancias/` | todas as instâncias usadas nos experimentos |
| `resumos/` | saídas das análises usadas nas tabelas do TCC |

Em `instancias/`:
- `grafos_n1a8.csv` e `grafos_n9.csv`: todos os grafos conexos com 1 a 9 vértices (`geng -c`);
- `exato_n1a8.csv` e `exato_n9.csv`: T(G), is(G) e uma cobertura ótima de cada grafo;
- `classes/` e `regulares/`: os grafos sorteados de cada classe e o T(G) de referência, quando conhecido.

## Testes

```bash
python3 -m pytest tests/ -q
TESSELACAO_CSV=instancias/grafos_n9.csv python3 -m pytest tests/ -q   # confere também o is(G) do CSV
```

## Reproduzindo os experimentos

Cada script retoma de onde parou se for interrompido, verifica todas as coberturas e, no fim,
imprime a tabela correspondente. Os resultados ficam nas pastas `resultados_*` (fora do git).

```bash
bash rodar_grade.sh       # calibração nos grafos com até 9 vértices (Seções 5.5 e 5.6; demora várias horas)
bash rodar_classes.sh     # bipartidos, threshold, cografos e cordais (Seção 5.7)
bash rodar_regulares.sh   # 3-regulares e 4-regulares (Seção 5.7)
```

A tabela de T(G) por n e a comparação com is(G) (Seção 5.3) saem de:

```bash
python3 relatorio.py --exato instancias/exato_n1a8.csv instancias/exato_n9.csv
```

Para gerar de novo os grafos com até 9 vértices e o T(G) exato (sobrescreve `instancias/`):

```bash
bash gerar_instancias.sh
```

As sementes são fixas: a semente de cada execução é calculada a partir do índice do grafo,
do número da execução e da semente base, então os resultados não dependem do número de
núcleos usados.
