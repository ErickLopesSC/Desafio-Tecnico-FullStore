#!/usr/bin/env python3
"""Registra uma ocorrência nos CSV de dados/ e mostra o impacto na escala.

Uso, a partir da raiz do repositório:
    python .claude/skills/registrar-ocorrencia/registrar.py afastamento C0035 2027-03-24 2027-03-25 --motivo "atestado médico"
    python .claude/skills/registrar-ocorrencia/registrar.py ferias C0039 2027-03-15 2027-03-21
    python .claude/skills/registrar-ocorrencia/registrar.py folga-fixa C0034 qua
    python .claude/skills/registrar-ocorrencia/registrar.py desligamento C0036 2027-03-20
    python .claude/skills/registrar-ocorrencia/registrar.py carga C0037 4
    python .claude/skills/registrar-ocorrencia/registrar.py admissao --nome "Nome Fictício" --data 2027-03-15
    ... --remover            desfaz um afastamento, férias, folga fixa ou desligamento já registrado
    ... --simular            faz tudo numa cópia temporária de dados/: não muda nada no repositório

Passos: valida os limites do cadastro (skill regras-escala, seção 4), grava a linha no formato normalizado, compara a
capacidade antes e depois (capacidade.py), confere a escala atual com os dados novos, diz quem pode cobrir os dias que
ficaram abaixo do mínimo e ajusta a escala com o mínimo de mudanças (python -m gerador --base).

Código de saída: 0 registrado e escala ajustada, 1 registrado mas o gerador falhou (a escala não foi ajustada),
2 pedido recusado ou entrada inválida (nada é gravado).
O núcleo usa só a biblioteca padrão; o ajuste da escala precisa do ortools (no .venv).
"""

from __future__ import annotations

import argparse
import codecs
import csv
import datetime as dt
import importlib.util
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Callable, Dict, List, Optional, Tuple

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
BACKEND = os.path.join(RAIZ, "backend")
sys.path.insert(0, BACKEND)

from escala.dados import (CARGAS_VALIDAS, DadosInvalidos, EscalaInvalida, carregar_loja,  # noqa: E402
                          ler_data, ler_dia_semana, ler_escala_de_arquivo, pasta_dados)
from escala.modelo import DIAS_SEMANA, Colaborador, DadosLoja, Escala, Periodo, formatar  # noqa: E402
from escala.regras import quem_pode_cobrir, verificar  # noqa: E402

LIMITE_FOLGAS_FIXAS = {5: 1, 4: 2}  # skill regras-escala, seção 4
ESCALA_PADRAO = os.path.join(RAIZ, "saida", "escala.json")


class Recusado(Exception):
    """O pedido fere uma regra do cadastro. Nada foi gravado."""


# ---------------------------------------------------------------- CSV

class Tabela:
    """Um CSV de dados/ que preserva as linhas existentes como estão e só acrescenta ou muda o necessário."""

    def __init__(self, pasta: str, nome: str, colunas: List[str]):
        self.nome = nome
        self.caminho = os.path.join(pasta, nome)
        self.original: Optional[bytes] = None
        self.bom = False
        self.fim_de_linha = "\n"
        self.colunas = list(colunas)
        self.linhas: List[List[str]] = []
        if os.path.exists(self.caminho):
            with open(self.caminho, "rb") as arquivo:
                self.original = arquivo.read()
            self.bom = self.original.startswith(codecs.BOM_UTF8)
            if b"\r\n" in self.original:  # checkout do git no Windows (autocrlf): mantém o CRLF
                self.fim_de_linha = "\r\n"
            linhas = list(csv.reader(io.StringIO(self.original.decode("utf-8-sig"))))
            if linhas:
                self.colunas = [c.strip() for c in linhas[0]]
                self.linhas = [l for l in linhas[1:] if any(c.strip() for c in l)]

    def coluna(self, nome: str) -> int:
        """Índice da coluna; se ela não existe (arquivo antigo), acrescenta no fim, vazia nas linhas atuais."""
        if nome not in self.colunas:
            self.colunas.append(nome)
        return self.colunas.index(nome)

    def valor(self, linha: List[str], nome: str) -> str:
        i = self.colunas.index(nome) if nome in self.colunas else -1
        return linha[i].strip() if 0 <= i < len(linha) else ""

    def definir(self, linha: List[str], nome: str, valor: str) -> None:
        i = self.coluna(nome)
        linha.extend([""] * (i + 1 - len(linha)))
        linha[i] = valor

    def acrescentar(self, valores: Dict[str, str]) -> List[str]:
        for nome in valores:
            self.coluna(nome)
        nova = [valores.get(nome, "") for nome in self.colunas]
        self.linhas.append(nova)
        return nova

    def gravar(self) -> None:
        saida = io.StringIO()
        escritor = csv.writer(saida, lineterminator=self.fim_de_linha)
        escritor.writerow(self.colunas)
        escritor.writerows(self.linhas)
        with open(self.caminho, "w", encoding="utf-8-sig" if self.bom else "utf-8", newline="") as arquivo:
            arquivo.write(saida.getvalue())

    def restaurar(self) -> None:
        if self.original is None:
            os.remove(self.caminho)
        else:
            with open(self.caminho, "wb") as arquivo:
                arquivo.write(self.original)


