# Changelog

Todas as mudanças relevantes deste projeto. Formato baseado em
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). Datas em DD/MM/AAAA.

## [Não publicado]

### Adicionado — tarefa agendada leva ao cofre o que vier da extensão; revisão de tags no Obsidian (26/11/2026)

- **Pedido:** a extensão também alimentar o segundo cérebro. Ela só baixa o arquivo (cai
  em `transcripts/avulsos/` pela junção de Downloads) e não fala com o app.
- **Solução escolhida pelo usuário:** tarefa do Agendador do Windows, criada por
  [`agendar_cofre.ps1`](agendar_cofre.ps1) ("YouTube para Markdown - cofre do Obsidian"):
  a cada 15 min e ao entrar no Windows roda `pythonw cofre.py --apply --log cofre.log`.
  Cobre a extensão, o app e qualquer outra origem, sem mexer na extensão e sem exigir o
  app aberto. Descartado: a extensão chamar o app (só funcionaria com ele aberto, que é o
  oposto do motivo de a extensão existir, e pediria permissão nova para `127.0.0.1`).
- **Cuidados da tarefa:** `IgnoreNew` (rodada nova não começa enquanto a anterior
  trabalha), limite de 1 h, só com o usuário logado (a unidade H: do Google Drive só
  existe na sessão dele), `pythonw` (sem janela). Transcrição com menos de 3 min é pulada:
  o app pode estar gravando a nota dela, e os dois juntos criariam nota em dobro. Nota
  feita só pelo dicionário (Ollama estava fechado) volta para a fila quando a IA estiver
  disponível. O log só é criado quando entra vídeo (a primeira versão criava um arquivo
  vazio a cada rodada; corrigido).
- **Tags sem a tela do app, conferidas no Obsidian:** toda nota ganha a caixinha
  `tags_revisadas` (falsa ao nascer) e guarda as tags novas sugeridas em `tags_sugeridas`
  (antes elas se perdiam). Caixinha marcada (no Obsidian ou pelo "Atualizar tags" do app)
  = o app nunca mais troca aquelas tags, nem quando o vídeo é transcrito de novo.
- **Propriedades de terceiros preservadas:** ao atualizar uma nota, o app troca só as
  propriedades dele (`DO_APP` em `cofre.py`) e mantém qualquer outra posta por você ou por
  outra ferramenta. Antes, trocava o bloco inteiro.
- **Cofre:** as 54 notas existentes ganharam `tags_revisadas: false` e, 49 delas, as
  `tags_sugeridas` tiradas do registro da última rodada (script com simulação antes;
  tags e corpo intocados).
- **Testes:** +4 em `tests/test_cofre.py` (49 no total). Tarefa disparada à mão: resultado
  0; `pythonw` com log testado num cofre temporário.

### Corrigido — a IA deixou de ver a lista de tags; agora descreve assuntos (26/11/2026)

- **Problema, visto na primeira carga dos 54 vídeos no cofre:** `vida-adulta` em 47,
  `segundo-cerebro` em 22, `relacionamentos` em 22 (inclusive em vídeos de programação
  e em aulas de storytelling) e `amizade` em só 2. As tags do dicionário estavam certas;
  o ruído era tudo o que a IA somava.
- **Causas:** (1) a instrução dizia "para um segundo cérebro", e o modelo tomou isso como
  assunto; (2) diante da lista de 27 tags, o `gemma3:4b` "escolhe" pelas primeiras
  (vida-adulta, masculinidade, relacionamentos). Tirar a frase e pedir "1 a 3, na dúvida
  não marque" não resolveu: testado em 12 vídeos, ele seguiu somando as do topo.
- **Solução:** a IA **não vê mais a lista**. Ela responde de 2 a 4 assuntos centrais com
  as próprias palavras ("design de sites", "finanças pessoais"), e o código traduz cada
  assunto para tag pelo mesmo dicionário de sinônimos (mais o nome de cada tag). Assunto
  sem tag correspondente vira sugestão de tag nova. A IA soma no máximo 2 tags às do
  dicionário. No mesmo teste de 12 vídeos, as somas viraram `literatura-classica` no de
  livros, `comunicacao` no de flerte, `habitos` no de vícios, e nada em vídeo de tecnologia.
- **Dicionário:** +25 sinônimos tirados dos assuntos que a IA apontou e não bateram
  (autoconfiança, timidez, saúde mental, design de sites...).
