#!/bin/bash
# Rodada de hora em hora dos vigias da PEC 32/2015 e do PL 2720/2023 (15 a 19/12 e 21 a 22/12/2026). Ver teste/rotina_15dez.md.
# Garante o monitor (destacado, sobrevive entre rodadas), mata os vigias velhos e resume a última hora.
cd /home/user/Teste-Molina/prototipo || exit 1
P=monitor15dez; FIM_TS=$(date -d 2026-12-22T09:00:00Z +%s)
if [ "$(date +%s)" -ge "$FIM_TS" ]; then echo FIM; exit 0; fi
pkill -f "teste/vigia.sh $P" 2>/dev/null
if ! pgrep -f "monitor.py .*--pasta $P" >/dev/null; then
  D=$(( FIM_TS - $(date +%s) ))
  setsid nohup python3 monitor.py --intervalo 30 --recheck 600 --dias 7 --duracao "$D" --pasta $P >> saida/$P.log 2>&1 < /dev/null &
  disown; echo "MONITOR RELANCADO"
fi
python3 - "$P" <<'PY'
import json, sys, time
e = json.load(open(f"saida/{sys.argv[1]}/estado.json"))
pec = sorted(k for k in e["votos"] if k.split(":", 1)[1].startswith("1228863-"))
pl = sorted(k for k, m in e["meta"].items() if m.get("materia") == "PL 2720/2023")
print("votacoes no estado", len(e["votos"]), "| PEC 32/2015", pec or "nenhuma", "| PL 2720/2023", pl or "nenhuma")
PY
grep -E "^erro" saida/$P.log | tail -2
grep -E "^SESSAO" saida/$P.log | tail -1
