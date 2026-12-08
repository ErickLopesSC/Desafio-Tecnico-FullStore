"""Modelo CP-SAT da escala (skill regras-escala, seção 6).

Variável: x[p, d] = 1 se a pessoa p trabalha no dia d.

Restrições duras:
- regras 5 e 6 e loja fechada no domingo: x = 0;
- regra 4: Σp x[p, d] >= mínimo(d);
- regra 1: semana inteira e disponível nos 7 dias: Σ x = carga;
- semana parcial: Σ x <= T (teto proporcional);
- regra 2: toda janela de 6 dias seguidos tem Σ x <= 5;
- regra 3: Σ x nos domingos <= nº de domingos − 1.

Objetivo, do mais importante para o menos importante:
1. só no modo base: menos células alteradas em relação à escala atual;
2. chegar perto do teto T nas semanas parciais;
3. equilibrar os domingos trabalhados (minimizar o máximo por pessoa);
4. folgas emendadas.

Se não houver solução (ou o tempo acabar antes de achar uma), o modelo é resolvido de novo com a cobertura e a carga
semanal como restrições suaves, com penalidade alta. Assim sempre sai uma escala, e o verificador mostra o que ficou
quebrado. O Resultado diz qual dos dois casos aconteceu (sem_tempo), porque só o primeiro prova que não há solução.
"""

from __future__ import annotations

import datetime as dt
import math
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ortools.sat.python import cp_model

from escala.modelo import DOMINGO, Colaborador, DadosLoja, Escala, Periodo
from escala.regras import MAX_DIAS_SEGUIDOS, verificar

# Pesos do objetivo: cada nível vale mais que o máximo possível de todos os níveis abaixo dele
PESO_EMENDADA = 1
PESO_DOMINGO = 1_000
PESO_PARCIAL = 10_000
PESO_ALTERACAO = 10_000_000
PESO_VIOLACAO = 100_000_000_000  # só no modo de reserva (cobertura ou carga quebrada); > 336 células × PESO_ALTERACAO


def arredondar(valor: float) -> int:
    """Arredonda meio para cima (round_half_up), sem o arredondamento bancário do round()."""
    return int(math.floor(valor + 0.5))


def teto_semana_parcial(pessoa: Colaborador, semana: List[dt.date]) -> int:
    """T = min(round_half_up(carga × dias disponíveis / 7), dias disponíveis sem folga fixa).

    `semana` traz só os dias dentro do período; os de fora contam como indisponíveis.
    """
    disponiveis = [d for d in semana if pessoa.disponivel(d)]
    sem_fixa = [d for d in disponiveis if not pessoa.tem_folga_fixa(d)]
    return min(arredondar(pessoa.carga * len(disponiveis) / 7), len(sem_fixa))


def semana_inteira_para(pessoa: Colaborador, semana: List[dt.date]) -> bool:
    return len(semana) == 7 and all(pessoa.disponivel(d) for d in semana)


@dataclass
class Resultado:
    escala: Escala
    completa: bool  # True: todas as restrições duras valem (cobertura e carga incluídas)
    pontos: List[dict]  # pontos de atenção da escala gerada (verificar)
    alteracoes: Optional[int]  # células diferentes da base; None sem base
    tempo: float  # segundos
    otima: bool  # o solver provou que é a melhor escala segundo o objetivo
    detalhes: Dict[str, int] = field(default_factory=dict)
    sem_tempo: bool = False  # o modelo estrito estourou o tempo sem provar que não há solução completa

    @property
    def resumo(self) -> str:
        if self.completa:
            partes = ["escala completa"]
        elif self.sem_tempo:
            partes = ["escala com pendências (o tempo acabou antes de achar uma escala completa: tente um --tempo maior)"]
        else:
            partes = ["escala com pendências (não há solução que cumpra tudo)"]
        partes.append("ótima" if self.otima else "viável (limite de tempo)")
        if self.alteracoes is not None:
            partes.append(f"{self.alteracoes} alteração(ões) em relação à escala atual")
        partes.append(f"{len(self.pontos)} ponto(s) de atenção")
        partes.append(f"{self.tempo:.1f} s")
        return ", ".join(partes)


