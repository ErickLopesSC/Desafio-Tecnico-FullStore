"""Linha de comando do verificar.cmd: os pontos de atenção de um arquivo de escala, só em JSON (CONTRATO.md, seção 2).

Uso:
    python -m escala.verificar <arquivo de escala>
    python -m escala.verificar -          (lê a escala da entrada padrão)

Lê os dados da loja indicada no campo `loja` da escala, na pasta dados/ (ou em DADOS_DIR).
O stdout recebe só o array JSON; uma escala sem problemas imprime []. Os erros vão para o stderr.
Códigos de saída: 0 = verificou (com ou sem pontos), 2 = entrada inválida, 3 = erro inesperado.
"""

from __future__ import annotations

import json
import sys
from typing import List, Optional

from .dados import DadosInvalidos, EscalaInvalida, carregar_loja, ler_escala_de_bytes
from .regras import verificar


def _erro(mensagem: str) -> None:
    sys.stderr.write(f"verificar: {mensagem}\n")


def main(argv: Optional[List[str]] = None) -> int:
    argumentos = sys.argv[1:] if argv is None else argv
    if len(argumentos) != 1:
        _erro("uso: verificar.cmd <arquivo de escala>   (ou - para ler da entrada padrão)")
        return 2
    caminho = argumentos[0]
    try:
        if caminho == "-":
            bruto = sys.stdin.buffer.read()
        else:
            with open(caminho, "rb") as arquivo:
                bruto = arquivo.read()
    except OSError as erro:
        _erro(f"não consegui ler {caminho}: {erro.strerror}")
        return 2
    try:
        escala = ler_escala_de_bytes(bruto)
        dados = carregar_loja(escala.loja_id)
    except (EscalaInvalida, DadosInvalidos) as erro:
        _erro(str(erro))
        return 2
    pontos = verificar(escala, dados)
    sys.stdout.write(json.dumps(pontos, ensure_ascii=True, indent=2) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    try:
        codigo = main()
    except Exception as erro:  # nunca deixar um traceback no stdout
        _erro(f"erro inesperado: {erro!r}")
        codigo = 3
    sys.exit(codigo)
