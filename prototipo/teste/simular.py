#!/usr/bin/env python3
"""Simulação com votos FICTÍCIOS para a redação ver o formato final dos textos.

- Senado rejeita o PL 2720/2023 (lista de 81 senadores de uma votação real, votos sorteados por partido).
- Câmara aprova a PEC 32/2015 em dois turnos (votos de outra PEC, a 5/2023, emprestados só como molde).

Uso (em prototipo/): python3 teste/simular.py
Gera textos_sim_pl2720.html e textos_sim_pec32.html.
"""
import copy, json, random, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import listas, pagina_textos as P, textos as T  # noqa: E402

DATA = "2026-12-08"
T.quando = lambda data: "hoje"  # como sairá no dia da votação
AVISO = ('<p style="border:2px solid #c0392b;padding:12px 14px;border-radius:6px;font-weight:600">'
         'SIMULAÇÃO COM VOTOS FICTÍCIOS. Os nomes são de parlamentares reais, mas os votos, o placar e as orientações '
         'foram inventados para mostrar o formato. Não publicar.</p>')
NAO_VOTOU_SF = "Presente – Não registrou voto (P-NRV)"


def por_partido(v, orient):
    """Refaz lista_por_partido (orientação e contagem) depois de mudar os votos."""
    grupos = {}
    for p in v["lista_nominal"]:
        g = grupos.setdefault(p["partido"], {"partido": p["partido"], "bancada_na_votacao": 0,
                                             "orientacao": orient.get(p["partido"]), "contagem": {}, "votos": {}})
        g["bancada_na_votacao"] += 1
        g["contagem"][p["voto"]] = g["contagem"].get(p["voto"], 0) + 1
        g["votos"].setdefault(p["voto"], []).append({"nome": p["nome"], "uf": p["uf"], "id": p["id"]})
    v["lista_por_partido"] = sorted(grupos.values(), key=lambda g: -g["bancada_na_votacao"])


def senado():
    base = next(v for v in listas.senado("2026-11-11") if len(v["lista_nominal"]) == 81)
    v = copy.deepcopy(base)
    rnd = random.Random(2720)
    # chance de votar a favor, por partido (fictício)
    favor = {"PL": .85, "PP": .8, "REPUBLICANOS": .75, "UNIÃO": .6, "PODEMOS": .5, "MDB": .35, "PSD": .3,
             "PSDB": .3, "PT": .05, "PSB": .1, "PDT": .1}
    for p in v["lista_nominal"]:
        if p["voto"].startswith("Presidente"):
            continue
        r = rnd.random()
        p["voto"] = (NAO_VOTOU_SF if r < .1 else
                     "Sim" if rnd.random() < favor.get(p["partido"], .3) else
                     "Abstenção" if r > .985 else "Não")
    pl = T.placar(v)
    v["pauta"].update({
        "id_votacao": 99001, "data_sessao": DATA, "inicio": f"{DATA}T16:00:00", "encerrada_em": f"{DATA}T16:20:00",
        "materia": "PL 2720/2023", "id_proposicao": 158351,
        "url_materia": "https://www25.senado.leg.br/web/atividade/materias/-/materia/158351",
        "o_que_foi_votado": "Votação nominal do Projeto de Lei nº 2.720, de 2023, nos termos do parecer.",
        "resultado": "Rejeitado",
        "informe": f"Projeto rejeitado (Sim: {pl['Sim']}; Não: {pl['Não']}; Abstenção: {pl['Abstenção']}). "
                   "A matéria vai ao Arquivo."})
    orient = {"PL": "Sim", "PP": "Sim", "REPUBLICANOS": "Sim", "PT": "Não", "PSB": "Não", "PDT": "Não", "MDB": "Livre",
              "PSD": "Livre"}
    v["orientacoes_brutas"] = [{"partido": "Governo", "voto": "NÃO"}, {"partido": "Oposição", "voto": "SIM"}] + \
                              [{"partido": k, "voto": x.upper()} for k, x in orient.items()]
    por_partido(v, orient)
    v["validacao"].update({"placar_oficial": {k: pl[k] for k in ("Sim", "Não", "Abstenção")}, "ok": True})
    return v


def camara():
    vs = listas.camara("2026-05-28")
    out = []
    for vid, seq, turno in (("2351506-104", "900", "primeiro"), ("2351506-122", "901", "segundo")):
        v = copy.deepcopy(next(x for x in vs if x["pauta"]["id_votacao"] == vid))
        pl = T.placar(v)
        res = (f"Aprovada, em {turno} turno, a Proposta de Emenda à Constituição nº 32, de 2015. "
               f"Sim: {pl['Sim']}; Não: {pl['Não']}; Abstenção: {pl['Abstenção']}.")
        v["pauta"].update({"id_votacao": f"1228863-{seq}", "data_sessao": DATA,
                           "encerrada_em": f"{DATA}T{'19:10' if turno == 'primeiro' else '21:05'}:00",
                           "materia": "PEC 32/2015", "id_proposicao": 1228863,
                           "url_materia": "https://www.camara.leg.br/propostas-legislativas/1228863",
                           "o_que_foi_votado": ("Votação do Substitutivo adotado pela Comissão Especial."
                                                if turno == "primeiro" else "Votação em segundo turno."),
                           "resultado": res})
        for o in v["orientacoes_brutas"]:
            if (o.get("lideranca") or o.get("partido")) == "Governo":
                o["orientacao"] = "Liberado"
        out.append(v)
    return out


def main():
    for ctxf, vs, saida in (("contexto/pl_peps.json", [senado()], "textos_sim_pl2720.html"),
                            ("contexto/pec_maioridade.json", camara(), "textos_sim_pec32.html")):
        ctx = json.load(open(RAIZ / ctxf, encoding="utf-8"))
        html = P.montar(ctx, DATA, vs, "Simulação de votação", aviso=AVISO)
        html = html.replace(": textos para a redação</h1>", ": simulação dos textos</h1>")
        html = html.replace("Gerados a partir das listas oficiais", "Simulação montada sobre listas de outra votação")
        (RAIZ / saida).write_text(html, encoding="utf-8")
        print(saida)


if __name__ == "__main__":
    main()
