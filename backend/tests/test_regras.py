"""Regras da escala (skill regras-escala, seções 3 e 9).

A loja L999 de teste começa com cobertura 0. Cada teste liga só o que está testando.
"""

from __future__ import annotations

from typing import List

import pytest

from apoio import CINCO_DOIS, QUATRO_TRES, dia, montar_escala
from escala.dados import carregar_loja, ler_escala
from escala.regras import quem_pode_cobrir, verificar

PESSOA = ("C1", "2020-01-01", "", "5")


def do_tipo(pontos: List[dict], tipo: str) -> List[tuple]:
    return [(p["data"], p["colaborador"]) for p in pontos if p["tipo"] == tipo]


# ---------------------------------------------------------------- escalas corretas

def test_cinco_dois_correto_nao_tem_pontos(criar_loja):
    assert verificar(montar_escala({"C1": CINCO_DOIS}), criar_loja()) == []


def test_quatro_tres_correto_nao_tem_pontos(criar_loja):
    dados = criar_loja(pessoas=[("C1", "2020-01-01", "", "4")])
    assert verificar(montar_escala({"C1": QUATRO_TRES}), dados) == []


def test_formato_de_cada_ponto(criar_loja):
    pontos = verificar(montar_escala({"C1": "TTTTTTT" * 4}), criar_loja())
    assert pontos
    for ponto in pontos:
        assert set(ponto) == {"tipo", "data", "colaborador", "mensagem"}
        assert ponto["mensagem"]


# ---------------------------------------------------------------- regra 1: folgas_semana

@pytest.mark.parametrize("carga, padrao, semanas_com_problema", [
    ("5", "TTTTTT. TTTTT.. TTTTT.. TTTTT..", ["2027-03-01"]),   # dia a mais na semana 1
    ("5", "TTTTT.. TTTT... TTTTT.. TTTTT..", ["2027-03-08"]),   # dia a menos na semana 2
    ("4", "TTTT... TTTTT.. TTTT... TTT....", ["2027-03-08", "2027-03-22"]),  # 4x3: 5 e 3 dias
])
def test_regra1_conta_os_dias_pela_carga(criar_loja, carga, padrao, semanas_com_problema):
    dados = criar_loja(pessoas=[("C1", "2020-01-01", "", carga)])
    pontos = verificar(montar_escala({"C1": padrao}), dados)
    assert do_tipo(pontos, "folgas_semana") == [(s, "C1") for s in semanas_com_problema]


def test_regra1_nao_vale_na_semana_parcial(criar_loja):
    # férias de quarta a sexta da semana 2 e admissão de outra pessoa na quarta da semana 3
    dados = criar_loja(pessoas=[PESSOA, ("C2", "2027-03-17", "", "5")],
                       ferias=[("C1", "2027-03-10", "2027-03-12")])
    escala = montar_escala({"C1": "TTTTT.. TT..... TTTTT.. TTTTT..",
                            "C2": "....... ....... ..TT... TTTTT.."})
    assert do_tipo(verificar(escala, dados), "folgas_semana") == []


def test_regra1_folga_fixa_nao_torna_a_semana_parcial(criar_loja):
    dados = criar_loja(folgas=[("C1", "sab")])
    pontos = verificar(montar_escala({"C1": "TTTT... TTTTT.. TTTTT.. TTTTT.."}), dados)
    assert do_tipo(pontos, "folgas_semana") == [("2027-03-01", "C1")]


# ---------------------------------------------------------------- regra 2: dias_seguidos

def test_regra2_atravessa_a_virada_da_semana(criar_loja):
    pontos = verificar(montar_escala({"C1": "...TTTT TT....."}), criar_loja())
    assert do_tipo(pontos, "dias_seguidos") == [("2027-03-09", "C1")]  # 04 a 09: o 6º dia é 09


def test_regra2_um_item_por_sequencia(criar_loja):
    pontos = verificar(montar_escala({"C1": "TTTTTTT TTT.... TTTTTT."}), criar_loja())
    # 01 a 10 é uma sequência só (6º dia = 06); 15 a 20 é outra (6º dia = 20)
    assert do_tipo(pontos, "dias_seguidos") == [("2027-03-06", "C1"), ("2027-03-20", "C1")]


def test_regra2_cinco_seguidos_pode(criar_loja):
    pontos = verificar(montar_escala({"C1": "..TTTTT .TTTTT."}), criar_loja())
    assert do_tipo(pontos, "dias_seguidos") == []


