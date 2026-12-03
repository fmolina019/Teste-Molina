#!/bin/bash
# uso: teste/checar.sh <pasta> "<rótulo>"   ex.: teste/checar.sh monitor2dez "10:02 BRT"
P=$1; cd /home/user/Teste-Molina/prototipo && sleep 5 && mkdir -p dados_$P && cp saida/$P/*.csv saida/$P/estado.json saida/$P.log dados_$P/ 2>/dev/null
python3 - "$P" <<'PY'
import csv,sys,datetime as dt
D=f'saida/{sys.argv[1]}/'
r=list(csv.DictReader(open(D+'ciclos.csv')))
ts=[dt.datetime.fromisoformat(x['inicio_utc']) for x in r]
b=[(a.strftime('%H:%M'),round((b-a).total_seconds()/60)) for a,b in zip(ts,ts[1:]) if (b-a).total_seconds()>120]
print('ciclos',len(r),'ultimo',r[-1]['inicio_utc'],'erros',sum(int(x['erros']) for x in r),'buracos',b)
for a in csv.DictReader(open(D+'aparicoes.csv')): print('NOVA',a['casa'],a['id'],a['materia'],a['registro_oficial_brt'],a['atraso_s'],a['n_votos'],a['descricao'][:90])
M=list(csv.DictReader(open(D+'mudancas.csv'))); PL={'Sim','Não','Abstenção','Obstrução','Artigo 17'}
print('mudancas',len(M),'| no placar',sum(1 for m in M if m['antes'] in PL or m['depois'] in PL))
print('sessao',list(csv.DictReader(open(D+'sessoes.csv')))[-1])
PY
cd .. && git add prototipo/dados_$P prototipo/textos_votacao.html && git commit -qm "Monitor $P: checagem $2

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01QU99D7GuJBXRZUsnGHS5gH" ; git push -q -u origin claude/epic-heisenberg-5eduq6 && echo push-ok
