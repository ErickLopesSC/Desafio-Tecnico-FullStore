"""Modelo de domínio da escala: loja, colaborador, período e escala.

As definições (disponível, semana inteira, motivo da indisponibilidade) seguem a skill regras-escala, seção 2.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

DIAS_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sab", "dom"]
DOMINGO = 6

MOTIVO_ANTES_ADMISSAO = "antes da admissão"
MOTIVO_DEPOIS_DESLIGAMENTO = "depois do desligamento"
MOTIVO_FERIAS = "férias"


def formatar(dia: dt.date) -> str:
    """Data curta para mensagens: 06/03 (sáb)."""
    return f"{dia:%d/%m} ({DIAS_SEMANA[dia.weekday()]})"


@dataclass(frozen=True)
class Periodo:
    inicio: dt.date
    fim: dt.date

    def __post_init__(self) -> None:
        if self.inicio > self.fim:
            raise ValueError(f"o início ({self.inicio}) é depois do fim ({self.fim})")

    def dias(self) -> List[dt.date]:
        return [self.inicio + dt.timedelta(days=n) for n in range((self.fim - self.inicio).days + 1)]

    def contem(self, dia: dt.date) -> bool:
        return self.inicio <= dia <= self.fim

    def semanas(self) -> List[List[dt.date]]:
        """Semanas de segunda a domingo que tocam o período, só com os dias dentro dele."""
        segunda = self.inicio - dt.timedelta(days=self.inicio.weekday())
        semanas = []
        while segunda <= self.fim:
            dias = [segunda + dt.timedelta(days=n) for n in range(7)]
            semanas.append([d for d in dias if self.contem(d)])
            segunda += dt.timedelta(days=7)
        return semanas

    def semanas_inteiras(self) -> List[List[dt.date]]:
        """Só as semanas com os 7 dias dentro do período: as únicas em que a regra 1 pode valer."""
        return [s for s in self.semanas() if len(s) == 7]


@dataclass(frozen=True)
class Ausencia:
    """Férias ou afastamento, do início ao fim, inclusive."""

    tipo: str  # "ferias" ou "afastamento"
    inicio: dt.date
    fim: dt.date
    motivo: str = ""

    def cobre(self, dia: dt.date) -> bool:
        return self.inicio <= dia <= self.fim


@dataclass
class Colaborador:
    id: str
    nome: str
    loja_id: str
    cargo: str
    admissao: dt.date
    desligamento: Optional[dt.date] = None
    carga: int = 5
    anotacao: str = ""
    ausencias: List[Ausencia] = field(default_factory=list)
    folgas_fixas: Set[int] = field(default_factory=set)  # 0 = seg ... 6 = dom

    def motivo_indisponivel(self, dia: dt.date) -> Optional[str]:
        """Por que a pessoa não pode trabalhar no dia, na ordem de prioridade da skill; None se pode."""
        if dia < self.admissao:
            return MOTIVO_ANTES_ADMISSAO
        if self.desligamento is not None and dia > self.desligamento:
            return MOTIVO_DEPOIS_DESLIGAMENTO
        for tipo in ("ferias", "afastamento"):
            for ausencia in self.ausencias:
                if ausencia.tipo == tipo and ausencia.cobre(dia):
                    return MOTIVO_FERIAS if tipo == "ferias" else (ausencia.motivo or "afastamento")
        return None

    def disponivel(self, dia: dt.date) -> bool:
        return self.motivo_indisponivel(dia) is None

    def tem_folga_fixa(self, dia: dt.date) -> bool:
        return dia.weekday() in self.folgas_fixas

    @property
    def escala_nome(self) -> str:
        return f"{self.carga}x{7 - self.carga}"


@dataclass
class Loja:
    id: str
    nome: str
    cobertura: List[int]  # mínimo de pessoas de seg (0) a dom (6)
    abre_domingo: bool = True
    cidade: str = ""
    uf: str = ""
    tipo: str = ""
    gerente: str = ""

    def minimo(self, dia: dt.date) -> int:
        if dia.weekday() == DOMINGO and not self.abre_domingo:
            return 0
        return self.cobertura[dia.weekday()]


@dataclass
class DadosLoja:
    """Tudo o que as regras precisam saber de uma loja."""

    loja: Loja
    colaboradores: Dict[str, Colaborador]  # na ordem do arquivo


@dataclass
class Escala:
    """Quem trabalha em cada dia. Uma data sem entrada significa que ninguém trabalha nela."""

    loja_id: str
    periodo: Periodo
    trabalham: Dict[dt.date, List[str]]  # sem IDs repetidos no dia

    def ids_no_dia(self, dia: dt.date) -> List[str]:
        return self.trabalham.get(dia, [])

    def trabalhou(self, colaborador_id: str, dia: dt.date) -> bool:
        return colaborador_id in self.trabalham.get(dia, ())

    def para_json(self) -> dict:
        """Formato do CONTRATO.md, seção 1: todas as datas do período, IDs em ordem."""
        return {
            "loja": self.loja_id,
            "inicio": self.periodo.inicio.isoformat(),
            "fim": self.periodo.fim.isoformat(),
            "trabalham": {d.isoformat(): sorted(self.ids_no_dia(d)) for d in self.periodo.dias()},
        }
