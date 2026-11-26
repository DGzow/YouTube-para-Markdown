# Segundo cérebro: cada transcrição vai também para o Obsidian, com tags

Toda transcrição feita no app é salva em **dois lugares**:

1. em `transcripts/`, como sempre;
2. como **nota no cofre do Obsidian** (`H:\Meu Drive\Segundo Cérebro\Vídeos`), com as
   **tags de assunto** já sugeridas.

Resumo, ideias principais e o resto são feitos depois, por outras ferramentas, em
cima da nota no cofre. O app cuida só de levar a transcrição para lá e de classificar
o assunto.

## O que aparece na tela

Depois que um vídeo é transcrito, o cartão dele ganha um painel:

- **"Salvo no cofre: nome da nota"**, e por onde vieram as tags (IA local ou só o
  dicionário).
- **A lista inteira de tags**, como caixinhas. As sugeridas já vêm marcadas.
- **Tags novas sugeridas**, se a IA achar que falta alguma na sua lista para descrever
  o vídeo. Vêm desmarcadas, com o motivo.
- Um campo para **digitar outra tag**.

Mexeu em alguma coisa? Clique em **Atualizar tags**. A nota é regravada na hora. Uma
tag nova que você marcar (ou digitar) passa a fazer parte da sua lista e aparece nos
próximos vídeos.

Numa playlist, cada vídeo entra no cofre sozinho, um depois do outro, sem precisar
clicar em nada. As caixinhas servem só para corrigir.

## Vídeos baixados pela extensão (ou de qualquer outro jeito)

Uma tarefa do Windows confere a pasta `transcripts/` **a cada 15 minutos** (e quando
você entra no Windows) e leva ao cofre toda transcrição que ainda não está lá. Funciona
com o app fechado. Um vídeo baixado pela extensão aparece no cofre em até 15 minutos.

Como não há tela nesse caminho, as tags são conferidas no Obsidian (abaixo).

## Revisar as tags no Obsidian

Toda nota tem, nas propriedades:

- **`tags`**: as tags sugeridas. Dá para tirar ou pôr direto ali.
- **`tags_sugeridas`**: assuntos que a IA apontou e que não estão na sua lista. Gostou
  de algum? Passe para `tags` (e, se quiser que ele valha para os próximos vídeos,
  acrescente em `config/tags.json`).
- **`tags_revisadas`**: uma caixinha. **Marque quando tiver conferido.** A partir daí o
  app nunca mais troca as tags daquela nota, nem se o vídeo for transcrito de novo.
  "Atualizar tags" na tela do app também marca a caixinha.

Para ver o que falta revisar, busque no Obsidian: `[tags_revisadas:false]`.

## De onde vêm as tags

1. **Palavras-chave do vídeo no YouTube.** O app busca as tags e hashtags que o
   criador cadastrou e procura nelas, e no título, as palavras da sua lista de
   sinônimos. Ex.: "livros" vira `leitura`; "claude code" vira `claude-code`. Essa
   parte não usa IA e acerta sempre que a palavra está lá.
2. **A IA local (Ollama)** lê o título, essas palavras e trechos da transcrição, e
   diz com as próprias palavras quais são os assuntos centrais do vídeo ("design de
   sites", "finanças pessoais"). O mesmo dicionário traduz esses assuntos para tags da
   sua lista, e ela acrescenta no máximo 2. Assunto que não corresponde a nenhuma tag
   aparece como **tag nova sugerida**. Ela roda no seu computador: nada é enviado para
   fora, e não há custo por vídeo. Leva de 5 a 30 segundos por vídeo.

As tags do YouTube não viram tag do cofre direto: são feitas para a busca do site,
com nome do canal, ano e dez variações da mesma palavra. Elas ficam guardadas na nota
(propriedade `palavras_youtube`) para consulta.

## Como é a nota no cofre

- **Propriedades** (o quadro do topo, no Obsidian): título, canal, link, duração, data
  da transcrição, tags e palavras-chave do YouTube.
- **Título, canal e link** para o vídeo.
- **A transcrição completa**, com o tempo de cada trecho clicável.

O nome da nota é o título do vídeo. O canal vira um link (`[[Nome do canal]]`), que
depois pode ganhar uma nota própria reunindo os vídeos dele.

## Se o mesmo vídeo for transcrito de novo

A nota **não é refeita**: o app atualiza só as propriedades dele (data, tags ainda não
revisadas) e não toca no resto. Tudo o que outras ferramentas ou você escreverem na nota,
inclusive propriedades novas, fica onde está.

## Quando a IA não está disponível

Se o Ollama estiver fechado, a nota vai para o cofre do mesmo jeito, com as tags do
dicionário, e o painel avisa. Quando o Ollama voltar, a tarefa de 15 em 15 minutos
refaz as tags dessas notas (se você ainda não as revisou).

## Ligar, desligar e acompanhar a tarefa

- Criar (ou recriar): `powershell -ExecutionPolicy Bypass -File .gendar_cofre.ps1`
- Remover: o mesmo comando com `-Remover` no fim.
- O que ela fez: arquivo `cofre.log`, na pasta do app. Só ganha linhas quando entra
  vídeo no cofre.

## Levar ao cofre as transcrições antigas (à mão)

No terminal, na pasta do app:

```
.venv\Scripts\python.exe cofre.py            (só mostra a lista do que faria)
.venv\Scripts\python.exe cofre.py --apply    (grava no cofre o que ainda não está lá)
```

`--refazer` sugere as tags de novo também para as notas que já estão no cofre (só as
propriedades mudam).

## Ajustes que você mesmo faz

Todos na pasta `config/`, sem mexer em código:

- **`tags.json`**: a lista de tags e os **sinônimos** que as disparam. São os
  sinônimos que decidem: tag faltando num vídeo? Acrescente a palavra que aparece no
  título ou no assunto dele. Tag aparecendo em vídeo errado? Tire o sinônimo que está
  pegando demais.
- **`cerebro.json`**: onde fica o cofre e qual modelo do Ollama usar.

## Limites

- A IA é pequena, para caber na placa de vídeo. Por isso ela não escolhe tags direto
  da lista (marcava as primeiras da lista em quase todo vídeo): só descreve o assunto,
  e o dicionário decide. Quanto mais sinônimos na lista, melhor a sugestão. As
  caixinhas ficam para corrigir o que escapar.
- Sem internet, a busca das palavras-chave do YouTube falha em silêncio, e a
  sugestão segue só com o texto.
- Enquanto sugere, o modelo ocupa ~3 GB da placa de vídeo e ~1,2 GB de RAM, e é
  descarregado 30 segundos depois.
