#!/usr/bin/env python3
"""
cofre.py — põe cada transcrição no cofre do Obsidian (o segundo cérebro), com tags.

A transcrição original continua em transcripts/ (o app nunca a edita). Aqui nasce
uma cópia como nota, no cofre configurado em config/cerebro.json:
    propriedades (tags, canal, link, datas) → título → transcrição completa.

Resumo, ideias e o resto são escritos depois na própria nota, por outras
ferramentas. Por isso, quando a nota já existe, o app só atualiza as propriedades
e nunca reescreve o corpo.

Também processa as transcrições que já existem (sempre primeiro só listando):
    python cofre.py              lista o que seria gravado, sem gravar nada
    python cofre.py --apply      sugere as tags e grava no cofre o que ainda falta
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
from datetime import date, datetime
from pathlib import Path

import cerebro
import yt_transcript_md as core

RAIZ = Path(__file__).parent
TRANSCRIPTS_DIR = RAIZ / "transcripts"
CONFIG_CEREBRO = RAIZ / "config" / "cerebro.json"

# Só uma sugestão de tags por vez: o servidor atende pedidos em paralelo, mas a placa
# de vídeo não comporta o modelo carregado duas vezes.
_uma_ia_por_vez = threading.Lock()


# --------------------------------------------------------------------------- #
# Configuração
# --------------------------------------------------------------------------- #


def configuracao(caminho: Path = CONFIG_CEREBRO) -> dict:
    """Lê config/cerebro.json, caindo nos valores-padrão se faltar algo (nunca quebra)."""
    padrao = {"pasta_cofre": str(Path.home() / "Segundo Cérebro"),
              "pasta_videos": "Vídeos", "modelo": cerebro.MODELO_PADRAO}
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        dados = {}
    conf = {**padrao, **{k: v for k, v in dados.items() if not k.startswith("_") and v}}
    # YT_COFRE troca o cofre sem editar o arquivo: é como os testes apontam para uma
    # pasta temporária e nunca gravam no cofre de verdade.
    if os.environ.get("YT_COFRE"):
        conf["pasta_cofre"] = os.environ["YT_COFRE"]
    return conf


def pasta_videos(conf: dict | None = None) -> Path:
    conf = conf or configuracao()
    return Path(conf["pasta_cofre"]) / conf["pasta_videos"]


# --------------------------------------------------------------------------- #
# Localizar arquivos
# --------------------------------------------------------------------------- #


def achar_transcricao(video_id: str) -> Path | None:
    """O .md mais recente deste vídeo em transcripts/ (o nome termina com o ID).

    A tela manda só o ID do vídeo, nunca um caminho: assim ninguém consegue pedir
    ao servidor para ler um arquivo fora da pasta de transcrições.
    """
    if not re.fullmatch(r"[\w-]{11}", video_id or ""):
        return None
    achados = [p for p in TRANSCRIPTS_DIR.rglob(f"*{video_id}.md") if p.stem[-11:] == video_id]
    return max(achados, key=lambda p: p.stat().st_mtime) if achados else None


def achar_nota(video_id: str, pasta: Path) -> Path | None:
    """A nota do cofre que tem `video_id: <ID>` nas propriedades, se já existir."""
    if not pasta.is_dir():
        return None
    marca = f"video_id: {video_id}\n"
    for nota in pasta.glob("*.md"):
        try:
            with nota.open(encoding="utf-8") as f:
                cabeca = f.read(3000)  # as propriedades ficam no topo; não lê o resto
        except OSError:
            continue
        if marca in cabeca:
            return nota
    return None


def nome_da_nota(titulo: str) -> str:
    """Título do vídeo → nome de arquivo aceito pelo Windows e pelo Obsidian.

    Tira os caracteres proibidos no Windows (\\ / : * ? " < > |) e os que o Obsidian
    usa em links ([ ] # ^), troca por espaço e corta em 100 caracteres.
    """
    limpo = re.sub(r'[\\/:*?"<>|\[\]#^]+', " ", titulo)
    limpo = re.sub(r"\s+", " ", limpo).strip(" .")
    return limpo[:100].rstrip(" .") or "Sem título"


def nome_do_canal(canal: str) -> str:
    """Nome do canal pronto para virar [[link]]: "Edson Castro [Oficial]" quebraria o link."""
    return nome_da_nota(canal.replace("[", "(").replace("]", ")")) if canal else ""


# --------------------------------------------------------------------------- #
# Montar e gravar a nota
# --------------------------------------------------------------------------- #


def _yaml(valor) -> str:
    """Texto seguro para as propriedades. Truque: uma string JSON é YAML válido."""
    return json.dumps(valor, ensure_ascii=False)


def _data_br(iso: str) -> str:
    """ "2026-11-16 14:55" → "16/11/2026". O que se lê na nota é sempre DD/MM/AAAA."""
    try:
        return datetime.strptime(iso[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return ""


# Propriedades que o app escreve. Qualquer outra que exista na nota (posta por você ou
# por outra ferramenta no Obsidian) é mantida quando o app atualiza a nota.
DO_APP = {"titulo", "canal", "url", "video_id", "duracao", "transcrito_em", "atualizado_em",
          "tags_por", "tags_revisadas", "tags", "tags_sugeridas", "palavras_youtube"}


def propriedades(meta: dict, sugestao: dict, tags: list[str] | None = None,
                 revisadas: bool = False) -> str:
    """O bloco de propriedades (frontmatter) da nota, com as linhas "---" em volta.

    `tags` substitui as da sugestão (usado para manter tags já revisadas).
    Datas em ISO aqui de propósito: é o formato que o Obsidian reconhece como data. Na
    parte que se lê, elas aparecem em DD/MM/AAAA.
    """
    canal = nome_do_canal(meta.get("channel", ""))
    tags = sugestao.get("tags", []) if tags is None else tags
    linhas = [
        "---",
        f"titulo: {_yaml(meta.get('title', ''))}",
        f"canal: {_yaml(f'[[{canal}]]' if canal else '')}",
        f"url: {core.watch_url(meta.get('video_id', ''))}",
        f"video_id: {meta.get('video_id', '')}",
        f"duracao: {_yaml(meta.get('duration', ''))}",
        f"transcrito_em: {meta.get('extracted_at', '')[:10]}",
        f"atualizado_em: {date.today().isoformat()}",
        # "dicionario" = IA estava fora do ar; a tarefa agendada refaz quando ela voltar
        f"tags_por: {_yaml(sugestao.get('modelo') or 'dicionario')}",
        # Caixinha no Obsidian. Marcada = tags conferidas por você: o app não mexe mais.
        f"tags_revisadas: {'true' if revisadas else 'false'}",
        "tags:",
        *[f"  - {t}" for t in tags],
    ]
    sugeridas = [n["tag"] for n in sugestao.get("tags_novas", [])]
    if sugeridas:
        linhas += ["tags_sugeridas:", *[f"  - {t}" for t in sugeridas]]
    palavras = sugestao.get("palavras_youtube") or []
    if palavras:
        linhas += ["palavras_youtube:", *[f"  - {_yaml(p)}" for p in palavras]]
    return "\n".join(linhas + ["---"]) + "\n"


def _frontmatter(texto: str) -> tuple[str, str]:
    """Separa a nota em (propriedades sem os "---", resto do texto)."""
    achou = re.match(r"---\n(.*?)\n---\n", texto, flags=re.DOTALL)
    return (achou.group(1), texto[achou.end():]) if achou else ("", texto)


def _por_chave(frontmatter: str) -> dict[str, str]:
    """ "chave: valor" + linhas recuadas abaixo dela (itens de lista) → {chave: bloco}.

    Linha que começa sem espaço abre uma propriedade nova; linhas recuadas ("  - x")
    pertencem à propriedade de cima. Sem biblioteca de YAML: o app só usa esse formato,
    que é também o que o Obsidian grava.
    """
    blocos: dict[str, str] = {}
    chave = None
    for linha in frontmatter.splitlines():
        if linha and not linha[0].isspace() and ":" in linha:
            chave = linha.split(":", 1)[0].strip()
            blocos[chave] = linha
        elif chave:
            blocos[chave] += "\n" + linha
    return blocos


def tags_da_nota(texto: str) -> tuple[list[str], bool]:
    """(tags, tags_revisadas) lidas das propriedades de uma nota."""
    blocos = _por_chave(_frontmatter(texto)[0])
    tags = re.findall(r"^\s+-\s+\"?([^\"\n]+?)\"?\s*$", blocos.get("tags", ""), flags=re.MULTILINE)
    revisadas = blocos.get("tags_revisadas", "").split(":", 1)[-1].strip().lower() == "true"
    return tags, revisadas


def corpo(transcricao: dict) -> str:
    """Título, linha do canal e a transcrição completa, com os tempos clicáveis."""
    meta = transcricao["meta"]
    url = core.watch_url(meta.get("video_id", ""))
    canal = nome_do_canal(meta.get("channel", ""))

    cabecalho = [f"[[{canal}]]"] if canal else []
    cabecalho.append(f"[Assistir no YouTube]({url})")
    if meta.get("duration"):
        cabecalho.append(meta["duration"])
    if _data_br(meta.get("extracted_at", "")):
        cabecalho.append(f"transcrito em {_data_br(meta['extracted_at'])}")

    linhas = ["", f"# {meta.get('title', '')}", "", "> " + " · ".join(cabecalho), "",
              "## Transcrição", ""]
    for segundos, tempo, texto in transcricao["paragrafos"]:
        if segundos is not None:
            linhas += [f"**[{tempo}]({url}&t={segundos}s)** {texto}", ""]
        else:
            linhas += [texto, ""]
    return "\n".join(linhas).rstrip() + "\n"


def _trocar_propriedades(texto: str, novas: str) -> str:
    """Troca as propriedades do app pelas novas e mantém as que não são dele."""
    antigo, resto = _frontmatter(texto)
    alheias = [bloco for chave, bloco in _por_chave(antigo).items() if chave not in DO_APP]
    if alheias:  # entram antes do "---" de fechamento
        novas = novas[: -len("---\n")] + "\n".join(alheias) + "\n---\n"
    return novas + (resto if antigo else "\n" + texto)


def gravar_nota(transcricao: dict, sugestao: dict, conf: dict | None = None) -> tuple[Path, bool]:
    """Cria a nota do vídeo no cofre, ou só atualiza as propriedades se ela já existe.

    Devolve (caminho, criou). Nota existente nunca tem o corpo reescrito: é ali que
    resumo e anotações de outras ferramentas ficam. E se as tags dela já foram
    revisadas (caixinha `tags_revisadas` marcada), elas também ficam como estão.
    """
    pasta = pasta_videos(conf)
    pasta.mkdir(parents=True, exist_ok=True)
    meta = transcricao["meta"]
    vid = meta.get("video_id", "")

    existente = achar_nota(vid, pasta)
    if existente:
        texto = existente.read_text(encoding="utf-8")
        tags_atuais, revisadas = tags_da_nota(texto)
        novas = propriedades(meta, sugestao, tags=tags_atuais if revisadas else None,
                             revisadas=revisadas)
        existente.write_text(_trocar_propriedades(texto, novas), encoding="utf-8")
        return existente, False

    destino = pasta / f"{nome_da_nota(meta.get('title') or vid)}.md"
    # Outro vídeo com o mesmo título já ocupa o nome: o ID diferencia os dois.
    if destino.exists():
        destino = pasta / f"{destino.stem} ({vid}).md"
    destino.write_text(propriedades(meta, sugestao) + corpo(transcricao), encoding="utf-8")
    return destino, True


def trocar_tags(nota: Path, tags: list[str]) -> None:
    """Troca só a lista de tags nas propriedades da nota e marca como revisadas.

    Usado pelo "Atualizar tags" da tela: quem clicou conferiu as tags, então a nota
    passa a ter `tags_revisadas: true` e o app não as troca mais.
    """
    texto = nota.read_text(encoding="utf-8")
    novo_bloco = "tags:\n" + "".join(f"  - {t}\n" for t in tags)
    # "tags:" seguido das linhas "  - algo", até a próxima propriedade.
    texto, trocas = re.subn(r"^tags:\n(?:  - .*\n)*", novo_bloco, texto, count=1,
                            flags=re.MULTILINE)
    if not trocas:
        raise ValueError("a nota não tem a lista de tags nas propriedades")
    texto = re.sub(r"^atualizado_em: .*$", f"atualizado_em: {date.today().isoformat()}",
                   texto, count=1, flags=re.MULTILINE)
    texto, marcou = re.subn(r"^tags_revisadas: .*$", "tags_revisadas: true", texto, count=1,
                            flags=re.MULTILINE)
    if not marcou:  # nota antiga, de antes da caixinha existir
        texto = texto.replace("\ntags:\n", "\ntags_revisadas: true\ntags:\n", 1)
    nota.write_text(texto, encoding="utf-8")


def acrescentar_tags_na_lista(novas: list[dict], caminho: Path = cerebro.CONFIG_TAGS) -> list[str]:
    """Põe em config/tags.json as tags novas que a pessoa aprovou. Devolve as acrescentadas."""
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    acrescentadas = []
    for item in novas:
        tag = core.slugify(item.get("tag", ""), max_len=40)
        if tag and tag not in dados["tags"]:
            dados["tags"][tag] = item.get("motivo") or tag.replace("-", " ")
            acrescentadas.append(tag)
    if acrescentadas:
        caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    return acrescentadas


# --------------------------------------------------------------------------- #
# Fluxo completo: sugerir tags + gravar
# --------------------------------------------------------------------------- #


def processar(video_id: str) -> dict:
    """Sugere as tags do vídeo e grava a nota no cofre.

    Sem IA disponível, grava mesmo assim, com as tags do dicionário. Devolve tudo
    que a tela precisa para mostrar as caixinhas de tags.
    """
    arquivo = achar_transcricao(video_id)
    if not arquivo:
        return {"ok": False, "error": "Não achei a transcrição deste vídeo em transcripts/."}

    conf = configuracao()
    transcricao = cerebro.ler_transcricao(arquivo)
    todas = cerebro.carregar_tags()
    aviso = ""

    ok_ia, dica = cerebro.ollama_disponivel(conf["modelo"])
    sugestao = None
    if ok_ia:
        try:
            with _uma_ia_por_vez:
                sugestao = cerebro.sugerir_tags(transcricao, todas, modelo=conf["modelo"])
        except Exception as exc:  # IA travou ou respondeu torto: segue só com o dicionário
            aviso = f"A IA local falhou ({exc}); tags só pelo dicionário."
    else:
        aviso = dica + " Tags só pelo dicionário."
    if sugestao is None:
        sugestao = cerebro.sugerir_tags(transcricao, todas, usar_ia=False)

    try:
        nota, criou = gravar_nota(transcricao, sugestao, conf)
        # As tags que de fato ficaram (numa nota já revisada, as suas; não a sugestão).
        tags, revisadas = tags_da_nota(nota.read_text(encoding="utf-8"))
    except OSError as exc:
        return {"ok": False, "error": f"Não consegui gravar no cofre ({conf['pasta_cofre']}): {exc}"}

    return {
        "ok": True,
        "video_id": video_id,
        "nota": str(nota),
        "nota_nome": nota.name,
        "criou": criou,
        "tags": tags,
        "tags_revisadas": revisadas,
        "tags_novas": [] if revisadas else sugestao["tags_novas"],
        "todas_tags": list(todas),
        "tags_por": sugestao["modelo"] or "dicionario",
        "aviso": aviso,
    }


def atualizar_tags(video_id: str, tags: list[str], novas: list[dict]) -> dict:
    """A pessoa mexeu nas caixinhas: grava as tags na nota e as novas aprovadas na lista."""
    if not re.fullmatch(r"[\w-]{11}", video_id or ""):
        return {"ok": False, "error": "Vídeo inválido."}
    nota = achar_nota(video_id, pasta_videos())
    if not nota:
        return {"ok": False, "error": "A nota deste vídeo não está no cofre."}
    acrescentadas = acrescentar_tags_na_lista(novas)
    validas = set(cerebro.carregar_tags())
    limpas = list(dict.fromkeys(core.slugify(t, max_len=40) for t in tags))
    limpas = [t for t in limpas if t in validas]
    trocar_tags(nota, limpas)
    return {"ok": True, "tags": limpas, "acrescentadas": acrescentadas,
            "todas_tags": list(cerebro.carregar_tags())}


def status() -> dict:
    """Para a tela: a IA está pronta? Onde fica o cofre?"""
    conf = configuracao()
    ok_ia, dica = cerebro.ollama_disponivel(conf["modelo"])
    return {"ia": ok_ia, "ia_dica": dica, "modelo": conf["modelo"],
            "cofre": str(pasta_videos(conf))}


# --------------------------------------------------------------------------- #
# Linha de comando: pôr no cofre as transcrições que já existem
# --------------------------------------------------------------------------- #


# A tarefa agendada pula transcrições mais novas que isto: o app ainda pode estar
# gravando a nota delas, e os dois ao mesmo tempo criariam a nota em dobro.
RECENTE_SEGUNDOS = 180


def montar_fila(arquivos: list[Path], pasta: Path, refazer: bool = False,
                ia_disponivel: bool = False, agora: float | None = None) -> list[Path]:
    """Quais transcrições precisam ir (ou voltar) para o cofre.

    - sem nota no cofre → entra (se não for recente demais);
    - nota feita só pelo dicionário (IA estava fora) e não revisada → entra quando a IA
      estiver disponível, para ganhar as tags dela;
    - `refazer` → todas.
    """
    agora = agora if agora is not None else datetime.now().timestamp()
    fila = []
    for arq in arquivos:
        if refazer:
            fila.append(arq)
            continue
        if agora - arq.stat().st_mtime < RECENTE_SEGUNDOS:
            continue
        nota = achar_nota(arq.stem[-11:], pasta)
        if nota is None:
            fila.append(arq)
        elif ia_disponivel:
            texto = nota.read_text(encoding="utf-8")
            # com ou sem aspas: o Obsidian pode regravar a propriedade sem elas
            so_dicionario = re.search(r'^tags_por: "?dicionario"?\s*$', texto, flags=re.MULTILINE)
            if so_dicionario and not tags_da_nota(texto)[1]:
                fila.append(arq)
    return fila


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Põe as transcrições no cofre do Obsidian.")
    parser.add_argument("--apply", action="store_true",
                        help="grava de verdade (sem isto, só lista o que faria)")
    parser.add_argument("--refazer", action="store_true",
                        help="sugere as tags de novo também para notas que já estão no cofre "
                             "(só as propriedades; tags revisadas ficam como estão)")
    parser.add_argument("--log", type=Path,
                        help="escreve o andamento neste arquivo (a tarefa agendada não tem tela)")
    args = parser.parse_args()

    def dizer(texto: str) -> None:
        # Com --log, o arquivo só é aberto aqui, na hora de escrever: rodada sem nada a
        # fazer não chega a criá-lo (a tarefa agendada roda de 15 em 15 minutos).
        if args.log:
            with args.log.open("a", encoding="utf-8") as arquivo:
                print(texto, file=arquivo)
        else:
            print(texto, flush=True)

    pasta = pasta_videos()
    arquivos = sorted(p for p in TRANSCRIPTS_DIR.rglob("*.md") if p.name != "README.md")
    ia_ok, _ = cerebro.ollama_disponivel(configuracao()["modelo"])
    fila = montar_fila(arquivos, pasta, args.refazer, ia_ok)

    # Com --log (tarefa agendada), rodada sem nada a fazer não escreve nada: o arquivo
    # só cresce quando entra vídeo no cofre.
    if args.log and not fila:
        return 0
    dizer(f"{datetime.now():%d/%m/%Y %H:%M} · cofre: {pasta}")
    dizer(f"{len(arquivos)} transcrições, {len(fila)} para gravar"
          + ("" if args.apply else " (simulação: rode com --apply para gravar)"))

    for i, arq in enumerate(fila, start=1):
        dizer(f"[{i}/{len(fila)}] {arq.name}")
        if not args.apply:
            continue
        r = processar(arq.stem[-11:])
        if r["ok"]:
            dizer(f"    -> {r['nota_nome']}  tags: {', '.join(r['tags'])}"
                  + (f"  | novas sugeridas: {', '.join(n['tag'] for n in r['tags_novas'])}"
                     if r["tags_novas"] else "")
                  + (f"\n    ! {r['aviso']}" if r["aviso"] else ""))
        else:
            dizer(f"    ! {r['error']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
