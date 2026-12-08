---
name: regras-escala
description: Motor de regras da escala 5x2 e 4x3 da Rede Aurora, com a semântica exata das regras 1 a 6, as decisões já tomadas e o modelo do gerador CP-SAT. Use antes de escrever ou mudar o verificador (regras.py), o gerador, os testes de regra ou qualquer resposta sobre como uma regra deve ser interpretada. Use também quando os dados mudarem (atestado, férias, folga fixa, admissão), para medir a capacidade com o capacidade.py.
allowed-tools: Bash(python *)
---

# Motor de regras da escala (5x2 e 4x3)

Este arquivo é a **referência única** de como as regras são interpretadas. O verificador (`backend/escala/regras.py`),
o gerador (`backend/gerador/cpsat.py`), os testes e as telas seguem este texto. Se uma regra precisar mudar,
mude aqui primeiro, depois o código e os testes. Uma interpretação nova que o Erick decidir entra na seção 5.

Fontes: `BRIEFING.md` (regras 1 a 5), `CONTRATO.md` (formatos e tipos) e as decisões do Erick registradas na seção 5.

## 1. Dados de entrada (`dados/`)

| Arquivo | Obrigatório | Observação |
| --- | --- | --- |
| `lojas.csv` | sim | `abre_domingo` = `sim` ou `nao` |
| `colaboradores.csv` | sim | filtrar por `loja_id`. `carga_semanal` é opcional (vazia ou coluna ausente vale 5) |
| `cobertura_minima.csv` | sim | uma linha por loja, colunas `seg` a `dom` |
| `ferias.csv` | não | do `inicio` ao `fim`, inclusive |
| `afastamentos.csv` | não | atestados e afins, do `inicio` ao `fim`, inclusive. A coluna `motivo` é texto livre |
| `folgas_fixas.csv` | não | `dia_semana` de `seg` a `dom`, uma linha por folga fixa |

Leitura **tolerante**, porque os arquivos saem da planilha do gerente:

- Os arquivos podem vir com BOM. Leia com `utf-8-sig`.
- As datas podem vir como `AAAA-MM-DD` ou `DD/MM/AAAA`.
- As linhas podem estar repetidas. Deduplique pelo `colaborador_id` e mantenha a primeira.
- Os espaços nas pontas são ignorados.
- O cargo é comparado em minúsculas.
- Um arquivo opcional ausente conta como vazio.

## 2. Definições

- **Período:** de `inicio` a `fim` da escala, inclusive. No desafio, de 2027-03-01 (segunda) a 2027-03-28 (domingo).
- **Semana:** de segunda a domingo. Uma semana só é "inteira" se os 7 dias estiverem dentro do período.
- **Disponível no dia `d`:** quando valem todas as condições abaixo.
  - `data_admissao <= d`.
  - `data_desligamento` está vazia ou `d <= data_desligamento`. A data de desligamento é o **último dia de trabalho**.
  - `d` não cai em férias.
  - `d` não cai em afastamento.
- **Motivo da indisponibilidade**, em ordem de prioridade:
  1. `antes da admissão`
  2. `depois do desligamento`
  3. `férias`
  4. o `motivo` do afastamento (por exemplo `atestado médico`)
- **Folga fixa não é indisponibilidade.** A pessoa está disponível, só não deve ser escalada naquele dia da semana.
- **Trabalhou no dia `d`:** o ID está em `trabalham[d]`. Uma data ausente em `trabalham` significa que ninguém trabalha nela. Um ID repetido no mesmo dia conta uma vez só.
- **Um dia indisponível conta como dia sem trabalho para as regras 2 e 3**, mesmo que a pessoa tenha sido escalada nele por engano. Esse erro aparece só como `indisponivel`.

## 3. Regras e pontos de atenção

| `tipo` | Regra | Quando gera | `data` | `colaborador` |
| --- | --- | --- | --- | --- |
| `folgas_semana` | 1 | Semana inteira em que a pessoa está disponível nos 7 dias e trabalhou um número de dias **diferente** de `carga_semanal` (5 na 5x2, 4 na 4x3). Vale para mais e para menos | segunda-feira da semana | quem |
| `dias_seguidos` | 2 | A pessoa chegou ao 6º dia seguido trabalhado e disponível. A sequência atravessa a virada de semana. **Um item por sequência**, mesmo que ela passe de 6 | o 6º dia | quem |
| `domingo_no_mes` | 3 | A pessoa não tem nenhum domingo do período sem trabalho. Um domingo indisponível conta como sem trabalho | `null` | quem |
| `cobertura_minima` | 4 | No dia, o número de pessoas **que trabalham e podem trabalhar** é menor que o mínimo daquele dia da semana | o dia | `null` |
| `indisponivel` | 5 | A pessoa foi escalada num dia em que não está disponível. Um item por dia | o dia | quem |
| `folga_fixa` | 6 (nova) | A pessoa foi escalada, estando disponível, no dia da semana da sua folga fixa. Se o dia também é indisponível, só sai `indisponivel` | o dia | quem |
| `colaborador_desconhecido` | extra | Um ID escalado que não está no cadastro da loja. Um item por dia | o dia | o ID |

