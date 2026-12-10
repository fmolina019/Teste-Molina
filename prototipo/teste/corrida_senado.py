"""Compara, numa votação nominal do Senado, quando a lista aparece em cada fonte.

Fontes, consultadas a cada --intervalo segundos:
  api     /dadosabertos/votacao: votação listada (com ou sem nomes) e votação com nomes
  pdf     /dadosabertos/processo/{id}: informe legislativo com documento "Lista de votação"
  site    página da matéria em www25.senado.leg.br (seção de votações)
  encontro /dadosabertos/plenario/encontro/{sessão}/resultado: placar (sem nomes) lançado no e-Plenário
  mapa    /parlam-servicosweb/.../mapa-votacao/materia/{matéria}/votacao/{código}: PDF gerado na hora,
          tentado para cada matéria da agenda com os próximos códigos de votação (último conhecido + 1 a 3)

As matérias vêm da agenda do plenário do dia (Brasília). Cada primeira aparição vai para
saida/corrida_senado_<data>.csv com a hora em UTC. Nos PDFs, grava também o início e o
término da votação impressos no documento (hora oficial do painel).

Uso: python3 teste/corrida_senado.py [--data AAAA-MM-DD] [--intervalo 20] [--horas 14]
"""
import argparse, csv, datetime as dt, json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.request

BRT = dt.timezone(dt.timedelta(hours=-3))
DA = "https://legis.senado.leg.br/dadosabertos"


def get(url, accept="application/json", tentativas=3):
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "monitor-votacoes"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(2 + 3 * i)
    raise err


def agora():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def materias_da_agenda(data):
    """Códigos de matéria e id de processo da agenda do plenário do dia."""
    raw = json.loads(get(f"{DA}/plenario/agenda/dia/{data.replace('-', '')}.json"))
    cods = set(re.findall(r'"CodigoMateria"\s*:\s*"?(\d+)', json.dumps(raw)))
    out = {}
    for c in cods:
        try:
            p = json.loads(get(f"{DA}/processo?codigoMateria={c}"))
            if p:
                out[c] = (p[0]["id"], p[0].get("identificacao", c))
        except Exception:  # noqa: BLE001
            pass
    return out


def sessoes_da_agenda(data):
    raw = json.dumps(json.loads(get(f"{DA}/plenario/agenda/dia/{data.replace('-', '')}.json")))
    return set(re.findall(r'"CodigoSessao"\s*:\s*"?(\d+)', raw))


MAPA = "https://legis.senado.leg.br/parlam-servicosweb/api/v1/relatorios/mapa-votacao/materia/{m}/votacao/{v}/ordenacao/nome"


def ultimo_codigo():
    ini = (dt.datetime.now(BRT).date() - dt.timedelta(days=60)).isoformat()
    fim = dt.datetime.now(BRT).date().isoformat()
    vs = json.loads(get(f"{DA}/votacao?dataInicio={ini}&dataFim={fim}&_t={time.time_ns()}"))
    return max(int(v["codigoSessaoVotacao"]) for v in vs)