def test_regra2_dia_indisponivel_corta_a_sequencia(criar_loja):
    dados = criar_loja(afastamentos=[("C1", "2027-03-04", "2027-03-04", "atestado médico")])
    pontos = verificar(montar_escala({"C1": "TTTTTTT TTT"}), dados)
    # 01-03 (3 dias), 04 indisponível (não conta), 05-10: o 6º dia é 10
    assert do_tipo(pontos, "dias_seguidos") == [("2027-03-10", "C1")]
    assert do_tipo(pontos, "indisponivel") == [("2027-03-04", "C1")]


# ---------------------------------------------------------------- regra 3: domingo_no_mes

def test_regra3_quem_trabalha_todos_os_domingos(criar_loja):
    pontos = verificar(montar_escala({"C1": "..TTTTT ..TTTTT ..TTTTT ..TTTTT"}), criar_loja())
    assert do_tipo(pontos, "domingo_no_mes") == [(None, "C1")]


# Nos três casos a pessoa está ESCALADA em todos os domingos; os indisponíveis contam como folga.
@pytest.mark.parametrize("pessoa, ferias, padrao, domingos_indisponiveis", [
    # férias no domingo 14
    (PESSOA, [("C1", "2027-03-14", "2027-03-14")], "..TTTTT ..TTTTT ..TTTTT ..TTTTT", ["2027-03-14"]),
    # admissão em 22/03 (4x3): os domingos 07, 14 e 21 são antes da admissão
    (("C1", "2027-03-22", "", "4"), [], "......T ......T ......T ...TTTT", ["2027-03-07", "2027-03-14", "2027-03-21"]),
    # desligamento em 19/03: os domingos 21 e 28 são depois do desligamento
    (("C1", "2020-01-01", "2027-03-19", "5"), [], "..TTTTT ..TTTTT ..TTT.T ......T", ["2027-03-21", "2027-03-28"]),
])
def test_regra3_domingo_indisponivel_conta_como_folga(criar_loja, pessoa, ferias, padrao, domingos_indisponiveis):
    dados = criar_loja(pessoas=[pessoa], ferias=ferias)
    pontos = verificar(montar_escala({"C1": padrao}), dados)
    assert do_tipo(pontos, "domingo_no_mes") == []
    assert [d for d, _ in do_tipo(pontos, "indisponivel") if d in domingos_indisponiveis] == domingos_indisponiveis


# ---------------------------------------------------------------- regra 4: cobertura_minima

def test_regra4_data_ausente_e_ninguem_trabalhando(criar_loja):
    dados = criar_loja(cobertura=(1, 0, 0, 0, 0, 0, 0))
    escala = ler_escala({"loja": "L999", "inicio": "2027-03-01", "fim": "2027-03-28",
                         "trabalham": {"2027-03-01": ["C1"], "2027-03-15": ["C1"]}})
    pontos = verificar(escala, dados)
    assert do_tipo(pontos, "cobertura_minima") == [("2027-03-08", None), ("2027-03-22", None)]


def test_regra4_id_repetido_conta_uma_vez(criar_loja):
    dados = criar_loja(cobertura=(2, 0, 0, 0, 0, 0, 0))
    escala = ler_escala({"loja": "L999", "inicio": "2027-03-01", "fim": "2027-03-01",
                         "trabalham": {"2027-03-01": ["C1", "C1"]}})
    assert do_tipo(verificar(escala, dados), "cobertura_minima") == [("2027-03-01", None)]


def test_regra4_indisponivel_e_desconhecido_nao_contam(criar_loja):
    dados = criar_loja(pessoas=[PESSOA, ("C2", "2020-01-01", "", "5")], cobertura=(2, 0, 0, 0, 0, 0, 0),
                       ferias=[("C2", "2027-03-01", "2027-03-01")])
    escala = ler_escala({"loja": "L999", "inicio": "2027-03-01", "fim": "2027-03-01",
                         "trabalham": {"2027-03-01": ["C1", "C2", "C9"]}})
    pontos = verificar(escala, dados)
    assert do_tipo(pontos, "cobertura_minima") == [("2027-03-01", None)]
    assert do_tipo(pontos, "indisponivel") == [("2027-03-01", "C2")]
    assert do_tipo(pontos, "colaborador_desconhecido") == [("2027-03-01", "C9")]