class _Modelo:
    def __init__(self, dados: DadosLoja, periodo: Periodo, base: Optional[Escala], flexivel: bool):
        self.dados, self.periodo, self.base, self.flexivel = dados, periodo, base, flexivel
        self.m = cp_model.CpModel()
        self.dias = periodo.dias()
        self.pessoas = list(dados.colaboradores.values())
        self.x: Dict[Tuple[str, dt.date], cp_model.IntVar] = {}
        self.termos: List[Tuple[int, cp_model.LinearExprT]] = []
        self.violacoes: List[cp_model.IntVar] = []
        self.faltas_parciais: List[cp_model.IntVar] = []
        self.alteracoes: List[cp_model.LinearExprT] = []
        self.status: Optional[int] = None  # status do último resolver()
        self._variaveis()
        self._cobertura()
        self._semanas()
        self._dias_seguidos()
        self._domingos()
        self._folgas_emendadas()
        self._base()
        self.m.Minimize(sum(peso * termo for peso, termo in self.termos))

    def _bloqueado(self, p: Colaborador, d: dt.date) -> bool:
        return (not p.disponivel(d)) or p.tem_folga_fixa(d) or (d.weekday() == DOMINGO and not self.dados.loja.abre_domingo)

    def _variaveis(self) -> None:
        for p in self.pessoas:
            for d in self.dias:
                var = self.m.NewBoolVar(f"x_{p.id}_{d:%m%d}")
                if self._bloqueado(p, d):
                    self.m.Add(var == 0)
                self.x[p.id, d] = var

    def _cobertura(self) -> None:
        for d in self.dias:
            total = sum(self.x[p.id, d] for p in self.pessoas)
            minimo = self.dados.loja.minimo(d)
            if self.flexivel:
                falta = self.m.NewIntVar(0, minimo, f"falta_{d:%m%d}")
                self.m.Add(total + falta >= minimo)
                self.violacoes.append(falta)
            else:
                self.m.Add(total >= minimo)

    def _semanas(self) -> None:
        for semana in self.periodo.semanas():
            for p in self.pessoas:
                total = sum(self.x[p.id, d] for d in semana)
                if semana_inteira_para(p, semana):
                    if self.flexivel:
                        desvio = self.m.NewIntVar(0, 7, f"desvio_{p.id}_{semana[0]:%m%d}")
                        self.m.Add(total - p.carga <= desvio)
                        self.m.Add(p.carga - total <= desvio)
                        self.violacoes.append(desvio)
                    else:
                        self.m.Add(total == p.carga)
                    continue
                teto = teto_semana_parcial(p, semana)
                self.m.Add(total <= teto)
                if teto > 0:
                    falta = self.m.NewIntVar(0, teto, f"parcial_{p.id}_{semana[0]:%m%d}")
                    self.m.Add(total + falta >= teto)
                    self.faltas_parciais.append(falta)
        self.termos.append((PESO_PARCIAL, sum(self.faltas_parciais)))
        if self.violacoes:
            self.termos.append((PESO_VIOLACAO, sum(self.violacoes)))

    def _dias_seguidos(self) -> None:
        janela = MAX_DIAS_SEGUIDOS + 1
        for p in self.pessoas:
            for i in range(len(self.dias) - janela + 1):
                self.m.Add(sum(self.x[p.id, d] for d in self.dias[i:i + janela]) <= MAX_DIAS_SEGUIDOS)

    def _domingos(self) -> None:
        domingos = [d for d in self.dias if d.weekday() == DOMINGO]
        if not domingos:
            return
        maximo = self.m.NewIntVar(0, len(domingos), "max_domingos")
        for p in self.pessoas:
            trabalhados = sum(self.x[p.id, d] for d in domingos)
            self.m.Add(trabalhados <= len(domingos) - 1)  # regra 3
            self.m.Add(trabalhados <= maximo)
        self.termos.append((PESO_DOMINGO, maximo))

    def _folgas_emendadas(self) -> None:
        pares = []
        for p in self.pessoas:
            for d1, d2 in zip(self.dias, self.dias[1:]):
                if self._bloqueado(p, d1) and self._bloqueado(p, d2):
                    continue  # par fixo, não depende do solver
                par = self.m.NewBoolVar(f"emendada_{p.id}_{d1:%m%d}")
                self.m.Add(par <= 1 - self.x[p.id, d1])
                self.m.Add(par <= 1 - self.x[p.id, d2])
                pares.append(par)
        self.termos.append((-PESO_EMENDADA, sum(pares)))

    def _base(self) -> None:
        if self.base is None:
            return
        for p in self.pessoas:
            for d in self.dias:
                var = self.x[p.id, d]
                self.alteracoes.append(1 - var if self.base.trabalhou(p.id, d) else var)
        self.termos.append((PESO_ALTERACAO, sum(self.alteracoes)))

    def resolver(self, limite_s: float, semente: int) -> Optional[Tuple[Escala, bool, Dict[str, int], Optional[int]]]:
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = limite_s
        solver.parameters.random_seed = semente
        solver.parameters.num_workers = 8
        solver.parameters.interleave_search = True  # busca determinística: mesma entrada, mesma escala
        status = self.status = solver.Solve(self.m)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return None
        trabalham = {d: sorted(p.id for p in self.pessoas if solver.Value(self.x[p.id, d])) for d in self.dias}
        detalhes = {
            "violacoes": int(sum(solver.Value(v) for v in self.violacoes)),
            "falta_parcial": int(sum(solver.Value(v) for v in self.faltas_parciais)),
        }
        alteracoes = int(sum(solver.Value(a) for a in self.alteracoes)) if self.base is not None else None
        return Escala(self.dados.loja.id, self.periodo, trabalham), status == cp_model.OPTIMAL, detalhes, alteracoes


def gerar(dados: DadosLoja, periodo: Periodo, base: Optional[Escala] = None,
          limite_s: float = 10.0, semente: int = 0) -> Resultado:
    """Gera a escala. Com `base`, ajusta a escala existente com o mínimo de mudanças."""
    inicio = time.monotonic()
    estrito = _Modelo(dados, periodo, base, flexivel=False)
    saida = estrito.resolver(limite_s, semente)
    sem_tempo = False
    if saida is None:
        # INFEASIBLE: provado que nenhuma escala cumpre tudo. UNKNOWN: o tempo acabou antes de achar uma.
        sem_tempo = estrito.status != cp_model.INFEASIBLE
        saida = _Modelo(dados, periodo, base, flexivel=True).resolver(limite_s, semente)
    if saida is None:  # só com limite de tempo pequeno demais: no modo flexível, a escala vazia é sempre viável
        raise RuntimeError("o solver não encontrou nenhuma escala dentro do limite de tempo; aumente o --tempo")
    escala, otima, detalhes, alteracoes = saida
    # Sem violações, todas as restrições duras valem, mesmo que a escala tenha vindo do modo flexível
    return Resultado(escala=escala, completa=detalhes["violacoes"] == 0, pontos=verificar(escala, dados),
                     alteracoes=alteracoes, tempo=time.monotonic() - inicio, otima=otima, detalhes=detalhes,
                     sem_tempo=sem_tempo)
