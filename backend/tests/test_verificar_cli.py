"""O verificar.cmd e a linha de comando python -m escala.verificar, de ponta a ponta (CONTRATO.md, seção 2)."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from apoio import CINCO_DOIS, montar_escala

BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RAIZ = os.path.dirname(BACKEND)

so_windows = pytest.mark.skipif(os.name != "nt", reason="o verificar.cmd só roda no Windows")


def ambiente(**extra: str) -> dict:
    """Ambiente de um terminal comum: o cmd acha comandos na pasta atual (como no terminal da banca)."""
    env = {k: v for k, v in os.environ.items() if k.lower() != "nodefaultcurrentdirectoryinexepath"}
    env["PYTHONPATH"] = BACKEND
    env["PYTHONIOENCODING"] = "utf-8"  # o stderr sai em UTF-8 mesmo sem PYTHONUTF8 na máquina
    env.update(extra)
    return env


def gravar(tmp_path, nome: str, conteudo) -> str:
    caminho = tmp_path / nome
    caminho.write_text(conteudo if isinstance(conteudo, str) else json.dumps(conteudo), encoding="utf-8")
    return str(caminho)


def python_m(*args: str, entrada: bytes = b"", **env: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "escala.verificar", *args], input=entrada,
                          capture_output=True, env=ambiente(**env), cwd=RAIZ)


def verificar_cmd(*args: str, **env: str) -> subprocess.CompletedProcess:
    return subprocess.run(["cmd", "/c", "verificar.cmd", *args], capture_output=True, env=ambiente(**env), cwd=RAIZ)


@pytest.fixture
def loja_ok(criar_loja, tmp_path):
    """Loja L999 com uma pessoa 5x2 e a escala dela sem problemas: devolve (pasta de dados, arquivo da escala)."""
    criar_loja()
    escala = montar_escala({"C1": CINCO_DOIS}).para_json()
    return str(tmp_path), gravar(tmp_path, "escala.json", escala)


# ---------------------------------------------------------------- python -m escala.verificar

def test_escala_sem_problemas_imprime_lista_vazia(loja_ok):
    dados, arquivo = loja_ok
    proc = python_m(arquivo, DADOS_DIR=dados)
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout) == []
    assert proc.stderr == b""


def test_le_da_entrada_padrao(loja_ok):
    dados, arquivo = loja_ok
    with open(arquivo, "rb") as f:
        proc = python_m("-", entrada=f.read(), DADOS_DIR=dados)
    assert proc.returncode == 0 and json.loads(proc.stdout) == []


def test_saida_e_ascii_e_tem_os_campos_do_contrato(criar_loja, tmp_path):
    criar_loja(folgas=[("C1", "sab")])
    arquivo = gravar(tmp_path, "escala.json", montar_escala({"C1": "TTTTTT."}).para_json())
    proc = python_m(arquivo, DADOS_DIR=str(tmp_path))
    proc.stdout.decode("ascii")  # acentos das mensagens saem como \uXXXX
    pontos = json.loads(proc.stdout)
    assert {"tipo", "data", "colaborador"} <= set(pontos[0])
    assert {p["tipo"] for p in pontos} >= {"folga_fixa", "dias_seguidos"}


@pytest.mark.parametrize("conteudo, trecho", [
    (None, "não consegui ler"),
    ("{isto não é json", "JSON"),
    ({"loja": "L999", "inicio": "2027-03-01"}, "faltam"),
    ({"loja": "L123", "inicio": "2027-03-01", "fim": "2027-03-28", "trabalham": {}}, "L123"),
])
def test_entrada_invalida_vai_para_o_stderr_com_codigo_2(loja_ok, tmp_path, conteudo, trecho):
    dados, _ = loja_ok
    arquivo = str(tmp_path / "nao_existe.json") if conteudo is None else gravar(tmp_path, "ruim.json", conteudo)
    proc = python_m(arquivo, DADOS_DIR=dados)
    assert proc.returncode == 2
    assert proc.stdout == b""
    assert trecho in proc.stderr.decode("utf-8", "replace")


def test_sem_argumento(loja_ok):
    proc = python_m()
    assert proc.returncode == 2 and proc.stdout == b"" and b"uso" in proc.stderr


# ---------------------------------------------------------------- verificar.cmd

@so_windows
def test_verificar_cmd_com_caminho_relativo_a_raiz(loja_ok):
    dados, arquivo = loja_ok
    proc = verificar_cmd(os.path.relpath(arquivo, RAIZ), DADOS_DIR=dados)
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout) == []


@so_windows
def test_verificar_cmd_com_os_dados_reais_da_l004(tmp_path):
    escala = {"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-28",
              "trabalham": {"2027-03-06": ["C0031", "C0032"]}}
    proc = verificar_cmd(gravar(tmp_path, "escala.json", escala))
    assert proc.returncode == 0, proc.stderr
    tipos = {p["tipo"] for p in json.loads(proc.stdout)}
    assert {"folgas_semana", "cobertura_minima", "folga_fixa"} <= tipos


@so_windows
def test_verificar_cmd_entrada_invalida(tmp_path):
    proc = verificar_cmd(str(tmp_path / "nao_existe.json"))
    assert proc.returncode == 2 and proc.stdout == b""
