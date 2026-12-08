#!/usr/bin/env python3
"""QA antes da entrega: roda as checagens automatizáveis e imprime uma tabela de OK, AVISO, FALHA ou PULADO.

Uso, a partir da raiz do repositório:
    python .claude/skills/qa-entrega/qa.py            # tudo
    python .claude/skills/qa-entrega/qa.py --rapido   # sem build do frontend e do Docker

Não altera nenhum arquivo versionado: a escala de comparação é gerada numa pasta temporária, e o build do frontend
escreve só em frontend/dist (ignorado pelo git). O código de saída é 1 se alguma checagem der FALHA.
Só biblioteca padrão, compatível com Python 3.9+.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import List, Optional, Tuple

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
BACKEND = os.path.join(RAIZ, "backend")
ESCALA = os.path.join("saida", "escala.json")

Resultado = Tuple[str, str, str]  # (checagem, situação, detalhe)


def ambiente() -> dict:
    # Como num terminal comum: o cmd acha comandos na pasta atual (o shell do Claude Code desliga isso)
    env = {k: v for k, v in os.environ.items() if k.lower() != "nodefaultcurrentdirectoryinexepath"}
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def rodar(cmd: List[str], cwd: str = RAIZ, timeout: int = 600, env: Optional[dict] = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout, env=env or ambiente())


def texto(proc: subprocess.CompletedProcess) -> str:
    return (proc.stdout + proc.stderr).decode("utf-8", "replace").strip()


def python_do_projeto() -> str:
    """O Python do .venv (com ortools e pytest), se existir; senão o que roda este script."""
    for caminho in (os.path.join(RAIZ, ".venv", "Scripts", "python.exe"), os.path.join(RAIZ, ".venv", "bin", "python")):
        if os.path.exists(caminho):
            return caminho
    return sys.executable


# ---------------------------------------------------------------- checagens

def arquivos_da_entrega() -> Resultado:
    faltando = [a for a in ("verificar.cmd", ESCALA, "README.md", "DECISOES.md", "FERRAMENTAS.md")
                if not os.path.exists(os.path.join(RAIZ, a))]
    if faltando:
        return ("Arquivos da entrega", "FALHA", "faltam: " + ", ".join(faltando))
    return ("Arquivos da entrega", "OK", "verificar.cmd, saida/escala.json, README, DECISOES e FERRAMENTAS existem")


def testes() -> Resultado:
    proc = rodar([python_do_projeto(), "-m", "pytest", "backend/tests", "-p", "no:cacheprovider"], timeout=900)
    resumos = [l for l in texto(proc).splitlines() if re.search(r"\d+ (passed|failed|error|skipped)", l)]
    ultima = resumos[-1].strip("= ") if resumos else (texto(proc).splitlines() or ["sem saída"])[-1]
    if proc.returncode != 0:
        return ("Testes (pytest)", "FALHA", ultima)
    if "skipped" in ultima:
        return ("Testes (pytest)", "AVISO", f"{ultima} (instale backend/requirements.txt no .venv)")
    return ("Testes (pytest)", "OK", ultima)


def verificar_escala() -> Resultado:
    proc = rodar(["cmd", "/c", "verificar.cmd", ESCALA]) if os.name == "nt" else None
    if proc is None:
        return ("verificar.cmd saida\\escala.json", "PULADO", "só roda no Windows")
    if proc.returncode != 0:
        return ("verificar.cmd saida\\escala.json", "FALHA", f"código {proc.returncode}: {texto(proc)[:200]}")
    try:
        pontos = json.loads(proc.stdout.decode("utf-8"))
    except ValueError:
        return ("verificar.cmd saida\\escala.json", "FALHA", "a saída não é só um JSON")
    if pontos:
        tipos = sorted({p.get("tipo", "?") for p in pontos})
        return ("verificar.cmd saida\\escala.json", "FALHA", f"{len(pontos)} ponto(s) de atenção: {', '.join(tipos)}")
    return ("verificar.cmd saida\\escala.json", "OK", "imprime [] (nenhum ponto de atenção)")


def contrato() -> Resultado:
    script = os.path.join(RAIZ, ".claude", "skills", "validar-contrato", "validar_contrato.py")
    proc = rodar([sys.executable, script, "tudo"])
    linhas = texto(proc).splitlines()
    resumo = linhas[-1] if linhas else "sem saída"
    if proc.returncode != 0:
        erros = [l.strip() for l in linhas if l.startswith("ERRO")]
        return ("Contrato (skill validar-contrato)", "FALHA", "; ".join(erros)[:300] or resumo)
    sem_aviso = re.search(r"(?<!\d)0 aviso", resumo)  # "10 aviso(s)" não conta como zero
    return ("Contrato (skill validar-contrato)", "OK" if sem_aviso else "AVISO", resumo)


def escala_atualizada() -> Resultado:
    nome = "Escala entregue x dados atuais"
    with tempfile.TemporaryDirectory() as pasta:
        nova = os.path.join(pasta, "escala.json")
        env = ambiente()
        env["PYTHONPATH"] = BACKEND
        proc = rodar([python_do_projeto(), "-m", "gerador", "--saida", nova], cwd=BACKEND, timeout=120, env=env)
        if proc.returncode == 2 or not os.path.exists(nova):
            return (nome, "PULADO", f"o gerador não rodou (ortools instalado no .venv?): {texto(proc)[:150]}")
        with open(nova, encoding="utf-8") as a, open(os.path.join(RAIZ, ESCALA), encoding="utf-8") as b:
            iguais = json.load(a) == json.load(b)
    if iguais:
        return (nome, "OK", "o gerador produz exatamente a escala entregue")
    return (nome, "AVISO", "a escala entregue difere da que o gerador produz hoje: ajuste manual do gerente ou "
                           "dados mudaram depois da geração. Confirme que é intencional")


def frontend() -> Resultado:
    if not os.path.exists(os.path.join(RAIZ, "frontend", "package.json")):
        return ("Build do frontend", "PULADO", "frontend/ ainda não existe")
    npm = shutil.which("npm")
    if not npm:
        return ("Build do frontend", "FALHA", "npm não encontrado")
    cwd = os.path.join(RAIZ, "frontend")
    if not os.path.isdir(os.path.join(cwd, "node_modules")):
        proc = rodar([npm, "ci"], cwd=cwd, timeout=900)
        if proc.returncode != 0:
            return ("Build do frontend", "FALHA", f"npm ci: {texto(proc)[-200:]}")
    proc = rodar([npm, "run", "build"], cwd=cwd, timeout=900)
    if proc.returncode != 0:
        return ("Build do frontend", "FALHA", texto(proc)[-300:])
    return ("Build do frontend", "OK", "npm run build sem erros (tipos incluídos)")


def docker() -> Resultado:
    if not os.path.exists(os.path.join(RAIZ, "docker-compose.yml")):
        return ("Build do Docker", "PULADO", "docker-compose.yml ainda não existe")
    exe = shutil.which("docker")
    if not exe or rodar([exe, "info"], timeout=60).returncode != 0:
        return ("Build do Docker", "PULADO", "Docker não instalado ou não está rodando")
    proc = rodar([exe, "compose", "build"], timeout=1800)
    if proc.returncode != 0:
        return ("Build do Docker", "FALHA", texto(proc)[-300:])
    return ("Build do Docker", "OK", "docker compose build sem erros")


def git() -> Resultado:
    proc = rodar(["git", "status", "--porcelain"])
    pendentes = [l[3:] for l in proc.stdout.decode("utf-8", "replace").splitlines() if l.strip()]
    detalhes = []
    if pendentes:
        detalhes.append(f"{len(pendentes)} arquivo(s) sem commit: {', '.join(pendentes[:6])}"
                        + (" ..." if len(pendentes) > 6 else ""))
    # Compara com o remoto de verdade: sem upstream, ou atrás dele, não dá para dizer "enviado"
    contagem = rodar(["git", "rev-list", "--left-right", "--count", "@{u}...HEAD"])
    if contagem.returncode != 0:
        detalhes.append("a branch não tem upstream no GitHub (o /terminar faz o push com -u)")
    else:
        atras, adiante = (int(n) for n in contagem.stdout.decode().split())
        if adiante:
            detalhes.append(f"{adiante} commit(s) ainda não enviados (o /terminar envia)")
        if atras:
            detalhes.append(f"{atras} commit(s) do remoto que não estão aqui: o push do /terminar vai falhar. "
                            "Traga com git pull antes")
    return ("Git", "AVISO" if detalhes else "OK", "; ".join(detalhes) or "tudo commitado e enviado")


SUSPEITOS = re.compile(r"(^|/)(\.env(\..*)?|.*\.(pem|key|p12|pfx)|id_(rsa|ed25519)|credentials.*\.json|secrets?\..*)$", re.I)


def segredos() -> Resultado:
    proc = rodar(["git", "ls-files", "--cached", "--others", "--exclude-standard"])
    achados = [a for a in proc.stdout.decode("utf-8", "replace").splitlines()
               if SUSPEITOS.search(a) and not a.endswith(".env.example")]
    if achados:
        return ("Segredos", "FALHA", "arquivos que parecem segredo e iriam para o git: " + ", ".join(achados))
    return ("Segredos", "OK", "nenhum .env, chave ou credencial entre os arquivos versionáveis")


def decisoes() -> Resultado:
    caminho = os.path.join(RAIZ, "DECISOES.md")
    if not os.path.exists(caminho):
        return ("DECISOES.md (do Erick)", "FALHA", "o arquivo não existe")
    with open(caminho, encoding="utf-8") as arquivo:
        conteudo = arquivo.read()
    vazias = []
    for bloco in re.split(r"\n(?=## )", conteudo)[1:]:
        titulo, _, corpo = bloco.partition("\n")
        if not re.sub(r"<!--.*?-->", "", corpo, flags=re.S).strip():  # só o comentário-guia do modelo
            vazias.append(titulo[3:].strip())
    if vazias:
        return ("DECISOES.md (do Erick)", "AVISO", "seções ainda vazias: " + ", ".join(vazias))
    return ("DECISOES.md (do Erick)", "OK", "todas as seções têm texto")


def ferramentas() -> Resultado:
    caminho = os.path.join(RAIZ, "FERRAMENTAS.md")
    if not os.path.exists(caminho):
        return ("FERRAMENTAS.md", "FALHA", "o arquivo não existe")
    with open(caminho, encoding="utf-8") as arquivo:
        conteudo = arquivo.read()
    sem_justificativa = []
    for bloco in re.split(r"\n(?=### )", conteudo)[1:]:
        titulo, _, corpo = bloco.partition("\n")
        corpo = re.sub(r"<!--.*?-->", "", corpo, flags=re.S)
        trecho = corpo.split("**Por que escolhi:**", 1)
        if len(trecho) == 2 and not trecho[1].split("\n---")[0].strip():
            sem_justificativa.append(titulo.strip("# `"))
    # O terminar roda depois do QA, então é normal ele ainda estar como planejado
    planejadas = [n for n in re.findall(r"\| \[`([^`]+)`\][^\n]*\| Planejad", conteudo) if n != "terminar"]
    detalhes = []
    if sem_justificativa:
        detalhes.append("sem justificativa: " + ", ".join(sem_justificativa))
    if planejadas:
        detalhes.append("ainda como planejadas no resumo: " + ", ".join(planejadas))
    return ("FERRAMENTAS.md", "AVISO" if detalhes else "OK", "; ".join(detalhes) or "todas com justificativa e situação")


def main(argv: Optional[List[str]] = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="QA antes da entrega.")
    parser.add_argument("--rapido", action="store_true", help="pula o build do frontend e do Docker")
    args = parser.parse_args(argv)

    checagens = [arquivos_da_entrega, testes, verificar_escala, contrato, escala_atualizada]
    if not args.rapido:
        checagens += [frontend, docker]
    checagens += [git, segredos, decisoes, ferramentas]

    resultados = []
    for checagem in checagens:
        try:
            resultados.append(checagem())
        except Exception as erro:  # uma checagem quebrada não derruba as outras
            resultados.append((checagem.__name__, "FALHA", f"erro ao checar: {erro!r}"))
        print(f"... {resultados[-1][0]}: {resultados[-1][1]}", flush=True)

    print("\n| Checagem | Situação | Detalhe |\n| --- | --- | --- |")
    for nome, situacao, detalhe in resultados:
        print(f"| {nome} | {situacao} | {detalhe.replace('|', '/')} |")
    falhas = sum(1 for _, s, _ in resultados if s == "FALHA")
    print(f"\n{falhas} falha(s), {sum(1 for _, s, _ in resultados if s == 'AVISO')} aviso(s).")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