def texto_linha(linha: List[str]) -> str:
    saida = io.StringIO()
    csv.writer(saida, lineterminator="").writerow(linha)
    return saida.getvalue()


# ---------------------------------------------------------------- ocorrências

Operacao = Tuple[Tabela, str, List[str]]  # (arquivo alterado, o que foi feito, avisos)


def _pessoa(dados: DadosLoja, cid: str) -> Colaborador:
    pessoa = dados.colaboradores.get(cid.strip())
    if pessoa is None:
        nomes = ", ".join(f"{p.id} ({p.nome})" for p in dados.colaboradores.values())
        raise Recusado(f"{cid} não é colaborador da loja {dados.loja.id}. Cadastrados: {nomes}")
    return pessoa


def _data(texto: str) -> dt.date:
    try:
        return ler_data(texto)
    except DadosInvalidos as erro:
        raise Recusado(str(erro))


def _da_pessoa(tabela: Tabela, linha: List[str], pessoa: Colaborador) -> bool:
    return (tabela.valor(linha, "colaborador_id") == pessoa.id
            and tabela.valor(linha, "loja_id") in ("", pessoa.loja_id))


def _ausencia(args, dados: DadosLoja, pasta: str, arquivo: str, rotulo: str) -> Operacao:
    pessoa = _pessoa(dados, args.colaborador)
    inicio, fim = _data(args.inicio), _data(args.fim)
    if inicio > fim:
        raise Recusado(f"o início ({inicio}) é depois do fim ({fim})")
    colunas = ["colaborador_id", "loja_id", "inicio", "fim"] + (["motivo"] if arquivo == "afastamentos.csv" else [])
    tabela = Tabela(pasta, arquivo, colunas)

    def mesma(linha: List[str]) -> bool:
        try:
            return (_da_pessoa(tabela, linha, pessoa) and ler_data(tabela.valor(linha, "inicio")) == inicio
                    and ler_data(tabela.valor(linha, "fim")) == fim)
        except DadosInvalidos:
            return False

    iguais = [l for l in tabela.linhas if mesma(l)]
    if args.remover:
        if not iguais:
            raise Recusado(f"não há {rotulo} de {pessoa.nome} de {inicio} a {fim} em {arquivo}")
        tabela.linhas = [l for l in tabela.linhas if not mesma(l)]
        return tabela, f"Removi {rotulo} de {pessoa.nome} ({pessoa.id}) de {inicio} a {fim} de {arquivo}.", []
    if iguais:
        raise Recusado(f"{arquivo} já tem {rotulo} de {pessoa.nome} de {inicio} a {fim}")

    avisos = []
    for ausencia in pessoa.ausencias:
        if ausencia.inicio <= fim and inicio <= ausencia.fim:
            tipo = "férias" if ausencia.tipo == "ferias" else (ausencia.motivo or "afastamento")
            avisos.append(f"se sobrepõe a {tipo} já registrado de {ausencia.inicio} a {ausencia.fim}")
    if inicio < pessoa.admissao:
        avisos.append(f"começa antes da admissão ({pessoa.admissao})")
    if pessoa.desligamento and fim > pessoa.desligamento:
        avisos.append(f"termina depois do desligamento ({pessoa.desligamento})")
    valores = {"colaborador_id": pessoa.id, "loja_id": pessoa.loja_id,
               "inicio": inicio.isoformat(), "fim": fim.isoformat()}
    if arquivo == "afastamentos.csv":
        valores["motivo"] = (args.motivo or "atestado médico").strip()
    nova = tabela.acrescentar(valores)
    return tabela, f"Registrei {rotulo} de {pessoa.nome} ({pessoa.id}) de {inicio} a {fim} em {arquivo}: " \
                   f"{texto_linha(nova)}", avisos


