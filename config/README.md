# config/

Ajustes que você muda **sem mexer no código**: editou o arquivo, a próxima
análise já usa a versão nova.

## `tags.json`: a lista de tags do segundo cérebro

Vocabulário fixo de assuntos usado por [cerebro.py](../cerebro.py) para sugerir as
tags de cada vídeo. Duas partes:

- **`tags`**: `"tag": "quando usar"`. A descrição é para você (e vira o texto de uma
  tag nova aprovada); a IA não a lê.
- **`sinonimos`**: `"tag": ["palavras", "que a indicam"]`. **É o que decide as tags.**
  As palavras são procuradas no título, nas tags/hashtags que o criador cadastrou no
  YouTube e nos assuntos que a IA descreve com as próprias palavras. O nome da tag
  também conta como sinônimo. Escreva sem acento; vale a palavra inteira ("ia" não é
  achado dentro de "amizade").
- A IA **não vê esta lista**: em 26/11/2026, vendo a lista, ela marcava as primeiras
  (vida-adulta, masculinidade...) em quase todo vídeo.

- **Só tags desta lista entram.** O que a IA escrever fora dela é descartado pelo
  código. É isso que impede o cofre de virar bagunça com "dinheiro", "financas" e
  "grana" para o mesmo assunto.
- Tag faltando num vídeo? Acrescente o sinônimo. Tag sobrando? Tire o sinônimo que
  está pegando demais.
- Assunto apontado pela IA que não bate com nenhum sinônimo vira até 2 **tags novas
  sugeridas**. Elas não entram sozinhas: marcando a caixinha no app, o próprio app
  acrescenta a tag aqui (com o motivo como descrição).
- Formato da tag: minúsculas, sem acento, palavras separadas por hífen
  (`vida-adulta`). O Obsidian usa esse texto como `#vida-adulta`.

## `cerebro.json`: onde fica o cofre e qual IA usar

- `pasta_cofre`: a pasta do cofre do Obsidian (hoje `H:\Meu Drive\Segundo Cérebro`,
  no Google Drive). Trocou de lugar ou de letra de unidade? Ajuste aqui.
- `pasta_videos`: subpasta das notas de vídeo dentro do cofre.
- `modelo`: modelo do Ollama que sugere as tags. Precisa estar baixado
  (`ollama pull NOME`) e caber inteiro na placa de vídeo.

Faltou o arquivo ou algum campo? O app usa os valores-padrão e segue funcionando.

## O que não fazer

- Não renomeie uma tag já usada no cofre sem renomear nas notas também: as notas
  antigas ficariam com a tag velha, separadas das novas.
- Chaves começando com `_` são comentário e são ignoradas.
