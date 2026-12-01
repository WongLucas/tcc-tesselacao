#!/bin/bash
# k-regulares (Seção 5.7): k = 3 com n = 24, 50, 76 e k = 4 com n = 25, 50, 75, 100 grafos por n.
# Três configurações, 3 sementes, uma execução por grafo. Retoma de onde parou.
# Usa os grafos de instancias/regulares; só gera de novo se eles não existirem.
set -e
cd "$(dirname "$0")"
if [ ! -f instancias/regulares/regular3.csv ]; then
  python3 gerar_classes.py --classes regular3 --ns 24 50 76 --saida instancias/regulares/tmp3
  python3 gerar_classes.py --classes regular4 --ns 25 50 75 --saida instancias/regulares/tmp4
  mv instancias/regulares/tmp3/regular3.csv instancias/regulares/tmp4/regular4.csv instancias/regulares/
  cat instancias/regulares/tmp3/referencia.csv > instancias/regulares/referencia.csv
  tail -n +2 instancias/regulares/tmp4/referencia.csv >> instancias/regulares/referencia.csv
  rm -r instancias/regulares/tmp3 instancias/regulares/tmp4
fi
for classe in regular3 regular4; do
  for cfg in "2 0.95 1e-3 T0_2_alpha_0.95" "2 0.99 1e-3 T0_2_alpha_0.99" "0.01 0.95 1e-5 temperatura_baixa"; do
    set -- $cfg
    for s in 0 1 2; do
      python3 executar.py instancias/regulares/$classe.csv --execucoes 1 --semente-base $s --total 300 \
        --T0 $1 --alpha $2 --Tmin $3 --saida resultados_regulares/$classe/$4/seed_$s/execucoes.csv
    done
  done
done
for f in resultados_regulares/*/*/seed_*/execucoes.csv; do
  echo -n "$f: "; python3 verificador.py $f | tail -1
done
python3 analisar_classes.py --referencia instancias/regulares/referencia.csv \
  --rodadas resultados_regulares/*/*/seed_*/execucoes.csv | tee resultados_regulares/analise.txt
echo "FIM"