- **Cofre:** as 54 notas tiveram as tags refeitas com `cofre.py --apply --refazer` (só as
  propriedades; o corpo das notas não foi tocado). Resultado: vida-adulta caiu de 47 para
  4 vídeos, segundo-cerebro de 22 para 6, relacionamentos de 22 para 6; 0 erros.
- Um vídeo ficou sem tag ("Como mudar RÁPIDO de vida": o sinônimo era "mudar de vida").
  Sinônimos novos em `habitos` e `filosofia` (reflexão, sentido da vida) e o vídeo foi
  refeito sozinho.

### Adicionado — toda transcrição vai também para o cofre do Obsidian, com tags (26/11/2026)

- **Pedido:** salvar cada transcrição no segundo cérebro **e** onde já era salva; tags
  sugeridas pelo conteúdo, com a lista inteira de tags para escolher na hora.
- **Novo [`cofre.py`](cofre.py):** grava a nota em `H:\Meu Drive\Segundo Cérebro\Vídeos`
  (configurável em [`config/cerebro.json`](config/cerebro.json)): propriedades (título,
  canal como `[[link]]`, url, `video_id`, duração, datas ISO para o Obsidian, tags,
  palavras-chave do YouTube) + título + transcrição completa com tempos clicáveis. Nome
  da nota = título sem os caracteres proibidos no Windows e nos links do Obsidian;
  título repetido de outro vídeo ganha o ID no nome.
- **Nota existente nunca tem o corpo reescrito**, só as propriedades. Porquê: resumo e
  anotações vão ser escritos na nota por outras ferramentas, e transcrever de novo não
  pode apagar esse trabalho.
- **Automático, sem confirmação:** depois de cada transcrição a página pede
  `/api/cerebro/processar` e o cartão mostra a lista inteira de tags em caixinhas, com as
  sugeridas marcadas, as tags novas sugeridas (desmarcadas, com o motivo) e um campo para
  digitar outra. "Atualizar tags" (`/api/cerebro/tags`) troca só a lista de tags na nota;
  tag nova aprovada entra em `config/tags.json`. Porquê automático: numa playlist de 20
  vídeos, confirmar um por um seria inviável; as caixinhas ficam para corrigir.
- **Fila no navegador e trava no servidor:** um vídeo por vez na IA (a placa não comporta
  o modelo duas vezes), enquanto o próximo vídeo continua sendo transcrito.
- **Ollama fechado não impede nada:** a nota é gravada com as tags do dicionário
  (`tags_por: dicionario`), e o painel avisa.
- **Só o ID do vídeo vem da tela:** o servidor acha o arquivo em `transcripts/` e
  recusa ID fora do formato do YouTube, para a página nunca escolher caminho em disco.
- **Transcrições antigas:** `python cofre.py` lista (simulação) e `--apply` grava o que
  falta; `--refazer` sugere as tags de novo sem tocar no corpo das notas.
- **`YT_COFRE`** (variável de ambiente) troca o cofre sem editar a configuração: é como
  os testes gravam numa pasta temporária.
- **Testes:** `tests/test_cofre.py` (8, pasta temporária) e o teste de tela
  [`tests/navegador/e2e_cerebro.py`](tests/navegador/) (Edge + Playwright para Python,
  fora do CI): transcrição simulada, tags pelo caminho real, confere nota, corpo
  preservado e `config/tags.json` intacto. Passou em 26/11/2026.

### Alterado — a IA local só sugere tags; resumo e ideias saem do app (26/11/2026)

- **Pedido:** resumo, ideias e afins serão feitos por terceiros; o Ollama fica só com as
  tags.
- `cerebro.py` perdeu resumo, ideias, leitura em blocos, encaixe de tempos e
  `config/correcoes.json` (que corrigia nomes no texto do resumo). Agora uma chamada só:
  título, palavras-chave do YouTube e uma **amostra de até 2500 palavras espalhada pelo
  vídeo todo** (um parágrafo a cada N, para pegar começo, meio e fim). De 15 s a 2 min por
  vídeo caiu para 5 a 30 s.
- A tag nova sugerida pela IA agora precisa ser assunto **central** que a lista não
  cobre: no teste anterior ela inventava ("animais-de-espeto").

### Adicionado — motor do segundo cérebro: resumo, ideias e tags com IA local (26/11/2026)

