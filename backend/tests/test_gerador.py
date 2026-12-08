"""Gerador CP-SAT (skill regras-escala, seção 6). Precisa do ortools; sem ele, estes testes são pulados."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

import pytest

pytest.importorskip("ortools")

from apoio import PERIODO, dia, montar_escala  # noqa: E402
from escala.dados import RAIZ, carregar_loja, ler_escala_de_arquivo  # noqa: E402
from escala.regras import verificar  # noqa: E402
from gerador.cpsat import gerar, semana_inteira_para, teto_semana_parcial  # noqa: E402

BACKEND = os.path.join(RAIZ, "backend")


@pytest.fixture(scope="module")
def l004():
    return carregar_loja("L004")


@pytest.fixture(scope="module")
def gerada(l004):
    return gerar(l004, PERIODO)


# ---------------------------------------------------------------- L004 de verdade

def test_l004_sai_completa_e_sem_pontos_de_atencao(gerada):
    assert gerada.completa
    assert gerada.pontos == []
    assert gerada.tempo < 15


def test_l004_semanas_parciais_ficam_exatamente_no_teto(l004, gerada):
    assert gerada.detalhes["falta_parcial"] == 0
    for semana in PERIODO.semanas():
        for p in l004.colaboradores.values():
            if not semana_inteira_para(p, semana):
                trabalhados = sum(gerada.escala.trabalhou(p.id, d) for d in semana)
                assert trabalhados == teto_semana_parcial(p, semana), (p.nome, semana[0])


def test_l004_sabrina_trabalha_3_dias_na_semana_do_atestado(gerada):
    semana2 = PERIODO.semanas()[1]
    assert sum(gerada.escala.trabalhou("C0032", d) for d in semana2) == 3
    assert not any(gerada.escala.trabalhou("C0032", dia(n)) for n in (10, 11, 12))


def test_l004_respeita_folgas_fixas(l004, gerada):
    for p in l004.colaboradores.values():
        assert not any(gerada.escala.trabalhou(p.id, d) for d in PERIODO.dias() if p.tem_folga_fixa(d)), p.nome


def test_l004_e_deterministica(l004, gerada):
    assert gerar(l004, PERIODO).escala.para_json() == gerada.escala.para_json()


def test_l004_ajuste_com_base_muda_pouco(l004, gerada, tmp_path):
    """Escala feita antes do atestado da Sabrina; depois o atestado chega e a escala é ajustada."""
    sem_atestado = tmp_path / "dados"
    shutil.copytree(os.path.join(RAIZ, "dados"), sem_atestado)
    (sem_atestado / "afastamentos.csv").write_text("colaborador_id,loja_id,inicio,fim,motivo\n", encoding="utf-8")
    base = gerar(carregar_loja("L004", str(sem_atestado)), PERIODO).escala

    ajuste = gerar(l004, PERIODO, base=base)
    assert ajuste.completa and ajuste.pontos == []
    do_zero = sum(base.trabalhou(p, d) != gerada.escala.trabalhou(p, d)
                  for p in l004.colaboradores for d in PERIODO.dias())
    assert ajuste.alteracoes < do_zero  # ajustar muda menos que gerar do zero
    assert ajuste.alteracoes <= 10


# ---------------------------------------------------------------- lojas mínimas

def test_sem_solucao_devolve_escala_com_pontos(criar_loja):
    dados = criar_loja(cobertura=(2, 2, 2, 2, 2, 2, 2))  # 1 pessoa não cobre 2 por dia
    resultado = gerar(dados, PERIODO, limite_s=5)
    assert not resultado.completa
    assert {p["tipo"] for p in resultado.pontos} == {"cobertura_minima"}
    assert resultado.detalhes["violacoes"] > 0


def test_carga_impossivel_devolve_escala_com_pontos(criar_loja):
    # 3 folgas fixas para quem faz 5x2: só sobram 4 dias por semana
    dados = criar_loja(folgas=[("C1", "seg"), ("C1", "ter"), ("C1", "qua")])
    resultado = gerar(dados, PERIODO, limite_s=5)
    assert not resultado.completa
    assert {p["tipo"] for p in resultado.pontos} == {"folgas_semana"}
    assert not any(resultado.escala.trabalhou("C1", d) for d in PERIODO.dias() if d.weekday() < 3)
    assert not resultado.sem_tempo and "não há solução" in resultado.resumo


def test_tempo_esgotado_nao_vira_falta_de_solucao(criar_loja, monkeypatch):
    # O modelo estrito estoura o tempo (UNKNOWN) numa loja que tem solução: não pode dizer "não há solução"
    from gerador import cpsat
    original = cpsat._Modelo.resolver

    def resolver_sem_tempo(self, limite_s, semente):
        if not self.flexivel:
            self.status = cpsat.cp_model.UNKNOWN
            return None
        return original(self, limite_s, semente)

    monkeypatch.setattr(cpsat._Modelo, "resolver", resolver_sem_tempo)
    resultado = gerar(criar_loja(), PERIODO, limite_s=5)
    assert resultado.sem_tempo
    assert resultado.completa and resultado.pontos == []
    assert "não há solução" not in resultado.resumo


def test_tempo_esgotado_com_pendencias_sugere_mais_tempo(criar_loja, monkeypatch):
    from gerador import cpsat
    original = cpsat._Modelo.resolver

    def resolver_sem_tempo(self, limite_s, semente):
        if not self.flexivel:
            self.status = cpsat.cp_model.UNKNOWN
            return None
        return original(self, limite_s, semente)

    monkeypatch.setattr(cpsat._Modelo, "resolver", resolver_sem_tempo)
    dados = criar_loja(folgas=[("C1", "seg"), ("C1", "ter"), ("C1", "qua")])
    resultado = gerar(dados, PERIODO, limite_s=5)
    assert not resultado.completa and resultado.sem_tempo
    assert "--tempo" in resultado.resumo and "não há solução" not in resultado.resumo


def test_loja_sem_domingo_ninguem_trabalha_no_domingo(criar_loja):
    # A base escala a pessoa de quarta a domingo. Sem cobertura mínima, só a regra 3 obriga a mudar um domingo,
    # e manter os outros três mudaria menos células: só o bloqueio da loja fechada obriga a tirar todos.
    dados = criar_loja(abre_domingo="nao")
    base = montar_escala({"C1": "..TTTTT ..TTTTT ..TTTTT ..TTTTT"})
    resultado = gerar(dados, PERIODO, base=base, limite_s=5)
    assert resultado.completa and resultado.pontos == []
    assert all(not resultado.escala.ids_no_dia(d) for d in PERIODO.dias() if d.weekday() == 6)


def test_prefere_folgas_emendadas(criar_loja):
    resultado = gerar(criar_loja(), PERIODO, limite_s=5)
    folga = [not resultado.escala.trabalhou("C1", d) for d in PERIODO.dias()]
    pares = sum(a and b for a, b in zip(folga, folga[1:]))
    assert resultado.pontos == []
    assert pares >= 4  # pelo menos uma folga emendada por semana


# ---------------------------------------------------------------- linha de comando

def test_cli_grava_a_escala_e_ela_passa_no_verificador(criar_loja, tmp_path):
    criar_loja()
    saida = tmp_path / "escala.json"
    env = dict(os.environ, DADOS_DIR=str(tmp_path), PYTHONPATH=BACKEND, PYTHONIOENCODING="utf-8")
    proc = subprocess.run([sys.executable, "-m", "gerador", "--loja", "L999", "--saida", str(saida), "--tempo", "5"],
                          capture_output=True, env=env, cwd=BACKEND)
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    escala = ler_escala_de_arquivo(str(saida))
    assert verificar(escala, carregar_loja("L999", str(tmp_path))) == []
    assert json.loads(saida.read_text(encoding="utf-8"))["loja"] == "L999"
