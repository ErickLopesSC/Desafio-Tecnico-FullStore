"""Leitura dos CSV de dados/ (a planilha do gerente) e do JSON da escala.

A leitura é tolerante, como pede a skill regras-escala (seção 1):
- aceita BOM;
- aceita datas AAAA-MM-DD ou DD/MM/AAAA;
- deduplica pelo colaborador_id, mantendo a primeira linha;
- ignora os espaços nas pontas;
- um arquivo opcional ausente conta como vazio.

O que não dá para interpretar vira DadosInvalidos ou EscalaInvalida, com uma mensagem que diz onde está o problema.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import unicodedata
from typing import Dict, List, Optional

from .modelo import DIAS_SEMANA, Ausencia, Colaborador, DadosLoja, Escala, Loja, Periodo

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CARGAS_VALIDAS = (4, 5)


class DadosInvalidos(Exception):
    """Os CSV de dados/ não permitem montar a loja."""


class EscalaInvalida(Exception):
    """O arquivo de escala não segue o formato do CONTRATO.md."""


def pasta_dados() -> str:
    """A pasta dados/ do repositório, ou a indicada na variável DADOS_DIR."""
    return os.environ.get("DADOS_DIR") or os.path.join(RAIZ, "dados")


def ler_data(texto: str, onde: str = "") -> dt.date:
    texto = (texto or "").strip()
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    raise DadosInvalidos(f"{onde}data inválida: {texto!r} (use AAAA-MM-DD)")


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def ler_dia_semana(texto: str, onde: str = "") -> int:
    chave = _sem_acento(texto.strip().lower())[:3]
    if chave not in DIAS_SEMANA:
        raise DadosInvalidos(f"{onde}dia da semana inválido: {texto!r} (use seg, ter, qua, qui, sex, sab ou dom)")
    return DIAS_SEMANA.index(chave)


def ler_csv(nome: str, pasta: str, obrigatorio: bool = True) -> List[Dict[str, str]]:
    caminho = os.path.join(pasta, nome)
    if not os.path.exists(caminho):
        if obrigatorio:
            raise DadosInvalidos(f"arquivo obrigatório não encontrado: {caminho}")
        return []
    with open(caminho, encoding="utf-8-sig", newline="") as arquivo:
        # Colunas a mais na linha viram a chave None (ignorada); colunas a menos viram valor None ("").
        return [
            {chave.strip(): (valor or "").strip() for chave, valor in linha.items() if chave is not None}
            for linha in csv.DictReader(arquivo)
        ]


def _da_loja(linha: Dict[str, str], loja_id: str) -> bool:
    """Arquivos sem a coluna loja_id valem para a loja pedida."""
    return linha.get("loja_id", loja_id) in ("", loja_id)


def carregar_loja(loja_id: str, pasta: Optional[str] = None) -> DadosLoja:
    pasta = pasta or pasta_dados()

    linha_loja = next((l for l in ler_csv("lojas.csv", pasta) if l.get("loja_id") == loja_id), None)
    if linha_loja is None:
        raise DadosInvalidos(f"a loja {loja_id} não está em lojas.csv")
    linha_cob = next((l for l in ler_csv("cobertura_minima.csv", pasta) if l.get("loja_id") == loja_id), None)
    if linha_cob is None:
        raise DadosInvalidos(f"a loja {loja_id} não está em cobertura_minima.csv")
    try:
        cobertura = [int(linha_cob[d]) for d in DIAS_SEMANA]
    except (KeyError, ValueError):
        raise DadosInvalidos(f"cobertura_minima.csv: a loja {loja_id} precisa de um número em cada coluna, de seg a dom")
    loja = Loja(
        id=loja_id,
        nome=linha_loja.get("nome", ""),
        cobertura=cobertura,
        abre_domingo=_sem_acento(linha_loja.get("abre_domingo", "sim").lower()) != "nao",
        cidade=linha_loja.get("cidade", ""),
        uf=linha_loja.get("uf", ""),
        tipo=linha_loja.get("tipo", ""),
        gerente=linha_loja.get("gerente_loja", ""),
    )

    colaboradores: Dict[str, Colaborador] = {}
    for n, linha in enumerate(ler_csv("colaboradores.csv", pasta), start=2):
        cid = linha.get("colaborador_id", "")
        if not cid or linha.get("loja_id") != loja_id or cid in colaboradores:
            continue
        onde = f"colaboradores.csv, linha {n} ({cid}): "
        carga_texto = linha.get("carga_semanal", "")
        try:
            carga = int(carga_texto) if carga_texto else 5
        except ValueError:
            carga = 0
        if carga not in CARGAS_VALIDAS:
            raise DadosInvalidos(f"{onde}carga_semanal precisa ser 5 (5x2) ou 4 (4x3), veio {carga_texto!r}")
        colaboradores[cid] = Colaborador(
            id=cid,
            nome=linha.get("nome") or cid,
            loja_id=loja_id,
            cargo=linha.get("cargo", "").lower(),
            admissao=ler_data(linha.get("data_admissao", ""), onde),
            desligamento=ler_data(linha["data_desligamento"], onde) if linha.get("data_desligamento") else None,
            carga=carga,
            anotacao=linha.get("anotacao_do_gerente", ""),
        )

    for nome_arquivo, tipo in (("ferias.csv", "ferias"), ("afastamentos.csv", "afastamento")):
        for n, linha in enumerate(ler_csv(nome_arquivo, pasta, obrigatorio=False), start=2):
            pessoa = colaboradores.get(linha.get("colaborador_id", ""))
            if pessoa is None or not _da_loja(linha, loja_id):
                continue
            onde = f"{nome_arquivo}, linha {n}: "
            inicio, fim = ler_data(linha.get("inicio", ""), onde), ler_data(linha.get("fim", ""), onde)
            if inicio > fim:
                raise DadosInvalidos(f"{onde}o início ({inicio}) é depois do fim ({fim})")
            pessoa.ausencias.append(Ausencia(tipo, inicio, fim, linha.get("motivo", "")))

    for n, linha in enumerate(ler_csv("folgas_fixas.csv", pasta, obrigatorio=False), start=2):
        pessoa = colaboradores.get(linha.get("colaborador_id", ""))
        if pessoa is not None and _da_loja(linha, loja_id):
            pessoa.folgas_fixas.add(ler_dia_semana(linha.get("dia_semana", ""), f"folgas_fixas.csv, linha {n}: "))

    return DadosLoja(loja=loja, colaboradores=colaboradores)


def ler_escala(conteudo: object) -> Escala:
    """Monta a Escala a partir do JSON já decodificado (CONTRATO.md, seção 1)."""
    if not isinstance(conteudo, dict):
        raise EscalaInvalida("a escala precisa ser um objeto JSON com loja, inicio, fim e trabalham")
    faltam = [c for c in ("loja", "inicio", "fim", "trabalham") if c not in conteudo]
    if faltam:
        raise EscalaInvalida(f"faltam os campos {', '.join(faltam)}")
    loja = conteudo["loja"]
    if not isinstance(loja, str) or not loja.strip():
        raise EscalaInvalida("o campo loja precisa ser o loja_id, em texto")
    try:
        periodo = Periodo(ler_data(str(conteudo["inicio"])), ler_data(str(conteudo["fim"])))
    except (DadosInvalidos, ValueError) as erro:
        raise EscalaInvalida(f"período inválido: {erro}")
    trabalham_json = conteudo["trabalham"]
    if not isinstance(trabalham_json, dict):
        raise EscalaInvalida("o campo trabalham precisa ser um objeto {data: [colaborador_id, ...]}")
    trabalham: Dict[dt.date, List[str]] = {}
    for chave, ids in trabalham_json.items():
        try:
            dia = ler_data(chave)
        except DadosInvalidos as erro:
            raise EscalaInvalida(f"trabalham: {erro}")
        if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
            raise EscalaInvalida(f"trabalham[{chave}] precisa ser uma lista de colaborador_id")
        unicos = list(dict.fromkeys(i.strip() for i in ids if i.strip()))
        trabalham[dia] = list(dict.fromkeys(trabalham.get(dia, []) + unicos))
    return Escala(loja_id=loja.strip(), periodo=periodo, trabalham=trabalham)


def escala_para_texto(escala: Escala) -> str:
    """JSON do CONTRATO.md, seção 1, com uma linha por dia (fácil de ler e de comparar no git)."""
    conteudo = escala.para_json()
    dias = ",\n".join(f'    "{dia}": {json.dumps(ids)}' for dia, ids in conteudo["trabalham"].items())
    return (
        "{\n"
        f'  "loja": {json.dumps(conteudo["loja"])},\n'
        f'  "inicio": "{conteudo["inicio"]}",\n'
        f'  "fim": "{conteudo["fim"]}",\n'
        '  "trabalham": {\n' + dias + "\n  }\n}\n"
    )


def gravar_escala(escala: Escala, caminho: str) -> None:
    pasta = os.path.dirname(os.path.abspath(caminho))
    os.makedirs(pasta, exist_ok=True)
    with open(caminho, "w", encoding="utf-8", newline="\n") as arquivo:
        arquivo.write(escala_para_texto(escala))


def ler_escala_de_arquivo(caminho: str) -> Escala:
    with open(caminho, "rb") as arquivo:
        return ler_escala_de_bytes(arquivo.read())


def ler_escala_de_bytes(bruto: bytes) -> Escala:
    try:
        conteudo = json.loads(bruto.decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise EscalaInvalida("o arquivo não está em UTF-8")
    except ValueError as erro:
        raise EscalaInvalida(f"o arquivo não é um JSON válido: {erro}")
    return ler_escala(conteudo)
