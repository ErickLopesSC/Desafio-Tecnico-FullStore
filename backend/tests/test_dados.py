"""Leitura dos dados e definições do modelo (skill regras-escala, seções 1 e 2)."""

from __future__ import annotations

import json

import pytest

from apoio import dia, escrever_csv
from escala.dados import (DadosInvalidos, EscalaInvalida, carregar_loja, gravar_escala, ler_escala,
                          ler_escala_de_arquivo, ler_escala_de_bytes)
from escala.modelo import Periodo


# ---------------------------------------------------------------- dados reais da L004

@pytest.fixture(scope="module")
def l004():
    return carregar_loja("L004")


def test_l004_tem_os_12_colaboradores_sem_duplicados(l004):
    assert len(l004.colaboradores) == 12
    assert l004.loja.nome == "Aurora Shopping Centro"
    assert l004.loja.abre_domingo is True


def test_l004_cobertura_por_dia_da_semana(l004):
    assert [l004.loja.minimo(dia(n)) for n in range(1, 8)] == [5, 5, 5, 6, 7, 8, 7]


def test_l004_otavio_e_meio_periodo_a_partir_de_22(l004):
    otavio = l004.colaboradores["C0040"]
    assert otavio.carga == 4
    assert otavio.escala_nome == "4x3"
    assert otavio.motivo_indisponivel(dia(21)) == "antes da admissão"
    assert otavio.disponivel(dia(22))


def test_l004_folgas_fixas(l004):
    folgas = {cid: c.folgas_fixas for cid, c in l004.colaboradores.items() if c.folgas_fixas}
    assert folgas == {"C0031": {5}, "C0033": {0}, "C0037": {1}}  # Bianca sáb, Kaique seg, Tatiane ter


def test_l004_atestado_da_sabrina_e_ferias(l004):
    sabrina = l004.colaboradores["C0032"]
    assert [sabrina.disponivel(dia(n)) for n in (9, 10, 11, 12, 13)] == [True, False, False, False, True]
    assert sabrina.motivo_indisponivel(dia(11)) == "atestado médico"
    marcelo = l004.colaboradores["C0035"]
    assert marcelo.motivo_indisponivel(dia(8)) == "férias"
    assert marcelo.motivo_indisponivel(dia(14)) == "férias"
    assert marcelo.disponivel(dia(15))


def test_l004_desligamento_e_o_ultimo_dia_de_trabalho(l004):
    vanessa = l004.colaboradores["C0038"]
    assert vanessa.disponivel(dia(19))
    assert vanessa.motivo_indisponivel(dia(20)) == "depois do desligamento"


def test_l004_admissao_vale_no_proprio_dia(l004):
    paula = l004.colaboradores["C1203"]
    assert paula.motivo_indisponivel(dia(16)) == "antes da admissão"
    assert paula.disponivel(dia(17))


# ---------------------------------------------------------------- leitura tolerante

def _loja_baguncada(pasta: str, com_opcionais: bool = False) -> None:
    escrever_csv(pasta, "lojas.csv", [["loja_id", "nome", "abre_domingo"], ["L999", "Teste", "sim"]], bom=True)
    escrever_csv(pasta, "cobertura_minima.csv",
                 [["loja_id", "seg", "ter", "qua", "qui", "sex", "sab", "dom"], ["L999", 1, 1, 1, 1, 1, 1, 1]])
    escrever_csv(pasta, "colaboradores.csv", [
        ["colaborador_id", "nome", "loja_id", "cargo", "data_admissao", "data_desligamento", "anotacao_do_gerente"],
        [" C1 ", "Ana", "L999", "Vendedora", "17/03/2027", "", ""],
        ["C1", "Ana repetida", "L999", "vendedor", "2020-01-01", "", ""],
        ["C2", "Bia", "L888", "vendedor", "2020-01-01", "", ""],
    ], bom=True)
    if com_opcionais:
        escrever_csv(pasta, "folgas_fixas.csv", [["colaborador_id", "loja_id", "dia_semana"], ["C1", "L999", "Sáb"]])


def test_leitura_tolerante(tmp_path):
    _loja_baguncada(str(tmp_path))
    dados = carregar_loja("L999", str(tmp_path))
    assert list(dados.colaboradores) == ["C1"]  # C2 é de outra loja
    ana = dados.colaboradores["C1"]
    assert ana.nome == "Ana"  # a primeira linha vence
    assert ana.admissao == dia(17)  # DD/MM/AAAA
    assert ana.cargo == "vendedora"
    assert ana.carga == 5  # sem a coluna carga_semanal
    assert ana.folgas_fixas == set() and ana.ausencias == []  # sem os arquivos opcionais


def test_linha_com_colunas_a_mais_ou_a_menos(tmp_path):
    _loja_baguncada(str(tmp_path))
    escrever_csv(str(tmp_path), "colaboradores.csv", [
        ["colaborador_id", "nome", "loja_id", "cargo", "data_admissao", "data_desligamento"],
        ["C1", "Ana", "L999", "vendedor", "2020-01-01", "", "sobrou", "uma vírgula a mais"],
        ["C2", "Bia", "L999", "vendedor", "2020-01-01"],
    ])
    dados = carregar_loja("L999", str(tmp_path))
    assert list(dados.colaboradores) == ["C1", "C2"]
    assert dados.colaboradores["C2"].desligamento is None


