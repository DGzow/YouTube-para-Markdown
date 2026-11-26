# config/

Ajustes que você muda **sem mexer no código**: editou o arquivo, a próxima
análise já usa a versão nova.

## `tags.json`: a lista de tags do segundo cérebro

Vocabulário fixo de assuntos usado por [cerebro.py](../cerebro.py) ao analisar um
vídeo. Duas partes:

- **`tags`**: `"tag": "quando usar"`. O texto é a instrução que a IA lê.
- **`sinonimos`**: `"tag": ["palavras", "que a indicam"]`. Se alguma aparece no
  título ou nas tags/hashtags que o criador cadastrou no YouTube, a tag entra **sem
  depender da IA**. Escreva sem acento; vale a palavra inteira ("ia" não é achado
  dentro de "amizade"). É a fonte mais confiável: nos testes de 27/11/2026, foi ela
  que acertou as tags, e a IA errou mais.

- **Só tags desta lista entram.** O que a IA escrever fora dela é descartado pelo
  código. É isso que impede o cofre de virar bagunça com "dinheiro", "financas" e
  "grana" para o mesmo assunto.
- **A descrição é a instrução que a IA lê.** Tag sendo sugerida em vídeo errado?
  Deixe a descrição mais específica.
- Quando a lista não cobre um vídeo, a IA devolve até 2 **tags novas sugeridas**,
  com o motivo. Elas não entram sozinhas: você decide se acrescenta aqui.
- Formato da tag: minúsculas, sem acento, palavras separadas por hífen
  (`vida-adulta`). O Obsidian usa esse texto como `#vida-adulta`.

## `correcoes.json`: nomes que a legenda erra

`"erro": "certo"`, aplicado no resumo e nas ideias que a IA escreve. A legenda
automática do YouTube ouve "Cloud Code" onde a pessoa disse "Claude Code", e a IA
repete o erro. Vale a expressão inteira, sem diferenciar maiúscula.

## O que não fazer

- Não renomeie uma tag já usada no cofre sem renomear nas notas também: as notas
  antigas ficariam com a tag velha, separadas das novas.
- Chaves começando com `_` são comentário e são ignoradas.
