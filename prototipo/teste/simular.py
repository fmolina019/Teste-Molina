#!/usr/bin/env python3
"""Simulação para a redação: gera os textos do PL das big techs com VOTOS FICTÍCIOS.

Os votos são copiados de outra votação real (PL 1969/2022, 24/11/2026) só para dar um padrão
realista de bancadas. Título e primeiro parágrafo de cada texto saem marcados como simulação,
para a marca ir junto quando o texto for copiado.
Uso: python3 teste/simular.py  → textos_simulacao.html
"""
import copy, json, re, sys
sys.path.insert(0, "/home/user/Teste-Molina/prototipo")
import listas, textos as T, pagina_textos as P

FONTE = "saida/listas/camara/2026-11-24/2332174-59.json"
AVISO = ("SIMULAÇÃO PARA TESTE: o PL das big techs ainda não foi votado. Os votos e o placar abaixo "
         "são fictícios, copiados de outra votação, e servem só para mostrar o formato.")

v = copy.deepcopy(json.load(open(FONTE, encoding="utf-8")))
p = T.placar(v)
total = p["Sim"] + p["Não"] + p["Abstenção"]
v["pauta"].update({"id_votacao": "SIMULACAO-1", "id_proposicao": 2562481, "materia": "PL 4675/2025",
                   "data_sessao": "2026-12-02", "encerrada_em": "2026-12-02T19:30:00",
                   "o_que_foi_votado": "Votação em turno único.",
                   "resultado": f"Aprovado o Substitutivo ao Projeto de Lei nº 4.675, de 2025. Sim: {p['Sim']}; Não: {p['Não']}; "
                                f"Abstenção: {p['Abstenção']}; Total: {total}."})
listas.camara = lambda data: [v]
listas.senado = lambda data: []
T.quando = lambda data: "hoje"
T.gravar = lambda *a, **k: None
# destaques fictícios: um aprovado (supressão de artigo) e um rejeitado
T.destaques_camara = lambda prop, data: [
    {"id": "SIMULACAO-D1", "registro": "2026-12-02T20:00:00", "resultado": "Suprimido o texto.",
     "abertura": "Votação do DTQ 4 (NOVO): Destaque para Votação em Separado do art. 12 do Substitutivo ao Projeto de Lei nº 4.675, de 2025, com vistas à sua supressão, apresentado ao PL 4675/2025 (161, I)."},
    {"id": "SIMULACAO-D2", "registro": "2026-12-02T20:20:00", "resultado": "Mantido o texto.",
     "abertura": "Votação do DTQ 7 (PL): Destaque para Votação em Separado do art. 3º do Substitutivo ao Projeto de Lei nº 4.675, de 2025, apresentado ao PL 4675/2025 (161, I)."}]
gerar = T.gerar


def gerar_marcado(ctx, data, vs=None):
    tx, notas = gerar(ctx, data, vs)
    for k, (t, corpo) in (tx or {}).items():
        tx[k] = (f"[SIMULAÇÃO] {t}", f"<p><strong>{T.esc(AVISO)}</strong></p>\n{corpo}")
    return tx, notas


T.gerar = gerar_marcado
sys.argv = ["pagina_textos.py", "--contexto", "contexto/pl_big_techs.json", "--data", "2026-12-02",
            "--titulo", "Simulação de textos", "--saida", "textos_simulacao.html"]
P.main()
s = open("textos_simulacao.html", encoding="utf-8").read()
s = s.replace("textos para a redação</h1>", "simulação dos textos</h1>", 1).replace(
    '<p class="lede">', f'<p class="lede"><strong>{T.esc(AVISO)}</strong> ', 1)
open("textos_simulacao.html", "w", encoding="utf-8").write(s)
