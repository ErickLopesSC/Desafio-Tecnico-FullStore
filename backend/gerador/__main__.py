"""Linha de comando do gerador: gera a escala e grava em saida/escala.json.

Uso, a partir de backend/ (ou com backend no PYTHONPATH):
    python -m gerador                                  # L004, 01/03 a 28/03/2027, grava saida/escala.json
    python -m gerador --base ../saida/escala.json      # ajusta a escala atual com o mínimo de mudanças
    python -m gerador --loja L004 --inicio 2027-03-01 --fim 2027-03-28 --saida outra.json --tempo 10

Código de saída: 0 escala completa, 1 escala com pendências, 2 entrada inválida, 3 o solver não achou nenhuma escala
no tempo dado (só com --tempo pequeno demais).
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional

from escala.dados import (RAIZ, DadosInvalidos, EscalaInvalida, carregar_loja, gravar_escala, ler_data,
                          ler_escala_de_arquivo)
from escala.modelo import Periodo

from .cpsat import gerar


def main(argv: Optional[List[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m gerador", description="Gera a escala da loja com o CP-SAT.")
    parser.add_argument("--loja", default="L004")
    parser.add_argument("--inicio", default="2027-03-01")
    parser.add_argument("--fim", default="2027-03-28")
    parser.add_argument("--saida", default=os.path.join(RAIZ, "saida", "escala.json"))
    parser.add_argument("--base", help="escala atual: ajusta com o mínimo de mudanças em vez de gerar do zero")
    parser.add_argument("--tempo", type=float, default=10.0, help="limite de tempo do solver, em segundos")
    args = parser.parse_args(argv)

    try:
        dados = carregar_loja(args.loja)
        periodo = Periodo(ler_data(args.inicio), ler_data(args.fim))
        base = ler_escala_de_arquivo(args.base) if args.base else None
    except (DadosInvalidos, EscalaInvalida, OSError, ValueError) as erro:
        sys.stderr.write(f"gerador: {erro}\n")
        return 2

    try:
        resultado = gerar(dados, periodo, base=base, limite_s=args.tempo)
    except RuntimeError as erro:
        sys.stderr.write(f"gerador: {erro}\n")
        return 3
    gravar_escala(resultado.escala, args.saida)
    print(f"Escala da loja {args.loja} de {periodo.inicio} a {periodo.fim} gravada em {args.saida}")
    print(f"Resultado: {resultado.resumo}")
    for ponto in resultado.pontos:
        print(f"  - {ponto['tipo']}: {ponto['mensagem']}")
    return 0 if resultado.completa else 1


if __name__ == "__main__":
    sys.exit(main())