def mapa(m, v):
    """Nº de votos no mapa de votação (PDF gerado na hora), ou None se ainda não existe."""
    req = urllib.request.Request(MAPA.format(m=m, v=v), headers={"User-Agent": "monitor-votacoes"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            dados = r.read()
    except urllib.error.HTTPError:
        return None
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(dados)
        f.flush()
        txt = subprocess.run(["pdftotext", f.name, "-"], capture_output=True, text=True).stdout
    return len(re.findall(r"^(Sim|Não|Abstenção)$", txt, re.M)), txt


def pdf_horas(url):
    """Início e término da votação impressos no PDF da lista."""
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(get(url, accept="*/*"))
            f.flush()
            txt = subprocess.run(["pdftotext", "-l", "1", f.name, "-"], capture_output=True, text=True).stdout
        ini = re.search(r"In[ií]cio Vota[cç][aã]o\s*([\d/]+ [\d:]+)", txt)
        fim = re.search(r"T[ée]rmino Vota[cç][aã]o\s*([\d/]+ [\d:]+)", txt)
        return (ini.group(1) if ini else ""), (fim.group(1) if fim else "")
    except Exception:  # noqa: BLE001
        return "", ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=dt.datetime.now(BRT).date().isoformat())
    ap.add_argument("--intervalo", type=int, default=20)
    ap.add_argument("--horas", type=float, default=14)
    a = ap.parse_args()

    base_dir = os.path.join(os.path.dirname(__file__), "..", "saida")
    os.makedirs(base_dir, exist_ok=True)
    caminho = os.path.join(base_dir, f"corrida_senado_{a.data}.csv")
    novo = not os.path.exists(caminho)
    arq = open(caminho, "a", newline="")
    w = csv.writer(arq)
    if novo:
        w.writerow(["visto_utc", "fonte", "evento", "chave", "materia", "detalhe"])
    vistos = set()
    if not novo:
        with open(caminho) as f:
            for r in csv.DictReader(f):
                vistos.add((r["fonte"], r["evento"], r["chave"]))

    def marca(fonte, evento, chave, materia="", detalhe=""):
        if (fonte, evento, chave) in vistos:
            return
        vistos.add((fonte, evento, chave))
        w.writerow([agora(), fonte, evento, chave, materia, detalhe])
        arq.flush()
        print(agora(), fonte, evento, chave, materia, detalhe, flush=True)

    materias, sessoes, t_agenda, base = {}, set(), 0, None
    fim = time.time() + a.horas * 3600
    while time.time() < fim:
        t0 = time.time()
        if t0 - t_agenda > 900:
            try:
                materias.update(materias_da_agenda(a.data))
                sessoes |= sessoes_da_agenda(a.data)
                base = ultimo_codigo()
            except Exception as e:  # noqa: BLE001
                print("erro agenda:", e, file=sys.stderr, flush=True)
            t_agenda = t0
        # api
        try:
            url = f"{DA}/votacao?dataInicio={a.data}&dataFim={a.data}&_t={time.time_ns()}"
            for v in json.loads(get(url)):
                k = str(v.get("codigoSessaoVotacao"))
                m = v.get("identificacao", "")
                marca("api", "listada", k, m, (v.get("descricaoVotacao") or "")[:90])
                if v.get("votos"):
                    marca("api", "nomes", k, m, f"{len(v['votos'])} votos")
        except Exception as e:  # noqa: BLE001
            print("erro api:", e, file=sys.stderr, flush=True)
        # mapa de votação, adivinhando os próximos códigos
        if base:
            for cod in list(materias):
                for v in range(base + 1, base + 4):
                    if ("mapa", "votos", f"{cod}/{v}") in vistos:
                        continue
                    try:
                        r = mapa(cod, v)
                        if r:
                            n, txt = r
                            marca("mapa", "existe", f"{cod}/{v}", materias[cod][1], f"{n} votos")
                            if n:
                                marca("mapa", "votos", f"{cod}/{v}", materias[cod][1], f"{n} votos")
                                d = os.path.join(base_dir, f"mapa_{cod}_{v}_{int(time.time())}.txt")
                                open(d, "w").write(txt)
                    except Exception as e:  # noqa: BLE001
                        print("erro mapa:", cod, v, e, file=sys.stderr, flush=True)
        # placar no e-Plenário (encontro)
        for cs in list(sessoes):
            try:
                e = json.loads(get(f"{DA}/plenario/encontro/{cs}/resultado"))
                for it in re.findall(r'\{"codItemResultado":"(\d+)"[^{}]*?"desItemResultado":"([^"]*)","indNominal":"S","qtdSim":"(\d+)","qtdNao":"(\d+)"', json.dumps(e, ensure_ascii=False, separators=(",", ":"))):
                    if int(it[2]) + int(it[3]) > 0:
                        marca("encontro", "placar", it[0], it[1], f"Sim {it[2]} Não {it[3]}")
            except Exception as e:  # noqa: BLE001
                print("erro encontro:", cs, e, file=sys.stderr, flush=True)
        # pdf no processo e site
        for cod, (pid, ident) in list(materias.items()):
            try:
                p = json.loads(get(f"{DA}/processo/{pid}"))
                for au in p.get("autuacoes", []):
                    for inf in au.get("informesLegislativos", []):
                        for d in inf.get("documentosAssociados", []):
                            if "lista de vota" in (d.get("descricao") or "").lower():
                                if ("pdf", "lista", d.get("url")) not in vistos:
                                    ini, ter = pdf_horas(d["url"])
                                    marca("pdf", "lista", d.get("url"), ident,
                                          f"{d.get('descricao')} | painel {ini} a {ter} | informe {inf.get('data')}")
            except Exception as e:  # noqa: BLE001
                print("erro processo:", cod, e, file=sys.stderr, flush=True)
            try:
                html = get(f"https://www25.senado.leg.br/web/atividade/materias/-/materia/{cod}/votacoes?_t={time.time_ns()}",
                           accept="text/html").decode("utf-8", "replace")
                for k in set(re.findall(r"votacao_(\d+)", html)):
                    marca("site", "votacao", k, ident)
            except Exception as e:  # noqa: BLE001
                print("erro site:", cod, e, file=sys.stderr, flush=True)
        time.sleep(max(1, a.intervalo - (time.time() - t0)))


if __name__ == "__main__":
    main()
