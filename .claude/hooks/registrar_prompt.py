#!/usr/bin/env python3
"""Registra o uso do Claude Code dentro do repositório, para ir junto nos commits.

O Claude Code roda este script a cada mensagem (evento UserPromptSubmit) e ao fim de cada
resposta (evento Stop), passando um JSON na entrada padrão. O script:

1. copia a conversa completa da sessão para prompts/conversas/<sessão>.jsonl;
2. na mensagem do participante, acrescenta o prompt ao arquivo Markdown do dia em prompts/claude-code/.

Ele nunca bloqueia nem altera a mensagem: qualquer erro é ignorado, e nada é
impresso, porque o que um hook de UserPromptSubmit imprime vira contexto para a IA.
"""

import datetime
import json
import os
import shutil
import sys


def main():
    dados = json.load(sys.stdin)
    raiz = os.environ.get("CLAUDE_PROJECT_DIR") or dados.get("cwd") or os.getcwd()
    sessao = dados.get("session_id") or "sessao"

    # 1. Conversa completa da sessão
    transcricao = dados.get("transcript_path")
    if transcricao and os.path.isfile(transcricao):
        pasta = os.path.join(raiz, "prompts", "conversas")
        os.makedirs(pasta, exist_ok=True)
        shutil.copyfile(transcricao, os.path.join(pasta, f"{sessao}.jsonl"))

    # 2. O prompt, legível, no arquivo do dia
    prompt = (dados.get("prompt") or "").strip()
    if not prompt:
        return
    agora = datetime.datetime.now().astimezone()
    pasta = os.path.join(raiz, "prompts", "claude-code")
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, f"{agora:%Y-%m-%d}.md")
    novo = not os.path.exists(caminho)
    with open(caminho, "a", encoding="utf-8") as arquivo:
        if novo:
            arquivo.write(f"# Prompts de {agora:%d/%m/%Y}\n")
        arquivo.write(f"\n## {agora:%H:%M:%S} · sessão {sessao[:8]}\n\n````text\n{prompt}\n````\n")


try:
    main()
except Exception:
    pass
sys.exit(0)
