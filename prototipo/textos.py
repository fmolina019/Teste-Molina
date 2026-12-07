#!/usr/bin/env python3
"""Gera os textos jornalísticos de uma matéria votada no Plenário, a partir das listas.

  1. texto geral  — "Deputados aprovam X; veja como cada um votou", com a lista completa
                    de quem votou contra e a favor (a menor primeiro).
  2. um texto por partido — "Como o PL votou no X? Veja nome por nome".

Junta todas as votações de mérito da matéria no dia (ex. primeiro e segundo turno) e marca
quem mudou: "votou a favor no segundo turno", "não votou no segundo turno", "votou apenas
no segundo turno". Rodar de novo quando sair outra votação atualiza os textos.

O contexto da lei vem de um arquivo JSON escrito antes (contexto/*.json): nada é inventado
aqui, só montado a partir dos dados oficiais e desse contexto.

Uso:
  python3 textos.py --contexto contexto/pl_big_techs.json --data 2026-12-02
Saída: saida/textos/<casa>/<data>/<id_proposicao>/geral.html, partido_<sigla>.html, notas.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
from collections import Counter

import coletor as c
import listas

OUT = c.SAIDA / "textos"
BRT = dt.timezone(dt.timedelta(hours=-3))

# siglas da API → grafia do manual (como no texto publicado do 6x1)
PARTIDO = {"UNIÃO": "União", "REPUBLICANOS": "Republicanos", "PODE": "Podemos", "NOVO": "Novo",
           "AVANTE": "Avante", "SOLIDARIEDADE": "Solidariedade", "REDE": "Rede", "CIDADANIA": "Cidadania",
           "MISSÃO": "Missão", "S/Partido": "sem partido", None: "sem partido"}
EXTENSO = ["zero", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez"]
EXTENSO_F = {1: "uma", 2: "duas"}
DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]


FEMININO = {"REDE"}


def partido(s):
    return PARTIDO.get(s, s)


def art(sig):
    return "a" if sig in FEMININO else "o"


def num(n: int, fem=False) -> str:
    """Manual: zero a dez por extenso; cem e mil também; 11 a 9.999 em algarismos."""
    if fem and n in EXTENSO_F:
        return EXTENSO_F[n]
    if 0 <= n <= 10:
        return EXTENSO[n]
    if n in (100, 1000):
        return {100: "cem", 1000: "mil"}[n]
    return f"{n:,}".replace(",", ".")


def plural(n, um, varios):
    return um if n == 1 else varios


def esc(s) -> str:
    return html.escape(str(s), quote=False)


# ------------------------------------------------------------------ classificar votações
def tipo_votacao(v) -> str:
    o, r = v["pauta"].get("o_que_foi_votado") or "", str(v["pauta"].get("resultado") or "")
    senado = v["pauta"]["casa"].startswith("Senado")
    if "DTQ" in o or "Destaque" in o or (senado and re.search(r"destacad[oa]", o)):
        return "destaque"
    if re.search(r"Requerimento|Recurso|preferência", r + " " + o):
        return "requerimento"
    if "turno" in (o + r).lower() or re.match(r"(Aprovad|Rejeitad)[oa] (o|a) (Projeto|Substitutivo|Subemenda|Medida|Proposta)", r):
        return "merito"
    if senado and (not re.search(r"Emenda", o) or "(Substitutivo)" in o):
        return "merito"  # no Senado, o substitutivo vem como "Emenda nº X (Substitutivo)"
    return "outro"


def turno(v) -> str:
    t = ((v["pauta"].get("o_que_foi_votado") or "") + " " + str(v["pauta"].get("resultado") or "")).lower()
    for k in ("primeiro turno", "segundo turno"):
        if k in t:
            return k
    return "turno único"


def placar(v) -> Counter:
    return Counter(p["voto"] for p in v["lista_nominal"])


def minimo(materia: str, camara: bool, votos: Counter) -> int:
    tipo = materia.split()[0] if materia else ""
    if tipo == "PEC":
        return 308 if camara else 49
    if tipo == "PLP":
        return 257 if camara else 41
    return (votos["Sim"] + votos["Não"] + votos["Abstenção"]) // 2 + 1  # maioria simples dos votos


def ampla(v, camara) -> bool:
    """Só chama de "ampla maioria" quando é incontestável: Sim ao menos 25% acima do mínimo
    exigido e pelo menos o triplo dos votos contrários."""
    p = placar(v)
    return p["Sim"] >= 1.25 * minimo(v["pauta"]["materia"], camara, p) and p["Sim"] >= 3 * p["Não"]


def orientacao(v, quem: str) -> str | None:
    for o in v.get("orientacoes_brutas", []):
        nome = o.get("lideranca") or o.get("partido") or ""
        if nome.lower() == quem.lower():
            ori = o.get("orientacao") or o.get("voto")
            return ori.capitalize() if ori else None
    return None


def quando(data: str) -> str:
    d = dt.date.fromisoformat(data)
    hoje = dt.datetime.now(BRT).date()
    if d == hoje:
        return "hoje"
    if 0 < (hoje - d).days < 7:
        return f"na {DIAS[d.weekday()]} ({d.day})" if d.weekday() < 5 else f"no {DIAS[d.weekday()]} ({d.day})"
    return f"em {d.day} de {['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'][d.month-1]}"


# ------------------------------------------------------------------ montar
def historico(meritos):
    """Para cada parlamentar: o voto em cada votação de mérito, em ordem."""
    h = {}
    for k, v in enumerate(meritos):
        for p in v["lista_nominal"]:
            r = h.setdefault(p["id"], {"nome": p["nome"], "partido": p["partido"], "uf": p["uf"], "votos": [None] * len(meritos)})
            r["votos"][k] = p["voto"]
            r["partido"], r["uf"] = p["partido"], p["uf"]  # partido na última votação
    return h


ROTULO = {"Sim": "a favor", "Não": "contra", "Abstenção": "abstenção", "Obstrução": "obstrução"}
VOTOU = ("Sim", "Não", "Abstenção", "Obstrução")


def grupo_e_nota(r, nomes_turno):
    """Grupo do parlamentar (pelo primeiro voto válido) e a nota de mudança, como no texto do 6x1."""
    vs = r["votos"]
    validos = [(k, x) for k, x in enumerate(vs) if x in VOTOU]
    if not validos:
        return None, ""
    k0, g = validos[0]
    notas = []
    if k0 > 0:
        so = [nomes_turno[k] for k, _ in validos]
        notas.append("votou apenas no " + " e no ".join(so))
    for k in range(k0 + 1, len(vs)):
        x = vs[k]
        if x not in VOTOU:
            notas.append(f"não votou no {nomes_turno[k]}")
        elif x != g:
            notas.append(f"votou {ROTULO.get(x, x.lower())} da proposta no {nomes_turno[k]}" if x in ("Sim", "Não")
                         else f"registrou {ROTULO.get(x, x.lower())} no {nomes_turno[k]}")
    return g, "; ".join(notas)


def item(r, nota, com_partido=True):
    s = (f"{esc(r['nome'])} ({esc(partido(r['partido']))}-{esc(r['uf'])})" if com_partido
         else f"{esc(r['nome'])} ({esc(r['uf'])})")
    return f"\t<li>{s}{' - ' + esc(nota) if nota else ''}</li>"


def listas_por_voto(rs, nomes_turno, com_partido=True):
    g = {}
    for r in sorted(rs, key=lambda r: listas.sem_acento(r["nome"]).lower()):
        voto, nota = grupo_e_nota(r, nomes_turno)
        if voto:
            g.setdefault(voto, []).append(item(r, nota, com_partido))
    return g


def ordem_grupos(g):
    """Sim e Não, o menor primeiro; abstenção e obstrução depois."""
    principais = sorted([k for k in ("Sim", "Não") if k in g], key=lambda k: len(g[k]))
    return principais + [k for k in ("Abstenção", "Obstrução") if k in g]


# cabeçalhos das listas, no formato da redação: <p><span class="topicText"><strong>X</strong>:</span></p>
TITULO_LISTA = {"Sim": "Votaram a favor", "Não": "Votaram contra", "Abstenção": "Abstenções",
                "Obstrução": "Obstruções", "Não votou": "Não votaram"}


def cabecalho(t):
    return f'<p><span class="topicText"><strong>{esc(t)}</strong>:</span></p>'


def ul(itens):
    return "<ul>\n" + "\n".join(itens) + "\n</ul>"


def bloco_listas(g):
    return "\n\n".join(cabecalho(TITULO_LISTA[k]) + "\n\n" + ul(g[k]) for k in ordem_grupos(g))


def frase_placar(meritos, nomes_turno):
    partes = []
    for k, v in enumerate(meritos):
        p = placar(v)
        contra = "nenhum contra" if p["Não"] == 0 else f"{num(p['Não'])} contra"
        s = f"{num(p['Sim'])} votos a favor e {contra}" if k == 0 else f"{num(p['Sim'])} a favor e {contra}"
        if p["Abstenção"]:
            s += f", com {num(p['Abstenção'], fem=True)} {plural(p['Abstenção'], 'abstenção', 'abstenções')}"
        partes.append(s)
    if len(meritos) == 1:
        return f"Foram {partes[0]}."
    turnos = [nomes_turno[0].replace(" turno", "")] + nomes_turno[1:]
    return "; ".join(f"{'No ' + turnos[0] if k == 0 else 'no ' + turnos[k]}, foram {s}" for k, s in enumerate(partes)) + "."


def frase_quorum(ctx, camara):
    if (ctx.get("materia") or "").split()[:1] == ["PEC"]:
        return (f"Por ser uma mudança na Constituição, a proposta precisava do voto favorável de pelo menos "
                f"{'308 dos 513 deputados' if camara else '49 dos 81 senadores'}.")
    return ""


def frase_1o_turno(v):
    p = placar(v)
    contra = "nenhum contra" if p["Não"] == 0 else f"{num(p['Não'])} contra"
    s = f"No primeiro turno, foram {num(p['Sim'])} a favor e {contra}"
    if p["Abstenção"]:
        s += f", com {num(p['Abstenção'], fem=True)} {plural(p['Abstenção'], 'abstenção', 'abstenções')}"
    return s + "."


def frase_minoria(h, meritos, nomes_turno, casa_pl):
    """Partido que mais contribuiu para o lado menor e, havendo segundo turno, o que mudou nele."""
    p0 = placar(meritos[0])
    lado = "Não" if p0["Não"] <= p0["Sim"] else "Sim"
    nome_lado = "votaram contra" if lado == "Não" else "votaram a favor"
    membros = [r for r in h.values() if r["votos"][0] == lado]
    if not membros:
        return ""
    cont = Counter(partido(r["partido"]) for r in membros)
    sig, n = cont.most_common(1)[0]
    frac = n / len(membros)
    if frac == 1:
        quanto = "Todos"
    elif frac > 0.5:
        quanto = "Mais da metade"
    elif frac == 0.5:
        quanto = "Metade"
    elif frac >= 0.45:
        quanto = "Quase metade"
    else:
        quanto = None
    s = (f"{quanto} dos {casa_pl} que {nome_lado} são do {sig}." if quanto
         else f"O {sig} tem a maior parte dos {casa_pl} que {nome_lado}: {num(n)} de {num(len(membros))}.")
    if len(meritos) > 1:
        ult = len(meritos) - 1
        nao = sum(1 for r in membros if r["votos"][ult] not in VOTOU)
        troca = sum(1 for r in membros if r["votos"][ult] in VOTOU and r["votos"][ult] != lado)
        extra = []
        if nao:
            extra.append(f"{num(nao)} não {plural(nao, 'votou', 'votaram')}")
        if troca:
            extra.append(f"{num(troca)} {plural(troca, 'trocou', 'trocaram')} de voto")
        if extra:
            s += f" No {nomes_turno[ult]}, " + ", enquanto ".join(extra) + "."
    return s


def frase_governo(v):
    g, o = orientacao(v, "Governo"), orientacao(v, "Oposição")
    if not g and not o:
        return "", ""
    trad = {"Sim": "a favor", "Não": "contra", "Liberado": "liberou o voto", "Livre": "liberou o voto", "Obstrução": "pela obstrução"}
    partes = []
    if g:
        partes.append("o governo orientou a base a votar " + trad.get(g, g.lower()) if g in ("Sim", "Não")
                      else "o governo " + trad.get(g, g.lower()))
    if o:
        partes.append("a oposição orientou " + trad.get(o, o.lower()) if o in ("Sim", "Não", "Obstrução")
                      else "a oposição " + trad.get(o, o.lower()))
    s = " e ".join(partes)
    return ("Governo e oposição se dividiram." if g and o and g != o and g in ("Sim", "Não") and o in ("Sim", "Não") else "",
            s[0].upper() + s[1:] + ".")


# ------------------------------------------------------------------ destaques
# resultado típico de destaque; a abertura (descUltimaAberturaVotacao) sozinha engana, porque
# votações seguintes, como requerimentos, herdam a abertura do último destaque
RES_DESTAQUE = re.compile(r"(Suprimid|Mantid|Aprovad[oa]s? (a|as|o) (Emenda|Destaque)|Rejeitad[oa]s? (a|as|o) (Emenda|Destaque))")


def destaques_camara(id_prop, data):
    """Todas as votações de destaque da matéria no dia, nominais ou simbólicas, com o que cada uma tratava."""
    cr = c.Cronometro()
    out = []
    for v in c.camara_listar(data, cr):
        if not str(v["id"]).startswith(f"{id_prop}-"):
            continue
        d = c.get_json(f"{c.CAMARA}/votacoes/{v['id']}", "camara", "detalhe").get("dados", {})
        ab = d.get("descUltimaAberturaVotacao") or ""
        res = d.get("descricao") or v.get("descricao") or ""
        if ("DTQ" in ab or ab.startswith("Destaque")) and RES_DESTAQUE.match(res):
            out.append({"id": v["id"], "registro": d.get("dataHoraRegistro"), "abertura": ab,
                        "resultado": d.get("descricao") or v.get("descricao") or ""})
    return sorted(out, key=lambda x: x["registro"] or "")


def autores_destaque(txt):
    nomes = []
    for a in [x.strip() for x in txt.split(",") if x.strip()]:
        if a.startswith("Fdr ") or a.lower().startswith("federação "):
            fed = re.sub(r"^(Fdr|Federação)\s+", "", a, flags=re.I).replace(" ", "-")
            nomes.append("da federação " + "-".join(partido(x) if x.upper() == x else x for x in fed.split("-")))
        else:
            sig = a.upper()
            nomes.append(f"{'da' if sig in FEMININO else 'do'} {partido(sig) if sig in PARTIDO else a}")
    if len(nomes) <= 1:
        return nomes[0] if nomes else ""
    return "de " + ", ".join(n.split(" ", 1)[1] for n in nomes[:-1]) + " e " + nomes[-1].split(" ", 1)[1]


def efeito_destaque(x):
    """Frase objetiva do que um destaque APROVADO mudou no texto, só com o que a API informa."""
    ab, r = x["abertura"], x["resultado"]
    if not re.match(r"(Suprimid|Aprovad)", r) or re.match(r"Aprovada a preferência", r):
        return None
    m = re.match(r"Votação do DTQ \d+ \(([^)]*)\):\s*(.*)", ab)
    autores, resto = (m.group(1), m.group(2)) if m else ("", ab)
    resto = re.sub(r",?\s*apresentad[oa] (ao|à|a) [^,]*?\(161, [IV]+\)\.?\s*$", "", resto).strip().rstrip(".")
    obj = re.sub(r"^(Destaque para Votação em Separado|Destaque para Proposição Autônoma|Destaque de Emenda[^,]*?|Destaque)\s*(do\(a\)|de|do|da)?\s*", "", resto)
    obj = re.sub(r"^(do\(a\)\s*)?Destaque para Proposição Autônoma\s*(do|da|dos|das)?\s*", "", obj)
    obj = obj.replace(", com vistas à sua supressão", "").replace("do(a) ", "")
    obj = re.sub(r"^art\. (\S+) d[oa] (Projeto|Substitutivo|Proposta|Medida|PEC|PL)\b.*$", r"o artigo \1", obj)
    obj = re.sub(r"\bart\. ", "artigo ", obj)
    obj = re.sub(r"^(da |a )?expressão", "a expressão", obj)
    obj = re.sub(r"^(do |o )?artigo", "o artigo", obj)
    quem = autores_destaque(autores)
    if "Proposição Autônoma" in resto:
        return quem, f"separou do texto {obj}, que vai tramitar como um projeto à parte", False
    if "Votação em Separado" in resto:
        return quem, f"retirou do texto {obj}", False
    em = re.search(r"Emendas? [^.;]*?(nº\s*[\d.]+)?(?=[.;]|$)", r)
    nome = (em.group(0) if em else "uma emenda").strip().rstrip(".")
    return quem, f"incluiu no texto a {nome.lower()}", True


def paragrafo_destaques(destaques, casa_pl):
    if not destaques:
        return None, []
    efeitos = [(x, efeito_destaque(x)) for x in destaques]
    aprov = [(x, e) for x, e in efeitos if e]
    rej = len(efeitos) - len(aprov)
    alertas = [f"{x['id']}: a API não traz o conteúdo da emenda aprovada; completar o que ela muda" for x, e in aprov if e[2]]
    alertas += [f"{x['id']}: revisar a linguagem do trecho do destaque (vem da descrição oficial)" for x, e in aprov]
    if not aprov:
        return topico("Texto-base foi mantido.",
                      f"{plural(rej, 'O destaque votado', 'Os ' + num(rej) + ' destaques votados')} depois, para tentar mudar o texto, "
                      f"{plural(rej, 'foi rejeitado', 'foram rejeitados')}."), alertas
    if len(aprov) == 1:
        quem, acao, _ = aprov[0][1]
        corpo = f"Depois da votação principal, os {casa_pl} aprovaram um destaque {quem} que {acao}."
    else:
        partes = [f"Um {quem} {acao}" if k == 0 else f"outro, {quem}, {acao}" for k, (_, (quem, acao, _)) in enumerate(aprov)]
        corpo = (f"Depois da votação principal, os {casa_pl} aprovaram {num(len(aprov))} destaques que mudaram o texto. "
                 + "; ".join(partes) + ".")
    if rej:
        corpo += f" {plural(rej, 'Outro destaque foi rejeitado', 'Outros ' + num(rej) + ' destaques foram rejeitados')}."
    return topico(plural(len(aprov), "Destaque aprovado mudou o texto.", "Destaques aprovados mudaram o texto."), corpo), alertas


def topico(t, resto=""):
    """Parágrafo com frase-título no padrão da redação: o span envolve o parágrafo inteiro e o
    strong só a frase-título. Ex.: <p><span class="topicText"><strong>Título.</strong> Resto.</span></p>"""
    return f'<p><span class="topicText"><strong>{esc(t)}</strong>{" " + esc(resto) if resto else ""}</span></p>'


def paragrafo_governo(v):
    t, txt = frase_governo(v)
    if not txt:
        return None
    return topico(t, txt) if t else f"<p>{esc(txt)}</p>"


def paragrafo(p):
    return topico(p["topico"], p["texto"])


def texto_geral(ctx, meritos, h, nomes_turno, data):
    camara = ctx["casa"] == "camara"
    v0, vu = meritos[0], meritos[-1]
    aprovado = str(vu["pauta"]["resultado"]).startswith("Aprovad") or "Aprovad" in str(vu["pauta"]["resultado"])[:40]
    quem, casa_pl, casa = ("Deputados", "deputados", "a Câmara dos Deputados") if camara else ("Senadores", "senadores", "o Senado")
    tb = ctx.get("texto_base", True)
    titulo = f"{quem} {'aprovam' if aprovado else 'rejeitam'} {ctx['apelido']}; veja como cada um votou"
    com = "Com ampla maioria, " if all(ampla(v, camara) for v in meritos) and aprovado else ""
    falta_2o = aprovado and nomes_turno[-1] == "primeiro turno"
    em_turno = (f" em {nomes_turno[0]}" if len(meritos) == 1 and nomes_turno[0] in ("primeiro turno", "segundo turno")
                else "")
    seguinte = ("A proposta ainda precisa ser votada em segundo turno antes de seguir adiante." if falta_2o
                else (ctx.get("proximo_passo_texto_base") or ctx["proximo_passo_lead"]) if aprovado and tb
                else ctx["proximo_passo_lead"] if aprovado else (ctx.get("rejeicao") or {}).get("lead", ""))
    lead = (f"{com}{casa if com else casa[0].upper() + casa[1:]} {'aprovou' if aprovado else 'rejeitou'} {quando(data)}{(',' + em_turno + ',') if em_turno else ''} "
            f"{'o texto-base d' + ctx['apresentacao_lead'] if tb and ctx['apresentacao_lead'][:2] in ('o ', 'a ') else ctx['apresentacao_lead']}. {seguinte}").strip()
    if len(meritos) > 1:
        top = f"Proposta foi {'aprovada' if aprovado else 'rejeitada'} em {num(len(meritos))} turnos."
    else:
        top = f"{'Texto-base' if tb else 'Proposta'} foi {'aprovad' + ('o' if tb else 'a') if aprovado else 'rejeitad' + ('o' if tb else 'a')}{em_turno}."
    corpo = [f"<p>{esc(lead)}</p>", "<h2>Como foi a votação</h2>",
             topico(top, " ".join(x for x in (frase_placar(meritos, nomes_turno), frase_quorum(ctx, camara),
                                             ctx.get("_frase_1o")) if x))]
    pg = paragrafo_governo(vu)
    if pg:
        corpo.append(pg)
    if ctx.get("_par_destaques"):
        corpo.append(ctx["_par_destaques"])
    m = frase_minoria(h, meritos, nomes_turno, casa_pl)
    if m:
        t, _, resto = m.partition(". ")
        corpo.append(topico(t + "." if resto else m, resto))
    corpo.append(bloco_listas(listas_por_voto(h.values(), nomes_turno)))
    corpo += [paragrafo(p) for p in ctx["paragrafos"]]
    if aprovado and not falta_2o and ctx.get("fechamento"):
        corpo.append(paragrafo(ctx["fechamento"]))
    elif not aprovado and (ctx.get("rejeicao") or {}).get("fechamento"):
        corpo.append(paragrafo(ctx["rejeicao"]["fechamento"]))
    return titulo, "\n\n".join(corpo)


def secao_partido(ctx, meritos, h, nomes_turno, data, sig):
    """Trecho de um partido no texto único por partido: resumo, orientação e nomes com UF."""
    camara = ctx["casa"] == "camara"
    membros = [r for r in h.values() if r["partido"] == sig]
    nome = partido(sig)
    vu = meritos[-1]
    aprovado = "Aprovad" in str(vu["pauta"]["resultado"])[:40]
    casa_pl, casa = ("deputados", "a Câmara") if camara else ("senadores", "o Senado")
    a = art(sig)
    sem = (nome or "").lower() in ("sem partido", "s/partido", "s/ partido")
    de_nome = "sem partido" if sem else f"{'da' if a == 'a' else 'do'} {nome}"
    titulo = ctx.get("titulo_partido", "Como {art} {partido} votou no {apelido}? Veja nome por nome").format(
        art=a.upper() if False else a, partido=nome, apelido=ctx["apelido"])
    titulo = titulo[0].upper() + titulo[1:]
    ult = len(meritos) - 1
    cont = Counter(r["votos"][ult] for r in membros)
    nv = sum(1 for r in membros if r["votos"][ult] not in VOTOU)
    pt = placar(vu)
    turno_txt = f" no {nomes_turno[ult]}" if len(meritos) > 1 else ""
    obj = ctx.get("nome_curto", ctx["apelido"])
    art_obj = ctx.get("artigo", "o")
    fim = f"{turno_txt}."
    frase_placar_casa = (f" {casa[0].upper() + casa[1:]} {'aprovou' if aprovado else 'rejeitou'} {quando(data)}"
                         f"{(',' + ctx['_em_turno'] + ',') if ctx.get('_em_turno') else ''} {('o texto-base d' + art_obj) if ctx.get('texto_base', True) else art_obj} {obj} por {num(pt['Sim'])} votos a {num(pt['Não'])}.")
    if len(membros) == 1:
        r = membros[0]
        x = r["votos"][ult]
        acao = {"Sim": "votou a favor", "Não": "votou contra", "Abstenção": "se absteve", "Obstrução": "registrou obstrução"}.get(x, "não votou")
        lead = f"O único {casa_pl[:-1] if camara else 'senador'} {de_nome}, {r['nome']} ({r['uf']}), {acao}{fim}"
    else:
        partes = []
        if cont["Sim"]:
            partes.append(f"{num(cont['Sim'])} {plural(cont['Sim'], 'votou', 'votaram')} a favor")
        if cont["Não"]:
            partes.append(f"{num(cont['Não'])} {'contra' if cont['Sim'] else plural(cont['Não'], 'votou contra', 'votaram contra')}")
        if cont["Abstenção"]:
            partes.append(f"{num(cont['Abstenção'])} {plural(cont['Abstenção'], 'se absteve', 'se abstiveram')}")
        if cont["Obstrução"]:
            partes.append(f"{num(cont['Obstrução'])} {plural(cont['Obstrução'], 'registrou', 'registraram')} obstrução")
        resumo = (", ".join(partes[:-1]) + " e " + partes[-1]) if len(partes) > 1 else (partes[0] if partes else "nenhum votou")
        unanime = [k for k in VOTOU if cont[k] == len(membros)]
        if unanime:
            acao = {"Sim": "votaram a favor", "Não": "votaram contra", "Abstenção": "se abstiveram", "Obstrução": "registraram obstrução"}[unanime[0]]
            lead = f"Os {num(len(membros))} {casa_pl} {de_nome} {acao}{fim}"
        else:
            lead = f"Dos {num(len(membros))} {casa_pl} {de_nome}, {resumo}{fim}"
        if nv:
            lead += f" Outros {num(nv)} não votaram." if nv > 1 else " Um não votou."
    ori = None
    for v in [vu]:
        for o in v.get("lista_por_partido", []):
            if o["partido"] == sig:
                ori = o.get("orientacao")
    corpo = [f"<h2>{esc('Sem partido' if sem else nome)}</h2>", f"<p>{esc(lead)}</p>"]
    if ori:
        base = ori.split(" (via ")[0]
        trad = {"Sim": "a favor", "Não": "contra"}
        via = (", seguindo a federação " + "-".join(partido(x) for x in ori.split("(via ")[1].rstrip(")").replace("Fdr ", "").split("-"))) if "(via " in ori else ""
        if base in trad:
            seguiu = sum(1 for r in membros if r["votos"][ult] == base)
            corpo.append(topico(f"Partido orientou voto {trad[base]}{via}.",
                                (("Todos os " + num(len(membros)) + " " + casa_pl + " seguiram a orientação" if seguiu == len(membros)
                                  else "A orientação foi seguida por " + num(seguiu) + " dos " + num(len(membros)) + " " + casa_pl)
                                 + (turno_txt + "." if turno_txt else ".")) if len(membros) > 1 else ""))
        else:
            corpo.append(topico(f"Partido {'liberou o voto' if base in ('Liberado', 'Livre') else 'orientou ' + base.lower()}{via}."))
    g = listas_por_voto(membros, nomes_turno, com_partido=False)
    corpo.append(bloco_listas(g))
    sem = sorted((r for r in membros if all(x not in VOTOU for x in r["votos"])), key=lambda r: listas.sem_acento(r["nome"]))
    if sem:
        corpo.append(cabecalho(TITULO_LISTA["Não votou"]) + "\n\n" + ul([item(r, "", False) for r in sem]))
    return "\n\n".join(corpo), frase_placar_casa



def texto_partidos(ctx, meritos, h, nomes_turno, data):
    """Texto único por partido: todos os partidos, do maior para o menor, cada um com seus nomes."""
    camara = ctx["casa"] == "camara"
    vu = meritos[-1]
    aprovado = "Aprovad" in str(vu["pauta"]["resultado"])[:40]
    padrao = "Como votou cada partido n{artigo} {apelido}? Veja nome por nome"
    titulo = ctx.get("titulo_partidos", padrao).format(apelido=ctx["apelido"], artigo=ctx.get("artigo", "o"))
    siglas = [s for s, _ in Counter(r["partido"] for r in h.values()).most_common()]
    secoes, placar_casa = [], ""
    for sig in siglas:
        sec, placar_casa = secao_partido(ctx, meritos, h, nomes_turno, data, sig)
        secoes.append(sec)
    casa_pl = "deputados" if camara else "senadores"
    lead = (placar_casa.strip() + f" Veja como votaram os {casa_pl} de cada um dos {num(len(siglas))} partidos, "
            "do maior para o menor.")
    corpo = [f"<p>{esc(lead)}</p>"]
    pg = paragrafo_governo(vu)
    if pg:
        corpo.append(pg)
    if ctx.get("_par_destaques"):
        corpo.append(ctx["_par_destaques"])
    corpo += secoes
    corpo += [paragrafo(ctx["paragrafos"][i]) for i in ctx.get("paragrafos_partido", [])]
    if aprovado and nomes_turno[-1] != "primeiro turno" and ctx.get("fechamento"):
        corpo.append(paragrafo(ctx["fechamento"]))
    elif not aprovado and (ctx.get("rejeicao") or {}).get("fechamento"):
        corpo.append(paragrafo(ctx["rejeicao"]["fechamento"]))
    return titulo, "\n\n".join(corpo)


def destino_senado(v):
    """'sancao', 'camara' ou None, pelo informe legislativo da votação no Senado."""
    t = (v["pauta"].get("informe") or "").lower()
    if "vai à sanção" in t or "à sanção" in t or "promulgação" in t:
        return "sancao"
    if any(x in t for x in ("volta à câmara", "retorna à câmara", "vai à câmara", "remetida à câmara",
                            "volta à casa de origem", "retorna à casa de origem")):
        return "camara"
    return None


def gerar(ctx, data, votacoes=None, destaques=None):
    camara = ctx["casa"] == "camara"
    ctx = dict(ctx)
    if votacoes is None:
        votacoes = listas.camara(data) if camara else listas.senado(data)
    da_materia = [v for v in votacoes if str(v["pauta"]["id_proposicao"]) == str(ctx["id_proposicao"])]
    da_materia.sort(key=lambda v: v["pauta"].get("encerrada_em") or "")
    meritos = [v for v in da_materia if tipo_votacao(v) == "merito" and not v.get("secreta")]
    notas = {"votacoes_da_materia": [{"id": v["pauta"]["id_votacao"], "tipo": tipo_votacao(v),
                                      "o_que_foi_votado": v["pauta"]["o_que_foi_votado"],
                                      "resultado": v["pauta"]["resultado"], "validacao_ok": v["validacao"].get("ok")}
                                     for v in da_materia]}
    if not meritos:
        notas["aviso"] = "nenhuma votação de mérito nominal ainda"
        return None, notas
    notas["alertas"] = [f"{v['pauta']['id_votacao']}: validação não fechou, revisar antes de publicar"
                        for v in meritos if not v["validacao"].get("ok")]
    notas["destaques_nao_cobertos"] = [n for n in notas["votacoes_da_materia"] if n["tipo"] in ("destaque", "outro")]
    if ctx.get("so_turno"):  # ex. PEC: textos só do segundo turno, com o placar do primeiro numa frase
        primeiro = [v for v in meritos if turno(v) == "primeiro turno"]
        meritos = [v for v in meritos if turno(v) == ctx["so_turno"]][-1:]
        if not meritos:
            notas["aviso"] = f"{ctx['so_turno']} ainda não votado"
            return None, notas
        if ctx["so_turno"] == "segundo turno":
            if primeiro:
                ctx["_frase_1o"] = frase_1o_turno(primeiro[-1])
            else:
                notas["alertas"].append("primeiro turno não encontrado nas votações do dia: texto sai sem o placar dele")
        ctx["_em_turno"] = f" em {ctx['so_turno']}"
    nomes_turno = [turno(v) for v in meritos]
    if len(set(nomes_turno)) < len(nomes_turno):  # ex. duas votações "turno único": numera
        nomes_turno = [f"votação {k + 1}" for k in range(len(meritos))]
    if ctx.get("texto_base") == "auto":  # texto-base quando a votação ressalva destaques
        ctx["texto_base"] = "ressalvad" in (meritos[-1]["pauta"].get("o_que_foi_votado") or "").lower()
    destino = destino_senado(meritos[-1]) if not camara else None
    if ctx.get("proximo_passo_por_destino"):  # Senado: o passo seguinte depende de o texto ter mudado
        escolha = ctx["proximo_passo_por_destino"].get(destino or "")
        if escolha:
            ctx["proximo_passo_lead"], ctx["fechamento"] = escolha["lead"], escolha.get("fechamento")
        else:
            ctx["fechamento"] = None
            rejeitado = "Aprovad" not in str(meritos[-1]["pauta"]["resultado"])[:40]
            if not ctx.get("texto_base") and not rejeitado:  # no texto-base o lead já diz que faltam os destaques
                notas["alertas"].append("passo seguinte não confirmado no informe do Senado (sanção ou volta à Câmara): "
                                        "lead sai sem a frase do passo seguinte, revisar antes de publicar")
    if not ctx.get("incluir_destaques", False):  # foco na votação principal: texto sai sem esperar destaques
        destaques = []
    if destaques is None:
        try:
            destaques = destaques_camara(ctx["id_proposicao"], data) if camara else []
        except Exception as e:  # sem destaques não impede o texto; vira alerta
            destaques, notas["alertas"] = [], notas["alertas"] + [f"destaques não consultados: {e}"]
    ultimo_merito = meritos[-1]["pauta"].get("encerrada_em") or ""
    destaques = [x for x in destaques if (x["registro"] or "") > (meritos[0]["pauta"].get("encerrada_em") or "")]
    par, al = paragrafo_destaques(destaques, "deputados" if camara else "senadores")
    ctx["_par_destaques"] = par
    notas["alertas"] += al
    notas["destaques"] = [{"id": x["id"], "abertura": x["abertura"], "resultado": x["resultado"],
                           "aprovado": bool(efeito_destaque(x))} for x in destaques]
    notas.pop("destaques_nao_cobertos", None)
    h = historico(meritos)
    textos = {"geral": texto_geral(ctx, meritos, h, nomes_turno, data)}
    textos["partidos"] = texto_partidos(ctx, meritos, h, nomes_turno, data)
    return textos, notas


def gravar(ctx, data, textos, notas):
    pasta = OUT / ctx["casa"] / data / str(ctx["id_proposicao"])
    pasta.mkdir(parents=True, exist_ok=True)
    for k, (t, corpo) in (textos or {}).items():
        (pasta / f"{k}.html").write_text(f"<h1>{esc(t)}</h1>\n{corpo}\n", encoding="utf-8")
    (pasta / "notas.json").write_text(json.dumps(notas, ensure_ascii=False, indent=1), encoding="utf-8")
    return pasta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--contexto", required=True)
    ap.add_argument("--data", required=True)
    a = ap.parse_args()
    ctx = json.load(open(a.contexto, encoding="utf-8"))
    textos, notas = gerar(ctx, a.data)
    pasta = gravar(ctx, a.data, textos, notas)
    print(pasta, len(textos or {}), "textos", notas.get("aviso", ""), notas.get("alertas", ""))


if __name__ == "__main__":
    main()
