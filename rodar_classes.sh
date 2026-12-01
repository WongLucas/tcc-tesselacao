#!/bin/bash
# Classes (Seção 5.7): bipartidos, threshold, cografos e cordais, n = 15, 30, 50, 100 grafos por n.
# Três configurações, 3 sementes, uma execução por grafo. Retoma de onde parou.
# Usa os grafos de instancias/classes; só gera de novo se eles não existirem.
set -e
cd "$(dirname "$0")"
[ -f instancias/classes/bipartido.csv ] || \
  python3 gerar_classes.py --classes bipartido threshold cografo cordal --saida instancias/classes
for classe in bipartido threshold cordal cografo; do
  for cfg in "2 0.95 1e-3 T0_2_alpha_0.95" "2 0.99 1e-3 T0_2_alpha_0.99" "0.01 0.95 1e-5 temperatura_baixa"; do
    set -- $cfg
    for s in 0 1 2; do
      python3 executar.py instancias/classes/$classe.csv --execucoes 1 --semente-base $s --total 300 \
        --T0 $1 --alpha $2 --Tmin $3 --saida resultados_classes/$classe/$4/seed_$s/execucoes.csv
    done
  done
done
for f in resultados_classes/*/*/seed_*/execucoes.csv; do
  echo -n "$f: "; python3 verificador.py $f --sem-maximo | tail -1
done
python3 analisar_classes.py --referencia instancias/classes/referencia.csv \
  --rodadas resultados_classes/*/*/seed_*/execucoes.csv | tee resultados_classes/analise.txt
echo "FIM"
