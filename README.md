# Escala Aurora: escala 5x2 da loja L004

Sistema para o gerente da **Aurora Shopping Centro (L004)** cadastrar a equipe e montar a escala de
**01/03 a 28/03/2027**, respeitando as regras da escala 5x2 (e 4x3, para meio período). O problema completo está no
[BRIEFING.md](BRIEFING.md), e os formatos de entrada e saída estão no [CONTRATO.md](CONTRATO.md).

O que o sistema entrega:

| Entrega | Onde | Para que serve |
| --- | --- | --- |
| A escala de março | [`saida/escala.json`](saida/escala.json) | Escala completa: cumpre todas as regras e tem 0 pontos de atenção |
| O verificador | [`verificar.cmd`](verificar.cmd) | Lê uma escala e lista os pontos de atenção em JSON (nível 2) |
| O gerador | `python -m gerador` | Monta a escala sozinho com um solver de otimização (nível 3) |
| A aplicação web | `iniciar.cmd` e depois http://localhost:8000 | Mostra a grade da escala, permite editar, verificar, gerar e ajustar, cadastrar ocorrências e ver quem pode cobrir um dia |

## Início rápido (Windows)

**Pré-requisitos:**

| Programa | Versão | Para que serve |
| --- | --- | --- |
| [Python](https://www.python.org/downloads/) | 3.9 ou mais novo (testado no 3.14) | Para tudo. Só o `verificar.cmd` dispensa qualquer outra instalação |
| [Node.js](https://nodejs.org/) | 18 ou mais novo (testado no 26) | Só para compilar a tela |

Na pasta do repositório, rode:

```bat
iniciar.cmd
```

O primeiro uso leva alguns minutos. O script:
1. cria o ambiente Python em `.venv`, se ainda não existir;
2. instala as dependências de `backend/requirements.txt`;
3. compila a tela em `frontend/dist`;
4. sobe o servidor.

Quando aparecer `Sistema no ar`, abra **http://localhost:8000** no navegador. Para parar, use `Ctrl+C` no terminal.

## Verificar uma escala (`verificar.cmd`)

```bat
verificar.cmd saida\escala.json
```

- O comando imprime **só** um array JSON com os pontos de atenção. Uma escala sem problemas imprime `[]`.
- Cada item tem `tipo`, `data`, `colaborador` e uma `mensagem` em português.
- O verificador usa só a biblioteca padrão do Python. Por isso não precisa do `.venv` nem de `pip install`: basta ter o
  `python` (ou o `py`) instalado.
- O código de saída é 0 com a verificação feita, mesmo que haja pontos de atenção. É 2 se a entrada for inválida (arquivo inexistente, JSON
  quebrado ou loja desconhecida), com a mensagem no stderr.

Também aceita a escala pela entrada padrão: `type minha.json | verificar.cmd -`.

## Gerar a escala pela linha de comando

A partir da pasta `backend`, com o `.venv` já criado pelo `iniciar.cmd`:

```bat
cd backend
..\.venv\Scripts\python -m gerador
..\.venv\Scripts\python -m gerador --base ..\saida\escala.json
```

- O primeiro comando gera do zero e grava `saida/escala.json`.
- O segundo ajusta a escala atual, mudando o menor número possível de dias.
- Opções: `--loja`, `--inicio`, `--fim`, `--saida <arquivo>` e `--tempo <segundos>` (o padrão é 10).
- Códigos de saída:
  - 0: escala completa;
  - 1: não existe escala que cumpra tudo, e a melhor possível foi gravada com os pontos de atenção;
  - 2: entrada inválida.

O gerador usa o **CP-SAT do OR-Tools**. Cada dia de cada pessoa vira uma variável, e as regras viram restrições.
- Quando não há solução, ele devolve a melhor escala possível e lista o que ficou quebrado, em vez de dar erro.
- Com a mesma entrada, ele produz sempre a mesma escala.

## Usar a tela

**Aba Escala**
- A grade tem uma linha por pessoa e uma coluna por dia, de 01 a 28/03.
- Cada célula mostra um destes estados:
  - trabalha;
  - folga;
  - indisponível: férias, atestado, antes da admissão ou depois do desligamento. Passe o mouse para ver o motivo;
  - folga fixa.
- **Clique numa célula** para alternar entre trabalha e folga. Os pontos de atenção e a linha de cobertura
  (presentes/mínimo) se atualizam na hora.
- O que foi mudado e ainda não foi salvo aparece **em lilás**:
  - um dia de trabalho novo fica lilás cheio;
  - uma folga nova fica lilás claro.

  Depois de **Salvar**, volta à cor normal: roxo para trabalho, branco para folga.
- **Clique num dia da linha de cobertura**, de preferência um que esteja abaixo do mínimo, para ver **quem pode cobrir**
  e que folga essa pessoa trocaria.
- Botões:
  - **Gerar do zero:** pede uma escala nova ao gerador.
  - **Ajustar com mínimo de mudanças:** corrige a escala da tela mexendo no menor número de dias.
  - **Salvar:** grava em `saida/escala.json`.
  - **Descartar mudanças:** volta para a escala salva.

  Gerar e ajustar só mostram o resultado na tela. Nada é gravado até você clicar em **Salvar**.

**Aba Colaboradores e ocorrências**
- Mostra a equipe: cargo, escala (5x2 ou 4x3), admissão, desligamento, folgas fixas e anotações do gerente.
- **Cadastrar colaborador ou registrar ocorrência:**
  - para **cadastrar um vendedor novo**, escolha o tipo "Admissão" e informe o nome, a data de admissão, o cargo e a
    escala (5x2 ou 4x3). O ID é dado automaticamente;
  - o mesmo formulário registra atestado ou afastamento, férias, folga fixa, desligamento e mudança de carga.
- O sistema grava no CSV certo em `dados/`, ajusta a escala salva com o mínimo de mudanças e mostra um relatório:
  - o que mudou na capacidade;
  - quais dias foram afetados;
  - quem cobre cada dia.
- Marque **"só simular"** para perguntar "e se...?" sem gravar nada.
- Pedidos que ferem o cadastro são recusados com a explicação. Exemplos: duas folgas fixas para quem faz 5x2, carga
  diferente de 4 ou 5, ocorrência repetida.

## As regras

As regras 1 a 5 vêm do briefing. A 6 e o tipo extra foram acrescentados conforme os dados novos. A interpretação
exata de cada uma, com as decisões tomadas, está em
[`.claude/skills/regras-escala/SKILL.md`](.claude/skills/regras-escala/SKILL.md).

| `tipo` | Regra |
| --- | --- |
| `folgas_semana` | Em cada semana (de segunda a domingo) em que a pessoa está disponível nos 7 dias, ela trabalha exatamente a sua carga: 5 dias na 5x2, 4 na 4x3 |
| `dias_seguidos` | Ninguém trabalha mais de 5 dias seguidos. A sequência atravessa a virada da semana |
| `domingo_no_mes` | Cada pessoa folga pelo menos 1 domingo no período |
| `cobertura_minima` | Em cada dia, pelo menos o mínimo de pessoas de `cobertura_minima.csv`. Só conta quem pode trabalhar no dia, e o gerente conta |
| `indisponivel` | Ninguém é escalado antes da admissão, depois do desligamento, nas férias ou num afastamento, como um atestado |
| `folga_fixa` | Ninguém é escalado no dia da sua folga fixa (`folgas_fixas.csv`) |
| `colaborador_desconhecido` | Um ID escalado que não está no cadastro da loja |

**Semana incompleta:** é a semana com férias, atestado, admissão ou desligamento no meio. Nela, a regra 1 não vale, e o
gerador limita a pessoa a uma parte proporcional da carga. Por exemplo, a Sabrina tem atestado de 10 a 12/03 e fica com
round(5 × 4/7) = 3 dias na semana.

## Testes

```bat
.venv\Scripts\python -m pytest backend\tests
```

Os testes rodam sobre lojas mínimas de teste e sobre cópias temporárias de `dados/`. Cobrem:
- cada regra;
- a leitura dos dados;
- o `verificar.cmd` de ponta a ponta;
- o gerador;
- a API.

## Rodar sem o `iniciar.cmd`

```bat
python -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
cd frontend && npm install && npm run build && cd ..
cd backend
..\.venv\Scripts\python -m uvicorn api.main:app --port 8000
```

**Para desenvolver a tela:**
- deixe a API rodando, como acima;
- em outro terminal, rode `cd frontend && npm run dev`;
- abra o endereço que o Vite mostrar. As chamadas a `/api` vão para a porta 8000.

A documentação automática da API fica em http://localhost:8000/docs.

## Estrutura

```
backend/
  escala/        núcleo, só com a biblioteca padrão: leitura dos CSV, modelo, regras e o verificador
  gerador/       gerador da escala com o OR-Tools CP-SAT (python -m gerador)
  api/           API FastAPI. Também serve a tela compilada
  tests/         testes (pytest)
frontend/        tela em React + TypeScript (Vite)
dados/           CSV da loja, fictícios. São a fonte única que a tela, o gerador e o verificador leem
saida/           escala.json, a escala entregue
verificar.cmd    verificador (nível 2)
iniciar.cmd      instala o que falta e sobe o sistema
.claude/skills/  skills do projeto (veja FERRAMENTAS.md)
```

## Documentos

- [BRIEFING.md](BRIEFING.md): o problema e o que entregar.
- [CONTRATO.md](CONTRATO.md): os formatos da escala e da saída do verificador.
- [dados/LEIAME.md](dados/LEIAME.md): o que há em cada CSV.
- [DECISOES.md](DECISOES.md): as decisões do participante, com as palavras dele.
- [FERRAMENTAS.md](FERRAMENTAS.md): as skills e os plugins do Claude Code que foram usados, e por quê.

## O que ficou de fora

O plano previa rodar tudo em Docker, mas o Docker não estava instalado no notebook da prova. A aplicação roda direto
no Windows com o `iniciar.cmd`.
