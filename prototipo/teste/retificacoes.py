"""Retificações de voto registradas pelo monitor (saida/<pasta>/mudancas.csv): um voto que já constava
da lista oficial e mudou depois (ex.: Sim -> Abstenção). Votos que apenas chegam aos poucos
(antes "(ausente)") não contam. Uso direto: python3 teste/retificacoes.py <pasta> imprime o total."""
import csv, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def ler(pasta="monitorlistas"):
    """{(casa, id): [linhas]} só com retificações; casa é 'Câmara' ou 'Senado'."""
    arq = RAIZ / "saida" / pasta / "mudancas.csv"
    out = {}
    if not arq.exists():
        return out
    for r in csv.DictReader(open(arq, encoding="utf-8")):
        if r["casa"] in ("Câmara", "Senado") and r["antes"] != "(ausente)" and r["antes"] != r["depois"]:
            out.setdefault((r["casa"], r["id"]), []).append(r)
    return out


def total(pasta="monitorlistas"):
    return sum(len(x) for x in ler(pasta).values())


if __name__ == "__main__":
    print(total(sys.argv[1] if len(sys.argv) > 1 else "monitorlistas"))
