"""API da escala (FastAPI). Serve também o frontend compilado (frontend/dist) na raiz.

Rodar, a partir de backend/:
    ../.venv/Scripts/python -m uvicorn api.main:app --port 8000      (Windows)
e abrir http://localhost:8000

Os CSV de dados/ continuam sendo a fonte única: a API lê os mesmos arquivos que o gerador e o verificar.cmd.
DADOS_DIR e ESCALA_ARQUIVO apontam para outra pasta e outro arquivo (os testes usam isso).
"""

from __future__ import annotations

import datetime as dt
import os
import re
import subprocess
import sys
from typing import List, Optional

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from escala.dados import (RAIZ, DadosInvalidos, EscalaInvalida, carregar_loja, gravar_escala, ler_escala,
                          ler_escala_de_arquivo, pasta_dados)
from escala.modelo import DadosLoja, Escala, Periodo
from escala.regras import presentes, quem_pode_cobrir, verificar

LOJA_PADRAO = "L004"
PERIODO_PADRAO = Periodo(dt.date(2027, 3, 1), dt.date(2027, 3, 28))
REGISTRAR = os.path.join(RAIZ, ".claude", "skills", "registrar-ocorrencia", "registrar.py")
FRONTEND = os.path.join(RAIZ, "frontend", "dist")

app = FastAPI(title="Escala Aurora", description="Escala 5x2 e 4x3 da Rede Aurora")


def arquivo_escala() -> str:
    return os.environ.get("ESCALA_ARQUIVO") or os.path.join(RAIZ, "saida", "escala.json")


def escala_salva() -> Optional[Escala]:
    caminho = arquivo_escala()
    return ler_escala_de_arquivo(caminho) if os.path.exists(caminho) else None


def contexto() -> tuple:
    """(dados da loja, período, escala salva) a partir dos arquivos atuais."""
    try:
        salva = escala_salva()
        loja = salva.loja_id if salva else LOJA_PADRAO
        periodo = salva.periodo if salva else PERIODO_PADRAO
        return carregar_loja(loja), periodo, salva
    except (DadosInvalidos, EscalaInvalida) as erro:
        raise HTTPException(500, f"dados inválidos: {erro}")


def escala_do_corpo(conteudo: dict, dados: DadosLoja) -> Escala:
    try:
        escala = ler_escala(conteudo)
    except EscalaInvalida as erro:
        raise HTTPException(422, str(erro))
    if escala.loja_id != dados.loja.id:
        raise HTTPException(422, f"a escala é da loja {escala.loja_id}, mas os dados são da {dados.loja.id}")
    return escala


def escala_vazia(dados: DadosLoja, periodo: Periodo) -> Escala:
    return Escala(dados.loja.id, periodo, {d: [] for d in periodo.dias()})


# ---------------------------------------------------------------- leitura

@app.get("/api/estado")
def estado() -> dict:
    dados, periodo, salva = contexto()
    escala = salva or escala_vazia(dados, periodo)
    dias = periodo.dias()
    return {
        "loja": {"id": dados.loja.id, "nome": dados.loja.nome, "cobertura": dados.loja.cobertura,
                 "abre_domingo": dados.loja.abre_domingo},
        "periodo": {"inicio": periodo.inicio.isoformat(), "fim": periodo.fim.isoformat(),
                    "dias": [d.isoformat() for d in dias]},
        "colaboradores": [{
            "id": p.id, "nome": p.nome, "cargo": p.cargo, "carga": p.carga, "escala_nome": p.escala_nome,
            "admissao": p.admissao.isoformat(),
            "desligamento": p.desligamento.isoformat() if p.desligamento else None,
            "anotacao": p.anotacao, "folgas_fixas": sorted(p.folgas_fixas),
            "indisponivel": {d.isoformat(): p.motivo_indisponivel(d) for d in dias if not p.disponivel(d)},
        } for p in dados.colaboradores.values()],
        "escala": escala.para_json(),
        "pontos": verificar(escala, dados),
    }


# ---------------------------------------------------------------- escala

@app.post("/api/escala/verificar")
def verificar_escala(conteudo: dict = Body(...)) -> dict:
    dados, _, _ = contexto()
    escala = escala_do_corpo(conteudo, dados)
    cobertura = {d.isoformat(): {"presentes": len(presentes(escala, dados, d)), "minimo": dados.loja.minimo(d)}
                 for d in escala.periodo.dias()}
    return {"pontos": verificar(escala, dados), "cobertura": cobertura}


@app.put("/api/escala")
def salvar_escala(conteudo: dict = Body(...)) -> dict:
    dados, _, _ = contexto()
    escala = escala_do_corpo(conteudo, dados)
    gravar_escala(escala, arquivo_escala())
    return {"pontos": verificar(escala, dados)}


class PedidoGerar(BaseModel):
    base: Optional[dict] = None


@app.post("/api/escala/gerar")
def gerar_escala(pedido: PedidoGerar) -> dict:
    try:
        from gerador import gerar
    except ImportError:
        raise HTTPException(503, "o gerador precisa do ortools: pip install -r backend/requirements.txt")
    dados, periodo, _ = contexto()
    base = escala_do_corpo(pedido.base, dados) if pedido.base else None
    resultado = gerar(dados, base.periodo if base else periodo, base=base)
    return {"escala": resultado.escala.para_json(), "resumo": resultado.resumo, "completa": resultado.completa,
            "alteracoes": resultado.alteracoes, "pontos": resultado.pontos}


