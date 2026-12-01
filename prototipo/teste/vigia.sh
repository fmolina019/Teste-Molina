#!/bin/bash
# Termina (e assim acorda a sessão) quando surgir no estado do monitor uma votação nova da matéria.
# uso: teste/vigia.sh <pasta> <prefixo do id>   ex.: teste/vigia.sh monitor2dez 2562481-
E=/home/user/Teste-Molina/prototipo/saida/$1/estado.json
conta() { python3 -c "import json,sys;print(sum(1 for k in json.load(open('$E'))['votos'] if k.split(':',1)[1].startswith('$2')))" 2>/dev/null || echo 0; }
base=$(conta)
while true; do n=$(conta); if [ "$n" -gt "$base" ]; then echo "NOVA VOTACAO da matéria $2: $base -> $n"; exit 0; fi; sleep 15; done