def test_regra4_folga_fixa_conta_na_cobertura(criar_loja):
    dados = criar_loja(cobertura=(1, 0, 0, 0, 0, 0, 0), folgas=[("C1", "seg")])
    escala = ler_escala({"loja": "L999", "inicio": "2027-03-01", "fim": "2027-03-01",
                         "trabalham": {"2027-03-01": ["C1"]}})
    pontos = verificar(escala, dados)
    assert do_tipo(pontos, "cobertura_minima") == []
    assert do_tipo(pontos, "folga_fixa") == [("2027-03-01", "C1")]


def test_regra4_gerente_conta_na_cobertura():
    # L004, segunda 01/03, mínimo 5: o Diego (gerente) mais 4 vendedores
    dados = carregar_loja("L004")
    escala = ler_escala({"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-01",
                         "trabalham": {"2027-03-01": ["C0030", "C0031", "C0032", "C0034", "C0035"]}})
    assert verificar(escala, dados) == []


def test_regra4_loja_sem_domingo(criar_loja):
    dados = criar_loja(cobertura=(0, 0, 0, 0, 0, 1, 1), abre_domingo="nao")
    pontos = verificar(montar_escala({"C1": CINCO_DOIS}), dados)
    assert [d for d, _ in do_tipo(pontos, "cobertura_minima")] == ["2027-03-06", "2027-03-13", "2027-03-20",
                                                                    "2027-03-27"]


# ---------------------------------------------------------------- regra 5: indisponivel

def test_regra5_antes_da_admissao_e_depois_do_desligamento(criar_loja):
    dados = criar_loja(pessoas=[("C1", "2027-03-03", "2027-03-05", "5")])
    pontos = verificar(montar_escala({"C1": "TTTTTT."}), dados)
    indisponiveis = {p["data"]: p["mensagem"] for p in pontos if p["tipo"] == "indisponivel"}
    assert sorted(indisponiveis) == ["2027-03-01", "2027-03-02", "2027-03-06"]  # 03 a 05 pode
    assert "antes da admissão" in indisponiveis["2027-03-01"]
    assert "depois do desligamento" in indisponiveis["2027-03-06"]


def test_regra5_ferias_e_atestado(criar_loja):
    dados = criar_loja(ferias=[("C1", "2027-03-02", "2027-03-02")],
                       afastamentos=[("C1", "2027-03-03", "2027-03-03", "atestado médico")])
    pontos = verificar(montar_escala({"C1": "TTTT"}), dados)
    mensagens = [p["mensagem"] for p in pontos if p["tipo"] == "indisponivel"]
    assert len(mensagens) == 2
    assert "férias" in mensagens[0] and "atestado médico" in mensagens[1]


# ---------------------------------------------------------------- regra 6: folga_fixa

def test_regra6_escalado_na_folga_fixa(criar_loja):
    dados = criar_loja(folgas=[("C1", "qua")])
    pontos = verificar(montar_escala({"C1": CINCO_DOIS}), dados)
    assert do_tipo(pontos, "folga_fixa") == [(f"2027-03-{d:02d}", "C1") for d in (3, 10, 17, 24)]


def test_regra6_folga_fixa_em_dia_indisponivel_so_gera_indisponivel(criar_loja):
    dados = criar_loja(folgas=[("C1", "qua")], ferias=[("C1", "2027-03-03", "2027-03-03")])
    pontos = verificar(montar_escala({"C1": "..T...."}), dados)
    assert [p["tipo"] for p in pontos if p["data"] == "2027-03-03"] == ["indisponivel"]


# ---------------------------------------------------------------- escala com todos os erros (dados reais)

def test_l004_escala_com_erros_de_proposito_gera_todos_os_tipos():
    dados = carregar_loja("L004")
    todos = list(dados.colaboradores)
    # todo mundo, todo dia, menos no sábado 27 (o domingo 28 vazio daria um domingo de folga a todos)
    trabalham = {f"2027-03-{d:02d}": list(todos) for d in range(1, 29) if d != 27}
    trabalham["2027-03-01"].append("C9999")
    escala = ler_escala({"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-28", "trabalham": trabalham})
    pontos = verificar(escala, dados)
    assert {p["tipo"] for p in pontos} == {
        "folgas_semana", "dias_seguidos", "domingo_no_mes", "cobertura_minima",
        "indisponivel", "folga_fixa", "colaborador_desconhecido",
    }
    assert do_tipo(pontos, "cobertura_minima") == [("2027-03-27", None)]
    assert ("2027-03-06", "C0030") in do_tipo(pontos, "dias_seguidos")  # Diego: 01 a 06
    assert ("2027-03-11", "C0032") in do_tipo(pontos, "indisponivel")  # atestado da Sabrina
    assert ("2027-03-06", "C0031") in do_tipo(pontos, "folga_fixa")  # Bianca no sábado
    assert ("2027-03-22", "C0040") in do_tipo(pontos, "folgas_semana")  # Otavio 4x3 trabalhando 6 dias


