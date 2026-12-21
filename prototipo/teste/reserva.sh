#!/bin/bash
# Reserva das listas: roda numa SEGUNDA sessão (outro contêiner). Mantém um monitor próprio
# (pasta monitorreserva) e termina, acordando aquela sessão, quando surgir votação nominal nova
# ou voto retificado. Não publica nem faz commit: quem publica é a sessão principal.
# uso (de qualquer pasta, em segundo plano): bash prototipo/teste/reserva.sh
cd "$(dirname "$0")/.." || exit 1
P=monitorreserva
FIM_TS=$(date -d "2026-12-22 06:00 -0300" +%s); AGORA=$(date +%s)
INICIO_TS=$(date -d "2026-12-21 06:00 -0300" +%s)
if [ "$AGORA" -lt "$INICIO_TS" ]; then sleep $((INICIO_TS - AGORA)); AGORA=$(date +%s); fi
if [ "$AGORA" -ge "$FIM_TS" ]; then echo "FIM: prazo encerrado"; exit 0; fi
mkdir -p saida
if ! pgrep -f "monitor.py .*--pasta $P" >/dev/null; then
  setsid nohup python3 monitor.py --intervalo 30 --recheck 600 --dias 7 --duracao $((FIM_TS - AGORA)) --pasta $P \
    >> saida/$P.log 2>&1 < /dev/null &
  echo "monitor da reserva iniciado"
fi
conta() { python3 -c "
import json,sys; sys.path.insert(0,'teste'); import retificacoes as r
print(len(json.load(open('saida/$P/estado.json'))['votos']) + r.total('$P'))" 2>/dev/null || echo -1; }
# espera a carga inicial do monitor (estado.json gravado)
until [ "$(conta)" -ge 0 ]; do sleep 5; done; sleep 40
base=$(conta); echo "reserva vigiando a partir de $base"
while true; do
  n=$(conta); if [ "$n" -gt "$base" ]; then echo "NOVIDADE NA RESERVA: $base -> $n"; exit 0; fi
  if ! pgrep -f "monitor.py .*--pasta $P" >/dev/null; then echo "MONITOR DA RESERVA PAROU"; exit 2; fi
  sleep 10
done