- **Pedido:** preparar as transcrições para um segundo cérebro no Obsidian (resumir,
  organizar, base de conhecimento) e, ao transcrever, sugerir tags de assunto pelo
  conteúdo do vídeo. Esta entrega é o motor; tela do app e gravação no cofre
  (`H:\Meu Drive\Segundo Cérebro`, Google Drive realdaniel2209) vêm depois.
- **Novo [`cerebro.py`](cerebro.py)** (só biblioteca padrão; testável por
  `python cerebro.py arquivo.md`, que só imprime): lê a transcrição e devolve resumo,
  até 8 ideias com o tempo do vídeo (vira link clicável), 2 a 6 tags e até 2 tags novas
  sugeridas com o motivo. Vídeo acima de 3000 palavras é lido em blocos (ideias de cada
  bloco, depois uma rodada que junta), porque a janela da IA na placa de 6 GB é de 8192
  tokens.
- **Por que IA local (Ollama) e não API paga:** escolha do usuário. Ollama 0.40.18
  instalado pelo instalador oficial (assinatura conferida: Ollama Inc.). O `winget`
  ficou a noite inteira parado no download, sem baixar nada.
- **Por que `gemma3:4b` e não `qwen2.5:7b`:** testados nos mesmos 3 vídeos. O qwen
  ocupava 5,4 GB, transbordava 21% para o processador e deixava o PC com 0,9 GB de RAM
  livre. O gemma ocupa 2,9 GB, roda 100% na GPU e escreveu resumos mais específicos.
- **Por que as tags vêm primeiro de um dicionário, e só depois da IA:** no primeiro
  teste a IA errou feio (vídeo de storytelling marcado como relacionamentos, amizade e
  hábitos; vídeo de Claude Code sem `claude-code`). Agora o app busca as palavras-chave
  e hashtags que o criador cadastrou no YouTube (via `yt-dlp`) e procura nelas e no
  título os sinônimos de `config/tags.json`: busca de palavra, sem IA, que acertou as
  tags nos 3 vídeos. A IA recebe essas pistas e só completa. As tags do YouTube não
  viram tag do cofre direto: são SEO (nome do canal, ano, dez variações da mesma
  palavra) e vídeos de playlist vêm sem nenhuma.
- **Por que tirar a trava `enum` das tags:** forçado a escolher da lista, o modelo de
  7B pegava as primeiras tags em ordem. Agora a resposta é livre e o código descarta o
  que não está na lista (depois de normalizar "Claude Code" para `claude-code`).
- **Conferências em código, sem confiar no modelo:** tempo inventado é encaixado no
  início do parágrafo certo; tempo em formato torto ("[00:39] - [01:18]") é aceito
  (no primeiro teste metade das ideias perdeu o link por isso); "(00:39)" repetido no
  fim da frase sai; máximo de 8 ideias (o gemma mandou 13).
- **RAM no limite:** `keep_alive` de 30 s (o padrão do Ollama segura o modelo 5 min) e
  `use_mmap: false`, que derrubou o `llama-server` de 3 GB para 1,2 GB de RAM com o
  modelo 100% na placa.
- **Nova pasta [`config/`](config/)**, editável sem mexer no código: `tags.json` (27
  tags com a explicação de uso + sinônimos) e `correcoes.json` (nomes que a legenda
  automática erra, como "Cloud Code" → "Claude Code", corrigidos no resumo e nas ideias).
- **Testes:** `tests/test_cerebro.py` (11 testes, IA sempre simulada); CI passa a
  compilar o `cerebro.py`. Documentação funcional em
  [`docs/segundo-cerebro.md`](docs/segundo-cerebro.md).
- **Sobre os 4 arquivos de `avulsos/` com ponto no início do nome:** renomeados à mão em
  agosto (o `slugify` não gera ponto e os títulos não começam com ponto). Não afetam o
  cofre, que dá nome próprio às notas.

### Alterado — extensão salva direto em `transcripts/avulsos/` (10/11/2026)

- **Pedido:** o `.md` da extensão ir direto para a pasta do app, sem passar por Downloads.
- **Limite do navegador:** extensão só grava dentro de Downloads; não existe permissão para
  outra pasta. Mandar o arquivo para o servidor local foi descartado porque exigiria o app
  aberto, e a extensão existe justamente para o uso sem ele.
- **Solução:** `Downloads\YouTube para Markdown` virou uma junção do Windows apontando para
  `transcripts/avulsos/`. Nenhuma linha de código mudou. Gravação pelo atalho conferida; as
  22 transcrições existentes ficaram intactas. Bônus: o app passa a marcar como "já
  transcrito" o que veio da extensão.
