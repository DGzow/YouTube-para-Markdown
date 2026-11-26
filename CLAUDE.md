# YouTube para Markdown

**Leia primeiro o [CHANGELOG.md](CHANGELOG.md).** Toda mudança entra lá, com o porquê.

## O que é

Ferramenta pessoal que transforma vídeos do YouTube em `.md` (frontmatter, texto em
parágrafos, tempos clicáveis). Duas peças, mesmo formato de arquivo:

- **App local em Python** (`app.py` + `interface/`, servidor em `127.0.0.1:7860`,
  CLI em `yt_transcript_md.py`): playlists, fila com pausa, login Google, Whisper.
- **Extensão de navegador** ([extensao/](extensao/)): o vídeo aberto, um clique,
  usando a sessão do navegador.

O usuário é iniciante em programação (sabe um pouco de Python): explicar o que cada
trecho faz ao mexer no código.

## Arquitetura

- `yt_transcript_md.py`: núcleo (legendas via `youtube-transcript-api` → `yt-dlp` →
  Whisper opcional; montagem do Markdown).
- `app.py`: servidor HTTP e rotas `/api/...`; página montada de `interface/`.
- `extensao/lib/markdown.js`: **cópia em JS** da montagem do Markdown. Regra mudou no
  Python → muda lá também (os dois geram arquivo idêntico, conferido em 10/11/2026).
- **Segundo cérebro:** toda transcrição vai também para o cofre do Obsidian
  (`H:\Meu Drive\Segundo Cérebro\Vídeos`, Google Drive realdaniel2209), com tags.
  - `cerebro.py`: **só sugere tags** (resumo e ideias são de outras ferramentas, por
    decisão do usuário). Dicionário de sinônimos sobre título + palavras-chave do YouTube
    (yt-dlp) primeiro; **Ollama local** (`gemma3:4b`) descreve assuntos de uma amostra,
    e o mesmo dicionário os traduz em tags (a IA não vê a lista).
  - `cofre.py`: grava a nota. **Nota existente: só as propriedades mudam, nunca o
    corpo** (é onde terceiros escrevem). `YT_COFRE` troca o cofre (testes).
  - **Tarefa agendada** (`agendar_cofre.ps1`, a cada 15 min): leva ao cofre o que vier
    da extensão (que não fala com o app). Tags conferidas no Obsidian: `tags_revisadas`
    marcada = o app nunca mais troca as tags. Propriedades que não são do app (`DO_APP`)
    são preservadas.
  - Os `.md` de `transcripts/` nunca são editados (reprocessar sobrescreve).
- `config/`: ajustes do usuário sem código (`tags.json`, `cerebro.json`).
- Testes Python em `tests/` (CI); testes da extensão em `extensao/testes/`. A IA é
  sempre simulada nos testes. Tela: `tests/navegador/` (Edge + Playwright, fora do CI;
  cofre temporário, transcrição simulada).

## Padrão visual

Tokens em `interface/estilo.css` (claro `:root`, escuro `.dark`), repetidos em
`extensao/popup/popup.css`. Sem cápsulas/selos. Contraste conferido por número.
Tema do app: botão único com fade linear; o popup segue o tema do sistema.

## Fluxo de Git

`direto na main` (projeto anterior a 24/11/2026): commit + push na `main` a cada feature.

## Armadilhas

- **PC com 16 GB de RAM sempre no limite e RTX 3050 de 6 GB: priorizar a GPU.** Modelo
  do Ollama tem de caber 100% na placa (`ollama ps` → `100% GPU`). `qwen2.5:7b` não
  coube (21% no processador). Manter `use_mmap: false` (sem ele o `llama-server` segura
  +1,8 GB de RAM) e `keep_alive` curto.
- **Nunca mostrar a lista de tags à IA local.** O `gemma3:4b` "escolhe" as primeiras
  da lista (vida-adulta, masculinidade...) em quase todo vídeo, com ou sem `enum`, com
  ou sem "na dúvida, não marque". Ela descreve assuntos em texto livre; o dicionário
  de sinônimos traduz para tags. E nada de "segundo cérebro" na instrução: virou tag
  em 22 de 54 vídeos.
- `.ps1` para o PowerShell 5.1 precisa ser salvo em UTF-8 **com BOM**, senão os acentos
  das mensagens saem trocados.
- O `winget install Ollama.Ollama` travou no download a noite inteira: baixar o
  instalador do GitHub oficial e conferir a assinatura.
- **Legenda do YouTube exige token anti-robô ("pot") desde 2025.** A URL de
  `captionTracks[].baseUrl` (`/api/timedtext`, com `exp=xpe`) volta **vazia** sem ele,
  e o token vale uma vez só (refazer a mesma URL também volta vazio). `get_transcript`
  chamado à mão responde 400 "Precondition check failed". Por isso a extensão **lê o
  painel "Transcrição" da página** (carregado por `get_panel` com a sessão do usuário).
  Testado em 10/11/2026.
- O painel tem duas versões: `transcript-segment-view-model` (nova, `PAmodern_transcript_view`)
  e `ytd-transcript-segment-renderer` (antiga, `engagement-panel-searchable-transcript`,
  em vídeos com capítulos). Num navegador de teste sem login, a antiga pode falhar no
  próprio YouTube (400); no navegador logado ela funciona.
- O botão "Mostrar transcrição" aparece **depois** de a página abrir: esperar por ele.
- `lerTranscricao` é serializada para a página: nada de import ou variável de fora.
- `Downloads\YouTube para Markdown` é uma **junção** para `transcripts/avulsos/` (a extensão
  só grava em Downloads). Desfazer só com `rmdir`; `Remove-Item -Recurse` ou excluir com
  conteúdo apaga as transcrições reais.
- No Windows, `--cookies-from-browser` do yt-dlp não funciona (DPAPI): use `cookies.txt`.
- Não tentar contornar detecção de automação do YouTube em teste.
