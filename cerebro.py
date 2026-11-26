#!/usr/bin/env python3
"""
cerebro.py — sugere as tags de assunto de uma transcrição, para o segundo cérebro.

Só tags: resumo e ideias são feitos depois, por outras ferramentas, em cima da nota
que o cofre.py grava no Obsidian.

As tags vêm de duas fontes, nesta ordem de confiança:
  1. dicionário de sinônimos (config/tags.json) aplicado ao título e às
     palavras-chave que o criador cadastrou no YouTube. Busca de palavra, sem IA;
  2. a IA local (Ollama), que lê o título, essas palavras e uma amostra do texto e
     descreve os assuntos com as próprias palavras; o mesmo dicionário traduz esses
     assuntos para tags da lista. Assunto sem tag correspondente vira sugestão de tag
     nova.

Teste rápido no terminal (imprime o resultado, não grava nada):
    python cerebro.py transcripts/avulsos/algum-video-ID.md

Só usa a biblioteca padrão do Python: o Ollama é um servidor local que responde
HTTP em 127.0.0.1:11434, então basta o urllib para conversar com ele.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yt_transcript_md as core

OLLAMA_URL = "http://127.0.0.1:11434"

# Modelo para a RTX 3050 de 6 GB deste PC. O gemma3 de 4 bilhões de parâmetros ocupa
# 2,9 GB e roda 100% na placa. O qwen2.5:7b (testado em 26/11/2026) precisava de 5,4 GB,
# transbordava 21% para o processador e apertava a RAM. O modelo em uso de fato vem de
# config/cerebro.json; este é o padrão se o arquivo faltar.
MODELO_PADRAO = "gemma3:4b"

# "Janela" de leitura do modelo, em tokens (pedaços de palavra; em português, ~1,5 por
# palavra). 8192 cabe na placa junto com o modelo, sem transbordar para a RAM.
JANELA_TOKENS = 8192

# Para escolher tags não é preciso ler o vídeo inteiro: uma amostra de até 2500
# palavras, espalhada do começo ao fim, mostra os assuntos. Cabe folgado na janela.
PALAVRAS_DA_AMOSTRA = 2500

# Tempo que o modelo fica carregado depois da última resposta. Curto de propósito:
# a RAM deste PC (16 GB) fica no limite com o modelo parado na memória.
MANTER_CARREGADO = "30s"

# Teto de tags por vídeo. Mais que isso, a tag deixa de dizer "do que trata".
MAX_TAGS = 6

# Quantas tags os assuntos da IA podem somar às do dicionário.
MAX_DA_IA = 2

CONFIG_TAGS = Path(__file__).parent / "config" / "tags.json"

# Um parágrafo da transcrição tem esta cara:
#   **[01:18](https://www.youtube.com/watch?v=ID&t=78s)** texto do parágrafo...
# O padrão abaixo separa três pedaços: o tempo escrito "01:18", os segundos "78" e
# o texto. Cada (...) é um "grupo" que o re.match devolve.
PARAGRAFO = re.compile(r"^\*\*\[(\d+:\d{2}(?::\d{2})?)\]\([^)]*?[?&]t=(\d+)s\)\*\*\s*(.*)$")


# --------------------------------------------------------------------------- #
# Leitura
# --------------------------------------------------------------------------- #


def carregar_tags(caminho: Path = CONFIG_TAGS) -> dict[str, str]:
    """Lê config/tags.json e devolve {tag: descrição}. Chaves com "_" são comentário."""
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return {tag: desc for tag, desc in dados["tags"].items() if not tag.startswith("_")}


def carregar_sinonimos(caminho: Path = CONFIG_TAGS) -> dict[str, list[str]]:
    """Lê a parte "sinonimos" de config/tags.json: {tag: [palavras que a indicam]}."""
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return {tag: lista for tag, lista in dados.get("sinonimos", {}).items()
            if not tag.startswith("_")}


def ler_transcricao(caminho: Path) -> dict:
    """Separa um .md do app em metadados (o frontmatter) e lista de parágrafos.

    Devolve {"meta": {...}, "paragrafos": [(segundos ou None, "mm:ss" ou "", texto)]}.
    """
    linhas = caminho.read_text(encoding="utf-8").splitlines()

    # Frontmatter: as linhas entre o primeiro "---" e o segundo, no formato chave: valor.
    meta: dict[str, str] = {}
    corpo_inicio = 0
    if linhas and linhas[0].strip() == "---":
        for i, linha in enumerate(linhas[1:], start=1):
            if linha.strip() == "---":
                corpo_inicio = i + 1
                break
            chave, _, valor = linha.partition(":")
            valor = valor.strip()
            if len(valor) >= 2 and valor[0] == valor[-1] == '"':
                valor = valor[1:-1].replace('\\"', '"')  # desfaz o yaml_escape do app
            meta[chave.strip()] = valor

    # Corpo: tudo depois de "## Transcrição". Linhas com tempo viram (segundos, tempo,
    # texto); transcrições salvas sem tempo viram (None, "", texto).
    paragrafos = []
    dentro = False
    for linha in linhas[corpo_inicio:]:
        if linha.startswith("## Transcrição"):
            dentro = True
            continue
        if not dentro or not linha.strip():
            continue
        achou = PARAGRAFO.match(linha)
        if achou:
            paragrafos.append((int(achou.group(2)), achou.group(1), achou.group(3)))
        else:
            paragrafos.append((None, "", linha.strip()))
    return {"meta": meta, "paragrafos": paragrafos, "caminho": str(caminho)}


def amostra(paragrafos: list, limite: int | None = None) -> str:
    """Texto de até `limite` palavras, com parágrafos espalhados pelo vídeo todo.

    Vídeo curto vai inteiro. Vídeo longo: pega 1 parágrafo a cada `passo`, para a
    amostra cobrir começo, meio e fim (os assuntos costumam mudar ao longo do vídeo).
    """
    # Lido aqui dentro, e não como valor padrão do parâmetro: o padrão é fixado uma vez
    # só, quando o Python cria a função, e não acompanharia mudança na constante.
    limite = limite or PALAVRAS_DA_AMOSTRA
    total = sum(len(p[2].split()) for p in paragrafos)
    passo = max(1, -(-total // limite))  # -(-a // b) = divisão arredondada para cima
    escolhidos, contagem = [], 0
    for p in paragrafos[::passo]:
        n = len(p[2].split())
        if escolhidos and contagem + n > limite:
            break
        escolhidos.append(p[2])
        contagem += n
    return "\n\n".join(escolhidos)


def _normalizar(texto: str) -> str:
    """ "Claude Code: Obsidian!" → " claude code obsidian ".

    Reaproveita o slugify do app (minúsculas, sem acento, só letras e números) e troca
    os hífens por espaço. Os espaços nas pontas deixam procurar palavra inteira com
    " palavra ": assim "ia" não é achado dentro de "amizade".
    """
    return " " + core.slugify(texto, max_len=10_000).replace("-", " ") + " "


def tags_por_sinonimo(textos: list[str], sinonimos: dict[str, list[str]]) -> list[str]:
    """Tags cujas palavras-chave aparecem em algum dos textos (título, tags do YouTube...).

    Não usa IA: é uma busca de palavra, então o resultado é sempre o mesmo e não erra
    por "imaginação". A ordem segue a da lista de sinônimos.
    """
    juntos = "".join(_normalizar(t) for t in textos if t)
    achadas = []
    for tag, palavras in sinonimos.items():
        if any(_normalizar(p) in juntos for p in palavras if p.strip()):
            achadas.append(tag)
    return achadas


def pistas_do_youtube(video_id: str) -> dict:
    """Busca no YouTube as palavras-chave que o criador cadastrou no vídeo.

    Devolve {"tags": [...], "hashtags": [...], "categorias": [...]}, ou listas vazias
    se não der (sem internet, vídeo removido): a sugestão segue só com o texto.
    As tags do YouTube são feitas para a busca do site (nome do canal, ano, variações
    da mesma palavra), por isso servem de PISTA e não viram tag do cofre direto.
    """
    vazio = {"tags": [], "hashtags": [], "categorias": []}
    base = core.ytdlp_base_cmd()
    if not base:
        return vazio
    # %(.{tags,categories,description})j = imprime só esses três campos, em JSON.
    cmd = base + ["--skip-download", "--no-warnings", "--print",
                  "%(.{tags,categories,description})j", core.watch_url(video_id)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                              timeout=90)
        dados = json.loads(proc.stdout.strip().splitlines()[-1])
    except (subprocess.SubprocessError, OSError, ValueError, IndexError):
        return vazio
    descricao = dados.get("description") or ""
    hashtags = list(dict.fromkeys(re.findall(r"#(\w+)", descricao)))
    return {
        "tags": dados.get("tags") or [],
        "hashtags": hashtags,
        "categorias": dados.get("categories") or [],
    }


# --------------------------------------------------------------------------- #
# Conversa com o Ollama
# --------------------------------------------------------------------------- #


def ollama_disponivel(modelo: str = MODELO_PADRAO) -> tuple[bool, str]:
    """Confere se o Ollama está rodando e se o modelo já foi baixado.

    Devolve (True, "") quando dá para usar, ou (False, "o que fazer") quando não.
    """
    try:
        with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=3) as resp:
            nomes = {m["name"] for m in json.load(resp).get("models", [])}
    except (urllib.error.URLError, OSError):
        return False, "O Ollama não está rodando. Abra o Ollama pelo menu Iniciar."
    if modelo not in nomes and f"{modelo}:latest" not in nomes:
        return False, f"Falta baixar o modelo. No terminal: ollama pull {modelo}"
    return True, ""


def _chamar(modelo: str, sistema: str, usuario: str, formato: dict) -> dict:
    """Faz uma pergunta ao Ollama e devolve a resposta já convertida de JSON.

    `formato` é um JSON Schema: o Ollama obriga o modelo a responder exatamente
    naquela forma (campos e tipos). Sem isso o modelo às vezes responde com texto
    solto e o programa não teria como ler.
    """
    pedido = {
        "model": modelo,
        "messages": [
            {"role": "system", "content": sistema},
            {"role": "user", "content": usuario},
        ],
        "format": formato,
        "stream": False,
        # Quanto tempo o modelo fica na memória depois de responder. O padrão do Ollama
        # é 5 min; aqui é curto para devolver a placa e a RAM logo ao resto do PC.
        "keep_alive": MANTER_CARREGADO,
        # temperatura baixa = respostas mais estáveis, menos "criativas".
        # use_mmap False: sem isso o Ollama mantém uma cópia do arquivo do modelo
        # "espelhada" na RAM mesmo com ele 100% na placa de vídeo (medido: 3 GB a mais).
        "options": {"temperature": 0.2, "num_ctx": JANELA_TOKENS, "use_mmap": False},
    }
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=json.dumps(pedido).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    # Tempo limite folgado: a primeira chamada carrega o modelo na placa de vídeo.
    with urllib.request.urlopen(req, timeout=600) as resp:
        resposta = json.load(resp)
    return json.loads(resposta["message"]["content"])


# Formato da resposta: só uma lista de assuntos em texto livre.
#
# A IA NÃO vê a lista de tags. Testado em 26/11/2026 nos 54 vídeos: mostrando a lista,
# o gemma3:4b somava as primeiras dela (vida-adulta, masculinidade, relacionamentos)
# até em vídeo de programação, com ou sem trava "enum" e com instrução de "na dúvida,
# não marque". Descrever o assunto com as próprias palavras ele faz bem; traduzir
# esses assuntos para a lista é trabalho do dicionário de sinônimos, no código.
FORMATO = {
    "type": "object",
    "properties": {"assuntos": {"type": "array", "items": {"type": "string"}}},
    "required": ["assuntos"],
}

INSTRUCOES = (
    "Você descreve do que um vídeo do YouTube trata. Responda em JSON.\n"
    "- assuntos: de 2 a 4 assuntos CENTRAIS do vídeo, cada um com 1 a 3 palavras, em "
    "português, minúsculas (ex.: 'finanças pessoais', 'aprender inglês', 'design de "
    "sites'). Só o tema principal; nada que apareça de passagem. As palavras-chave do "
    "YouTube, quando vierem, são a melhor pista."
)


def _mensagem(meta: dict, pistas: dict, texto: str) -> str:
    """Título, canal, pistas do YouTube e a amostra do texto, nessa ordem."""
    linhas = [f"Título: {meta.get('title', '')}", f"Canal: {meta.get('channel', '')}"]
    palavras = pistas.get("tags", []) + [f"#{h}" for h in pistas.get("hashtags", [])]
    if palavras:
        linhas.append("Palavras-chave do YouTube: " + ", ".join(palavras[:40]))
    return "\n".join(linhas) + "\n\nTrechos da transcrição:\n" + texto


def _com_nomes(sinonimos: dict[str, list[str]], tags: dict[str, str]) -> dict[str, list[str]]:
    """Sinônimos + o próprio nome de cada tag ("vida-adulta" também acha "vida adulta")."""
    completo = {t: list(sinonimos.get(t, [])) for t in tags}
    for tag in tags:
        completo[tag].append(tag.replace("-", " "))
    return completo


def sugerir_tags(
    transcricao: dict,
    tags: dict[str, str] | None = None,
    modelo: str = MODELO_PADRAO,
    pistas: dict | None = None,
    sinonimos: dict[str, list[str]] | None = None,
    usar_ia: bool = True,
) -> dict:
    """Sugere as tags de uma transcrição (o dicionário de `ler_transcricao`).

    1. dicionário sobre o título e as palavras-chave do YouTube;
    2. a IA descreve os assuntos centrais com as próprias palavras, e o mesmo
       dicionário traduz esses assuntos para tags da lista (no máximo MAX_DA_IA novas);
    3. assunto que não vira tag nenhuma vira sugestão de tag nova (no máximo 2).

    `pistas` pode vir pronto (testes); se não vier, é buscado no YouTube.
    `usar_ia` False: só o passo 1 (para quando o Ollama não está disponível).
    """
    tags = tags if tags is not None else carregar_tags()
    dicionario = _com_nomes(sinonimos if sinonimos is not None else carregar_sinonimos(), tags)
    meta = transcricao["meta"]
    if pistas is None:
        pistas = pistas_do_youtube(meta.get("video_id", ""))

    textos = [meta.get("title", "")] + pistas.get("tags", []) + pistas.get("hashtags", [])
    ja_achadas = tags_por_sinonimo(textos, dicionario)

    inicio = time.monotonic()
    assuntos: list[str] = []
    if usar_ia:
        resposta = _chamar(modelo, INSTRUCOES,
                           _mensagem(meta, pistas, amostra(transcricao["paragrafos"])), FORMATO)
        assuntos = [a.strip() for a in resposta.get("assuntos", []) if str(a).strip()][:4]

    da_ia, novas = [], []
    for assunto in assuntos:
        achadas = tags_por_sinonimo([assunto], dicionario)
        da_ia += [t for t in achadas if t not in ja_achadas and t not in da_ia]
        tag_nova = core.slugify(assunto, max_len=40)
        if not achadas and tag_nova and tag_nova not in {n["tag"] for n in novas}:
            novas.append({"tag": tag_nova, "motivo": f"assunto apontado pela IA: {assunto}"})

    return {
        # As do dicionário vêm primeiro e sempre ficam; a IA soma no máximo MAX_DA_IA.
        "tags": (ja_achadas + da_ia[:MAX_DA_IA])[:MAX_TAGS],
        "tags_novas": novas[:2],
        "tags_dicionario": ja_achadas,
        "assuntos": assuntos,
        "palavras_youtube": pistas.get("tags", []),
        "hashtags_youtube": pistas.get("hashtags", []),
        "modelo": modelo if usar_ia else "",
        "segundos_gastos": round(time.monotonic() - inicio, 1),
    }


# --------------------------------------------------------------------------- #
# Linha de comando (para testar)
# --------------------------------------------------------------------------- #


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Sugere tags de transcrições com a IA local.")
    parser.add_argument("arquivos", nargs="+", type=Path, help="um ou mais .md de transcripts/")
    parser.add_argument("--modelo", default=MODELO_PADRAO)
    args = parser.parse_args()

    ok, dica = ollama_disponivel(args.modelo)
    if not ok:
        print(dica, file=sys.stderr)
        return 1

    for arquivo in args.arquivos:
        print(f"\n=== {arquivo.name}", file=sys.stderr)
        resultado = sugerir_tags(ler_transcricao(arquivo), modelo=args.modelo)
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
