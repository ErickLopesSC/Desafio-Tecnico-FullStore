# Escala 5x2 na Rede Aurora

Programa de Estágio FullStore · Bloco 3

## O problema

Com o fim da escala 6x1, muitos lojistas vão precisar se adaptar à nova escala 5x2: cada pessoa trabalha 5 dias
e folga 2 por semana.

Para isso, precisamos de um sistema em que seja possível cadastrar os colaboradores de uma loja e montar a escala deles.

No papel, você desenhou as telas, as regras de negócio e as configurações desse sistema. Agora, implemente o que
desenhou, com a ajuda do Claude. A cópia da sua folha está com você: use como quiser.

Você é a única pessoa de engenharia, de produto e de QA desta empresa. As decisões são suas.

## A Rede Aurora

A Rede Aurora é uma rede fictícia de moda feminina, com lojas em shoppings e na rua. As lojas de shopping abrem
todos os dias, inclusive domingo, que é um dos dias que mais vendem. Cada loja tem um gerente e uma equipe de vendedores.

A loja deste desafio é a **Aurora Shopping Centro (L004)**, em São Paulo. Os dados dela estão em [`dados/`](dados/), do jeito que o gerente
mantém na planilha dele.

## Mais contexto: as regras da escala

As regras abaixo são **fictícias e simplificadas** para este desafio. Não é preciso conhecer a lei trabalhista.

A escala é de **01/03/2027 (segunda-feira) a 28/03/2027 (domingo)**: quatro semanas, cada uma de segunda a domingo.

| # | Regra |
| --- | --- |
| 1 | Em cada semana, cada colaborador trabalha 5 dias e folga 2. Na semana em que a pessoa não está disponível todos os dias (férias, admissão ou desligamento), esta regra não vale para ela |
| 2 | Ninguém trabalha mais de 5 dias seguidos, inclusive na virada de uma semana para a outra |
| 3 | Cada colaborador tem pelo menos 1 domingo sem trabalhar no mês |
| 4 | Todo dia, a loja precisa ter pelo menos a cobertura mínima de pessoas definida para aquele dia da semana |
| 5 | Ninguém pode ser escalado num dia de férias, antes de ser admitido ou depois de ser desligado |

Um dia em que a pessoa não está disponível conta como dia sem trabalho para as regras 2 e 3.

## O que o sistema pode fazer

Duas ideias que os lojistas pedem com frequência:

- **Pontos de atenção.** O sistema avisa quando a escala quebra alguma regra: um dia abaixo da cobertura mínima,
  alguém com 6 dias seguidos, alguém sem domingo de folga.
- **Folgas automáticas.** O sistema sugere uma escala que respeita as regras, e o gerente ajusta o que quiser.

Você não precisa fazer tudo. Uma forma de pensar o tamanho da entrega:

| Nível | O que o sistema faz |
| --- | --- |
| 1 | Cadastrar e listar colaboradores e montar a escala do período à mão |
| 2 | O nível 1, e mostrar os pontos de atenção da escala |
| 3 | O nível 2, e sugerir as folgas automaticamente |

Um nível bem feito e testado vale mais do que um nível acima pela metade.

## O que entregar

1. **O código do sistema**, com instruções de como rodar no `README` do seu repositório, se precisar.
2. **A escala da loja** em `saida/escala.json`, no formato do [`CONTRATO.md`](CONTRATO.md).
3. **Se fizer o nível 2 ou 3:** o comando `verificar.cmd`, descrito no [`CONTRATO.md`](CONTRATO.md).
4. **O [`DECISOES.md`](DECISOES.md)** preenchido com as suas palavras.

Para encerrar, digite `/terminar` no Claude Code.
