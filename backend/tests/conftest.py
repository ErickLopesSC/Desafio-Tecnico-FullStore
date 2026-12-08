"""Fixture da loja mínima L999, montada numa pasta temporária. Os auxiliares estão em apoio.py."""

from __future__ import annotations

from typing import Sequence, Tuple

import pytest

from apoio import escrever_csv
from escala.dados import carregar_loja
from escala.modelo import DadosLoja

Pessoa = Tuple[str, str, str, str]  # (id, admissão, desligamento, carga)


@pytest.fixture
def criar_loja(tmp_path):
    """Monta a loja L999 numa pasta temporária e devolve os DadosLoja.

    Por padrão, a cobertura é 0 em todos os dias, para isolar as outras regras. Os testes da regra 4 passam a
    cobertura que querem.
    """

    def criar(
        pessoas: Sequence[Pessoa] = (("C1", "2020-01-01", "", "5"),),
        cobertura: Sequence[int] = (0, 0, 0, 0, 0, 0, 0),
        ferias: Sequence[Tuple[str, str, str]] = (),
        afastamentos: Sequence[Tuple[str, str, str, str]] = (),
        folgas: Sequence[Tuple[str, str]] = (),
        abre_domingo: str = "sim",
    ) -> DadosLoja:
        pasta = str(tmp_path)
        escrever_csv(pasta, "lojas.csv", [
            ["loja_id", "nome", "cidade", "uf", "tipo", "gerente_loja", "abre_domingo"],
            ["L999", "Loja Teste", "São Paulo", "SP", "shopping", "C1", abre_domingo],
        ])
        escrever_csv(pasta, "cobertura_minima.csv", [
            ["loja_id", "seg", "ter", "qua", "qui", "sex", "sab", "dom"],
            ["L999", *[str(c) for c in cobertura]],
        ])
        escrever_csv(pasta, "colaboradores.csv", [
            ["colaborador_id", "nome", "loja_id", "cargo", "data_admissao", "data_desligamento",
             "carga_semanal", "anotacao_do_gerente"],
            *[[cid, f"Pessoa {cid}", "L999", "vendedor", adm, desl, carga, ""] for cid, adm, desl, carga in pessoas],
        ])
        escrever_csv(pasta, "ferias.csv", [["colaborador_id", "loja_id", "inicio", "fim"],
                                           *[[c, "L999", i, f] for c, i, f in ferias]])
        escrever_csv(pasta, "afastamentos.csv", [["colaborador_id", "loja_id", "inicio", "fim", "motivo"],
                                                 *[[c, "L999", i, f, m] for c, i, f, m in afastamentos]])
        escrever_csv(pasta, "folgas_fixas.csv", [["colaborador_id", "loja_id", "dia_semana"],
                                                 *[[c, "L999", d] for c, d in folgas]])
        return carregar_loja("L999", pasta)

    return criar
