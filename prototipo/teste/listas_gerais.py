#!/usr/bin/env python3
"""Página com as listas nominais (geral e por partido) de todas as votações do teste,
menos as matérias que já têm textos próprios. Sem texto: a redação monta a matéria.

Uso (em prototipo/): python3 teste/listas_gerais.py [--saida listas_votacoes.html]
  [--inicio 2026-12-08T07:00] [--fim 2026-12-20T07:00] [--excluir 1228863,158351] [--cache saida/cache_listas]
Com --cache, dias anteriores a ontem são lidos do disco depois da primeira coleta.
Imprime "MUDOU" quando o conteúdo (sem a hora de atualização) difere da última geração.
"""
import argparse, datetime as dt, hashlib, html, json, sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import listas, textos as T  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import retificacoes  # noqa: E402

INICIO, FIM = "2026-12-08T07:00", "2026-12-10T07:00"  # horário de Brasília
EXCLUIR = {"1228863", "158351"}  # PEC 32/2015 (Câmara) e PL 2720/2023 (Senado)
BRT = dt.timezone(dt.timedelta(hours=-3))
CSS = (RAIZ / "pagina_textos.css").read_text(encoding="utf-8")
esc = html.escape


CACHE = None
FALHAS = []
RETIF = {}  # {(casa, id_votacao): [retificações]} lidas do monitor


def coleta(f, d, hoje):
    arq = CACHE / f"{f.__name__}_{d}.json" if CACHE else None
    if arq and arq.exists():
        r = json.loads(arq.read_text(encoding="utf-8"))
        # dia em cache com voto retificado depois da gravação: busca de novo na API
        desde = dt.datetime.fromtimestamp(arq.stat().st_mtime, dt.timezone.utc).isoformat()
        if not any(x["detectado_em_utc"] > desde for v in r for x in RETIF.get(chave(v), [])):
            return r
    r = f(d.isoformat())
    if arq and d < hoje - dt.timedelta(days=1):
        arq.write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    return r


def chave(v):
    return ("Câmara" if v["pauta"]["casa"].startswith("Câmara") else "Senado", str(v["pauta"]["id_votacao"]))


def quando_br(utc):
    return dt.datetime.fromisoformat(utc).astimezone(BRT).strftime("%d/%m às %H:%M")


def alerta(v):
    """Aviso de votos retificados depois que a lista saiu; a lista abaixo já traz a versão corrigida."""
    rs = RETIF.get(chave(v))
    if not rs:
        return ""
    h = {str(k): r for k, r in T.historico([v]).items()}
    itens = []
    for x in rs:
        pid, _, nome = x["parlamentar"].partition("|")
        r = h.get(pid)
        quem = f"{r['nome']} ({T.partido(r['partido'])}-{r['uf']})" if r else (nome or pid)
        itens.append(f"<li>{esc(quem)}: {esc(x['antes'])} &rarr; {esc(x['depois'])} "
                     f"(detectado em {esc(quando_br(x['detectado_em_utc']))})</li>")
    n = len(rs)
    casa = chave(v)[0]
    return (f'<div class="alerta" role="alert"><b>&#9888; {n} {"voto retificado" if n == 1 else "votos retificados"} '
            f'pela {"Câmara" if casa == "Câmara" else "Senado"} depois que a lista saiu.</b> '
            f'As listas abaixo já trazem a versão corrigida.<ul>{"".join(itens)}</ul></div>')


def votacoes():
    hoje = dt.datetime.now(BRT).date()
    d, fim = dt.date.fromisoformat(INICIO[:10]), min(dt.date.fromisoformat(FIM[:10]), hoje)
    out = []
    while d <= fim:
        for f in (listas.camara, listas.senado):
            try:
                out += coleta(f, d, hoje)
            except Exception as e:  # um dia sem resposta não derruba a página
                FALHAS.append(f"{f.__name__} {d}")
                print(f"aviso: {f.__name__} {d}: {e}", file=sys.stderr)
        d += dt.timedelta(days=1)
    vs = [v for v in out if str(v["pauta"].get("id_proposicao")) not in EXCLUIR and not v.get("secreta")
          and INICIO <= quando(v)[:16] < FIM and v.get("lista_nominal")]
    return sorted(vs, key=quando, reverse=True)


def quando(v):
    """Fim da votação; no Senado, antes da orientação de bancada sair, vale o dia da sessão."""
    p = v["pauta"]
    return p.get("encerrada_em") or (f"{p['data_sessao']}T23:59" if p.get("data_sessao") else "")


def lista_geral(v):
    h = T.historico([v])
    g = T.listas_por_voto(h.values(), ["votação"])
    return T.bloco_listas(g)


