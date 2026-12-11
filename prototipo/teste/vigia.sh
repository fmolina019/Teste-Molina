#!/bin/bash
# Termina (e assim acorda a sessão) quando surgir votação nova da matéria:
#  - nominal: aparece no estado do monitor (conferido a cada 15 s)
#  - na listagem do dia (a cada 60 s), inclusive simbólica na Câmara ou votação do Senado ainda sem nomes
# uso: teste/vigia.sh <pasta> <matéria>
#   Câmara: prefixo do id da votação        ex.: teste/vigia.sh monitor2dez 2562481-
#   Senado: identificação da matéria        ex.: teste/vigia.sh monitor8dez "PL 2720/2023"
#   TODAS: qualquer votação nominal nova fora da PEC 32/2015 e do PL 2720/2023 (só pelo estado do monitor)
#   TUDO: qualquer votação nominal nova, de qualquer matéria (só pelo estado do monitor)
E=/home/user/Teste-Molina/prototipo/saida/$1/estado.json; P=$2
if [[ "$P" == */* ]]; then CASA=senado; else CASA=camara; fi
conta() { python3 - "$E" "$P" "$CASA" <<'PY' 2>/dev/null || echo 0
import json, sys
e, p, casa = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
if p == "TUDO":  # votação nova ou voto retificado depois que a lista saiu
    sys.path.insert(0, "/home/user/Teste-Molina/prototipo/teste"); import retificacoes
    print(len(e["votos"]) + retificacoes.total(sys.argv[1].split("/")[-2]))
elif p == "TODAS":  # qualquer votação fora das matérias com textos próprios
    print(sum(1 for k in e["votos"] if not k.split(":", 1)[1].startswith("1228863-")
              and e["meta"].get(k, {}).get("materia") != "PL 2720/2023"))
elif casa == "senado":
    print(sum(1 for k, m in e["meta"].items() if k.startswith("Senado:") and m.get("materia") == p))
else:
    print(sum(1 for k in e["votos"] if k.split(":", 1)[1].startswith(p)))
PY
}
lista() { cd /home/user/Teste-Molina/prototipo && python3 - "$P" "$CASA" <<'PY' 2>/dev/null || echo -1
import coletor as c, datetime as dt, sys
p, casa = sys.argv[1], sys.argv[2]
d = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date().isoformat()
if casa == "senado":
    import time; vs = c.get_json(f"{c.SENADO}/votacao?dataInicio={d}&dataFim={d}&_t={time.time_ns()}", "senado", "vigia")
    print(sum(1 for v in (vs if isinstance(vs, list) else []) if v.get("identificacao") == p))
else:
    print(sum(1 for v in c.camara_listar(d, c.Cronometro()) if str(v["id"]).startswith(p)))
PY
}
B=/home/user/Teste-Molina/prototipo/saida/$1/base_vigia
if [ "$P" = TUDO ] && [ -s "$B" ]; then base=$(cat "$B"); rm -f "$B"; else base=$(conta); fi; if [ "$P" = TODAS ] || [ "$P" = TUDO ]; then lbase=-1; else lbase=$(lista); fi; k=0
while true; do
  n=$(conta); if [ "$n" -gt "$base" ]; then echo "NOVA VOTACAO NOMINAL da matéria $P: $base -> $n"; exit 0; fi
  k=$((k+1)); if [ "$P" != TODAS ] && [ "$P" != TUDO ] && [ $((k % 4)) -eq 0 ]; then l=$(lista); if [ "$lbase" -ge 0 ] && [ "$l" -gt "$lbase" ]; then echo "NOVA VOTACAO (listagem) da matéria $P: $lbase -> $l"; exit 0; fi; [ "$lbase" -lt 0 ] && lbase=$l; fi
  sleep 15
done