- **Cuidado registrado** (README da extensão, `transcripts/README.md`, `CLAUDE.md`): desfazer
  só com `rmdir` no atalho. Excluir com conteúdo apagaria as transcrições reais.

### Adicionado — extensão de navegador (10/11/2026)

- **Nova pasta [`extensao/`](extensao/):** extensão para Edge e Chrome (Manifest V3). No
  vídeo aberto, um clique no ícone baixa (ou copia) a transcrição em `.md`, no mesmo
  formato do app: frontmatter, parágrafos, tempos clicáveis, nome `titulo-ID.md`. Salva em
  `Downloads/YouTube para Markdown/`. Chaves "Marcações de tempo" e "Perguntar onde salvar",
  lembradas entre usos.
- **Por que ler o painel "Transcrição" da página, e não a URL da legenda:** testado hoje, a
  URL de `captionTracks` volta **vazia** sem o token anti-robô (`pot`) que o YouTube passou a
  exigir, e o token vale uma vez só (refazer a URL idêntica também volta vazio). O
  `get_transcript` chamado à mão responde 400 "Precondition check failed". O painel é
  carregado pela própria página, com a sessão do usuário, e entrega tempo + texto de cada
  trecho. Ganho prático: na extensão não existe bloqueio de IP nem `cookies.txt`, as duas
  maiores dores registradas abaixo.
- **Montagem do Markdown em JavaScript** (`extensao/lib/markdown.js`), traduzida de
  `yt_transcript_md.py`. Saída comparada com a do Python para os mesmos trechos: idêntica,
  fora a data de extração. O painel só informa o início de cada trecho; a duração é o tempo
  até o próximo (o último vai até o fim do vídeo).
- **Corrida de tempo resolvida:** o botão "Mostrar transcrição" só aparece depois que a
  descrição termina de carregar, e o primeiro teste falhou dizendo "sem transcrição". O
  leitor espera até 6 s pelo botão e, na metade, abre a descrição.
- O leitor fecha o painel se foi ele que abriu, para a página ficar como estava.
- **Permissões mínimas:** só `www.youtube.com`, `scripting`, `downloads` e `storage`. A
  extensão não enxerga a URL de nenhum outro site (o teste confirma isso).
- **Popup** com os tokens de cor do app; tema segue o sistema. Contraste calculado nos dois
  temas; o verde de sucesso ganhou token próprio (`--ok-text`, 4,68:1) porque o `--ok` do app
  não chega a 4,5:1 como texto.
- **Testes:** `npm test` (unidade, 7 casos, também no CI) e `npm run test:e2e` (Playwright:
  carrega a extensão num Chromium, baixa um vídeo real, confere arquivo, nome pedido e painel
  fechado; 3 de 3 rodadas passando). Ícones gerados do `icone.ico`.
- **Limites conhecidos:** sem Whisper, sem playlist (continuam no app); o idioma é o que o
  YouTube escolhe para o painel (palpite gravado em `language`); Shorts não entram.
- Criados `CLAUDE.md` (com as armadilhas do token) e `docs/` (documentação funcional,
  começando pela extensão).

### Adicionado — atalho na Área de Trabalho com ícone próprio (04/11/2026)

- **`abrir.pyw`:** lançador usado pelo atalho. Se a porta 7860 já responde, só abre o
  navegador; assim, clicar duas vezes no ícone não tenta subir um segundo servidor (que
  morreria com "porta ocupada" sem avisar). Se não responde, inicia o `app.py`.
- **Servidor com console escondido** (`python.exe` + `CREATE_NO_WINDOW`), e não com
  `pythonw.exe`: o app chama `yt-dlp`, que chama `ffmpeg`. Filhos de um processo sem console
  abrem um console próprio e piscariam janelas pretas a cada vídeo; com o console escondido
  eles o herdam e nada aparece.
- A saída vai para `servidor.log` (sem buffer, `PYTHONUNBUFFERED=1`, para o log ser útil na
  hora). Se o servidor fecha nos primeiros 2 s, o lançador mostra as últimas linhas do log
  numa caixa de mensagem, já que não existe terminal para ler o erro.
- **`icone.ico`:** folha de documento com um "play", em vermelho, com tamanhos de 16 a 256 px.
- `servidor.log` entrou no `.gitignore`.

### Alterado — mensagem clara para lista privada sem sessão válida (21/09/2026)

