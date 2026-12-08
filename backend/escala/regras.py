"""Regras da escala: os pontos de atenção (CONTRATO.md, seção 2) e quem pode cobrir um dia.

A semântica segue a skill regras-escala (.claude/skills/regras-escala/SKILL.md), seções 3 e 7.
Cada ponto de atenção é um dict com tipo, data (AAAA-MM-DD ou None), colaborador (ID ou None) e mensagem.
"""

from __future__ import annotations

import datetime as dt
from typing import Dict, List, Optional

from .modelo import DIAS_SEMANA, DOMINGO, Colaborador, DadosLoja, Escala, formatar

FOLGAS_SEMANA = "folgas_semana"
DIAS_SEGUIDOS = "dias_seguidos"
DOMINGO_NO_MES = "domingo_no_mes"
COBERTURA_MINIMA = "cobertura_minima"
INDISPONIVEL = "indisponivel"
FOLGA_FIXA = "folga_fixa"
COLABORADOR_DESCONHECIDO = "colaborador_desconhecido"

MAX_DIAS_SEGUIDOS = 5


def _ponto(tipo: str, data: Optional[dt.date], colaborador: Optional[str], mensagem: str) -> Dict[str, Optional[str]]:
    return {
        "tipo": tipo,
        "data": data.isoformat() if data else None,
        "colaborador": colaborador,
        "mensagem": mensagem,
    }


def _trabalha_de_fato(escala: Escala, pessoa: Colaborador, dia: dt.date) -> bool:
    """Escalada e disponível. Um dia indisponível conta como dia sem trabalho para as regras 2 e 3."""
    return escala.trabalhou(pessoa.id, dia) and pessoa.disponivel(dia)


def presentes(escala: Escala, dados: DadosLoja, dia: dt.date) -> List[str]:
    """Quem conta na cobertura do dia: escalado, da loja e disponível. Folga fixa conta, porque a pessoa está lá."""
    return [
        cid for cid in dict.fromkeys(escala.ids_no_dia(dia))
        if cid in dados.colaboradores and dados.colaboradores[cid].disponivel(dia)
    ]


def sobra(escala: Escala, dados: DadosLoja, dia: dt.date) -> int:
    """Quantas pessoas o dia tem acima do mínimo (negativo = abaixo da cobertura)."""
    return len(presentes(escala, dados, dia)) - dados.loja.minimo(dia)


# ---------------------------------------------------------------- regras por colaborador

def _regra_indisponivel_e_folga_fixa(escala: Escala, p: Colaborador) -> List[dict]:
    pontos = []
    for dia in escala.periodo.dias():
        if not escala.trabalhou(p.id, dia):
            continue
        motivo = p.motivo_indisponivel(dia)
        if motivo:
            pontos.append(_ponto(INDISPONIVEL, dia, p.id,
                                 f"{p.nome} está escalado(a) em {formatar(dia)}, mas não pode trabalhar: {motivo}."))
        elif p.tem_folga_fixa(dia):
            pontos.append(_ponto(FOLGA_FIXA, dia, p.id,
                                 f"{p.nome} está escalado(a) em {formatar(dia)}, que é o dia da sua folga fixa "
                                 f"({DIAS_SEMANA[dia.weekday()]})."))
    return pontos


def _regra_dias_seguidos(escala: Escala, p: Colaborador) -> List[dict]:
    pontos, seguidos = [], 0
    for dia in escala.periodo.dias():
        seguidos = seguidos + 1 if _trabalha_de_fato(escala, p, dia) else 0
        if seguidos == MAX_DIAS_SEGUIDOS + 1:  # um item por sequência, no 6º dia
            pontos.append(_ponto(DIAS_SEGUIDOS, dia, p.id,
                                 f"{p.nome} chega a {seguidos} dias seguidos de trabalho em {formatar(dia)}; "
                                 f"o máximo é {MAX_DIAS_SEGUIDOS}."))
    return pontos


def _regra_folgas_semana(escala: Escala, p: Colaborador) -> List[dict]:
    pontos = []
    for semana in escala.periodo.semanas_inteiras():
        if not all(p.disponivel(dia) for dia in semana):
            continue  # semana parcial: a regra 1 não vale
        trabalhados = sum(1 for dia in semana if escala.trabalhou(p.id, dia))
        if trabalhados != p.carga:
            pontos.append(_ponto(FOLGAS_SEMANA, semana[0], p.id,
                                 f"{p.nome} trabalha {trabalhados} dia(s) na semana de {formatar(semana[0])} a "
                                 f"{formatar(semana[-1])}; na escala {p.escala_nome} são {p.carga} dias e "
                                 f"{7 - p.carga} folgas."))
    return pontos


def _regra_domingo_no_mes(escala: Escala, p: Colaborador) -> List[dict]:
    domingos = [dia for dia in escala.periodo.dias() if dia.weekday() == DOMINGO]
    if domingos and all(_trabalha_de_fato(escala, p, dia) for dia in domingos):
        return [_ponto(DOMINGO_NO_MES, None, p.id,
                       f"{p.nome} trabalha em todos os {len(domingos)} domingos do período; "
                       f"precisa folgar em pelo menos 1.")]
    return []


# ---------------------------------------------------------------- regras por dia

