#!/bin/bash
# Regera os grafos conexos com 1 <= n <= 9 (nauty) e o T(G) exato de cada um.
# SOBRESCREVE os arquivos de instancias/. Precisa do nauty (no Ubuntu: sudo apt install nauty).
set -e
cd "$(dirname "$0")"
GENG="${GENG:-nauty-geng}"   # em outras instalações o programa se chama só "geng"
for n in 1 2 3 4 5 6 7 8; do "$GENG" -cq $n; done | python3 metricas_grafos.py --saida instancias/grafos_n1a8.csv
"$GENG" -cq 9 | python3 metricas_grafos.py --saida instancias/grafos_n9.csv --processos 4
python3 exato.py instancias/grafos_n1a8.csv --saida resultados_exato_n1a8
python3 exato.py instancias/grafos_n9.csv --saida resultados_exato_n9
cp resultados_exato_n1a8/exato.csv instancias/exato_n1a8.csv
cp resultados_exato_n9/exato.csv instancias/exato_n9.csv
python3 verificador.py resultados_exato_n1a8/certificados.csv --grafos instancias/grafos_n1a8.csv | tail -1
python3 verificador.py resultados_exato_n9/certificados.csv --grafos instancias/grafos_n9.csv | tail -1
echo "FIM"