Detalhes que costumam gerar dúvida:

- **Regra 1, semana parcial:** se a pessoa não está disponível em algum dia da semana (férias, afastamento, admissão ou desligamento), a regra 1 **não vale** para ela nessa semana. A folga fixa não torna a semana parcial.
- **Regra 2, começo do período:** não sabemos o que houve antes de `inicio`, então a sequência começa do zero.
- **Regra 2, o que corta a sequência:** um dia sem trabalho ou um dia indisponível. Depois do corte, uma nova sequência de 6 gera um novo item.
- **Regra 3, quem entra:** vale para todos os colaboradores da loja. Quem fica indisponível em algum domingo, como o Otavio antes de 22/03 ou a Vanessa depois de 19/03, cumpre a regra automaticamente.
- **Regra 4, quem conta:** o gerente conta, junto com todos os cargos. Uma pessoa escalada indisponível ou desconhecida **não conta**, porque não estará na loja. Uma pessoa escalada na sua folga fixa **conta**, porque está na loja; o problema dela é `folga_fixa`.
- **Regra 4, loja sem domingo:** se `abre_domingo = nao`, o mínimo do domingo vale 0.
- **Ordem da saída:** livre. A saída é só o array JSON no stdout, com `ensure_ascii=True`. Cada item pode ter `mensagem` em português.
- **Entrada inválida:** arquivo inexistente, JSON inválido, `loja` fora de `lojas.csv` ou datas inválidas. A mensagem vai para o stderr, com código de saída 2, e **nada** vai para o stdout.

## 4. Cadastro: limites e avisos

- **`carga_semanal`:** só 5 (5x2) ou 4 (4x3, meio período).
- **Limite de folgas fixas por pessoa:** 1 para quem faz 5x2 e 2 para quem faz 4x3. Acima do limite, o cadastro é **bloqueado**: a API devolve 422.
- **Folga fixa que derruba a cobertura:** quando a folga fixa deixa o dia com menos pessoas disponíveis que o mínimo, o cadastro **avisa e não bloqueia**, porque a decisão é do gerente.

## 5. Decisões já tomadas (não reabrir sem o Erick)

| Decisão | Origem |
| --- | --- |
| O gerente (Diego) conta na cobertura mínima | Erick, 07/12. O texto fala em "pessoas", e sem o gerente a semana 2 fica sem solução |
| Folga fixa é uma das folgas da semana, não uma folga a mais | Erick, 07/12 |
| Limite de folgas fixas de 1 (5x2) e 2 (4x3). Pedido que derruba a cobertura gera aviso e não bloqueia | Erick, 07/12 |
| Atestado (`afastamentos.csv`) é indisponibilidade, com tipo `indisponivel` | Erick, 07/12 |
| `folgas_fixas.csv`, `afastamentos.csv` e `carga_semanal` são opcionais. Sem eles, vale 5x2 sem folga fixa | Erick, 07/12 |
| Semana parcial no gerador: teto proporcional (seção 6) | Erick, 07/12 |
| A cobertura conta só quem pode trabalhar no dia | Plano aprovado, 07/12 |

## 6. Gerador (CP-SAT, `backend/gerador/cpsat.py`)

| Elemento | No modelo |
| --- | --- |
| Variável | `x[p,d] ∈ {0,1}`: a pessoa `p` trabalha no dia `d` |
| Regra 5 | `x = 0` nos dias indisponíveis |
| Regra 6 | `x = 0` no dia da folga fixa |
| Loja fechada | `x = 0` no domingo se `abre_domingo = nao` |
| Regra 4 | `Σp x[p,d] >= mínimo(d)` |
| Regra 1 | semana inteira e disponível nos 7 dias: `Σ x = carga` |
| Semana parcial | `Σ x <= T`, com `T = min(round_half_up(carga × dias_disponíveis / 7), dias disponíveis sem folga fixa)`. Os dias fora do período contam como indisponíveis |
| Regra 2 | toda janela de 6 dias seguidos dentro do período: `Σ x <= 5` |
| Regra 3 | `Σ x[p, domingos] <= nº de domingos − 1`. Fica de fora quem já tem algum domingo indisponível |

**Objetivo**, com pesos e em ordem de importância. Cada nível pesa mais que o máximo possível de todos os níveis abaixo dele:

