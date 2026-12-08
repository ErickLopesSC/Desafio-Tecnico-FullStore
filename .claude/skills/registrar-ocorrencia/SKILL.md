---
name: registrar-ocorrencia
description: Registra uma ocorrência da loja (atestado ou outro afastamento, férias, folga fixa, admissão, desligamento ou mudança de carga 5x2/4x3) nos CSV de dados/, valida os limites do cadastro, mede o impacto na capacidade, diz quem pode cobrir e ajusta saida/escala.json com o mínimo de mudanças. Use quando o Erick (ou o "gerente") contar um fato novo, ou perguntar "e se..." sobre um (com --simular, sem mudar nada).
allowed-tools: Bash(python *)
---

# Registrar uma ocorrência

Quando chega um fato novo (a Sabrina pegou atestado, a Renata pediu demissão, entrou gente nova), o caminho é sempre o
mesmo: gravar nos CSV, conferir os limites, medir a capacidade, ver o que quebrou na escala atual e ajustar com o mínimo
de mudanças. O script `registrar.py` faz tudo isso numa chamada. A semântica das regras é a da skill `regras-escala`.

## Passo 1: entender o pedido

| Ocorrência | Comando (a partir da raiz) | Arquivo |
| --- | --- | --- |
| Atestado ou outro afastamento | `registrar.py afastamento <ID> <início> <fim> [--motivo "atestado médico"]` | `afastamentos.csv` |
| Férias | `registrar.py ferias <ID> <início> <fim>` | `ferias.csv` |
| Folga fixa | `registrar.py folga-fixa <ID> <seg..dom>` | `folgas_fixas.csv` |
| Desligamento | `registrar.py desligamento <ID> <último dia de trabalho>` | `colaboradores.csv` |
| Mudança de carga | `registrar.py carga <ID> <5 ou 4>` | `colaboradores.csv` |
| Admissão | `registrar.py admissao --nome "<nome>" --data <admissão> [--cargo vendedor] [--carga 5] [--id] [--anotacao]` | `colaboradores.csv` |

O caminho completo é `python .claude/skills/registrar-ocorrencia/registrar.py`.

- Os IDs estão em `dados/colaboradores.csv`. Com um ID errado, o script recusa e lista os cadastrados.
- As datas podem ser `AAAA-MM-DD` ou `DD/MM/AAAA`. O script grava sempre em ISO. "Três dias de atestado a partir de 10/03" é de 10 a 12/03, inclusive.
- O desligamento é o **último dia de trabalho**.
- `--remover` desfaz um afastamento, férias, folga fixa ou desligamento já registrado, com os mesmos dados.
- Se faltar algo essencial (quem, quais dias), **pergunte** antes de rodar. Não invente datas.
- Só dados fictícios, como os de `dados/`. Não use nomes de pessoas reais na admissão.

## Passo 2: fato ou hipótese?

- **Fato** ("a Sabrina pegou atestado"): rode sem `--simular`. O script muda o CSV em `dados/` e regrava
  `saida/escala.json` ajustada.
- **Hipótese** ("e se o Rafael faltar no sábado?", "quem cobriria?"): rode com `--simular`. Tudo acontece numa cópia
  temporária de `dados/`, e a escala ajustada vai para a pasta temporária que o script mostra. **Nada no repositório muda.**

Outras opções: `--sem-ajuste` pula o gerador (só registra e diagnostica). `--dados`, `--escala` e `--saida` apontam para outros
arquivos, por exemplo uma cópia de teste.

## Passo 3: ler o relatório

O script recusa (código 2, **nada gravado**) quando o pedido fere o cadastro:

- o ID não é da loja;
- as datas são inválidas ou o início vem depois do fim;
- a ocorrência já está registrada;
- a folga fixa passa do limite (1 para 5x2, 2 para 4x3);
- a carga não é 4 nem 5, ou a nova carga deixaria folgas fixas demais;
- o desligamento cai antes da admissão.

Repasse o motivo. Mudar um limite é decisão do Erick e vai primeiro para a seção 5 da `regras-escala`.

Quando registra, ele imprime 4 partes:

1. **Ocorrência:** a linha gravada e os avisos, por exemplo uma sobreposição com férias ou um desligamento substituído.
2. **Capacidade, antes e depois:** só os dias e semanas que mudaram. `NO LIMITE` (sobra 0) quer dizer que todos os
   disponíveis precisam trabalhar. `IMPOSSÍVEL` (sobra < 0) quer dizer que nenhuma escala cumpre a cobertura daquele dia.
3. **Escala atual com os dados novos:** os pontos de atenção que a ocorrência criou e, para cada dia abaixo do mínimo,
   **quem pode cobrir com uma troca simples** (`quem_pode_cobrir`, um passo só).
4. **Escala ajustada:** o gerador com `--base` refaz a escala mudando o mínimo de células. Ele lista, dia a dia, quem
   entra e quem sai. Essa é a **resposta de quem cobre**, inclusive quando a solução é uma cadeia de trocas que a parte 3
   não enxerga. No fim vêm os pontos de atenção que sobraram, e nenhum quer dizer `[]` no `verificar.cmd`.

Se a parte 4 disser "não consegui rodar o gerador" (código 1), **a ocorrência ficou gravada, mas a escala não foi
ajustada**. Num fato real, o `saida/escala.json` ficou desatualizado em relação aos dados. Resolva a causa mostrada
e rode `python -m gerador --base ../saida/escala.json` a partir de `backend/`.

## Passo 4: responder

Responda em português claro, nesta ordem:
- o que foi gravado;
- o que mudou na capacidade, com destaque para `NO LIMITE` e `IMPOSSÍVEL`;
- quem cobre cada dia afetado e que folga cada pessoa trocou, a partir da parte 4;
- o que ficou pendente.

Se sobrou ponto de atenção, explique que não há escala que cumpra tudo e o que o gerente pode fazer: chamar alguém
de folga fixa, aceitar um dia a menos ou mudar as férias.

Num fato registrado de verdade:
1. Rode `python .claude/skills/validar-contrato/validar_contrato.py tudo`.
2. Proponha **um commit** com o CSV e o `saida/escala.json`, por exemplo "Registrei o atestado de X de 10 a 12/03 e
   ajustei a escala".
3. Se a ocorrência levou a uma decisão de regra, lembre o Erick de anotar no `DECISOES.md`. Esse arquivo é só dele.

## Bom saber

- **Semana parcial:** com uma ausência, a semana da pessoa passa a ter o teto proporcional da `regras-escala`
  (seção 6). Por isso uma ausência que cai em dias de folga ainda pode tirar um dia de trabalho da semana.
  - Exemplo: um atestado de 2 dias deixa 5 dias disponíveis. O teto fica em round(5 × 5/7) = 4.
  - Avise o Erick quando isso acontecer, para ele não estranhar a mudança.
- **O script grava preservando o arquivo:** as outras linhas ficam como estavam, inclusive as aspas e o fim de linha
  (CRLF no checkout do Windows). Só a linha nova vem no formato normalizado.
- **O ajuste precisa do `ortools`,** que fica no `.venv` da raiz. Sem ele, as partes 1 a 3 funcionam, e a parte 4 diz
  como instalar.
