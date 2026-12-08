---
name: validar-contrato
description: Confere as entregas contra o CONTRATO.md. Valida o formato do saida/escala.json (seção 1) e roda o verificar.cmd para conferir se a saída é só um array JSON com tipo, data e colaborador no formato da tabela de tipos (seção 2). Use depois de gerar ou editar saida/escala.json, depois de mudar o verificador ou o verificar.cmd, e antes de qualquer entrega.
allowed-tools: Bash(python *)
---

# Validar o contrato

A banca confere as entregas de forma automática, pelos formatos do [`CONTRATO.md`](../../../CONTRATO.md).
Um erro de formato pode derrubar a entrega inteira, mesmo com a lógica certa. Por isso, antes de dar uma entrega por
pronta, rode este script e corrija todo `ERRO`.

## Como rodar

Sempre a partir da raiz do repositório:

```bash
# Tudo o que a banca vai conferir: formato do saida/escala.json (com loja e período do desafio) e saída do verificar.cmd
python .claude/skills/validar-contrato/validar_contrato.py tudo

# Só o formato de um arquivo de escala (--desafio exige L004 e 2027-03-01 a 2027-03-28)
python .claude/skills/validar-contrato/validar_contrato.py escala saida/escala.json --desafio

# Roda verificar.cmd <arquivo> e confere a saída
python .claude/skills/validar-contrato/validar_contrato.py verificar <arquivo de escala>

# Confere uma saída do verificar.cmd já salva num arquivo
python .claude/skills/validar-contrato/validar_contrato.py pontos <arquivo>
```

Cada linha sai como `OK`, `AVISO` ou `ERRO`. O código de saída é 0 sem erros e 1 com algum erro.

## O que é conferido

**Seção 1: `escala.json`**
- O arquivo é JSON válido em UTF-8. Um BOM gera aviso.
- A raiz é um objeto com `loja`, `inicio`, `fim` e `trabalham`. Campos a mais geram aviso.
- `loja` existe em `dados/lojas.csv`.
- `inicio` e `fim` são datas `AAAA-MM-DD`, com `inicio <= fim`.
- Com `--desafio`: a loja é L004 e o período é de 2027-03-01 a 2027-03-28.
- Toda chave de `trabalham` é data `AAAA-MM-DD` dentro do período.
- Todo valor é uma lista de `colaborador_id` da loja.
- Um ID repetido no dia gera aviso. Uma data do período sem entrada gera aviso, porque significa que ninguém trabalha nela.

**Seção 2: saída do `verificar.cmd`**
- O comando roda a partir da raiz, como a banca roda, com o caminho relativo quando possível (`saida\escala.json`), e sai com código 0.
- O stdout é **só** um array JSON. Qualquer texto a mais é erro. Uma escala sem problemas imprime `[]`.
- Cada item tem `tipo`, `data` e `colaborador`. Campos a mais, como `mensagem`, são permitidos.
- Conforme a tabela do contrato e os tipos extras da skill `regras-escala`:

| `tipo` | `data` | `colaborador` |
| --- | --- | --- |
| `folgas_semana` | `AAAA-MM-DD` numa segunda-feira | ID |
| `dias_seguidos` | `AAAA-MM-DD` | ID |
| `domingo_no_mes` | `null` | ID |
| `cobertura_minima` | `AAAA-MM-DD` | `null` |
| `indisponivel` | `AAAA-MM-DD` | ID |
| `folga_fixa` (extra) | `AAAA-MM-DD` | ID |
| `colaborador_desconhecido` (extra) | `AAAA-MM-DD` | ID |

- Um tipo que não está na tabela gera aviso. Documente o tipo novo na skill `regras-escala` e acrescente-o em `TIPOS_EXTRAS` no script.
- Uma `data` fora do período da escala gera aviso.
- Algo escrito no stderr gera aviso. Mais de 30 s de execução também gera aviso.

## O que o script não confere

Ele confere o **formato**, não se os pontos de atenção estão **certos**. A lógica das regras é testada pelo pytest
(`backend/tests`) e definida na skill `regras-escala`. Um `[]` com formato válido pode esconder um verificador
que não acusa nada. Por isso, confira também com uma escala que tenha erros de propósito: ela precisa gerar os tipos esperados.