- **Sintoma:** a "Assistir mais tarde" falhava com `ERROR: [youtube:tab] WL: YouTube said:
  The playlist does not exist.`, texto que não diz o que fazer. Hoje cedo a mesma lista abriu
  com 280 vídeos; depois de uma nova exportação do `cookies.txt` passou a falhar.
- **Causa investigada:** o arquivo regravado tinha 12 cookies e não trazia `LOGIN_INFO`, `SID`,
  `HSID`, `SSID`, `SAPISID`, `__Secure-1PSID` nem `__Secure-1PAPISID`. Sem eles o YouTube trata
  a requisição como deslogada e responde que a lista privada "não existe". Causa provável: o
  YouTube rotaciona os cookies da janela que continua aberta. Só os NOMES foram inspecionados;
  nenhum valor foi lido.
- `_erro_ytdlp` reconhece "playlist does not exist" e "this playlist is private". Com cookies,
  manda exportar de novo (janela anônima, `robots.txt`, fechar a janela). Sem cookies, manda
  escolher "arquivo cookies.txt" em Opções.
- `DICA_COOKIES` e o README passaram a descrever esse jeito de exportar.

### Corrigido — cookies e mensagens de bloqueio enganosas (21/09/2026)

- **Sintoma:** um vídeo falhou com `IpBlocked` e, na linha do `yt-dlp`, a mensagem de que o
  Windows não deixa ler os cookies do Chrome/Edge/Brave. Ou seja, a tentativa foi feita com
  o seletor **Cookies** em um navegador, caminho que nunca funciona no Windows (o navegador
  criptografa o banco de cookies). O seletor estava dentro de **Opções**, fechado, e não dava
  para ver o que estava valendo.
- **`arquivo cookies.txt` agora vem selecionado** quando o arquivo existe na pasta
  (`html_opcao_cookies()`), e os seletores de cookies e pausa têm `autocomplete="off"`, para o
  navegador não restaurar um valor antigo ao recarregar a página.
- **Resumo ao lado de "Opções"** ("· cookies.txt · pausa 6 s"), atualizado a cada mudança. Se
  o cookie escolhido for chrome, edge, brave ou opera no Windows, o resumo fica em vermelho com
  "(não funciona no Windows)".
- **Dica de erro inteligente:** quando a falha é bloqueio de IP ou limite de requisições
  (`IpBlocked`, `RequestBlocked`, `429`, `Too Many Requests`), a dica manda esperar e reduzir a
  fila, e **não** sugere mais o Whisper (ele também baixa o áudio do YouTube, então seria
  bloqueado igual). A detecção usa `\b429\b` para não confundir com "1429".
- A mensagem de `IpBlocked` deixou de sugerir `--cookies-from-browser chrome` (não funciona no
  Windows) e passou a sugerir esperar ou usar `cookies.txt`. Vale também para a CLI.
- **Armadilha do meu próprio script de edição:** escrever `\b` em texto Python comum gera um
  caractere de backspace no arquivo, em vez de `\b` da expressão regular. Os testes de
  `foi_bloqueio` pegaram o caso `1429`. Em edição por script, usar string crua (`r"..."`).

### Alterado — novo visual, com tema claro e escuro (21/09/2026)

- **Interface refeita** para um visual mais limpo e fluido: campo de links em destaque
  com o botão principal dentro dele, idioma como controle segmentado, opções
  secundárias recolhidas em **Opções**, playlists como cartões com ícone e marca de
  seleção, e barra de progresso fina na borda do campo (indeterminada ao ler links,
  proporcional ao andar da fila).
- **Tema claro e escuro** com um botão só, no padrão de fade linear (View Transitions
  API; sem ela, `transition` em `html` e `body`). A escolha fica salva no navegador e o
  primeiro acesso segue o tema do sistema. Um script no `<head>` aplica o tema antes da
  primeira pintura, para a página não piscar no tema errado.
- **Contraste conferido por cálculo (WCAG), nos dois temas.** Um par falhou na primeira
  versão (botão principal no escuro, 4,47:1) e o tom do acento foi ajustado para 5,0:1.
  Contornos de caixa de marcar e de chave usam um token próprio (`--borda-forte`) porque
  contorno de controle exige 3:1, e o token de linha decorativa não chega nisso.
- **Sem cápsulas nem selos:** o selo "CC" foi removido; "já transcrito", contagens e
  status são texto, com cor e ícone.
