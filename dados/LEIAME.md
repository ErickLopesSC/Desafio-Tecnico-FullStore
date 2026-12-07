# Dados

Dados fictícios da Aurora Shopping Centro (L004), uma loja de shopping da Rede Aurora. Nenhuma pessoa é real.
Os arquivos saíram da planilha do gerente, do jeito que ele mantém.

Os CSV usam vírgula como separador e UTF-8. No Excel, abra por Dados > De Texto/CSV.

| Arquivo | O que é |
| --- | --- |
| `lojas.csv` | A loja: nome, cidade, tipo, gerente e se abre aos domingos |
| `colaboradores.csv` | Quem trabalha na loja: cargo, admissão, desligamento e anotações do gerente |
| `cobertura_minima.csv` | Quantas pessoas a loja precisa ter, no mínimo, em cada dia da semana |
| `ferias.csv` | Quem tem férias no período, do primeiro ao último dia, inclusive |
| `folgas_fixas.csv` | Opcional. Quem tem folga fixa e em qual dia da semana (`seg` a `dom`). Sem o arquivo, ninguém tem |
| `afastamentos.csv` | Opcional. Atestados e outros afastamentos, do primeiro ao último dia, inclusive |

Todas as datas estão no formato `AAAA-MM-DD`.

## Colunas

**`colaboradores.csv`**

| Coluna | O que é |
| --- | --- |
| `colaborador_id` | O código da pessoa, usado na escala |
| `cargo` | O cargo da pessoa |
| `data_admissao` | Quando a pessoa entrou na loja |
| `data_desligamento` | O último dia de trabalho de quem está saindo. Vazio para quem continua |
| `carga_semanal` | Opcional. Dias de trabalho por semana: 5 (escala 5x2) ou 4 (meio período, 4x3). Sem a coluna, vale 5 |
| `anotacao_do_gerente` | O que o gerente anotou sobre a pessoa, do jeito que ele escreveu. Pode estar vazio |

**`cobertura_minima.csv`**

Uma coluna por dia da semana, de `seg` a `dom`, com o número mínimo de pessoas trabalhando.