def afastamento(args, dados: DadosLoja, pasta: str) -> Operacao:
    return _ausencia(args, dados, pasta, "afastamentos.csv", "o afastamento")


def ferias(args, dados: DadosLoja, pasta: str) -> Operacao:
    return _ausencia(args, dados, pasta, "ferias.csv", "as férias")


def folga_fixa(args, dados: DadosLoja, pasta: str) -> Operacao:
    pessoa = _pessoa(dados, args.colaborador)
    try:
        indice = ler_dia_semana(args.dia)
    except DadosInvalidos as erro:
        raise Recusado(str(erro))
    dia = DIAS_SEMANA[indice]
    tabela = Tabela(pasta, "folgas_fixas.csv", ["colaborador_id", "loja_id", "dia_semana"])

    def mesma(linha: List[str]) -> bool:
        try:
            return _da_pessoa(tabela, linha, pessoa) and ler_dia_semana(tabela.valor(linha, "dia_semana")) == indice
        except DadosInvalidos:
            return False

    if args.remover:
        if not any(mesma(l) for l in tabela.linhas):
            raise Recusado(f"{pessoa.nome} não tem folga fixa na {dia}")
        tabela.linhas = [l for l in tabela.linhas if not mesma(l)]
        return tabela, f"Removi a folga fixa de {pessoa.nome} ({pessoa.id}) na {dia}.", []
    if indice in pessoa.folgas_fixas:
        raise Recusado(f"{pessoa.nome} já tem folga fixa na {dia}")
    limite = LIMITE_FOLGAS_FIXAS[pessoa.carga]
    if len(pessoa.folgas_fixas) + 1 > limite:
        atuais = ", ".join(DIAS_SEMANA[i] for i in sorted(pessoa.folgas_fixas))
        raise Recusado(f"{pessoa.nome} faz {pessoa.escala_nome} e já tem folga fixa em {atuais}. O limite é "
                       f"{limite} (skill regras-escala, seção 4). Remova a atual antes, com --remover")
    nova = tabela.acrescentar({"colaborador_id": pessoa.id, "loja_id": pessoa.loja_id, "dia_semana": dia})
    return tabela, f"Registrei a folga fixa de {pessoa.nome} ({pessoa.id}) na {dia} em folgas_fixas.csv: " \
                   f"{texto_linha(nova)}", []


def _linha_do_cadastro(tabela: Tabela, pessoa: Colaborador) -> List[str]:
    # A leitura fica com a primeira linha de cada ID; é essa que vale mudar.
    return next(l for l in tabela.linhas if _da_pessoa(tabela, l, pessoa))


COLUNAS_CADASTRO = ["colaborador_id", "nome", "loja_id", "cargo", "data_admissao", "data_desligamento",
                    "carga_semanal", "anotacao_do_gerente"]