def lista_partidos(v, camara):
    h = T.historico([v])
    orient = {o["partido"]: o.get("orientacao") for o in v.get("lista_por_partido", [])}
    casa_pl = "deputados" if camara else "senadores"
    partes = []
    for sig, _ in Counter(r["partido"] for r in h.values()).most_common():
        membros = [r for r in h.values() if r["partido"] == sig]
        cont = Counter(r["votos"][0] for r in membros)
        nv = sum(1 for r in membros if r["votos"][0] not in T.VOTOU)
        resumo = ", ".join(f"{T.num(cont[k], fem=k in ('Abstenção', 'Obstrução'))} {T.plural(cont[k], T.ROTULO[k], T.ROTULO[k].replace('ção', 'ções')) if k in ('Abstenção', 'Obstrução') else T.ROTULO[k]}"
                           for k in T.VOTOU if cont[k])
        nome = T.partido(sig)
        linha = f"{T.num(len(membros))} {casa_pl}: {resumo or 'nenhum voto'}" + (f"; {T.num(nv)} não {T.plural(nv, 'votou', 'votaram')}" if nv else "") + "."
        bloco = [f"<h2>{esc(nome)}</h2>", f"<p>{esc(linha[0].upper() + linha[1:])}</p>"]
        if orient.get(sig):
            bloco.append(f"<p>Orientação do partido: {esc(orient[sig].split(' (via ')[0])}.</p>")
        g = T.listas_por_voto(membros, ["votação"], com_partido=False)
        if g:
            bloco.append(T.bloco_listas(g))
        sem = sorted((r for r in membros if r["votos"][0] not in T.VOTOU), key=lambda r: listas.sem_acento(r["nome"]))
        if sem:
            bloco.append(T.cabecalho(T.TITULO_LISTA["Não votou"]) + "\n\n" + T.ul([T.item(r, "", False) for r in sem]))
        partes.append("\n\n".join(bloco))
    return "\n\n".join(partes)


def bloco(chave, rotulo, corpo):
    return (f'<details class="t" id="{esc(chave)}"><summary><span>{esc(rotulo)}</span></summary>'
            f'<div class="acoes"><button data-c="h">Copiar HTML</button><button data-c="t">Copiar texto</button><em></em></div>'
            f'<article>{corpo}</article><textarea hidden>{esc(corpo)}</textarea></details>')


def cartao(k, v):
    p, camara = v["pauta"], v["pauta"]["casa"].startswith("Câmara")
    pl = T.placar(v)
    placar = f"Sim: {pl['Sim']}; Não: {pl['Não']}" + (f"; Abstenção: {pl['Abstenção']}" if pl["Abstenção"] else "") + \
             (f"; Obstrução: {pl['Obstrução']}" if pl["Obstrução"] else "")
    hora = (p.get("encerrada_em") or "")[:16].replace("T", " às ") or f"{p.get('data_sessao') or ''}, horário a confirmar"
    ori = []
    for o in v.get("orientacoes_brutas", []):
        quem, x = o.get("lideranca") or o.get("partido"), o.get("orientacao") or o.get("voto")
        if quem and x:
            ori.append(f"{quem}: {x.capitalize()}")
    conf = "lista confere com o placar" if v["validacao"].get("ok") else "LISTA NÃO FECHA COM O PLACAR: revisar"
    if p.get("fonte") == "mapa":
        conf = ("PRÉVIA pelo mapa de votação do Senado, " + ("confere com o placar" if v["validacao"].get("ok")
                else "NÃO FECHA COM O PLACAR: revisar") + "; a lista oficial da API substitui esta assim que sair")
    return f"""<section class="vot" id="v{esc(str(p['id_votacao']))}">
{alerta(v)}
<h2>{esc(p['materia'] or 'Sem matéria')} <small>{'Câmara' if camara else 'Senado'} · {esc(hora)} · votação {esc(str(p['id_votacao']))}</small></h2>
<p class="nota">{esc((p.get('ementa') or '')[:400])}</p>
<p>{('<b>O que foi votado:</b> ' + esc(p.get('o_que_foi_votado') or '') + '<br>') if (p.get('o_que_foi_votado') or '') != str(p.get('resultado') or '') else ''}<b>Resultado:</b> {esc(str(p.get('resultado') or ''))}<br>
<b>Placar das listas:</b> {esc(placar)} ({esc(conf)})</p>
{('<p class="nota"><b>Orientações:</b> ' + esc('; '.join(ori)) + '</p>') if ori else ''}
{bloco(f'g{k}', 'Lista geral (nome, partido e estado)', lista_geral(v))}
{bloco(f'p{k}', 'Lista por partido, da maior bancada para a menor', lista_partidos(v, camara))}
</section>"""


