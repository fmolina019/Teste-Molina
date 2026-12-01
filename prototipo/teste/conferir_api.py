# Confere, direto nas APIs, se toda votação nominal desde o início do teste está no estado do monitor.
import sys, json, time, datetime as dt
sys.path.insert(0, '/home/user/Teste-Molina/prototipo')
import coletor as c
e = json.load(open(f'/home/user/Teste-Molina/prototipo/saida/{sys.argv[1]}/estado.json'))
ini, hoje = sys.argv[2], dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date()
fim = (hoje + dt.timedelta(days=1)).isoformat()
d = c.get_json(f"{c.CAMARA}/votacoes?idOrgao=180&dataInicio={ini}&dataFim={fim}&itens=100", 'camara', 'x').get('dados', [])
cam = [v['id'] for v in d if c.PADRAO_NOMINAL.search(v.get('descricao') or '')]
s = c.get_json(f"{c.SENADO}/votacao?dataInicio={ini}&dataFim={hoje.isoformat()}&_t={time.time_ns()}", 'senado', 'x') or []
sen = [str(v['codigoSessaoVotacao']) for v in s]
falta = [f'Câmara:{i}' for i in cam if f'Câmara:{i}' not in e['votos']] + [f'Senado:{i}' for i in sen if f'Senado:{i}' not in e['votos']]
print(f'API desde {ini}: camara', len(cam), 'senado', len(sen), '| faltando no monitor:', falta or 'nenhuma')