- **Página tirada de dentro do `app.py`** para a pasta `interface/` (`pagina.html`,
  `estilo.css`, `app.js`), com README próprio. Eram 750 linhas de HTML/CSS/JS dentro de
  um texto do Python. O servidor monta o documento a cada acesso, então editar e
  recarregar o navegador basta. O `app.py` encolheu de ~1.300 para ~550 linhas.
- **Alinhamento:** as playlists ficavam 2 px para dentro do cartão "Assistir mais tarde"
  (efeito do `padding` da lista rolável). Corrigido com margem negativa compensando o
  padding, que continua existindo para a sombra do hover não ser cortada.

### Adicionado — pausa entre vídeos e "já transcrito" (21/09/2026)

- **Pausa entre vídeos da fila**, em **Opções** (nenhuma, 3, 6, 10 ou 20 s; padrão 6 s),
  com variação de ±30% para o ritmo não ser de robô. Reduz o risco de HTTP 429 / IpBlocked
  ao transcrever muitos vídeos seguidos. A tela mostra a contagem enquanto espera.
- **"Já transcrito"** na lista de vídeos de uma playlist: o servidor procura o ID do
  vídeo (últimos 11 caracteres do nome do arquivo) em **todas** as pastas de
  `transcripts/`, então um vídeo feito por outra playlist ou como link avulso também
  conta. **Marcar todos** pula esses; dá para marcá-los à mão para refazer.

### Alterado — vídeos avulsos vão para `transcripts/avulsos/` (21/09/2026)

- Antes, o vídeo colado como link direto era salvo solto na raiz de `transcripts/`, ao
  lado das pastas das playlists. Agora vai para a subpasta `avulsos/` (constante
  `PASTA_AVULSOS` no `app.py`). Arquivos antigos na raiz continuam valendo: o
  "já transcrito" os reconhece. A CLI não foi alterada.

### Adicionado — escolher os vídeos antes de transcrever (21/09/2026)

- **Sintoma que motivou:** a "Assistir mais tarde" tem 280 vídeos e o app transcrevia a
  playlist inteira sem perguntar.
- Depois de ler um link de playlist, o app mostra a **lista de vídeos com caixas de
  marcar**, começando tudo desmarcado. Botões **Marcar todos** e **Desmarcar todos**,
  contador ("12 de 280 selecionados") e botão "Transcrever selecionados (N)".
- **Campo de filtro por título.** "Marcar todos" age só sobre o que está visível, então
  dá para filtrar um assunto e marcar só esses. Com centenas de vídeos, ir marcando um a
  um seria inviável.
- **Vídeo avulso continua indo direto,** sem tela extra. Misturando links, os avulsos
  entram sempre e a tela avisa quantos são.
- **Cancelar** volta ao estado inicial sem transcrever nada.
- **Como foi feito:** `run()` do JavaScript foi dividido em etapas. `run()` lê os
  links, `mostrarSeletor()` cuida da escolha e `transcrever()` roda a fila. `montarJobs()`
  monta a fila a partir do que foi marcado. Títulos entram com `textContent`, nunca como
  HTML, para um título de vídeo com `<` não quebrar a página.
- Nenhuma rota nova: o servidor já devolvia a lista de vídeos em `/api/expand`.

### Corrigido — "Requested format is not available" ao buscar legenda (21/09/2026)

- **Sintoma:** vídeo com legenda automática falhava com `yt-dlp → ERROR: Requested format
  is not available`, e a `youtube-transcript-api` respondia `IpBlocked`.
- **Causa 1:** o YouTube protege os formatos com um desafio em JavaScript. O `yt-dlp` só
  usa o `deno` por padrão; nesta máquina há `node`, que precisa ser pedido com
  `--js-runtimes node`, e o pacote `yt-dlp-ejs` traz o script do desafio. Sem isso o
  `yt-dlp` só enxergava imagens, e o erro de formato abortava **antes** de gravar a
  legenda. Correção em `ytdlp_base_cmd()`, que é usada por legenda, playlist e Whisper.
  O Whisper precisava disso mais do que todos: ele baixa o áudio.
- **Causa 2 (rede de segurança):** `--ignore-no-formats-error` na busca de legenda. O app
  nunca baixa vídeo ali, então a falta de formato não pode impedir a gravação do texto.
- `yt-dlp-ejs` entrou em `requirements.txt`.
- **Fora do alcance do código:** o `HTTP 429 Too Many Requests` e o `IpBlocked` são o
  YouTube limitando o IP depois de muitas requisições seguidas (por exemplo, uma playlist
  inteira). Passa sozinho com o tempo.

