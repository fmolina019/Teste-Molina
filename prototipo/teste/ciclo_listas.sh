#!/bin/bash
# Uma rodada completa da página de listas de votação, numa só chamada e com saída curta.
#  0. encerra o vigia anterior (a sessão relança um novo em seguida)
#  1. (re)inicia o monitor, destacado, se não estiver rodando
#  2. resume a última hora do monitor
#  3. regenera listas_votacoes.html; imprime PUBLICAR se o conteúdo mudou
#  4. guarda cópia dos dados e faz commit e push no branch atual
# uso (de qualquer pasta): bash prototipo/teste/ciclo_listas.sh
cd "$(dirname "$0")/.." || exit 1
P=monitorlistas
INICIO=2026-12-08T07:00
FIM=2026-12-22T07:00                       # horário de Brasília
INICIO_TS=$(date -d "2026-12-21 06:00 -0300" +%s)   # janela de 24 h: 21/12 6h a 22/12 6h
FIM_TS=$(date -d "2026-12-22 06:00 -0300" +%s)
AGORA=$(date +%s)
if [ "$AGORA" -lt "$INICIO_TS" ]; then echo "AGUARDANDO: a janela começa em 21/12, 6h"; exit 0; fi
if [ "$AGORA" -ge "$FIM_TS" ]; then echo "FIM: prazo encerrado (22/12, 6h)"; fi
pkill -f "teste/vigia.sh $P" 2>/dev/null

if ! pgrep -f "monitor.py .*--pasta $P" >/dev/null; then
  DUR=$((FIM_TS - AGORA)); [ $DUR -lt 600 ] && DUR=600
  python3 -c "import json,sys;p='saida/$P/estado.json';e=json.load(open(p));e['fim']=$FIM_TS;json.dump(e,open(p,'w'))" 2>/dev/null
  setsid nohup python3 monitor.py --intervalo 30 --recheck 600 --dias 7 --duracao $DUR --pasta $P \
    >> saida/$P.log 2>&1 < /dev/null &
  echo "monitor iniciado"; sleep 20
fi

python3 - "$P" <<'PY'
import csv, sys, datetime as dt, json, os
D = f"saida/{sys.argv[1]}/"
if not os.path.exists(D + "ciclos.csv"):
    print("monitor ainda sem ciclos"); sys.exit()
r = list(csv.DictReader(open(D + "ciclos.csv")))
if not r:
    print("monitor ainda sem ciclos"); sys.exit()
lim = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)
h = [x for x in r if dt.datetime.fromisoformat(x["inicio_utc"]) >= lim]
ts = [dt.datetime.fromisoformat(x["inicio_utc"]) for x in r]
bur = [(a.strftime("%H:%M"), round((b - a).total_seconds() / 60)) for a, b in zip(ts, ts[1:])
       if b >= lim and (b - a).total_seconds() > 120]
e = json.load(open(D + "estado.json"))
s = (list(csv.DictReader(open(D + "sessoes.csv"))) or [{}])[-1] if os.path.exists(D + "sessoes.csv") else {}
print(f"monitor: {len(r)} ciclos ({len(h)} na última hora), erros na hora {sum(int(x['erros']) for x in h)},"
      f" buracos {bur}, {len(e['votos'])} votações no estado")
print(f"sessão: Câmara {s.get('camara_detalhe', '?')} | Senado {s.get('senado_detalhe', '?')}")
PY

# base do vigia: votações no estado (mais votos retificados) antes de gerar a página; o vigia conta a partir daqui,
# e assim não perde votação registrada entre esta rodada e o relançamento dele
python3 -c "import json,sys;sys.path.insert(0,'teste');import retificacoes as r;print(len(json.load(open('saida/$P/estado.json'))['votos'])+r.total('$P'))" \
  > saida/$P/base_vigia 2>/dev/null || rm -f saida/$P/base_vigia

python3 teste/listas_gerais.py --inicio $INICIO --fim $FIM --cache saida/cache_listas 2>/dev/null \
  | awk '{print "listas:", $2, $3, $4; if ($4=="MUDOU") print "PUBLICAR"}'

mkdir -p dados_$P && cp saida/$P/*.csv saida/$P/estado.json dados_$P/ 2>/dev/null
cd .. && git add prototipo/dados_$P prototipo/listas_votacoes.html prototipo/listas_votacoes.hash 2>/dev/null
git diff --cached --quiet || git commit -qm "Listas de votação: rodada $(TZ=America/Sao_Paulo date +'%d/%m %H:%M')"
git push -q -u origin HEAD 2>/dev/null && echo push-ok || echo "push FALHOU"
