# Ferramentas: skills e plugins

> Regra do desafio: "Para cada skill ou plugin usado, é necessário justificar o uso e deixar anotado qual foi utilizado
> e o porquê da escolha."

O registro abaixo (tipo, origem, o que faz e onde foi usado) é mantido junto com os commits. O campo
**"Por que escolhi"** é do Erick, escrito com as palavras dele.

## Resumo

| Ferramenta | Tipo | Origem | Situação |
| --- | --- | --- | --- |
| [`regras-escala`](#regras-escala) | Skill | Criada neste projeto | Em uso |
| [`validar-contrato`](#validar-contrato) | Skill | Criada neste projeto | Em uso |
| [`qa-entrega`](#qa-entrega) | Skill | Criada neste projeto | Planejada (Fase 2) |
| [`registrar-ocorrencia`](#registrar-ocorrencia) | Skill | Criada neste projeto | Planejada (Fase 2) |
| [`feature-dev`](#feature-dev) | Plugin | Diretório de plugins da Anthropic | Em uso (`code-reviewer` na Fase 1) |
| [`frontend-design`](#frontend-design) | Plugin | Diretório de plugins da Anthropic | Instalado, ainda não usado |
| [`typescript-lsp`](#typescript-lsp) | Plugin | Plugins oficiais do Claude Code | Instalado, ainda não usado |
| [`terminar`](#terminar) | Skill | Modelo do desafio | Planejada (encerramento) |

Os três plugins foram instalados em 07/12/2026 no **escopo de usuário** (`~/.claude/settings.json`), e não no repositório.
Por isso este arquivo é o único registro deles no projeto.

---

## Skills criadas neste projeto

Ficam em `.claude/skills/<nome>/`. Os scripts usam só a biblioteca padrão do Python.

### `regras-escala`

- **O que faz:** é a referência única de como as regras da escala são interpretadas. Isso inclui as regras 1 a 6, os tipos extras, a semana parcial, quem conta na cobertura e as decisões já tomadas. Mostra como cada regra vira restrição no gerador. Traz o script `capacidade.py`, que compara a cobertura mínima com a capacidade da equipe por dia e por semana.
- **Criada em:** 07/12/2026, no commit `628e98d`.
- **Onde foi usada:**
  - 07/12/2026: o `capacidade.py` confirmou a semana 2 no limite (43 exigidos, 43 de capacidade) e os sábados 13 e 20 sem sobra.
  - 07/12/2026, Fase 1: carregada antes de escrever o núcleo. O modelo, a leitura dos dados, as regras e os testes seguem as seções 1 a 3, 7 e 9 da skill (commits `b10e9d8` e `5e4a7a0`).
  - Os testes mostraram que a seção 7 (quem pode cobrir) não considerava a troca de folga ao contar os dias seguidos. A skill foi corrigida no mesmo commit do código (`5e4a7a0`).
  - A usar na Fase 2: o gerador segue a seção 6.
- **Alternativas que existiam:**
  - Deixar as regras só no código e nos comentários.
  - Confiar na conversa com a IA, que se perde ao trocar de sessão ou de máquina.
- **Por que escolhi:**

  Escolhi criar essa skill para executar com mais eficiência as regras necessárias para gerir a escala e seus problemas. Ela serve justamente para por em pratica as regras necessárias.

### `validar-contrato`

- **O que faz:** o script `validar_contrato.py` confere as duas entregas que a banca corrige automaticamente:
  - o formato do `saida/escala.json` (seção 1 do `CONTRATO.md`);
  - a saída do `verificar.cmd` (seção 2), que precisa ser só um array JSON com `tipo`, `data` e `colaborador` conforme a tabela de tipos.
- **Criada em:** 07/12/2026, no commit `cf58252`.
- **Onde foi usada:**
  - 07/12/2026: testada com o exemplo do contrato, com uma escala válida da L004 e com arquivos quebrados de propósito.
  - 07/12/2026, Fase 1: rodou o `verificar.cmd` numa escala da L004 com erros de propósito e confirmou que a saída segue o contrato: 130 pontos de 6 tipos, 0 erros. Ela precisou de um ajuste para rodar o `cmd` como num terminal comum (commit `acb6dcd`).
  - A usar na Fase 2 (`saida/escala.json`) e no `qa-entrega`.
- **Alternativas que existiam:**
  - Conferir o formato a olho.
  - Confiar só nos testes automatizados, que verificam a lógica e não o formato da entrega.
- **Por que escolhi:**

  Escolhi criar essa para validar as saídas que o projeto pede, e evitar que eu entregue algo incoerente com o que foi pedido.

### `qa-entrega`

- **O que faz (planejado):** é um checklist de qualidade que o Erick roda com `/qa-entrega` antes do `/terminar`. Ele não altera nada e devolve uma tabela de OK e FALHA. Confere:
  - os testes;
  - o gerador e o verificador (`[]`);
  - a `validar-contrato`;
  - o build do frontend e o do Docker;
  - os passos do README;
  - o `git status`.
- **Criada em:** ainda não. Será criada no fim da Fase 2, quando os comandos que ela usa existirem.
- **Onde foi usada:** ainda não.
- **Alternativas que existiam:** conferir tudo à mão antes de entregar. O `/terminar` só faz commit e push, sem conferir qualidade.
- **Por que escolhi:**

  Escolhi criar essa, pois, como eu sou de engenharia, de produto e de QA nesse projeto, fiz essa skill para me ajudar a checar a qualidade do produto final, antes de, de fato, dar o projeto como pronto e enviar.

### `registrar-ocorrencia`

- **O que faz (planejado):** é o procedimento para quando o gerente avisa de um atestado, férias, folga fixa, admissão, desligamento ou mudança de carga. Os passos:
  1. Grava no CSV certo, no formato normalizado.
  2. Valida os limites.
  3. Mede a capacidade.
  4. Refaz a escala com o mínimo de mudanças.
  5. Diz quem pode cobrir.
- **Criada em:** ainda não. Será criada no fim da Fase 2.
- **Onde foi usada:** ainda não.
- **Alternativas que existiam:** tratar cada ocorrência caso a caso na conversa, como foi feito com o atestado da Sabrina e a entrada do Otavio na primeira sessão.
- **Por que escolhi:**

  Criei essa skill para outra regra que foi necessárias, que foi para registrar as ocorrencias de atestado, férias, folga fixa, admissão, desligamento ou mudança de carga.

---

## Plugins

### `feature-dev`

- **Origem:** `feature-dev@anthropic-plugin-directory`, instalado em 07/12/2026 com `/plugin`.
- **O que traz:**
  - o comando `/feature-dev`, um fluxo guiado de desenvolvimento em 7 etapas;
  - três agentes: `code-explorer`, que analisa o código existente; `code-architect`, que desenha a arquitetura de uma funcionalidade; e `code-reviewer`, que revisa o código e reporta só os problemas de alta confiança.
- **Como será usado:**
  - `code-architect`: uma vez, no início da Fase 3, para desenhar a API e os tipos do frontend a partir do núcleo pronto.
  - `code-reviewer`: no fim das Fases 1, 2, 3 e 4, sobre o código da fase. As correções viram commits novos.
  - O fluxo completo `/feature-dev` **não** será usado, porque repetiria a descoberta e a arquitetura que o plano já fez.
- **Onde foi usado:**
  - 07/12/2026, fim da Fase 1: o agente `code-reviewer` revisou, só lendo o código, o núcleo, as regras e o `verificar.cmd` (commits `b10e9d8`, `5e4a7a0` e `acb6dcd`). Ele não achou bug no código de produção. Apontou:
    - dois testes da regra 3 que passavam sem testar o que diziam, corrigidos em `654ccdb`;
    - uma leitura de CSV que quebrava com colunas a mais, corrigida em `e71b89a`.
- **Por que escolhi:**

  Escolhi esse plugin para facilitar e melhorar o desnvolvimento geral do projeto, principalmente a parte do backend, mas também o front.

### `frontend-design`

- **Origem:** `frontend-design@anthropic-plugin-directory`, instalado em 07/12/2026 com `/plugin`.
- **O que traz:** uma skill de direção visual para interfaces: tipografia, paleta, layout e escolhas que fogem do visual genérico.
- **Como será usado:** no início da Fase 4, antes de codar as telas. Ele define a direção visual da grade da escala (pessoas × 28 dias), com os estados trabalha, folga, indisponível e folga fixa, os pontos de atenção e o cadastro.
- **Onde foi usado:** ainda não.
- **Por que escolhi:**

  Escolhi para garantir a entrega de um bom frontend, um bom design, bem organizado, objetivo e funcional.

### `typescript-lsp`

- **Origem:** `typescript-lsp@claude-plugins-official`, instalado em 07/12/2026 com `/plugin`.
- **Dependência:** `typescript-language-server` e `typescript`, instalados globalmente com `npm install -g` em 07/12/2026. Sem eles o plugin não funciona.
- **O que traz:** o servidor de linguagem do TypeScript para o Claude Code. Com ele, a IA vê os erros de tipo logo depois de cada edição e consegue ir à definição ou às referências.
- **Como será usado:** nas Fases 3 (cliente da API em TypeScript) e 4 (telas em React). O `npm run build` continua como checagem final.
- **Onde foi usado:** ainda não.
- **Por que escolhi:**

  Escolhi pois estou usando React no front, e esse plugin é bom com o React, evitando erros de tipo.

---

## Skill do modelo do desafio

### `terminar`

- **Origem:** veio com o repositório modelo (`.claude/skills/terminar/`). Só roda quando o Erick digita `/terminar`.
- **O que faz:** faz o commit final, envia para o GitHub e confere se o último commit chegou.
- **Onde foi usada:** ainda não. Fica para o encerramento.
- **Essa eu não escolhi. Já veio por padrão do projeto.**