1. **Só no modo `base`**, que ajusta uma escala existente: minimizar as células alteradas. Esse termo vem primeiro, para que um ajuste depois de um atestado não reorganize o mês inteiro só para emendar folgas.
2. Penalizar quanto falta para `T` em cada semana parcial, para manter a proporção.
3. Equilibrar os domingos trabalhados entre as pessoas, minimizando o máximo por pessoa.
4. Com peso leve, preferir folgas emendadas (pares de dias seguidos de folga).

**Execução:** limite de 10 s, seed fixa e busca intercalada (`interleave_search`), que é determinística: a mesma entrada gera a mesma escala. A L004 sai ótima em cerca de 6 s.

**Sem solução:** o solver roda de novo no modo de reserva, com a cobertura (regra 4) e a carga semanal (regra 1) como restrições suaves e penalidade acima de todos os outros termos. As regras 2, 3, 5 e 6 continuam duras. Como a escala vazia é sempre viável nesse modo, sempre sai uma escala, e o verificador mostra os pontos de atenção. Nunca levante uma exceção para o usuário.

**Exemplo de teto proporcional:** a Sabrina tem atestado de 10 a 12/03 e fica com 4 dias disponíveis na semana 2. O teto é round_half_up(5 × 4/7) = round_half_up(2,86) = **3**.

## 7. Quem pode cobrir um dia (`quem_pode_cobrir`)

Para um dia `d` abaixo do mínimo, liste cada pessoa que atende a todas as condições:
- está disponível em `d`;
- não trabalha em `d`;
- não tem folga fixa no dia da semana de `d`;
- não ficaria sem domingo de folga, se `d` for domingo;
- não chegaria a 6 dias seguidos, **considerando a troca**. Quem trabalha de 02 a 06 pode cobrir o dia 01 se folgar num desses dias.

Para cada uma, sugira **trocas** na mesma semana: dias em que ela trabalha, em que a cobertura tem sobra (pessoas válidas > mínimo) e em que a folga nova mantém a sequência em até 5 dias. Assim as regras 1 e 2 continuam valendo.

Cada candidato recebe um `efeito`:
- `troca`: existe pelo menos uma troca possível.
- `semana_parcial`: a regra 1 não vale para a pessoa nessa semana, então basta trabalhar no dia.
- `dia_a_mais`: não há troca possível, e a semana dela ficaria com um dia a mais.

Os candidatos vêm nessa ordem. A decisão é do gerente.

## 8. Diagnóstico de capacidade (`capacidade.py`)

Rode a partir da raiz do repositório:

```bash
python .claude/skills/regras-escala/capacidade.py                # L004, março/2027, pasta dados/
python .claude/skills/regras-escala/capacidade.py --json         # saída para outras ferramentas
python .claude/skills/regras-escala/capacidade.py --dados <pasta> --loja L004 --inicio 2027-03-01 --fim 2027-03-28
```

O script compara o mínimo de cada dia e de cada semana com a capacidade da equipe. Usa as mesmas definições deste
arquivo e o teto proporcional nas semanas parciais. Ele também confere se há folga suficiente nos domingos para a regra 3.

Como ler:
- **`sobra < 0` (IMPOSSÍVEL):** não existe escala que cumpra a cobertura. É preciso mudar os dados (contratar, mudar férias) ou aceitar o ponto de atenção.
- **`sobra = 0` (NO LIMITE):** todo mundo que pode trabalhar tem de trabalhar. Qualquer atestado novo quebra o dia ou a semana.
- **`sobra >= 0` em tudo:** é condição **necessária, não suficiente**. As regras 2 e 3 e a combinação entre os dias ainda podem impedir uma solução. Quem prova é o gerador.

Números da L004 em 07/12/2026: a semana 2 exige 43 e tem capacidade de 43 (sobra 0, por causa do atestado da Sabrina). Os sábados 13 e 20 têm sobra 0.

## 9. Casos que os testes precisam cobrir

- Regra 1: 5x2 e 4x3 com dias a mais e a menos; isenção na semana parcial; a folga fixa não isenta.
- Regra 2: sequência que atravessa a virada de semana; um item só numa sequência de 7 ou mais; a data no 6º dia; dia indisponível cortando a sequência.
- Regra 3: pessoa que trabalha todos os domingos; domingo indisponível contando como folga.
- Regra 4: data ausente em `trabalham`; ID repetido no dia; pessoa indisponível ou desconhecida que não conta; gerente que conta; loja sem domingo.
- Regra 5: antes da admissão, depois do desligamento (o próprio dia do desligamento é válido), férias e atestado.
- Regra 6: escalado na folga fixa; folga fixa em dia indisponível, que gera só `indisponivel`.
- Dados: datas `DD/MM/AAAA`, linha duplicada, arquivos opcionais ausentes, BOM.
- Entrada inválida: stderr e código 2, sem nada no stdout.