def desligamento(args, dados: DadosLoja, pasta: str) -> Operacao:
    pessoa = _pessoa(dados, args.colaborador)
    tabela = Tabela(pasta, "colaboradores.csv", COLUNAS_CADASTRO)
    linha = _linha_do_cadastro(tabela, pessoa)
    anterior = tabela.valor(linha, "data_desligamento")
    if args.remover:
        if not anterior:
            raise Recusado(f"{pessoa.nome} não tem desligamento registrado")
        tabela.definir(linha, "data_desligamento", "")
        return tabela, f"Tirei o desligamento de {pessoa.nome} ({pessoa.id}), que era {anterior}.", []
    if not args.data:
        raise Recusado("informe a data do desligamento (o último dia de trabalho)")
    data = _data(args.data)
    if data < pessoa.admissao:
        raise Recusado(f"o desligamento ({data}) é antes da admissão ({pessoa.admissao})")
    avisos = [f"substitui o desligamento anterior, {anterior}"] if anterior else []
    tabela.definir(linha, "data_desligamento", data.isoformat())
    return tabela, f"Registrei o desligamento de {pessoa.nome} ({pessoa.id}) em {data} (último dia de trabalho) " \
                   f"em colaboradores.csv.", avisos


def carga(args, dados: DadosLoja, pasta: str) -> Operacao:
    pessoa = _pessoa(dados, args.colaborador)
    if args.valor not in CARGAS_VALIDAS:
        raise Recusado(f"a carga semanal precisa ser 5 (5x2) ou 4 (4x3), veio {args.valor}")
    if args.valor == pessoa.carga:
        raise Recusado(f"{pessoa.nome} já faz {pessoa.escala_nome}")
    if len(pessoa.folgas_fixas) > LIMITE_FOLGAS_FIXAS[args.valor]:
        raise Recusado(f"{pessoa.nome} tem {len(pessoa.folgas_fixas)} folgas fixas, e quem faz {args.valor}x"
                       f"{7 - args.valor} pode ter no máximo {LIMITE_FOLGAS_FIXAS[args.valor]}. Remova uma antes")
    tabela = Tabela(pasta, "colaboradores.csv", COLUNAS_CADASTRO)
    tabela.definir(_linha_do_cadastro(tabela, pessoa), "carga_semanal", str(args.valor))
    return tabela, f"Mudei a carga de {pessoa.nome} ({pessoa.id}) de {pessoa.escala_nome} para " \
                   f"{args.valor}x{7 - args.valor} em colaboradores.csv.", []


def admissao(args, dados: DadosLoja, pasta: str) -> Operacao:
    tabela = Tabela(pasta, "colaboradores.csv", COLUNAS_CADASTRO)
    existentes = {tabela.valor(l, "colaborador_id") for l in tabela.linhas}
    if args.id:
        cid = args.id.strip()
        if cid in existentes:
            raise Recusado(f"o ID {cid} já existe em colaboradores.csv")
    else:
        numeros = [int(m.group(1)) for m in (re.fullmatch(r"C(\d+)", i) for i in existentes) if m]
        cid = f"C{max(numeros, default=0) + 1:04d}"
    if not (args.nome or "").strip():
        raise Recusado("informe o nome, com --nome")
    if not args.data:
        raise Recusado("informe a data de admissão, com --data")
    if args.valor not in CARGAS_VALIDAS:
        raise Recusado(f"a carga semanal precisa ser 5 (5x2) ou 4 (4x3), veio {args.valor}")
    data = _data(args.data)
    nova = tabela.acrescentar({
        "colaborador_id": cid, "nome": args.nome.strip(), "loja_id": dados.loja.id,
        "cargo": (args.cargo or "vendedor").strip().lower(), "data_admissao": data.isoformat(),
        "data_desligamento": "", "carga_semanal": str(args.valor), "anotacao_do_gerente": (args.anotacao or "").strip(),
    })
    return tabela, f"Cadastrei {args.nome.strip()} como {cid}, admissão em {data}, em colaboradores.csv: " \
                   f"{texto_linha(nova)}", []


OPERACOES: Dict[str, Callable[..., Operacao]] = {
    "afastamento": afastamento, "ferias": ferias, "folga-fixa": folga_fixa,
    "desligamento": desligamento, "carga": carga, "admissao": admissao,
}


# ---------------------------------------------------------------- impacto

