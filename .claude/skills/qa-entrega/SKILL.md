---
name: qa-entrega
description: QA antes da entrega. Roda os testes, o gerador contra a escala entregue, o verificar.cmd, a validar-contrato, os builds do frontend e do Docker, confere o git, segredos, o README, o DECISOES.md e o FERRAMENTAS.md, e devolve uma tabela de OK, AVISO e FALHA sem alterar nada. Só roda quando o Erick digita /qa-entrega, antes do /terminar.
disable-model-invocation: true
allowed-tools: Bash(python *) Bash(git status *) Bash(git log *) Bash(git diff *) Read Grep Glob
---

# QA antes da entrega

O Erick digitou `/qa-entrega`. O objetivo é dizer, com evidência, se o repositório está pronto para o `/terminar`.
**Não altere nenhum arquivo e não faça commit.** Se algo falhar, relate na tabela e sugira a correção no fim. Quem
decide corrigir é o Erick, e a correção vira um commit novo, fora desta skill.

## Passo 1: checagens automáticas

Rode a partir da raiz do repositório:

```bash
python .claude/skills/qa-entrega/qa.py
```

Use `--rapido` só se o Erick pedir: ele pula os builds do frontend e do Docker. O script leva cerca de 1 minuto sem
os builds e não grava nada versionado (a escala de comparação vai para uma pasta temporária, e o build do frontend
escreve em `frontend/dist`, ignorado pelo git). O código de saída é 1 se houver alguma FALHA.

| Checagem | O que confere | FALHA quando |
| --- | --- | --- |
| Arquivos da entrega | `verificar.cmd`, `saida/escala.json`, `README.md`, `DECISOES.md` e `FERRAMENTAS.md` existem | falta algum |
| Testes (pytest) | `backend/tests` com o Python do `.venv`. Testes pulados (sem `ortools`) viram AVISO | algum teste falha |
| `verificar.cmd saida\escala.json` | roda como a banca roda e espera `[]` | código ≠ 0, saída que não é JSON ou algum ponto de atenção |
| Contrato | a skill `validar-contrato` no modo `tudo` (seções 1 e 2 do `CONTRATO.md`) | algum `ERRO` |
| Escala entregue x dados atuais | gera de novo com `python -m gerador` e compara com `saida/escala.json` | nunca: a diferença é AVISO, porque pode ser um ajuste manual do gerente |
| Build do frontend | `npm run build` em `frontend/` (roda `npm ci` antes, se faltar `node_modules`) | erro de build ou de tipo |
| Build do Docker | `docker compose build`. Fica PULADO se o Docker não estiver rodando | erro de build |
| Git | arquivos sem commit, commits não enviados, branch sem upstream ou atrás do remoto | nunca: é AVISO, porque o `/terminar` faz o commit e o push (mas atrás do remoto o push falha: traga antes com `git pull`) |
| Segredos | `.env`, chaves e credenciais entre os arquivos que iriam para o git | achou algum |
| `DECISOES.md` | seções que ainda só têm o comentário-guia | nunca: é AVISO, porque o arquivo é do Erick |
| `FERRAMENTAS.md` | campos "Por que escolhi" vazios e ferramentas ainda "Planejadas" no resumo (menos o `terminar`) | nunca: é AVISO |

## Passo 2: checagens de leitura (você faz)

1. **README.** Leia o `README.md` inteiro, como alguém que nunca viu o projeto. Para cada passo:
   - o comando existe e é o que o projeto usa de fato (compare com `verificar.cmd`, `backend/requirements.txt`,
     `frontend/package.json`, `Dockerfile`, `docker-compose.yml` e `python -m gerador --help`);
   - os arquivos, pastas, portas e URLs citados existem e batem com a configuração;
   - os pré-requisitos (versões do Python, do Node e do Docker) estão escritos;
   - dá para usar a aplicação só lendo o README, como o Erick pediu.

   Cada passo errado ou faltando é uma FALHA, com a linha do README.
2. **Prompts.** `git status --short prompts/`: arquivos novos ou modificados ali são esperados. O `/terminar` os
   inclui. Só é FALHA se algum arquivo de `prompts/` aparecer como apagado (`D`).
3. **Pontos que o script não vê.** Confira com `git status --short` se há arquivo grande, temporário ou gerado que não
   deveria ir para o git (`node_modules`, `dist`, `.venv`, `__pycache__`, `.pytest_cache`). Se houver, é FALHA, e a
   correção é o `.gitignore`.

## Passo 3: resposta

Responda com **uma tabela só**, juntando as linhas do script e as do passo 2:

| Checagem | Situação | Detalhe |
| --- | --- | --- |

Depois da tabela:
- Se houver FALHA, diga em uma linha cada como corrigir. Não corrija.
- Lembre o Erick do que é dele: as seções vazias do `DECISOES.md` e os "Por que escolhi" do `FERRAMENTAS.md`.
- Termine com uma destas frases:
  - "Pronto para o /terminar." (nenhuma FALHA)
  - "Ainda não: corrija as falhas acima e rode /qa-entrega de novo."
