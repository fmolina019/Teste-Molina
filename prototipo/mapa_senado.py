"""Lista nominal do Senado pelo "Mapa de Votação Nominal" (parlam-servicosweb).

O mapa é um PDF gerado na hora a partir do sistema interno do Senado e traz nome, UF, partido e
voto de cada senador enquanto a API /dadosabertos/votacao ainda lista a votação sem nomes (em 10/12/2026,
PL 6155/2026: mapa completo às 16h58, API ainda vazia). Serve de prévia até a lista oficial sair na API.
Precisa do pdftotext (poppler-utils).
"""
import re, subprocess, tempfile, time, urllib.error, urllib.request

URL = ("https://legis.senado.leg.br/parlam-servicosweb/api/v1/relatorios/mapa-votacao/"
       "materia/{m}/votacao/{v}/ordenacao/nome")
LINHA = re.compile(r"^(\S.*?)\s{2,}([A-Z]{2})\s{2,}(\S+)\s{2,}(\S.*?)\s*$")


def baixar(materia, votacao, tentativas=2):
    """PDF do mapa, ou None se o Senado ainda não tem mapa para essa votação."""
    req = urllib.request.Request(URL.format(m=materia, v=votacao), headers={"User-Agent": "monitor-votacoes"})
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError:
            return None  # 500 "Nenhum mapa de votação ... encontrado"
        except Exception:  # noqa: BLE001  conexão interrompida: tenta de novo
            if i == tentativas - 1:
                raise
            time.sleep(2)


def votos(materia, votacao):
    """[{nome, uf, partido, voto}] em ordem do PDF, ou None se não há mapa."""
    pdf = baixar(materia, votacao)
    if not pdf:
        return None
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(pdf)
        f.flush()
        txt = subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, text=True).stdout
    out = []
    for ln in txt.splitlines():
        m = LINHA.match(ln)
        if m and m.group(1) != "SENADOR" and not ln.startswith(("Data:", "Matéria:", "Descrição:")):
            out.append({"nome": m.group(1).strip(), "uf": m.group(2), "partido": m.group(3), "voto": m.group(4)})
    return out or None


if __name__ == "__main__":
    import sys
    from collections import Counter
    vs = votos(sys.argv[1], sys.argv[2])
    print(len(vs or []), Counter(x["voto"] for x in vs or []))