### Adicionado — cartão "Assistir mais tarde" (21/09/2026)

- Cartão fixo no bloco **Minha conta** que liga/desliga o link
  `youtube.com/playlist?list=WL` no campo de links e já seleciona **arquivo cookies.txt**
  no seletor de cookies. Se o `cookies.txt` não estiver na pasta, mostra um aviso.
- **Por que fixo e fora da lista da conta:** a YouTube Data API não entrega a "Assistir
  mais tarde" (o Google a esconde dos apps desde 2016), então ela nunca viria da lista
  do login. O caminho que funciona é o `yt-dlp` com `cookies.txt`, e esse não depende do
  login Google, por isso o cartão aparece mesmo desconectado.
- A função de clique foi generalizada (`alternarLink`) e atende os dois grupos de cartões.

### Adicionado — login com Google e lista das minhas playlists (21/09/2026)

- **`youtube_conta.py`**: login OAuth com a conta Google e listagem das playlists pela
  YouTube Data API v3. A interface ganhou o bloco **Minha conta**: botão "Entrar com
  Google", lista de playlists clicáveis (cada clique liga/desliga o link da playlist no
  campo de links, então dá para marcar várias) e botão "Sair".
- **Por que OAuth e não o `cookies.txt`:** o `cookies.txt` entrega a sessão inteira do
  YouTube e o formato da página que lista playlists muda sem aviso. O OAuth pede uma
  permissão única e revogável, e a API oficial tem contrato estável.
- **Escopo `youtube.readonly` (somente leitura):** o app não consegue alterar nem apagar
  nada na conta.
- **Arquivos sensíveis:** `client_secret.json` (identifica o app, baixado do Google
  Cloud) e `token.json` (identifica o usuário, criado no login) entraram no `.gitignore`.
- **Limites conhecidos:** a "Assistir mais tarde" e as "Curtidas" não aparecem, porque a
  API não as expõe como playlists comuns. Com o app do Google Cloud em modo **Teste**, o
  login expira a cada 7 dias; o app detecta, apaga o token vencido e volta ao estado
  "desconectado" em vez de quebrar.
- **Bibliotecas importadas dentro das funções:** sem `google-auth-oauthlib` e
  `google-api-python-client` o app continua abrindo; só o bloco Minha conta avisa.
- Dependências novas em `requirements.txt`: `google-auth-oauthlib`,
  `google-api-python-client`. Testes novos em `tests/test_youtube_conta.py`.
- Rotas novas no servidor local: `GET /api/conta`, `GET /api/playlists`,
  `POST /api/conta/entrar`, `POST /api/conta/sair`.

### Adicionado — playlists na interface

- Links de playlist agora são expandidos automaticamente com o `yt-dlp` e todos os
  vídeos entram na fila de transcrição.
- Cada playlist ganha uma subpasta própria dentro de `transcripts/`. O nome inclui o
  título e o ID da playlist para evitar colisões; links de vídeos avulsos mantêm o
  comportamento anterior.
- A interface mostra o total real de vídeos, elimina entradas repetidas e indica a
  subpasta em que cada Markdown foi salvo.

### Adicionado — transcrição do áudio com Whisper (terceiro caminho)

- **`transcricao_audio.py`**: quando nem a `youtube-transcript-api` nem o yt-dlp acham
  legenda, baixa a trilha de áudio e transcreve **localmente** com `faster-whisper`.
  Nada sai da máquina. Na interface é o interruptor "Transcrever o áudio se não houver
  legenda" + seletor de modelo; na CLI, `--whisper [MODELO]` (padrão `small`).
- **O ffmpeg do sistema não é necessário.** O áudio é baixado no formato original
  (`-f bestaudio[ext=m4a]/bestaudio/best`, sem pós-processamento) e o PyAV — que vem
  junto com o `faster-whisper` — decodifica direto. Exigir ffmpeg significaria mais uma
  instalação manual no Windows.
- **`condition_on_previous_text=False`** na chamada do Whisper: em áudio longo, o padrão
  (`True`) entra em loop repetindo a mesma frase. `vad_filter=True` corta o silêncio,
  o que reduz alucinação e tempo de CPU.
- **Modelo em cache de módulo** (`_cache_modelo`), com chave `(nome, device, compute_type)`:
  carregar o modelo custa segundos, e uma fila de vídeos recarregaria a cada item.