def _regra_cobertura(escala: Escala, dados: DadosLoja) -> List[dict]:
    pontos = []
    for dia in escala.periodo.dias():
        quantos, minimo = len(presentes(escala, dados, dia)), dados.loja.minimo(dia)
        if quantos < minimo:
            pontos.append(_ponto(COBERTURA_MINIMA, dia, None,
                                 f"{formatar(dia)}: {quantos} pessoa(s) trabalhando, o mínimo é {minimo}."))
    return pontos


def _regra_desconhecidos(escala: Escala, dados: DadosLoja) -> List[dict]:
    pontos = []
    for dia in escala.periodo.dias():
        for cid in dict.fromkeys(escala.ids_no_dia(dia)):
            if cid not in dados.colaboradores:
                pontos.append(_ponto(COLABORADOR_DESCONHECIDO, dia, cid,
                                     f"{cid} está escalado(a) em {formatar(dia)}, mas não é colaborador(a) "
                                     f"da loja {dados.loja.id}."))
    return pontos


def _ordem(ponto: dict) -> tuple:
    return (ponto["data"] or "9999-99-99", ponto["tipo"], ponto["colaborador"] or "")


def verificar(escala: Escala, dados: DadosLoja) -> List[dict]:
    """Todos os pontos de atenção da escala, em ordem de data. Uma escala sem problemas devolve []."""
    pontos: List[dict] = []
    for pessoa in dados.colaboradores.values():
        pontos += _regra_folgas_semana(escala, pessoa)
        pontos += _regra_dias_seguidos(escala, pessoa)
        pontos += _regra_domingo_no_mes(escala, pessoa)
        pontos += _regra_indisponivel_e_folga_fixa(escala, pessoa)
    pontos += _regra_cobertura(escala, dados)
    pontos += _regra_desconhecidos(escala, dados)
    return sorted(pontos, key=_ordem)


# ---------------------------------------------------------------- quem pode cobrir

def _cabe_no_dia(escala: Escala, p: Colaborador, dia: dt.date, folga_nova: Optional[dt.date] = None) -> bool:
    """Se a pessoa trabalhar no dia (e folgar em `folga_nova`, numa troca), fica em até 5 dias seguidos?"""
    total = 1
    for passo in (-1, 1):
        atual = dia + dt.timedelta(days=passo)
        while escala.periodo.contem(atual) and atual != folga_nova and _trabalha_de_fato(escala, p, atual):
            total += 1
            atual += dt.timedelta(days=passo)
    return total <= MAX_DIAS_SEGUIDOS


def quem_pode_cobrir(escala: Escala, dados: DadosLoja, dia: dt.date) -> List[dict]:
    """Quem pode trabalhar no dia sem quebrar as regras 2, 3, 5 e 6, e que folga trocar para manter a regra 1.

    Cada item tem colaborador, nome, efeito e trocas:
    - efeito "troca": trabalhar no dia e folgar num dos dias em `trocas` mantém as regras 1 e 2 e a cobertura;
    - efeito "semana_parcial": a regra 1 não vale para a pessoa nessa semana, então basta trabalhar no dia;
    - efeito "dia_a_mais": não há dia com sobra para trocar; a semana ficaria com um dia a mais.
    Fica de fora quem passaria de 5 dias seguidos mesmo com a troca.
    """
    if not escala.periodo.contem(dia):
        raise ValueError(f"{dia} está fora do período da escala")
    semana = next(s for s in escala.periodo.semanas() if dia in s)
    domingos = [d for d in escala.periodo.dias() if d.weekday() == DOMINGO]
    candidatos = []
    for p in dados.colaboradores.values():
        if not p.disponivel(dia) or escala.trabalhou(p.id, dia) or p.tem_folga_fixa(dia):
            continue
        if dia.weekday() == DOMINGO and all(_trabalha_de_fato(escala, p, d) for d in domingos if d != dia):
            continue  # ficaria sem nenhum domingo de folga (regra 3)
        trocas = [d for d in semana if d != dia and _trabalha_de_fato(escala, p, d)
                  and sobra(escala, dados, d) > 0 and _cabe_no_dia(escala, p, dia, folga_nova=d)]
        semana_inteira = len(semana) == 7 and all(p.disponivel(d) for d in semana)
        cabe_sem_troca = _cabe_no_dia(escala, p, dia)
        if not semana_inteira and cabe_sem_troca:
            trocas, efeito = [], "semana_parcial"
        elif trocas:
            efeito = "troca"
        elif semana_inteira and cabe_sem_troca:
            efeito = "dia_a_mais"
        else:
            continue  # passaria de 5 dias seguidos
        if efeito == "troca":
            mensagem = (f"{p.nome} pode cobrir {formatar(dia)} e folgar em "
                        + " ou ".join(formatar(d) for d in trocas) + ".")
        elif efeito == "semana_parcial":
            mensagem = f"{p.nome} pode cobrir {formatar(dia)}; a regra 1 não vale para ela(e) nesta semana."
        else:
            trabalhados = sum(1 for d in semana if escala.trabalhou(p.id, d))
            mensagem = (f"{p.nome} pode cobrir {formatar(dia)}, mas ficaria com {trabalhados + 1} dias na semana, "
                        f"porque nenhum dia de trabalho dela(e) na semana tem sobra para trocar.")
        candidatos.append({"colaborador": p.id, "nome": p.nome, "efeito": efeito,
                           "trocas": [d.isoformat() for d in trocas], "mensagem": mensagem})
    prioridade = {"troca": 0, "semana_parcial": 1, "dia_a_mais": 2}
    return sorted(candidatos, key=lambda c: (prioridade[c["efeito"]], c["nome"]))
