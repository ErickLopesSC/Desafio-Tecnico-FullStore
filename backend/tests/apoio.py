"""Auxiliares dos testes: datas de março de 2027, padrões de escala e escrita de CSV.

Padrão de escala: uma string com um caractere por dia a partir de 01/03/2027. "T" = trabalha, qualquer outro = folga.
Espaços são ignorados, para separar as semanas: "TTTTT.. TTTTT.. TTTTT.. TTTTT..".
"""

from __future__ import annotations

import csv
import datetime as dt
import os
from typing import Dict, Iterable, Optional, Sequence

from escala.modelo import Escala, Periodo

INICIO = dt.date(2027, 3, 1)  # segunda-feira
FIM = dt.date(2027, 3, 28)  # domingo
PERIODO = Periodo(INICIO, FIM)

# 5 dias de trabalho de segunda a sexta, folga no sábado e no domingo: cumpre as regras 1, 2 e 3
CINCO_DOIS = "TTTTT.. TTTTT.. TTTTT.. TTTTT.."
# 4 dias de trabalho, de segunda a quinta
QUATRO_TRES = "TTTT... TTTT... TTTT... TTTT..."


def dia(n: int) -> dt.date:
    """O dia n de março de 2027."""
    return dt.date(2027, 3, n)


def escrever_csv(pasta: str, nome: str, linhas: Sequence[Sequence[str]], bom: bool = False) -> None:
    with open(os.path.join(pasta, nome), "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as arquivo:
        csv.writer(arquivo).writerows(linhas)


def montar_escala(padroes: Dict[str, str], loja: str = "L999", periodo: Periodo = PERIODO,
                  extras: Optional[Dict[dt.date, Iterable[str]]] = None) -> Escala:
    trabalham: Dict[dt.date, list] = {d: [] for d in periodo.dias()}
    for cid, padrao in padroes.items():
        padrao = padrao.replace(" ", "")
        for n, marca in enumerate(padrao):
            d = periodo.inicio + dt.timedelta(days=n)
            if marca == "T" and d in trabalham:
                trabalham[d].append(cid)
    for d, ids in (extras or {}).items():
        trabalham.setdefault(d, []).extend(ids)
    return Escala(loja_id=loja, periodo=periodo, trabalham=trabalham)