- **CPU com `int8`, GPU com `float16`**, decidido em tempo de execução por
  `ctranslate2.get_cuda_device_count()`.
- **O campo `source` do frontmatter passa a registrar `whisper:small`** (e o modelo usado),
  para dar para distinguir texto lido de legenda oficial de texto reconhecido do áudio.

### Corrigido

- A expansão de playlist chamava o tradutor de erros do `yt-dlp` sem o argumento
  que informa se havia cookies, causando `_erro_ytdlp() missing 1 required positional
  argument` em vez de mostrar a causa real.
- Quando a leitura de cookies do Chrome, Edge ou Brave falha, playlists públicas
  agora são tentadas novamente sem cookies automaticamente.

- **Aviso falso "Falta instalar: yt-dlp" com o yt-dlp instalado.** `checar_dependencias()`
  procurava o executável (`shutil.which("yt-dlp")`), e o `pip install yt-dlp` nem sempre
  deixa um `yt-dlp.exe` no PATH — nesta máquina, `C:\Python314\Scripts` só tem o `pip`.
  Agora a checagem é pelo **módulo** (`importlib.util.find_spec("yt_dlp")`).
- **O fallback de yt-dlp nunca rodava, pelo mesmo motivo.** `fetch_via_ytdlp()` chamava
  `subprocess.run(["yt-dlp", ...])`, que falhava sem o `.exe`. Passou a montar o comando
  com `[sys.executable, "-m", "yt_dlp", ...]`, caindo no `.exe` só se o módulo não existir.
  Consequência prática: com uma das duas bibliotecas falhando, o app dizia "não consegui
  baixar a legenda" sem nunca ter tentado o segundo caminho.
- **`diagnostico.py` carregava o mesmo erro** — reportava "yt-dlp NÃO instalado" e chamava
  `["yt-dlp", "--list-subs"]`. Passou a usar `core.ytdlp_disponivel()` / `core.ytdlp_base_cmd()`,
  e agora também informa se o `faster-whisper` está disponível.
- **Saída do yt-dlp lida como cp1252 no Windows**, o que estourava `UnicodeDecodeError`
  em mensagem de erro com acento. `subprocess.run` agora recebe `encoding="utf-8",
  errors="replace"`.

### Adicionado

- **Suporte a `cookies.txt` (formato Netscape)**, via `--cookies ARQUIVO` na CLI e a opção
  "arquivo cookies.txt" no seletor COOKIES da interface web (o app procura `cookies.txt`,
  `www.youtube.com_cookies.txt` ou `youtube.com_cookies.txt` na própria pasta).
  **Motivo:** a partir do Chrome 127 o banco de cookies usa *app-bound encryption*, e o
  `--cookies-from-browser chrome|edge` morre com `Failed to decrypt with DPAPI` no Windows.
  O caminho do navegador continua no seletor, mas deixou de ser o recomendado.
- **Nova tentativa com `--sub-langs all`** quando o yt-dlp responde "no subtitles for the
  requested languages". Existindo legenda em outro idioma, entregar em espanhol vale mais
  que não entregar nada.
- **`_erro_ytdlp()`**: traduz a saída crua do yt-dlp para uma linha que diz o que fazer
  (DPAPI, restrição de idade, "sign in to confirm", DRM, vídeo sem legenda nenhuma).
  Antes, o card de erro mostrava um `stderr` truncado em 260 caracteres.

### Documentação

- Criados `README.md` na raiz e em `transcripts/`, e este `CHANGELOG.md`.

### Observado (não é bug do app)

- Vídeos sem **nenhuma** faixa de legenda exposta ao público retornam
  `TranscriptsDisabled` na `youtube-transcript-api` e "has no subtitles" no yt-dlp.
  Verificado no caso `HyUE5Bg4ZuU`: a página `/watch` anônima não traz `captionTracks`,
  e nenhum player client (`web`, `mweb`, `ios`, `web_safari`, `android_vr`) lista legenda —
  o `tv` ainda responde "DRM protected". Nesse cenário só há dois caminhos: cookies de uma
  sessão logada que enxergue a transcrição, ou transcrever o áudio localmente — que é
  exatamente o que o `--whisper` passou a fazer.
- **Python 3.14 tem rodas para tudo o que o Whisper precisa** (`ctranslate2` 4.8.1,
  `av` 18.0.0, `onnxruntime` 1.28.0), verificado com `pip install --dry-run`. Nenhuma
  compilação local foi necessária.
</content>
