"""API FastAPI sobre uma cópia temporária de dados/ e de saida/escala.json."""

from __future__ import annotations

import json
import os
import shutil

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from escala.dados import RAIZ  # noqa: E402


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    shutil.copytree(os.path.join(RAIZ, "dados"), tmp_path / "dados")
    shutil.copy(os.path.join(RAIZ, "saida", "escala.json"), tmp_path / "escala.json")
    monkeypatch.setenv("DADOS_DIR", str(tmp_path / "dados"))
    monkeypatch.setenv("ESCALA_ARQUIVO", str(tmp_path / "escala.json"))
    from api.main import app
    return TestClient(app)


def escala(cliente):
    return cliente.get("/api/estado").json()["escala"]


def test_estado_traz_loja_colaboradores_escala_e_pontos(cliente):
    estado = cliente.get("/api/estado").json()
    assert estado["loja"]["id"] == "L004" and len(estado["loja"]["cobertura"]) == 7
    assert len(estado["periodo"]["dias"]) == 28
    sabrina = next(c for c in estado["colaboradores"] if c["id"] == "C0032")
    assert sabrina["indisponivel"] == {f"2027-03-{d}": "atestado médico" for d in (10, 11, 12)}
    bianca = next(c for c in estado["colaboradores"] if c["id"] == "C0031")
    assert bianca["folgas_fixas"] == [5]
    assert estado["pontos"] == []


def test_verificar_mostra_pontos_e_cobertura_sem_salvar(cliente, tmp_path):
    atual = escala(cliente)
    atual["trabalham"]["2027-03-13"] = atual["trabalham"]["2027-03-13"][1:]
    resposta = cliente.post("/api/escala/verificar", json=atual).json()
    assert resposta["cobertura"]["2027-03-13"] == {"presentes": 7, "minimo": 8}
    assert "cobertura_minima" in {p["tipo"] for p in resposta["pontos"]}
    assert cliente.get("/api/estado").json()["pontos"] == []  # nada foi salvo


def test_salvar_grava_o_arquivo(cliente, tmp_path):
    atual = escala(cliente)
    atual["trabalham"]["2027-03-01"] = []
    assert cliente.put("/api/escala", json=atual).status_code == 200
    salvo = json.loads((tmp_path / "escala.json").read_text(encoding="utf-8"))
    assert salvo["trabalham"]["2027-03-01"] == []


def test_escala_invalida_ou_de_outra_loja_da_422(cliente):
    assert cliente.post("/api/escala/verificar", json={"loja": "L004"}).status_code == 422
    outra = dict(escala(cliente), loja="L001")
    assert cliente.post("/api/escala/verificar", json=outra).status_code == 422


def test_quem_pode_cobrir(cliente):
    atual = escala(cliente)
    resposta = cliente.post("/api/escala/cobertura", json={"escala": atual, "data": "2027-03-02"}).json()
    assert all({"colaborador", "efeito", "mensagem"} <= set(c) for c in resposta["candidatos"])
    assert cliente.post("/api/escala/cobertura", json={"escala": atual, "data": "2027-04-01"}).status_code == 422


def test_ocorrencia_recusada_da_422_e_simulacao_nao_grava(cliente, tmp_path):
    recusada = cliente.post("/api/ocorrencias", json={"tipo": "folga-fixa", "colaborador": "C0031", "dia": "dom"})
    assert recusada.status_code == 422 and "limite" in recusada.json()["detail"]
    antes = (tmp_path / "dados" / "afastamentos.csv").read_bytes()
    simulada = cliente.post("/api/ocorrencias", json={"tipo": "afastamento", "colaborador": "C0035",
                                                      "inicio": "2027-03-24", "fim": "2027-03-25", "simular": True,
                                                      })
    assert simulada.status_code == 200 and "SIMULAÇÃO" in simulada.json()["relatorio"]
    assert (tmp_path / "dados" / "afastamentos.csv").read_bytes() == antes


def test_ocorrencia_grava_na_pasta_de_dados(cliente, tmp_path):
    pytest.importorskip("ortools")
    resposta = cliente.post("/api/ocorrencias", json={"tipo": "afastamento", "colaborador": "C0035",
                                                      "inicio": "2027-03-24", "fim": "2027-03-25"})
    assert resposta.status_code == 200 and resposta.json()["codigo"] == 0
    assert "C0035,L004,2027-03-24,2027-03-25" in (tmp_path / "dados" / "afastamentos.csv").read_text(encoding="utf-8")
    assert cliente.get("/api/estado").json()["pontos"] == []  # a escala foi ajustada junto


def test_gerar_com_base_nao_muda_uma_escala_ja_valida(cliente):
    pytest.importorskip("ortools")
    resposta = cliente.post("/api/escala/gerar", json={"base": escala(cliente)}).json()
    assert resposta["completa"] and resposta["alteracoes"] == 0 and resposta["pontos"] == []
