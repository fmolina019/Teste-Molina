#!/usr/bin/env python3
"""Monta uma página com os textos gerados, para o editor revisar e copiar.

Uso: python3 pagina_textos.py --contexto contexto/x.json --data AAAA-MM-DD [--versoes] --saida pagina.html
--versoes acrescenta a versão só com a primeira votação de mérito (como se publicada antes do 2º turno).
"""
import argparse, html, json
import listas, textos as T

CSS = open(__file__.replace("pagina_textos.py", "pagina_textos.css"), encoding="utf-8").read()


def bloco(chave, rotulo, titulo, corpo, aberto=False):
    return (f'<details class="t" id="{html.escape(chave)}"{" open" if aberto else ""}><summary><span>{html.escape(rotulo)}</span>'
            f'<b>{html.escape(titulo)}</b></summary><div class="acoes"><button data-c="h">Copiar HTML</button>'
            f'<button data-c="t">Copiar texto</button><em></em></div>'
            f'<article><h1>{html.escape(titulo)}</h1>\n{corpo}</article>'
            f'<textarea hidden>{html.escape("<h1>" + html.escape(titulo) + "</h1>" + chr(10) + corpo)}</textarea></details>')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--contexto", required=True); ap.add_argument("--data", required=True)
    ap.add_argument("--saida", required=True); ap.add_argument("--versoes", action="store_true")
    ap.add_argument("--titulo", default="Textos da votação")
    a = ap.parse_args()
    ctx = json.load(open(a.contexto, encoding="utf-8"))
    vs = listas.camara(a.data) if ctx["casa"] == "camara" else listas.senado(a.data)
    open(a.saida, "w", encoding="utf-8").write(montar(ctx, a.data, vs, a.titulo, a.versoes))
    print(a.saida)


def montar(ctx, data, vs, titulo, versoes=False, aviso=""):
    """Página completa (HTML) com os textos de uma matéria a partir das votações já baixadas."""
    a = argparse.Namespace(data=data, titulo=titulo, versoes=versoes)
    tx, notas = T.gerar(ctx, a.data, vs)
    T.gravar(ctx, a.data, tx, notas)
    partes = []
    if not tx:
        partes.append(f'<p class="vazio">Ainda não há votação nominal de mérito de {html.escape(ctx["materia"])} em {html.escape(a.data)}.</p>')
    else:
        g = tx.pop("geral")
        partes.append('<h2>Texto principal</h2>' + bloco("geral", "Atualizado com todas as votações", *g, aberto=True))
        if a.versoes and not ctx.get("so_turno"):  # textos de um turno só não têm versão 1
            mer = [v for v in vs if str(v["pauta"]["id_proposicao"]) == str(ctx["id_proposicao"]) and T.tipo_votacao(v) == "merito"]
            mer.sort(key=lambda v: v["pauta"]["encerrada_em"])
            if len(mer) > 1:
                primeiro = [v for v in vs if v is mer[0] or T.tipo_votacao(v) != "merito"]
                t1, _ = T.gerar(ctx, a.data, primeiro)
                partes.append(bloco("v1", "Versão 1: publicada só com a primeira votação", *t1["geral"]))
        partes.append('<h2>Texto por partido</h2>' + bloco("partidos", "Todos os partidos, da maior bancada para a menor", *tx["partidos"]))
    vot = "".join(f'<tr><td>{html.escape(str(n["id"]))}</td><td>{html.escape(n["tipo"])}</td><td>{html.escape(str(n["resultado"]))}</td>'
                  f'<td>{"sim" if n["validacao_ok"] else "<b>revisar</b>"}</td></tr>' for n in notas["votacoes_da_materia"])
    alert = "".join(f"<li>{html.escape(x)}</li>" for x in notas.get("alertas", []))
    dest = len(notas.get("destaques_nao_cobertos", []))
    out = f"""<title>{html.escape(a.titulo)}</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=Inter:wght@400;600&display=swap" rel="stylesheet">
<style>{CSS}</style>
<header class="band"><div class="wrap"><h1>{html.escape(ctx['materia'])}: textos para a redação</h1>
<p class="lede">Gerados a partir das listas oficiais {'da Câmara' if ctx['casa']=='camara' else 'do Senado'} de {html.escape(a.data)}, conferidas com o placar. Revisar antes de publicar. Seção: Política.</p></div></header>
<main class="band"><div class="wrap">
{aviso}{''.join(partes)}
<h2>Votações da matéria no dia</h2>
<div class="scroll"><table><thead><tr><th>Votação</th><th>Tipo</th><th>Resultado oficial</th><th>Lista confere</th></tr></thead><tbody>{vot}</tbody></table></div>
{('<h3>Alertas</h3><ul>' + alert + '</ul>') if alert else ''}
{f'<p class="nota">{dest} votação(ões) de destaque ou emenda ainda não entram no texto (regra em aberto).</p>' if dest else ''}
</div></main>
<script>{{
document.querySelectorAll('.acoes button').forEach(b=>b.addEventListener('click',async()=>{{
 const d=b.closest('details'),em=d.querySelector('em');
 const v=b.dataset.c==='h'?d.querySelector('textarea').value:d.querySelector('article').innerText;
 try{{await navigator.clipboard.writeText(v);em.textContent='Copiado'}}catch(e){{em.textContent='Não deu para copiar: selecione o texto'}}
 setTimeout(()=>em.textContent='',2500)}}));
}}</script>"""
    return out


if __name__ == "__main__":
    main()