class PedidoCobertura(BaseModel):
    escala: dict
    data: str


@app.post("/api/escala/cobertura")
def cobertura(pedido: PedidoCobertura) -> dict:
    dados, _, _ = contexto()
    escala = escala_do_corpo(pedido.escala, dados)
    try:
        dia = dt.date.fromisoformat(pedido.data)
        return {"candidatos": quem_pode_cobrir(escala, dados, dia)}
    except ValueError as erro:
        raise HTTPException(422, str(erro))


# ---------------------------------------------------------------- ocorrências (skill registrar-ocorrencia)

class Ocorrencia(BaseModel):
    tipo: str
    colaborador: Optional[str] = None
    inicio: Optional[str] = None
    fim: Optional[str] = None
    motivo: Optional[str] = None
    dia: Optional[str] = None
    data: Optional[str] = None
    valor: Optional[int] = None
    nome: Optional[str] = None
    cargo: Optional[str] = None
    remover: bool = False
    simular: bool = False


def argumentos(o: Ocorrencia) -> List[str]:
    def exigir(*campos: str) -> List[str]:
        faltando = [c for c in campos if getattr(o, c) in (None, "")]
        if faltando:
            raise HTTPException(422, "faltam os campos: " + ", ".join(faltando))
        return [str(getattr(o, c)) for c in campos]

    if o.tipo in ("afastamento", "ferias"):
        args = [o.tipo, *exigir("colaborador", "inicio", "fim")]
        if o.tipo == "afastamento" and o.motivo:
            args += ["--motivo", o.motivo]
    elif o.tipo == "folga-fixa":
        args = [o.tipo, *exigir("colaborador", "dia")]
    elif o.tipo == "desligamento":
        args = [o.tipo, *exigir("colaborador")] + ([] if o.remover else exigir("data"))
    elif o.tipo == "carga":
        args = [o.tipo, *exigir("colaborador", "valor")]
    elif o.tipo == "admissao":
        args = [o.tipo, "--nome", *exigir("nome"), "--data", *exigir("data"), "--carga", str(o.valor or 5)]
        if o.cargo:
            args += ["--cargo", o.cargo]
    else:
        raise HTTPException(422, f"tipo de ocorrência desconhecido: {o.tipo}")
    if o.remover and o.tipo in ("afastamento", "ferias", "folga-fixa", "desligamento"):
        args.append("--remover")
    if o.simular:
        args.append("--simular")
    return args


@app.post("/api/ocorrencias")
def registrar(ocorrencia: Ocorrencia) -> dict:
    cmd = [sys.executable, REGISTRAR, *argumentos(ocorrencia), "--dados", os.path.abspath(pasta_dados()),
           "--escala", os.path.abspath(arquivo_escala())]
    proc = subprocess.run(cmd, capture_output=True, timeout=300,
                          env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    relatorio = proc.stdout.decode("utf-8", "replace").strip()
    erro = proc.stderr.decode("utf-8", "replace").strip()
    if proc.returncode == 2:
        raise HTTPException(422, erro.replace("registrar: ", "", 1) or "pedido recusado")
    return {"relatorio": relatorio + (f"\n\n{erro}" if erro else ""), "codigo": proc.returncode,
            "simulacao": simulacao(relatorio) if ocorrencia.simular and proc.returncode == 0 else None}


def simulacao(relatorio: str) -> Optional[dict]:
    """A escala simulada, para a tela mostrar na grade: o registrar.py diz onde gravou a cópia dos dados e a escala."""
    pasta = re.search(r"Cópia dos dados em (.+)", relatorio)
    gravada = re.search(r"gravada em (.+)", relatorio)
    if not pasta or not gravada:
        return None
    escala = ler_escala_de_arquivo(gravada.group(1).strip())
    dados = carregar_loja(escala.loja_id, pasta.group(1).strip())
    dias = escala.periodo.dias()
    return {
        "colaboradores": [{
            "id": p.id, "nome": p.nome, "cargo": p.cargo, "carga": p.carga, "escala_nome": p.escala_nome,
            "admissao": p.admissao.isoformat(),
            "desligamento": p.desligamento.isoformat() if p.desligamento else None,
            "anotacao": p.anotacao, "folgas_fixas": sorted(p.folgas_fixas),
            "indisponivel": {d.isoformat(): p.motivo_indisponivel(d) for d in dias if not p.disponivel(d)},
        } for p in dados.colaboradores.values()],
        "escala": escala.para_json(),
        "pontos": verificar(escala, dados),
        "cobertura": {d.isoformat(): {"presentes": len(presentes(escala, dados, d)), "minimo": dados.loja.minimo(d)}
                      for d in dias},
    }


# ---------------------------------------------------------------- frontend compilado

if os.path.isdir(os.path.join(FRONTEND, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND, "assets")), name="assets")
if os.path.isdir(FRONTEND):
    @app.get("/", include_in_schema=False)
    def pagina() -> FileResponse:
        return FileResponse(os.path.join(FRONTEND, "index.html"))
