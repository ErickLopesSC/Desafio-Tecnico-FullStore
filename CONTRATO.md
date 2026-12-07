# Contrato

Por dentro, o sistema é seu: telas, organização e tecnologia. Por fora, ele precisa respeitar dois formatos,
para a banca conseguir conferir todas as entregas do mesmo jeito.

## 1. A escala: `saida/escala.json`

A escala diz quem trabalha em cada dia. Quem não aparece num dia não trabalha nele.

```json
{
  "loja": "L999",
  "inicio": "2027-03-01",
  "fim": "2027-03-28",
  "trabalham": {
    "2027-03-01": ["C9001", "C9002", "C9004"],
    "2027-03-02": ["C9001", "C9003", "C9004"]
  }
}
```

- `loja`: o `loja_id` de `dados/lojas.csv`.
- `inicio` e `fim`: o período da escala, no formato `AAAA-MM-DD`.
- `trabalham`: para cada data do período, a lista de `colaborador_id` de quem trabalha. Uma data que não aparece
  significa que ninguém trabalha nela.

O exemplo acima é de uma loja inventada. Use os dados da sua loja.

## 2. Os pontos de atenção: `verificar.cmd`

Só para os níveis 2 e 3. Crie na raiz do repositório um arquivo `verificar.cmd` que recebe o caminho de um arquivo de
escala e imprime, na saída, os pontos de atenção dela em JSON:

```text
verificar.cmd saida\escala.json
```

```json
[
  { "tipo": "cobertura_minima", "data": "2027-03-06", "colaborador": null },
  { "tipo": "dias_seguidos", "data": "2027-03-13", "colaborador": "C9002" },
  { "tipo": "domingo_no_mes", "data": null, "colaborador": "C9003" }
]
```

- O comando roda a partir da raiz do repositório e lê os dados da loja indicada no campo `loja` da escala.
- Ele imprime só o JSON, nada mais. Uma escala sem problemas imprime `[]`.
- A ordem dos itens não importa. Cada item pode ter outros campos, como uma `mensagem`, além dos três obrigatórios.

Os tipos de ponto de atenção das regras do briefing:

| `tipo` | Regra | `data` | `colaborador` |
| --- | --- | --- | --- |
| `folgas_semana` | 1 | A segunda-feira da semana com o problema | Quem |
| `dias_seguidos` | 2 | O 6º dia seguido de trabalho. Um item por sequência | Quem |
| `domingo_no_mes` | 3 | `null` | Quem |
| `cobertura_minima` | 4 | O dia abaixo da cobertura | `null` |
| `indisponivel` | 5 | O dia em que a pessoa foi escalada sem poder trabalhar | Quem |

Se o seu sistema tiver regras além destas, use um `tipo` novo com um nome claro.
