#!/usr/bin/env python3
"""Confere as entregas contra o CONTRATO.md: o formato do escala.json (seção 1) e a saída do verificar.cmd (seção 2).

Uso, a partir da raiz do repositório:
    python .claude/skills/validar-contrato/validar_contrato.py escala [arquivo] [--desafio]
    python .claude/skills/validar-contrato/validar_contrato.py pontos <arquivo com a saída do verificar>
    python .claude/skills/validar-contrato/validar_contrato.py verificar [arquivo de escala]
    python .claude/skills/validar-contrato/validar_contrato.py tudo

O arquivo padrão é saida/escala.json. O modo `tudo` é `escala --desafio` mais `verificar` sobre esse arquivo.
Cada linha sai como OK, AVISO ou ERRO. O código de saída é 0 sem erros e 1 com algum erro.
Só biblioteca padrão, compatível com Python 3.9+.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Set

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
ESCALA_PADRAO = os.path.join("saida", "escala.json")

# Seção 1 do desafio (BRIEFING.md)
DESAFIO = {"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-28"}

# Seção 2: tipo -> (regra para `data`, regra para `colaborador`)
#   data: "segunda" = data ISO numa segunda-feira, "dia" = data ISO, "nulo" = null
#   colaborador: "id" = texto não vazio, "nulo" = null
TIPOS_CONTRATO = {
    "folgas_semana": ("segunda", "id"),
    "dias_seguidos": ("dia", "id"),
    "domingo_no_mes": ("nulo", "id"),
    "cobertura_minima": ("dia", "nulo"),
    "indisponivel": ("dia", "id"),
}
# Tipos novos documentados na skill regras-escala (o contrato permite tipos novos)
TIPOS_EXTRAS = {
    "folga_fixa": ("dia", "id"),
    "colaborador_desconhecido": ("dia", "id"),
}
DATA_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class Relatorio:
    def __init__(self) -> None:
        self.erros = 0
        self.avisos = 0

    def ok(self, msg: str) -> None:
        print(f"OK     {msg}")

    def aviso(self, msg: str) -> None:
        self.avisos += 1
        print(f"AVISO  {msg}")

    def erro(self, msg: str) -> None:
        self.erros += 1
        print(f"ERRO   {msg}")


def data_iso(valor: Any) -> Optional[dt.date]:
    """Devolve a data se `valor` for texto AAAA-MM-DD válido; senão None."""
    if not isinstance(valor, str) or not DATA_ISO.match(valor):
        return None
    try:
        return dt.date.fromisoformat(valor)
    except ValueError:
        return None


def ler_csv(nome: str) -> List[Dict[str, str]]:
    caminho = os.path.join(os.environ.get("DADOS_DIR") or os.path.join(RAIZ, "dados"), nome)
    if not os.path.exists(caminho):
        return []
    with open(caminho, encoding="utf-8-sig", newline="") as arquivo:
        return [{(k or "").strip(): (v or "").strip() for k, v in l.items()} for l in csv.DictReader(arquivo)]


def ids_da_loja(loja: str) -> Set[str]:
    return {l["colaborador_id"] for l in ler_csv("colaboradores.csv") if l.get("loja_id") == loja}


# ---------------------------------------------------------------- seção 1: escala.json

def resolver(caminho: str) -> str:
    """Caminho absoluto: relativo à pasta atual ou, se não existir lá, à raiz do repositório."""
    if os.path.isabs(caminho) or os.path.exists(caminho):
        return os.path.abspath(caminho)
    return os.path.join(RAIZ, caminho)


def validar_escala(caminho: str, rel: Relatorio, desafio: bool) -> Optional[dict]:
    print(f"== Seção 1: formato de {caminho}")
    caminho = resolver(caminho)
    if not os.path.exists(caminho):
        rel.erro("arquivo não encontrado")
        return None
    with open(caminho, "rb") as arquivo:
        bruto = arquivo.read()
    if bruto.startswith(b"\xef\xbb\xbf"):
        rel.aviso("o arquivo começa com BOM; grave em UTF-8 sem BOM")
        bruto = bruto[3:]
    try:
        escala = json.loads(bruto.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        rel.erro(f"não é JSON válido em UTF-8: {e}")
        return None
    if not isinstance(escala, dict):
        rel.erro("a raiz do JSON precisa ser um objeto")
        return None

    faltam = [c for c in ("loja", "inicio", "fim", "trabalham") if c not in escala]
    for chave in faltam:
        rel.erro(f"falta o campo obrigatório `{chave}`")
    extras = sorted(set(escala) - {"loja", "inicio", "fim", "trabalham"})
    if extras:
        rel.aviso(f"campos além do contrato: {', '.join(extras)}")
    if faltam:
        return None

    loja, inicio, fim, trabalham = escala["loja"], data_iso(escala["inicio"]), data_iso(escala["fim"]), escala["trabalham"]
    if not isinstance(loja, str) or not loja:
        rel.erro("`loja` precisa ser texto")
        return None
    lojas = {l["loja_id"] for l in ler_csv("lojas.csv")}
    if loja in lojas:
        rel.ok(f"`loja` {loja} existe em dados/lojas.csv")
    else:
        rel.erro(f"`loja` {loja} não está em dados/lojas.csv")
    if inicio is None or fim is None:
        rel.erro("`inicio` e `fim` precisam ser datas AAAA-MM-DD")
        return None
    if inicio > fim:
        rel.erro(f"`inicio` ({inicio}) é depois de `fim` ({fim})")
        return None
    rel.ok(f"período de {inicio} a {fim}")
    if desafio:
        for chave, esperado in DESAFIO.items():
            if escala[chave] != esperado:
                rel.erro(f"o desafio pede `{chave}` = {esperado}, mas está {escala[chave]}")
        if all(escala[c] == v for c, v in DESAFIO.items()):
            rel.ok("loja e período são os do desafio (L004, 2027-03-01 a 2027-03-28)")

    if not isinstance(trabalham, dict):
        rel.erro("`trabalham` precisa ser um objeto {data: [ids]}")
        return None
    conhecidos = ids_da_loja(loja)
    erros_antes = rel.erros
    desconhecidos: Set[str] = set()
    for chave, ids in trabalham.items():
        dia = data_iso(chave)
        if dia is None:
            rel.erro(f"`trabalham` tem uma chave que não é data AAAA-MM-DD: {chave!r}")
            continue
        if not inicio <= dia <= fim:
            rel.erro(f"`trabalham` tem a data {chave}, fora do período")
        if not isinstance(ids, list) or not all(isinstance(i, str) and i for i in ids):
            rel.erro(f"`trabalham[{chave}]` precisa ser uma lista de colaborador_id (texto)")
            continue
        if len(set(ids)) != len(ids):
            rel.aviso(f"`trabalham[{chave}]` repete algum ID")
        desconhecidos.update(i for i in ids if i not in conhecidos)
    if desconhecidos:
        rel.erro(f"IDs que não são da loja {loja} em dados/colaboradores.csv: {', '.join(sorted(desconhecidos))}")
    faltando = [
        (inicio + dt.timedelta(days=n)).isoformat()
        for n in range((fim - inicio).days + 1)
        if (inicio + dt.timedelta(days=n)).isoformat() not in trabalham
    ]
    if faltando:
        rel.aviso(f"{len(faltando)} data(s) do período sem entrada (ninguém trabalha nelas): {', '.join(faltando[:5])}"
                  + (" ..." if len(faltando) > 5 else ""))
    if rel.erros == erros_antes:
        total = sum(len(set(v)) for v in trabalham.values() if isinstance(v, list))
        rel.ok(f"`trabalham` tem {len(trabalham)} data(s) e {total} escalação(ões), todas com IDs da loja")
    return escala


# ---------------------------------------------------------------- seção 2: saída do verificar.cmd

def validar_pontos(texto: str, rel: Relatorio, escala: Optional[dict] = None) -> None:
    print("== Seção 2: saída do verificar.cmd")
    if not texto.strip():
        rel.erro("a saída está vazia; uma escala sem problemas precisa imprimir []")
        return
    try:
        pontos = json.loads(texto)
    except ValueError as e:
        rel.erro(f"a saída não é só um JSON (há texto a mais ou JSON inválido): {e}")
        return
    if not isinstance(pontos, list):
        rel.erro("a saída precisa ser um array JSON")
        return
    rel.ok(f"a saída é só um array JSON, com {len(pontos)} item(ns)")

    inicio = data_iso(escala.get("inicio")) if escala else None
    fim = data_iso(escala.get("fim")) if escala else None
    contagem: Dict[str, int] = {}
    erros_antes = rel.erros
    for n, item in enumerate(pontos):
        onde = f"item {n}"
        if not isinstance(item, dict):
            rel.erro(f"{onde}: precisa ser um objeto")
            continue
        faltam = [c for c in ("tipo", "data", "colaborador") if c not in item]
        if faltam:
            rel.erro(f"{onde}: faltam os campos {', '.join(faltam)}")
            continue
        tipo = item["tipo"]
        if not isinstance(tipo, str) or not tipo:
            rel.erro(f"{onde}: `tipo` precisa ser texto")
            continue
        contagem[tipo] = contagem.get(tipo, 0) + 1
        regra = TIPOS_CONTRATO.get(tipo) or TIPOS_EXTRAS.get(tipo)
        if regra is None:
            if contagem[tipo] == 1:
                rel.aviso(f"tipo `{tipo}` não está no contrato nem na skill regras-escala; documente-o")
            continue
        regra_data, regra_colab = regra
        data, colab = item["data"], item["colaborador"]
        if regra_data == "nulo" and data is not None:
            rel.erro(f"{onde} ({tipo}): `data` precisa ser null")
        elif regra_data in ("dia", "segunda"):
            dia = data_iso(data)
            if dia is None:
                rel.erro(f"{onde} ({tipo}): `data` precisa ser AAAA-MM-DD, veio {data!r}")
            else:
                if regra_data == "segunda" and dia.weekday() != 0:
                    rel.erro(f"{onde} ({tipo}): `data` precisa ser a segunda-feira da semana, veio {data}")
                if inicio and fim and not inicio <= dia <= fim:
                    rel.aviso(f"{onde} ({tipo}): `data` {data} fora do período da escala")
        if regra_colab == "nulo" and colab is not None:
            rel.erro(f"{onde} ({tipo}): `colaborador` precisa ser null")
        elif regra_colab == "id" and (not isinstance(colab, str) or not colab):
            rel.erro(f"{onde} ({tipo}): `colaborador` precisa ser o colaborador_id, veio {colab!r}")
    if rel.erros == erros_antes and pontos:
        resumo = ", ".join(f"{t}: {q}" for t, q in sorted(contagem.items()))
        rel.ok(f"todos os itens seguem o contrato ({resumo})")


def rodar_verificar(caminho: str, rel: Relatorio) -> Optional[str]:
    print(f"== Rodando: verificar.cmd {caminho}")
    if os.name != "nt":
        rel.erro("o verificar.cmd só roda no Windows")
        return None
    if not os.path.exists(os.path.join(RAIZ, "verificar.cmd")):
        rel.erro("verificar.cmd não existe na raiz do repositório")
        return None
    absoluto = resolver(caminho)
    # Como a banca: a partir da raiz e, se possível, com o caminho relativo (ex.: saida\escala.json)
    relativo = os.path.relpath(absoluto, RAIZ)
    argumento = absoluto if relativo.startswith("..") else relativo
    # Num terminal comum o cmd acha comandos na pasta atual; alguns ambientes (como o shell do Claude Code)
    # desligam isso com NoDefaultCurrentDirectoryInExePath. Tirar a variável reproduz o terminal da banca.
    ambiente = {k: v for k, v in os.environ.items() if k.lower() != "nodefaultcurrentdirectoryinexepath"}
    comeco = time.monotonic()
    proc = subprocess.run(["cmd", "/c", "verificar.cmd", argumento], cwd=RAIZ, capture_output=True, env=ambiente)
    duracao = time.monotonic() - comeco
    if proc.returncode != 0:
        rel.erro(f"verificar.cmd saiu com código {proc.returncode}: {proc.stderr.decode('utf-8', 'replace').strip()}")
        return None
    if proc.stderr.strip():
        rel.aviso(f"verificar.cmd escreveu no stderr: {proc.stderr.decode('utf-8', 'replace').strip()[:200]}")
    if duracao > 30:
        rel.aviso(f"verificar.cmd levou {duracao:.0f} s")
    try:
        return proc.stdout.decode("utf-8")
    except UnicodeDecodeError:
        rel.erro("a saída do verificar.cmd não é UTF-8")
        return None


def main(argv: Optional[List[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Confere as entregas contra o CONTRATO.md.")
    parser.add_argument("modo", choices=["escala", "pontos", "verificar", "tudo"])
    parser.add_argument("arquivo", nargs="?", default=None)
    parser.add_argument("--desafio", action="store_true", help="exige loja L004 e período 2027-03-01 a 2027-03-28")
    args = parser.parse_args(argv)
    rel = Relatorio()

    if args.modo == "escala":
        validar_escala(args.arquivo or ESCALA_PADRAO, rel, args.desafio)
    elif args.modo == "pontos":
        if not args.arquivo:
            parser.error("o modo pontos precisa do arquivo com a saída do verificar.cmd")
        with open(args.arquivo, encoding="utf-8") as arquivo:
            validar_pontos(arquivo.read(), rel)
    else:
        caminho = args.arquivo or ESCALA_PADRAO
        escala = validar_escala(caminho, rel, args.modo == "tudo" or args.desafio)
        saida = rodar_verificar(caminho, rel)
        if saida is not None:
            validar_pontos(saida, rel, escala)

    print(f"\nResultado: {rel.erros} erro(s), {rel.avisos} aviso(s)")
    return 1 if rel.erros else 0


if __name__ == "__main__":
    sys.exit(main())
