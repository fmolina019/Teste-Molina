#!/bin/bash
# Termina (e assim acorda a sessão) quando surgir votação nova da matéria:
#  - nominal: aparece no estado do monitor (conferido a cada 15 s)
#  - qualquer uma, inclusive destaque simbólico: aparece na listagem da Câmara do dia (a cada 60 s)
# uso: teste/vigia.sh <pasta> <prefixo do id>   ex.: teste/vigia.sh monitor2dez 2562481-
E=/home/user/Teste-Molina/prototipo/saida/$1/estado.json; P=$2
conta() { python3 -c "import json;print(sum(1 for k in json.load(open('$E'))['votos'] if k.split(':',1)[1].startswith('$P')))" 2>/dev/null || echo 0; }
lista() { cd /home/user/Teste-Molina/prototipo && python3 -c "
import coletor as c, datetime as dt
d=dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date().isoformat()
print(sum(1 for v in c.camara_listar(d, c.Cronometro()) if str(v['id']).startswith('$P')))" 2>/dev/null || echo -1; }
base=$(conta); lbase=$(lista); k=0
while true; do
  n=$(conta); if [ "$n" -gt "$base" ]; then echo "NOVA VOTACAO NOMINAL da matéria $P: $base -> $n"; exit 0; fi
  k=$((k+1)); if [ $((k % 4)) -eq 0 ]; then l=$(lista); if [ "$lbase" -ge 0 ] && [ "$l" -gt "$lbase" ]; then echo "NOVA VOTACAO (listagem) da matéria $P: $lbase -> $l"; exit 0; fi; [ "$lbase" -lt 0 ] && lbase=$l; fi
  sleep 15
done