def periodo():
    f = lambda x: dt.datetime.fromisoformat(x).strftime("%-d/%m, %-Hh")
    return f"de {f(INICIO)} a {f(FIM)}" if FIM < "2026-12-19" else f"desde {f(INICIO)}"


def main():
    global INICIO, FIM, EXCLUIR, CACHE
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default=str(RAIZ / "listas_votacoes.html"))
    ap.add_argument("--inicio", default=INICIO)
    ap.add_argument("--fim", default=FIM)
    ap.add_argument("--excluir", default=",".join(sorted(EXCLUIR)))
    ap.add_argument("--cache")
    a = ap.parse_args()
    INICIO, FIM = a.inicio, a.fim
    EXCLUIR = {x for x in a.excluir.split(",") if x}
    if a.cache:
        CACHE = Path(a.cache)
        CACHE.mkdir(parents=True, exist_ok=True)
    RETIF.update(retificacoes.ler())
    vs = votacoes()
    if FALHAS and a.cache:  # modo serviço: página incompleta não substitui a anterior
        print(a.saida, 0, "votações", "FALHOU", "; ".join(FALHAS))
        sys.exit(1)
    agora = dt.datetime.now(BRT).strftime("%d/%m às %H:%M")
    com_retif = [v for v in vs if RETIF.get(chave(v))]
    topo = ""
    if com_retif:
        n = sum(len(RETIF[chave(v)]) for v in com_retif)
        links = "; ".join(f'<a href="#v{esc(str(v["pauta"]["id_votacao"]))}">{esc(v["pauta"]["materia"] or "votação")} '
                          f'({esc(str(v["pauta"]["id_votacao"]))}): {len(RETIF[chave(v)])}</a>' for v in com_retif)
        topo = (f'<div class="alerta" role="alert"><b>&#9888; Atenção: {n} {"voto foi retificado" if n == 1 else "votos foram retificados"} '
                f'depois da publicação da lista oficial.</b> {links}.</div>')
    corpo = topo + "".join(cartao(k, v) for k, v in enumerate(vs)) or \
        '<p class="vazio">Nenhuma votação nominal no período, fora as duas matérias acompanhadas à parte.</p>'
    out = f"""<title>Listas de votação</title>
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;600&display=swap" rel="stylesheet">
<style>{CSS}
.vot{{border-top:2px solid var(--rule);padding-top:6px;margin-top:22px}}
.alerta{{border:2px solid var(--hot);color:var(--hotink);background:var(--paper);padding:10px 14px;margin:14px 0;border-radius:6px;animation:pisca 1.2s ease-in-out infinite}}
.alerta ul{{margin:6px 0 0 18px;padding:0}}.alerta a{{color:inherit}}
@keyframes pisca{{50%{{border-color:transparent;box-shadow:0 0 0 4px var(--hot)}}}}
@media (prefers-reduced-motion: reduce){{.alerta{{animation:none}}}}</style>
<header class="band"><div class="wrap"><h1>Listas de votação nominal</h1>
<p class="lede">Câmara e Senado, {periodo()} (horário de Brasília), mais recentes primeiro.{" Fora a PEC 32/2015 e o PL 2720/2023, que têm páginas próprias." if EXCLUIR else ""}
Listas oficiais conferidas com o placar, sem texto: a redação monta a matéria. Atualizado em {agora} ({len(vs)} votações).</p></div></header>
<main class="band"><div class="wrap">{corpo}</div></main>
<script>{{
document.querySelectorAll('.acoes button').forEach(b=>b.addEventListener('click',async()=>{{
 const d=b.closest('details'),em=d.querySelector('em');
 const v=b.dataset.c==='h'?d.querySelector('textarea').value:d.querySelector('article').innerText;
 try{{await navigator.clipboard.writeText(v);em.textContent='Copiado'}}catch(e){{em.textContent='Não deu para copiar: selecione o texto'}}
 setTimeout(()=>em.textContent='',2500)}}));
}}</script>"""
    marca = Path(a.saida).with_suffix(".hash")
    h = hashlib.sha256(out.replace(agora, "").encode()).hexdigest()
    antes = marca.read_text().strip() if marca.exists() else ""
    if h != antes:
        Path(a.saida).write_text(out, encoding="utf-8")
        marca.write_text(h)
    print(a.saida, len(vs), "votações", "MUDOU" if h != antes else "igual")


if __name__ == "__main__":
    main()