def _capacidade():
    caminho = os.path.join(RAIZ, ".claude", "skills", "regras-escala", "capacidade.py")
    spec = importlib.util.spec_from_file_location("capacidade", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _situacao(sobra: int) -> str:
    return "IMPOSSÍVEL" if sobra < 0 else ("NO LIMITE" if sobra == 0 else "ok")


def relatar_capacidade(antes: dict, depois: dict) -> List[str]:
    linhas = []
    dias_antes = {d["data"]: d for s in antes["semanas"] for d in s["dias"]}
    for semana_antes, semana in zip(antes["semanas"], depois["semanas"]):
        for dia in semana["dias"]:
            velho = dias_antes.get(dia["data"])
            if velho and velho["sobra"] != dia["sobra"]:
                d = dt.date.fromisoformat(dia["data"])
                linhas.append(f"  {formatar(d)}: sobra {velho['sobra']} -> {dia['sobra']} ({_situacao(dia['sobra'])})")
        if semana_antes["sobra"] != semana["sobra"]:
            linhas.append(f"  semana de {semana['inicio']}: exigido {semana['exigido']}, capacidade "
                          f"{semana_antes['capacidade']} -> {semana['capacidade']}, sobra {semana['sobra']} "
                          f"({_situacao(semana['sobra'])})")
    if antes["domingos"]["sobra"] != depois["domingos"]["sobra"]:
        linhas.append(f"  domingos: sobra {antes['domingos']['sobra']} -> {depois['domingos']['sobra']} "
                      f"({_situacao(depois['domingos']['sobra'])})")
    if not linhas:
        linhas.append("  nenhuma mudança de capacidade no período")
    criticos = [d for s in depois["semanas"] for d in s["dias"] if d["sobra"] < 0]
    if criticos:
        linhas.append("  ATENÇÃO: dias sem pessoas suficientes nem com todo mundo trabalhando: "
                      + ", ".join(formatar(dt.date.fromisoformat(d["data"])) for d in criticos))
    return linhas


def nome(dados: DadosLoja, cid: str) -> str:
    pessoa = dados.colaboradores.get(cid)
    return pessoa.nome if pessoa else cid


def relatar_escala_atual(base: Escala, dados: DadosLoja) -> List[str]:
    pontos = verificar(base, dados)
    if not pontos:
        return ["  a escala atual continua sem nenhum ponto de atenção"]
    linhas = [f"  {len(pontos)} ponto(s) de atenção:"]
    linhas += [f"  - {p['tipo']}: {p['mensagem']}" for p in pontos[:25]]
    if len(pontos) > 25:
        linhas.append(f"  ... e mais {len(pontos) - 25}")
    descobertos = sorted({dt.date.fromisoformat(p["data"]) for p in pontos if p["tipo"] == "cobertura_minima"})
    for dia in descobertos:
        candidatos = quem_pode_cobrir(base, dados, dia)
        linhas.append(f"  Quem pode cobrir {formatar(dia)}, sem mexer no resto da escala:")
        linhas += [f"    - {c['mensagem']}" for c in candidatos[:6]] or ["    - ninguém sem quebrar outra regra"]
    return linhas


def python_do_projeto() -> str:
    for caminho in (os.path.join(RAIZ, ".venv", "Scripts", "python.exe"), os.path.join(RAIZ, ".venv", "bin", "python")):
        if os.path.exists(caminho):
            return caminho
    return sys.executable


def ajustar(pasta: str, loja: str, periodo: Periodo, base_caminho: Optional[str], saida: str,
            tempo: float) -> Tuple[Optional[str], str]:
    """Roda python -m gerador com DADOS_DIR=pasta. Devolve (resumo, erro)."""
    cmd = [python_do_projeto(), "-m", "gerador", "--loja", loja, "--inicio", periodo.inicio.isoformat(),
           "--fim", periodo.fim.isoformat(), "--saida", saida, "--tempo", str(tempo)]
    if base_caminho:
        cmd += ["--base", base_caminho]
    env = dict(os.environ, DADOS_DIR=pasta, PYTHONPATH=BACKEND, PYTHONIOENCODING="utf-8")
    try:
        proc = subprocess.run(cmd, cwd=BACKEND, capture_output=True, env=env, timeout=tempo * 2 + 120)
    except subprocess.TimeoutExpired:
        return None, "o gerador passou do tempo e foi interrompido"
    saida_texto = proc.stdout.decode("utf-8", "replace")
    erro = proc.stderr.decode("utf-8", "replace")
    if "No module named 'ortools'" in erro:
        return None, "o ortools não está instalado no .venv (pip install -r backend/requirements.txt)"
    # O gerador sai com 1 tanto na escala com pendências quanto num erro inesperado (traceback do Python):
    # só a linha "Resultado:" prova que ele terminou e gravou a escala.
    resumo = next((l[len("Resultado: "):] for l in saida_texto.splitlines() if l.startswith("Resultado: ")), None)
    if proc.returncode not in (0, 1) or resumo is None:
        return None, f"código {proc.returncode}: " + (erro or saida_texto).strip()[-400:]
    return resumo, ""


def relatar_mudancas(antes: Escala, depois: Escala, dados: DadosLoja) -> List[str]:
    linhas = []
    total = 0
    for dia in depois.periodo.dias():
        velhos, novos = set(antes.ids_no_dia(dia)), set(depois.ids_no_dia(dia))
        entram, saem = sorted(novos - velhos), sorted(velhos - novos)
        if not entram and not saem:
            continue
        total += len(entram) + len(saem)
        partes = []
        if entram:
            partes.append("entra " + ", ".join(nome(dados, c) for c in entram))
        if saem:
            descricao = []
            for c in saem:
                pessoa = dados.colaboradores.get(c)
                motivo = pessoa.motivo_indisponivel(dia) if pessoa else None
                descricao.append(nome(dados, c) + (f" ({motivo})" if motivo else " (folga)"))
            partes.append("sai " + ", ".join(descricao))
        linhas.append(f"  {formatar(dia)}: " + "; ".join(partes))
    return [f"  {total} célula(s) alterada(s):"] + linhas if linhas else ["  nenhuma mudança na escala"]


# ---------------------------------------------------------------- linha de comando

def montar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Registra uma ocorrência e mostra o impacto na escala.")
    sub = parser.add_subparsers(dest="tipo", required=True)

    def comuns(p: argparse.ArgumentParser) -> None:
        p.add_argument("--loja", help="padrão: a loja da escala atual, ou L004")
        p.add_argument("--dados", help="pasta dos CSV (padrão: dados/ ou DADOS_DIR)")
        p.add_argument("--escala", default=ESCALA_PADRAO, help="escala atual, usada como base do ajuste")
        p.add_argument("--saida", help="onde gravar a escala ajustada (padrão: a própria --escala; no --simular, "
                                       "uma pasta temporária)")
        p.add_argument("--simular", action="store_true", help="faz tudo numa cópia temporária de dados/")
        p.add_argument("--sem-ajuste", action="store_true", help="não roda o gerador")
        p.add_argument("--tempo", type=float, default=10.0, help="limite do gerador, em segundos")

    for tipo in ("afastamento", "ferias"):
        p = sub.add_parser(tipo)
        p.add_argument("colaborador")
        p.add_argument("inicio")
        p.add_argument("fim")
        if tipo == "afastamento":
            p.add_argument("--motivo", default="atestado médico")
        p.add_argument("--remover", action="store_true")
        comuns(p)
    p = sub.add_parser("folga-fixa")
    p.add_argument("colaborador")
    p.add_argument("dia", help="seg, ter, qua, qui, sex, sab ou dom")
    p.add_argument("--remover", action="store_true")
    comuns(p)
    p = sub.add_parser("desligamento")
    p.add_argument("colaborador")
    p.add_argument("data", nargs="?", help="último dia de trabalho")
    p.add_argument("--remover", action="store_true")
    comuns(p)
    p = sub.add_parser("carga")
    p.add_argument("colaborador")
    p.add_argument("valor", type=int, help="5 (5x2) ou 4 (4x3)")
    comuns(p)
    p = sub.add_parser("admissao")
    p.add_argument("--nome", required=True)
    p.add_argument("--data", required=True, help="data de admissão")
    p.add_argument("--cargo", default="vendedor")
    p.add_argument("--carga", dest="valor", type=int, default=5)
    p.add_argument("--id", help="padrão: o próximo ID livre")
    p.add_argument("--anotacao")
    comuns(p)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = montar_parser().parse_args(argv)

    base: Optional[Escala] = None
    try:
        if os.path.exists(args.escala):
            base = ler_escala_de_arquivo(args.escala)
    except (EscalaInvalida, OSError) as erro:
        sys.stderr.write(f"registrar: a escala atual ({args.escala}) não pôde ser lida: {erro}\n")
        return 2
    loja = args.loja or (base.loja_id if base else "L004")
    periodo = base.periodo if base else Periodo(dt.date(2027, 3, 1), dt.date(2027, 3, 28))

    # O gerador roda com cwd=backend/: os caminhos precisam ser absolutos para valer a partir de onde o usuário está
    args.escala = os.path.abspath(args.escala)
    args.saida = os.path.abspath(args.saida) if args.saida else None
    pasta = os.path.abspath(args.dados or pasta_dados())
    saida = args.saida or args.escala
    if args.simular:
        temporaria = tempfile.mkdtemp(prefix="ocorrencia-")
        shutil.copytree(pasta, os.path.join(temporaria, "dados"))
        pasta = os.path.join(temporaria, "dados")
        saida = args.saida or os.path.join(temporaria, "escala.json")
        print(f"SIMULAÇÃO: nada no repositório muda. Cópia dos dados em {pasta}\n")

    capacidade = _capacidade()
    try:
        dados_antes = carregar_loja(loja, pasta)
        cap_antes = capacidade.analisar(pasta, loja, periodo.inicio, periodo.fim)
        tabela, feito, avisos = OPERACOES[args.tipo](args, dados_antes, pasta)
    except (Recusado, DadosInvalidos) as erro:
        sys.stderr.write(f"registrar: recusado, nada foi gravado: {erro}\n")
        return 2

    tabela.gravar()
    try:
        dados = carregar_loja(loja, pasta)
    except DadosInvalidos as erro:  # não deveria acontecer: desfaz para não deixar dados/ quebrado
        tabela.restaurar()
        sys.stderr.write(f"registrar: a gravação deixaria os dados inválidos e foi desfeita: {erro}\n")
        return 2

    print("1. Ocorrência")
    print(f"  {feito}")
    for aviso in avisos:
        print(f"  AVISO: {aviso}")

    print("\n2. Capacidade (capacidade.py), antes -> depois")
    for linha in relatar_capacidade(cap_antes, capacidade.analisar(pasta, loja, periodo.inicio, periodo.fim)):
        print(linha)

    if base is not None:
        print(f"\n3. Escala atual ({os.path.relpath(args.escala, RAIZ)}) com os dados novos")
        for linha in relatar_escala_atual(base, dados):
            print(linha)

    if args.sem_ajuste:
        print("\n4. Ajuste da escala: pulado (--sem-ajuste)")
        return 0
    print("\n4. Escala ajustada com o mínimo de mudanças (python -m gerador --base)" if base is not None
          else "\n4. Escala gerada (não havia escala atual)")
    resumo, erro = ajustar(pasta, loja, periodo, args.escala if base is not None else None, saida, args.tempo)
    if resumo is None:
        print(f"  não consegui rodar o gerador: {erro}")
        if args.simular:
            print("  Na simulação, só a cópia temporária foi alterada; o repositório continua como estava.")
        else:
            print("  A ocorrência ficou gravada, mas a escala NÃO foi ajustada. Corrija o problema e rode: "
                  "python -m gerador --base ../saida/escala.json (a partir de backend/)")
        return 1
    nova = ler_escala_de_arquivo(saida)
    print(f"  gravada em {saida}")
    print(f"  resultado: {resumo}")
    if base is not None:
        for linha in relatar_mudancas(base, nova, dados):
            print(linha)
    pontos = verificar(nova, dados)
    print("  pontos de atenção na escala ajustada: " + (str(len(pontos)) if pontos else "nenhum ([] no verificar.cmd)"))
    for ponto in pontos[:25]:
        print(f"  - {ponto['tipo']}: {ponto['mensagem']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
