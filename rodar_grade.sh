#!/bin/bash
# Calibração (Seção 5.5): 12 combinações de T0 e alpha + temperatura baixa, nos grafos com 1 <= n <= 9.
# Uma execução por grafo; 5 sementes para n <= 8 e 3 para n = 9. Retoma de onde parou.
set -e
cd "$(dirname "$0")"
CONFIGS=()
for T0 in 0.5 1 2 5; do
  for a in 0.90 0.95 0.99; do CONFIGS+=("$T0 $a 1e-3 T0_${T0}_alpha_${a}"); done
done
CONFIGS+=("0.01 0.95 1e-5 temperatura_baixa")
for cfg in "${CONFIGS[@]}"; do
  set -- $cfg
  for s in 0 1 2 3 4; do
    python3 executar.py instancias/grafos_n1a8.csv --execucoes 1 --semente-base $s --total 12113 \
      --T0 $1 --alpha $2 --Tmin $3 --saida resultados_grade/n1a8/$4/seed_$s/execucoes.csv
  done
  for s in 0 1 2; do
    python3 executar.py instancias/grafos_n9.csv --execucoes 1 --semente-base $s --total 261080 \
      --T0 $1 --alpha $2 --Tmin $3 --saida resultados_grade/n9/$4/seed_$s/execucoes.csv
  done
done
for f in resultados_grade/*/*/seed_*/execucoes.csv; do
  echo -n "$f: "; python3 verificador.py $f | tail -1
done
python3 analise_n1a9.py --exato instancias/exato_n1a8.csv instancias/exato_n9.csv \
  --raiz resultados_grade | tee resultados_grade/analise_n1a9.txt
echo "FIM"