def test_dia_da_semana_com_acento_e_maiuscula(tmp_path):
    _loja_baguncada(str(tmp_path), com_opcionais=True)
    assert carregar_loja("L999", str(tmp_path)).colaboradores["C1"].folgas_fixas == {5}


def test_loja_inexistente(tmp_path):
    _loja_baguncada(str(tmp_path))
    with pytest.raises(DadosInvalidos, match="L123"):
        carregar_loja("L123", str(tmp_path))


def test_carga_invalida(criar_loja):
    with pytest.raises(DadosInvalidos, match="carga_semanal"):
        criar_loja(pessoas=[("C1", "2020-01-01", "", "6")])


def test_data_invalida_diz_onde(criar_loja):
    with pytest.raises(DadosInvalidos, match="linha 2"):
        criar_loja(pessoas=[("C1", "2020-13-45", "", "5")])


def test_dia_da_semana_invalido(criar_loja):
    with pytest.raises(DadosInvalidos, match="dia da semana"):
        criar_loja(folgas=[("C1", "feriado")])


def test_loja_sem_domingo_tem_minimo_zero_no_domingo(criar_loja):
    dados = criar_loja(cobertura=(3, 3, 3, 3, 3, 3, 3), abre_domingo="nao")
    assert dados.loja.minimo(dia(6)) == 3
    assert dados.loja.minimo(dia(7)) == 0


def test_prioridade_do_motivo(criar_loja):
    dados = criar_loja(pessoas=[("C1", "2027-03-10", "", "5")], ferias=[("C1", "2027-03-08", "2027-03-12")],
                       afastamentos=[("C1", "2027-03-11", "2027-03-11", "atestado médico")])
    c1 = dados.colaboradores["C1"]
    assert c1.motivo_indisponivel(dia(9)) == "antes da admissão"
    assert c1.motivo_indisponivel(dia(11)) == "férias"  # férias vêm antes do afastamento
    assert c1.motivo_indisponivel(dia(13)) is None


# ---------------------------------------------------------------- período e semanas

def test_semanas_de_um_periodo_que_nao_comeca_na_segunda():
    periodo = Periodo(dia(3), dia(16))  # quarta a terça
    assert [len(s) for s in periodo.semanas()] == [5, 7, 2]
    assert periodo.semanas_inteiras() == [[dia(n) for n in range(8, 15)]]


def test_periodo_do_desafio_tem_4_semanas_inteiras():
    assert len(Periodo(dia(1), dia(28)).semanas_inteiras()) == 4


# ---------------------------------------------------------------- JSON da escala

def test_ler_escala_remove_ids_repetidos_e_aceita_dd_mm_aaaa():
    escala = ler_escala({"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-28",
                         "trabalham": {"2027-03-01": ["C0030", "C0030", "C0031"], "02/03/2027": ["C0032"]}})
    assert escala.ids_no_dia(dia(1)) == ["C0030", "C0031"]
    assert escala.trabalhou("C0032", dia(2))
    assert escala.ids_no_dia(dia(3)) == []


@pytest.mark.parametrize("conteudo, trecho", [
    ([], "objeto"),
    ({"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-28"}, "trabalham"),
    ({"loja": "", "inicio": "2027-03-01", "fim": "2027-03-28", "trabalham": {}}, "loja"),
    ({"loja": "L004", "inicio": "2027-03-28", "fim": "2027-03-01", "trabalham": {}}, "período"),
    ({"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-28", "trabalham": []}, "trabalham"),
    ({"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-28", "trabalham": {"ontem": []}}, "data inválida"),
    ({"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-28", "trabalham": {"2027-03-01": "C1"}}, "lista"),
])
def test_escala_invalida(conteudo, trecho):
    with pytest.raises(EscalaInvalida, match=trecho):
        ler_escala(conteudo)


def test_escala_de_bytes_com_bom_e_json_invalido():
    escala = ler_escala_de_bytes(b'\xef\xbb\xbf{"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-02", '
                                 b'"trabalham": {}}')
    assert escala.periodo == Periodo(dia(1), dia(2))
    with pytest.raises(EscalaInvalida, match="JSON"):
        ler_escala_de_bytes(b"{nada")


def test_gravar_e_ler_a_escala_de_volta(tmp_path):
    escala = ler_escala({"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-03",
                         "trabalham": {"2027-03-02": ["C0031", "C0030"]}})
    caminho = str(tmp_path / "sub" / "escala.json")
    gravar_escala(escala, caminho)
    texto = open(caminho, encoding="utf-8").read()
    assert '"2027-03-02": ["C0030", "C0031"]' in texto  # uma linha por dia
    assert json.loads(texto) == escala.para_json()
    assert ler_escala_de_arquivo(caminho).para_json() == escala.para_json()


def test_para_json_lista_todas_as_datas_do_periodo():
    escala = ler_escala({"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-03",
                         "trabalham": {"2027-03-02": ["C0031", "C0030"]}})
    assert escala.para_json() == {
        "loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-03",
        "trabalham": {"2027-03-01": [], "2027-03-02": ["C0030", "C0031"], "2027-03-03": []},
    }