# ---------------------------------------------------------------- quem pode cobrir

def test_quem_pode_cobrir_sugere_troca_de_folga(criar_loja):
    pessoas = [(f"C{n}", "2020-01-01", "", "5") for n in range(1, 5)]
    dados = criar_loja(pessoas=pessoas, cobertura=(3, 1, 1, 1, 1, 1, 0), folgas=[("C4", "seg")])
    escala = montar_escala({"C1": "TTTTT..", "C2": ".TTTTT.", "C3": ".TTTTT.", "C4": ".TTTTT."})
    candidatos = quem_pode_cobrir(escala, dados, dia(1))
    assert [c["colaborador"] for c in candidatos] == ["C2", "C3"]  # C4 tem folga fixa na segunda
    assert candidatos[0]["efeito"] == "troca"
    # terça a sexta têm sobra (4 ou 3 pessoas para mínimo 1); sábado tem 3 para mínimo 1
    assert candidatos[0]["trocas"] == ["2027-03-02", "2027-03-03", "2027-03-04", "2027-03-05", "2027-03-06"]


def test_quem_pode_cobrir_respeita_dias_seguidos_e_indisponibilidade(criar_loja):
    pessoas = [(f"C{n}", "2020-01-01", "", "5") for n in range(1, 4)]
    dados = criar_loja(pessoas=pessoas, afastamentos=[("C3", "2027-03-08", "2027-03-08", "atestado médico")])
    escala = montar_escala({"C1": "..TTTTT", "C2": "..TTTT."})
    nomes = [c["colaborador"] for c in quem_pode_cobrir(escala, dados, dia(8))]
    assert nomes == ["C2"]  # C1 iria ao 6º dia seguido; C3 está de atestado


def test_quem_pode_cobrir_troca_que_quebra_a_sequencia(criar_loja):
    # C1 trabalha de 02 a 06: cobrir o dia 01 sem troca daria 6 seguidos; com a troca, não
    dados = criar_loja(cobertura=(1, 0, 0, 0, 0, 0, 0))
    candidatos = quem_pode_cobrir(montar_escala({"C1": ".TTTTT."}), dados, dia(1))
    assert [(c["colaborador"], c["efeito"]) for c in candidatos] == [("C1", "troca")]
    assert candidatos[0]["trocas"] == ["2027-03-02", "2027-03-03", "2027-03-04", "2027-03-05", "2027-03-06"]


def test_quem_pode_cobrir_semana_parcial_e_dia_a_mais(criar_loja):
    pessoas = [(f"C{n}", "2020-01-01", "", "5") for n in range(1, 3)]
    dados = criar_loja(pessoas=pessoas, cobertura=(1, 1, 1, 1, 1, 1, 1),
                       ferias=[("C2", "2027-03-02", "2027-03-07")])
    # C1 trabalha de quarta a domingo sozinha: nenhum dia dela tem sobra para trocar.
    # C2 está de férias de terça a domingo: semana parcial, a regra 1 não vale.
    escala = montar_escala({"C1": "..TTTTT"})
    efeitos = {c["colaborador"]: c["efeito"] for c in quem_pode_cobrir(escala, dados, dia(1))}
    assert efeitos == {"C2": "semana_parcial", "C1": "dia_a_mais"}


def test_quem_pode_cobrir_nao_tira_o_ultimo_domingo_de_folga(criar_loja):
    pessoas = [(f"C{n}", "2020-01-01", "", "5") for n in range(1, 3)]
    dados = criar_loja(pessoas=pessoas)
    escala = montar_escala({"C1": "..TTTTT ..TTTTT ..TTTTT ..TTTT.", "C2": CINCO_DOIS})
    assert [c["colaborador"] for c in quem_pode_cobrir(escala, dados, dia(28))] == ["C2"]


def test_quem_pode_cobrir_fora_do_periodo(criar_loja):
    with pytest.raises(ValueError):
        quem_pode_cobrir(montar_escala({"C1": CINCO_DOIS}), criar_loja(), dia(31))
