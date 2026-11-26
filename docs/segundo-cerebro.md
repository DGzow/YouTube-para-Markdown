# Segundo cérebro: resumo, ideias e tags de cada vídeo

Lê uma transcrição já salva e devolve o essencial dela: um resumo curto, as ideias
principais (cada uma com o link para o ponto exato do vídeo) e as tags de assunto.
É o primeiro passo para juntar os vídeos num cofre do Obsidian, onde dá para
navegar por tema e cruzar o que vários vídeos dizem sobre o mesmo assunto.

Tudo roda **no seu computador**, com uma IA local (Ollama). Nada é enviado para
serviço pago, e não há custo por vídeo.

> **Estado atual (27/11/2026):** funciona pelo terminal, para testar a qualidade.
> A tela no app (confirmar as tags com um clique) e a gravação no cofre vêm a seguir.

## O que você recebe

| Parte | Como é |
|---|---|
| Resumo | 2 a 4 frases com a mensagem central do vídeo. |
| Ideias | Até 8 frases que se entendem sozinhas, cada uma com o tempo do vídeo. |
| Tags | De 2 a 6 assuntos, sempre tirados da sua lista de tags. |
| Tags novas sugeridas | Até 2 assuntos que faltam na sua lista, com o motivo. Só entram se você acrescentar. |
| Palavras-chave do YouTube | As que o criador cadastrou no vídeo, guardadas como vieram. |

## De onde vêm as tags

1. **Palavras-chave do vídeo no YouTube.** O app busca as tags e hashtags que o
   criador cadastrou e procura nelas (e no título) as palavras da sua lista de
   sinônimos. Ex.: "livros" vira `leitura`; "claude code" vira `claude-code`. Essa
   parte não usa IA e acerta sempre que a palavra está lá.
2. **A IA lê o vídeo** e completa com o que faltou, principalmente quando o criador
   não cadastrou palavra-chave nenhuma (comum em aulas de playlist).

As tags do YouTube não viram tag do cofre direto: são feitas para a busca do site,
com nome do canal, ano e dez variações da mesma palavra.

## Como usar (por enquanto, no terminal)

1. Deixe o **Ollama** aberto (ícone na bandeja, perto do relógio).
2. Na pasta do app, rode:

   ```
   .venv\Scripts\python.exe cerebro.py "transcripts\avulsos\nome-do-video-ID.md"
   ```

3. O resultado aparece na tela. Nada é gravado nem alterado.

Um vídeo de 15 a 20 minutos leva de 20 segundos a 2 minutos.

## Ajustes que você mesmo faz

Todos na pasta `config/`, sem mexer em código:

- **`tags.json`**: a lista de tags (com a explicação de quando usar cada uma) e os
  sinônimos que as disparam. Tag aparecendo em vídeo errado? Deixe a explicação mais
  específica ou tire o sinônimo que está pegando demais.
- **`correcoes.json`**: nomes que a legenda automática erra e que o resumo deve
  escrever certo (ex.: "Cloud Code" → "Claude Code").

## Limites

- A IA é pequena, para caber na placa de vídeo: às vezes acrescenta uma tag que não
  tem a ver. Por isso a tela vai mostrar a lista inteira de tags para você marcar e
  desmarcar antes de salvar.
- Sem internet, a busca das palavras-chave do YouTube falha em silêncio e a análise
  segue só com o texto.
- Enquanto analisa, o modelo ocupa ~3 GB da placa de vídeo e ~1,2 GB de RAM, e é
  descarregado 30 segundos depois.
