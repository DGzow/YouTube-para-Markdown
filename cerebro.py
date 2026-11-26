#!/usr/bin/env python3
"""
cerebro.py — lê uma transcrição e pede à IA local (Ollama) um resumo, as ideias
principais (com o tempo do vídeo) e as tags de assunto.

É a primeira peça do "segundo cérebro": o app transcreve, este módulo entende o
conteúdo, e depois a nota vai para o cofre do Obsidian.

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
# 2,9 GB e roda 100% na placa. O qwen2.5:7b (testado em 27/11/2026) precisava de 5,4 GB,
# transbordava 21% para o processador e apertava a RAM. Trocável por argumento.
MODELO_PADRAO = "gemma3:4b"

# "Janela" de leitura do modelo, em tokens (pedaços de palavra; em português, ~1,5 por
# palavra). 8192 cabe na placa junto com o modelo. Janela maior transbordaria para a
# memória comum e ficaria bem mais lento.
JANELA_TOKENS = 8192

# Quantas palavras de transcrição mandamos por vez. 3000 palavras ≈ 4500-5000 tokens,
# o que deixa espaço na janela para as instruções e para a resposta.
PALAVRAS_POR_BLOCO = 3000

CONFIG_TAGS = Path(__file__).parent / "config" / "tags.json"
CONFIG_CORRECOES = Path(__file__).parent / "config" / "correcoes.json"

# Teto de ideias por vídeo: o gemma, solto, chegou a mandar 13.
MAX_IDEIAS = 8

# Tempo que o modelo fica carregado depois da última resposta. Curto de propósito:
# a RAM deste PC (16 GB) fica no limite com o modelo parado na memória.
MANTER_CARREGADO = "30s"

# Teto de tags por vídeo. Mais que isso, a tag deixa de dizer "do que trata".
MAX_TAGS = 6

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


def carregar_correcoes(caminho: Path = CONFIG_CORRECOES) -> dict[str, str]:
    """Lê config/correcoes.json: {"erro": "certo"}. Sem o arquivo, nenhuma correção."""
    if not caminho.exists():
        return {}
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return dados.get("correcoes", {})


def corrigir(texto: str, correcoes: dict[str, str]) -> str:
    """Troca cada erro conhecido pela grafia certa, ignorando maiúsculas.

    \\b é "fronteira de palavra": "Cloud Code" é trocado, mas "Cloud Codes" não.
    re.escape trata pontos e outros símbolos do erro como texto comum.
    """
    for errado, certo in correcoes.items():
        texto = re.sub(rf"\b{re.escape(errado)}\b", certo, texto, flags=re.IGNORECASE)
    return texto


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
    se não der (sem internet, vídeo removido): a análise segue só com a transcrição.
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


def _blocos(paragrafos: list, limite: int | None = None) -> list[list]:
    """Agrupa parágrafos em blocos de até `limite` palavras, sem cortar parágrafo."""
    # Lido aqui dentro, e não como valor padrão do parâmetro: o padrão é fixado uma vez
    # só, quando o Python cria a função, e não acompanharia mudança na constante.
    limite = limite or PALAVRAS_POR_BLOCO
    blocos, atual, contagem = [], [], 0
    for p in paragrafos:
        n = len(p[2].split())
        if atual and contagem + n > limite:
            blocos.append(atual)
            atual, contagem = [], 0
        atual.append(p)
        contagem += n
    if atual:
        blocos.append(atual)
    return blocos


def _texto_do_bloco(bloco: list) -> str:
    """Remonta o bloco como texto com o tempo entre colchetes: "[01:18] texto"."""
    return "\n\n".join(f"[{tempo}] {texto}" if tempo else texto for _, tempo, texto in bloco)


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
    naquela forma (campos, tipos e, nas tags, só valores da lista). Sem isso o modelo
    às vezes responde com texto solto e o programa não teria como ler.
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
    with urllib.request.urlopen(req, timeout=900) as resp:
        resposta = json.load(resp)
    return json.loads(resposta["message"]["content"])


# Formatos de resposta (JSON Schema). "ideia" + "tempo" permite o link clicável.
_IDEIA = {
    "type": "object",
    "properties": {"ideia": {"type": "string"}, "tempo": {"type": "string"}},
    "required": ["ideia", "tempo"],
}


def _formato_final() -> dict:
    return {
        "type": "object",
        "properties": {
            "resumo": {"type": "string"},
            "ideias": {"type": "array", "items": _IDEIA},
            # As tags vêm como texto livre, e _arrumar descarta o que não está na lista.
            # Travar com "enum" foi testado em 27/11/2026 e piorou: o modelo de 7B,
            # forçado a escolher, pegava as primeiras tags da lista em ordem.
            "tags": {"type": "array", "items": {"type": "string"}},
            "tags_novas": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"tag": {"type": "string"}, "motivo": {"type": "string"}},
                    "required": ["tag", "motivo"],
                },
            },
        },
        "required": ["resumo", "ideias", "tags", "tags_novas"],
    }


_FORMATO_BLOCO = {
    "type": "object",
    "properties": {"ideias": {"type": "array", "items": _IDEIA}},
    "required": ["ideias"],
}


def _instrucoes_finais(tags: dict[str, str]) -> str:
    lista = "\n".join(f"- {tag}: {desc}" for tag, desc in tags.items())
    return (
        "Você organiza um segundo cérebro pessoal a partir de vídeos do YouTube. "
        "Responda sempre em português do Brasil, em JSON.\n\n"
        "Campos:\n"
        "- resumo: 2 a 4 frases com a mensagem central, afirmadas diretamente. Proibido "
        "começar com 'O vídeo', 'Neste vídeo' ou 'O autor'. Exemplo bom: 'Amizade na "
        "vida adulta exige energia e iniciativa...'.\n"
        "- ideias: de 4 a 8 ideias principais, cada uma numa frase completa que se "
        "entenda sozinha, com o tempo mm:ss do trecho onde ela aparece.\n"
        "- tags: de 2 a 5 tags COPIADAS EXATAMENTE da lista abaixo, as que descrevem o "
        "ASSUNTO principal. Ignore assuntos que aparecem só de passagem. As palavras-chave "
        "do YouTube, quando vierem, são a melhor pista do assunto.\n"
        "- tags_novas: no máximo 2 tags que faltam na lista para descrever bem este "
        "vídeo (minúsculas, sem acento, com hífen), com o motivo. Lista vazia se a lista "
        "atual já cobre o assunto.\n\n"
        "A transcrição é automática e erra nomes próprios: confie no título e nas "
        "palavras-chave para a grafia certa (ex.: 'Cloud Code' na fala é 'Claude Code').\n\n"
        f"Tags disponíveis:\n{lista}"
    )


def _cabecalho(meta: dict, pistas: dict, ja_achadas: list[str]) -> str:
    """Primeiras linhas da mensagem: título, canal e as pistas do YouTube, se houver."""
    linhas = [f"Título: {meta.get('title', '')}", f"Canal: {meta.get('channel', '')}"]
    palavras = pistas.get("tags", []) + [f"#{h}" for h in pistas.get("hashtags", [])]
    if palavras:
        linhas.append("Palavras-chave do YouTube: " + ", ".join(palavras[:40]))
    if ja_achadas:
        linhas.append("Tags já confirmadas pelas palavras-chave (mantenha e complete): "
                      + ", ".join(ja_achadas))
    return "\n".join(linhas) + "\n\n"


def analisar(
    transcricao: dict,
    tags: dict[str, str] | None = None,
    modelo: str = MODELO_PADRAO,
    progresso=None,
    pistas: dict | None = None,
    sinonimos: dict[str, list[str]] | None = None,
    correcoes: dict[str, str] | None = None,
) -> dict:
    """Analisa uma transcrição (o dicionário de `ler_transcricao`).

    As tags vêm de duas fontes, nesta ordem de confiança:
      1. dicionário de sinônimos aplicado ao título + palavras-chave do YouTube
         (sem IA: busca de palavra, não erra por imaginação);
      2. a IA, que recebe essas pistas e completa o que faltar.

    Vídeo curto: uma chamada só, com o texto inteiro.
    Vídeo longo: primeiro tira as ideias de cada bloco ("mapa"), depois junta essas
    ideias numa chamada final que escreve o resumo e escolhe as tags ("redução").
    `progresso`, se vier, é uma função chamada com mensagens de andamento.
    `pistas` pode vir pronto (testes); se não vier, é buscado no YouTube.
    """
    tags = tags if tags is not None else carregar_tags()
    sinonimos = sinonimos if sinonimos is not None else carregar_sinonimos()
    avisar = progresso or (lambda _msg: None)
    meta = transcricao["meta"]

    if pistas is None:
        avisar("buscando as palavras-chave no YouTube")
        pistas = pistas_do_youtube(meta.get("video_id", ""))
    textos = [meta.get("title", "")] + pistas.get("tags", []) + pistas.get("hashtags", [])
    ja_achadas = [t for t in tags_por_sinonimo(textos, sinonimos) if t in tags]

    cabecalho = _cabecalho(meta, pistas, ja_achadas)
    blocos = _blocos(transcricao["paragrafos"])
    inicio = time.monotonic()

    if len(blocos) <= 1:
        avisar("lendo o vídeo inteiro")
        texto = _texto_do_bloco(blocos[0]) if blocos else ""
        resultado = _chamar(
            modelo, _instrucoes_finais(tags), cabecalho + "Transcrição:\n" + texto,
            _formato_final(),
        )
    else:
        ideias_parciais = []
        for i, bloco in enumerate(blocos, start=1):
            avisar(f"lendo a parte {i} de {len(blocos)}")
            parcial = _chamar(
                modelo,
                "Extraia em português do Brasil, em JSON, as 3 a 6 ideias principais "
                "deste trecho de vídeo, cada uma numa frase completa, com o tempo "
                "[mm:ss] do trecho onde aparece.",
                cabecalho + f"Trecho {i} de {len(blocos)}:\n" + _texto_do_bloco(bloco),
                _FORMATO_BLOCO,
            )
            ideias_parciais += parcial.get("ideias", [])
        avisar("juntando as partes")
        lista = "\n".join(f"[{d.get('tempo', '')}] {d.get('ideia', '')}" for d in ideias_parciais)
        resultado = _chamar(
            modelo, _instrucoes_finais(tags),
            cabecalho + "Ideias extraídas de cada parte do vídeo, em ordem:\n" + lista,
            _formato_final(),
        )

    final = _arrumar(resultado, tags, transcricao, modelo, time.monotonic() - inicio,
                     correcoes if correcoes is not None else carregar_correcoes())
    # As tags do dicionário vêm primeiro e sempre ficam; a IA só acrescenta.
    final["tags"] = list(dict.fromkeys(ja_achadas + final["tags"]))[:MAX_TAGS]
    final["tags_dicionario"] = ja_achadas
    final["palavras_youtube"] = pistas.get("tags", [])
    final["hashtags_youtube"] = pistas.get("hashtags", [])
    return final


# --------------------------------------------------------------------------- #
# Conferência da resposta
# --------------------------------------------------------------------------- #


def _segundos(tempo: str) -> int | None:
    """ "01:18" → 78; "1:02:03" → 3723; "[00:39] - [01:18]" → 39; sem tempo → None.

    Pega o PRIMEIRO tempo que aparecer no texto: o modelo às vezes responde um
    intervalo ou põe colchetes, e no primeiro teste metade das ideias perdeu o link
    porque a leitura exigia o formato exato.
    """
    achou = re.search(r"\d{1,2}(?::\d{2}){1,2}", tempo or "")
    if not achou:
        return None
    total = 0
    for p in achou.group(0).split(":"):
        total = total * 60 + int(p)
    return total


def _arrumar(bruto: dict, tags: dict, transcricao: dict, modelo: str, gasto: float,
             correcoes: dict[str, str] | None = None) -> dict:
    """Não confia cegamente no modelo: confere tags, tempos e textos antes de devolver."""
    correcoes = correcoes or {}
    # Tags: sem repetição, só da lista. Uma "nova" que já existe na lista vai para tags.
    # slugify: "Claude Code" ou "claude code" viram "claude-code" antes de comparar.
    normalizadas = (core.slugify(t, max_len=40) for t in bruto.get("tags", []))
    escolhidas = list(dict.fromkeys(t for t in normalizadas if t in tags))
    novas = []
    for item in bruto.get("tags_novas", [])[:2]:
        tag = core.slugify(item.get("tag", ""), max_len=40)
        if not tag:
            continue
        if tag in tags:
            if tag not in escolhidas:
                escolhidas.append(tag)
        elif tag not in {n["tag"] for n in novas}:
            novas.append({"tag": tag, "motivo": item.get("motivo", "").strip()})

    # Tempos: o modelo às vezes inventa um tempo que não existe. Encaixamos no início
    # do parágrafo mais próximo que começa antes daquele ponto (ou descartamos o tempo).
    inicios = sorted(s for s, _, _ in transcricao["paragrafos"] if s is not None)
    ideias = []
    for item in bruto.get("ideias", []):
        # O gemma repete o tempo no fim da frase ("...interagir (00:39)"). O link já
        # mostra o tempo, então tiramos: o regex pega "(mm:ss)" ou "[mm:ss]" no final.
        texto = re.sub(r"\s*[(\[]\d{1,2}(?::\d{2}){1,2}[)\]]\.?\s*$", "",
                       item.get("ideia", "")).strip()
        if not texto:
            continue
        if len(ideias) == MAX_IDEIAS:
            break
        texto = corrigir(texto, correcoes)
        seg = _segundos(item.get("tempo", ""))
        if seg is not None and inicios:
            anteriores = [s for s in inicios if s <= seg]
            seg = anteriores[-1] if anteriores else inicios[0]
        else:
            seg = None
        ideias.append({"ideia": texto, "segundos": seg,
                       "tempo": core.format_ts(seg) if seg is not None else ""})

    return {
        "resumo": corrigir(bruto.get("resumo", "").strip(), correcoes),
        "ideias": ideias,
        "tags": escolhidas,
        "tags_novas": novas,
        "modelo": modelo,
        "segundos_gastos": round(gasto, 1),
    }


# --------------------------------------------------------------------------- #
# Linha de comando (para testar)
# --------------------------------------------------------------------------- #


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Analisa transcrições com a IA local (Ollama).")
    parser.add_argument("arquivos", nargs="+", type=Path, help="um ou mais .md de transcripts/")
    parser.add_argument("--modelo", default=MODELO_PADRAO)
    args = parser.parse_args()

    ok, dica = ollama_disponivel(args.modelo)
    if not ok:
        print(dica, file=sys.stderr)
        return 1

    for arquivo in args.arquivos:
        print(f"\n=== {arquivo.name}", file=sys.stderr)
        resultado = analisar(
            ler_transcricao(arquivo), modelo=args.modelo,
            progresso=lambda msg: print(f"  {msg}...", file=sys.stderr),
        )
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
