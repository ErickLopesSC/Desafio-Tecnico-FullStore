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
| [`qa-entrega`](#qa-entrega) | Skill | Criada neste projeto | Criada e testada; o uso de verdade é no encerramento |
| [`registrar-ocorrencia`](#registrar-ocorrencia) | Skill | Criada neste projeto | Em uso |
| [`feature-dev`](#feature-dev) | Plugin | Diretório de plugins da Anthropic | Em uso (`code-reviewer` nas Fases 1, 2 e 3+4; `code-architect` não usado) |
| [`frontend-design`](#frontend-design) | Plugin | Diretório de plugins da Anthropic | Usado na Fase 4 |
| [`typescript-lsp`](#typescript-lsp) | Plugin | Plugins oficiais do Claude Code | Instalado, mas não iniciou na Fase 4 (ver abaixo) |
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
  - 07/12/2026, Fase 2: o gerador CP-SAT segue a seção 6 (commit `6fa3512`). No mesmo commit, a seção 6 ganhou a ordem real do objetivo, a busca determinística e o modo flexível para quando não há solução.
  - O `capacidade.py` passou a ser chamado pela `registrar-ocorrencia`, para comparar a capacidade antes e depois de cada ocorrência (commit `6b6c21f`).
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
  - 07/12/2026, Fase 2: conferiu o `saida/escala.json` gerado antes do commit `92af702`. As seções 1 e 2 deram 0 erros e 0 avisos, e o `verificar.cmd` imprimiu `[]`.
  - Passou a ser chamada pela `qa-entrega` (commit `2973dc9`) e é indicada no fim da `registrar-ocorrencia`.
- **Alternativas que existiam:**
  - Conferir o formato a olho.
  - Confiar só nos testes automatizados, que verificam a lógica e não o formato da entrega.
- **Por que escolhi:**

  Escolhi criar essa para validar as saídas que o projeto pede, e evitar que eu entregue algo incoerente com o que foi pedido.

### `qa-entrega`

- **O que faz:** é um checklist de qualidade que o Erick roda com `/qa-entrega` antes do `/terminar`. Só roda quando ele digita o comando (`disable-model-invocation`). Não altera nada e devolve uma tabela de OK, AVISO e FALHA. O script `qa.py` confere:
  - os arquivos da entrega;
  - os testes (pytest);
  - o `verificar.cmd saida\escala.json`, que precisa imprimir `[]`;
  - a `validar-contrato`;
  - se o gerador ainda produz a escala entregue;
  - o build do frontend e o do Docker, que ficam como PULADO enquanto não existem;
  - o `git status`;
  - se há segredos entre os arquivos versionáveis;
  - as seções vazias do `DECISOES.md` e do `FERRAMENTAS.md`.

  A IA confere à parte, lendo, os passos do README e os prompts.
- **Criada em:** 07/12/2026, no commit `2973dc9`.
- **Onde foi usada:**
  - 07/12/2026: testada ao ser criada. Com a escala atual, deu 0 falhas e 3 avisos esperados (git, `DECISOES.md` e `FERRAMENTAS.md`). Com uma escala quebrada numa pasta temporária, deu FALHA no `verificar.cmd`.
  - O uso de verdade fica para o encerramento.
- **Alternativas que existiam:** conferir tudo à mão antes de entregar. O `/terminar` só faz commit e push, sem conferir qualidade.
- **Por que escolhi:**

  Escolhi criar essa, pois, como eu sou de engenharia, de produto e de QA nesse projeto, fiz essa skill para me ajudar a checar a qualidade do produto final, antes de, de fato, dar o projeto como pronto e enviar.

### `registrar-ocorrencia`

- **O que faz:** é o procedimento para quando o gerente avisa de um atestado, férias, folga fixa, admissão, desligamento ou mudança de carga. O script `registrar.py` faz numa chamada:
  1. Grava no CSV certo, no formato normalizado, sem mexer nas outras linhas.
  2. Valida os limites do cadastro e recusa o que fere a regra, sem gravar nada.
  3. Compara a capacidade antes e depois, com o `capacidade.py`.
  4. Mostra os pontos de atenção que a escala atual ganhou e quem pode cobrir cada dia.
  5. Refaz a escala com o mínimo de mudanças (`python -m gerador --base`) e lista quem entra e quem sai em cada dia.

  Com `--simular`, faz tudo numa cópia temporária, para perguntas do tipo "e se...".
- **Criada em:** 07/12/2026, no commit `6b6c21f`.
- **Onde foi usada:**
  - 07/12/2026: respondeu quem cobre o atestado da Sabrina (10 a 12/03). Numa cópia de `dados/` sem o atestado, gerou a escala que valeria sem ele, registrou o atestado por cima e mostrou as mudanças mínimas.
  - Na mesma data, foi testada com recusas, com os 6 tipos de ocorrência numa cópia dos dados, com um atestado fictício, com um sábado impossível de cobrir e sem o `ortools`.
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
  - 07/12/2026, fim da Fase 2: o `code-reviewer` revisou, só lendo o código, o gerador CP-SAT, os testes dele e os scripts das skills `qa-entrega` e `registrar-ocorrencia` (commits `6fa3512` a `6b6c21f`). Ele conferiu as restrições e os pesos do modelo e não achou erro grave. Os achados confirmados viraram commits:
    - o gerador tratava "o tempo acabou" como "não há solução", corrigido em `09bd434`;
    - o teste da loja sem domingo passava sem testar nada, o que foi confirmado tirando a regra numa cópia do código, corrigido em `d1e1d58`;
    - a `registrar-ocorrencia` lia um erro do gerador como sucesso e não aceitava caminhos relativos, corrigida em `6784903`;
    - a `qa-entrega` dava dois OK falsos (contrato com 10 avisos e branch sem upstream), corrigida em `143ec3a`.
  - Um achado de baixa gravidade ficou sem mudança: os pesos do objetivo foram calculados para lojas de até cerca de 37 pessoas. A L004 tem 12.
  - Na mesma revisão, a suspeita sobre o teste das folgas emendadas não se confirmou: o teste falha quando o peso vai a zero.
  - 07/12/2026, Fase 3: **o `code-architect` não foi usado.** Às 23h07 faltavam menos de 50 minutos para o fim do prazo. O contrato da API foi definido direto a partir do núcleo, que já estava pronto e testado (commit `a54ed85`).
  - 07/12/2026, fim das Fases 3 e 4: o `code-reviewer` revisou a API e a tela numa revisão curta, por causa do prazo.
    - Confirmou que o contrato bate entre a tela e a API e que as datas não sofrem com o fuso.
    - Achou um bug: o painel "quem pode cobrir" ficava em "Buscando…" para sempre depois de alternar uma célula. Foi corrigido em `7314c0d`.
    - A outra suspeita, um erro 500 com data fora do período, não se confirmou: a API já responde 422, e há teste para isso.
- **Por que escolhi:**

  Escolhi esse plugin para facilitar e melhorar o desnvolvimento geral do projeto, principalmente a parte do backend, mas também o front.

### `frontend-design`

- **Origem:** `frontend-design@anthropic-plugin-directory`, instalado em 07/12/2026 com `/plugin`.
- **O que traz:** uma skill de direção visual para interfaces: tipografia, paleta, layout e escolhas que fogem do visual genérico.
- **Como foi usado:** no início da Fase 4, antes de codar as telas, para definir a direção visual da grade da escala (pessoas × 28 dias), com os estados trabalha, folga, indisponível e folga fixa, os pontos de atenção e o cadastro.
- **Onde foi usado:** 07/12/2026, Fase 4 (commit `8863356`). A skill foi carregada antes de escrever a tela. A direção escolhida:
  - a grade funciona como um quadro de turnos, com blocos azul-petróleo para os dias trabalhados;
  - os domingos ficam sombreados e há uma separação visual entre as semanas;
  - os dias indisponíveis são hachurados, e a fonte é a Bahnschrift, que já vem no Windows.
- **Por que escolhi:**

  Escolhi para garantir a entrega de um bom frontend, um bom design, bem organizado, objetivo e funcional.

### `typescript-lsp`

- **Origem:** `typescript-lsp@claude-plugins-official`, instalado em 07/12/2026 com `/plugin`.
- **Dependência:** `typescript-language-server` e `typescript`, instalados globalmente com `npm install -g` em 07/12/2026. Sem eles o plugin não funciona.
- **O que traz:** o servidor de linguagem do TypeScript para o Claude Code. Com ele, a IA vê os erros de tipo logo depois de cada edição e consegue ir à definição ou às referências.
- **Como seria usado:** nas Fases 3 (cliente da API em TypeScript) e 4 (telas em React). O `npm run build` continuaria como checagem final.
- **Onde foi usado:** 07/12/2026, Fase 4. Tentei usá-lo sobre a tela pronta (`frontend/src/api.ts`), e o servidor não iniciou: "Could not find a valid TypeScript installation".
  - O motivo: o plugin procura o TypeScript na raiz do repositório, e ele só está instalado em `frontend/node_modules`.
  - Faltavam menos de 45 minutos para o prazo, então não configurei o plugin.
  - A checagem de tipos da tela foi a do `npm run build` (`tsc`), que passa sem erros.
- **Por que escolhi:**

  Escolhi pois estou usando React no front, e esse plugin é bom com o React, evitando erros de tipo.

---

## Skill do modelo do desafio

### `terminar`

- **Origem:** veio com o repositório modelo (`.claude/skills/terminar/`). Só roda quando o Erick digita `/terminar`.
- **O que faz:** faz o commit final, envia para o GitHub e confere se o último commit chegou.
- **Onde foi usada:** ainda não. Fica para o encerramento.
- **Essa eu não escolhi. Já veio por padrão do projeto.**
