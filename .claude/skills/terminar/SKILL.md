---
name: terminar
description: Encerra a prova. Faz o commit final de tudo, envia para o GitHub e confere se chegou. Só roda quando o próprio candidato digita /terminar.
disable-model-invocation: true
allowed-tools: Bash(git status *) Bash(git add *) Bash(git commit *) Bash(git push *) Bash(git rev-parse *) Bash(git ls-remote *) Bash(git branch *) Bash(git config *)
---

# Terminar a prova

O candidato digitou `/terminar`. Garanta que tudo o que está na pasta do repositório chegou ao GitHub. Siga os passos
na ordem.

1. Se você iniciou servidores, watchers ou outros processos em segundo plano nesta sessão, pare todos eles.
2. Na raiz do repositório, rode `git add -A` e depois `git commit -m "Encerra a prova"`.
   - Se não houver nada para commitar, siga para o passo 3.
   - Se o commit falhar por falta de nome ou e-mail no git, pergunte ao candidato o nome e o e-mail do GitHub dele,
     configure só neste repositório (`git config user.name` e `git config user.email`) e tente de novo.
3. Rode `git push -u origin <branch atual>`.
4. Confira que o GitHub recebeu o último commit: o resultado de `git rev-parse HEAD` precisa ser igual ao de
   `git ls-remote origin refs/heads/<branch atual>`.
5. Responda ao candidato com uma destas mensagens:
   - "Tudo enviado. Último commit no GitHub: <os 7 primeiros caracteres do commit>."
   - "ERRO: <o que falhou>. Levante a mão e chame um avaliador."

Regras:

- Não altere nenhum arquivo. O que estiver na pasta é o que vai para o GitHub.
- Não tente consertar o git: nada de `push --force`, `--amend`, `reset`, `rebase` ou apagar arquivos.
