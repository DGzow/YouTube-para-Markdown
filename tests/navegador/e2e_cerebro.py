"""
Teste de tela do segundo cérebro, no Edge de verdade (Playwright).

Rode na pasta do app:
    .venv\\Scripts\\python.exe tests\\navegador\\e2e_cerebro.py

O que acontece:
  1. sobe o app.py numa porta própria, com o cofre numa pasta TEMPORÁRIA (YT_COFRE):
     o cofre de verdade nunca é tocado;
  2. a transcrição é simulada (page.route devolve uma já existente em transcripts/),
     para o teste não depender do YouTube nem levar bloqueio;
  3. as tags passam pelo caminho real: dicionário + Ollama (precisa estar aberto);
  4. confere a nota gravada, tira fotos nos dois temas, mexe nas caixinhas e confere
     que só as tags mudaram, sem mexer no resto da nota nem na lista de tags.

Fotos em tests/navegador/saida/ (fora do Git).
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

RAIZ = Path(__file__).resolve().parents[2]
SAIDA = Path(__file__).parent / "saida"
PORTA = 7871
VIDEO = "aIf8_9YJw9E"  # "6 verdades duras sobre amizades", já transcrito em transcripts/
sys.path.insert(0, str(RAIZ))

import cerebro  # noqa: E402  (depois do sys.path, de propósito)


def esperar_servidor(url: str, segundos: int = 30) -> None:
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except OSError:
            time.sleep(0.5)
    raise RuntimeError("o app não subiu a tempo")


def resposta_transcricao() -> dict:
    """O que o /api/transcript devolveria, montado a partir do arquivo já salvo."""
    arquivo = next((RAIZ / "transcripts").rglob(f"*{VIDEO}.md"))
    meta = cerebro.ler_transcricao(arquivo)["meta"]
    return {"ok": True, "video_id": VIDEO, "title": meta["title"], "channel": meta["channel"],
            "language": "pt", "duration": meta.get("duration", ""), "words": 4239,
            "source": "teste", "markdown": arquivo.read_text(encoding="utf-8"),
            "filename": arquivo.name, "saved_path": str(arquivo), "saved_folder": "avulsos",
            "save_error": None}


def main() -> int:
    ok, dica = cerebro.ollama_disponivel("gemma3:4b")
    if not ok:
        print(f"Ollama indisponível: {dica}")
        return 1
    SAIDA.mkdir(exist_ok=True)
    lista_tags = RAIZ / "config" / "tags.json"
    hash_lista = hashlib.sha256(lista_tags.read_bytes()).hexdigest()

    with tempfile.TemporaryDirectory() as cofre_teste:
        env = {**os.environ, "YT_COFRE": cofre_teste, "PYTHONUTF8": "1"}
        servidor = subprocess.Popen(
            [sys.executable, str(RAIZ / "app.py"), "--port", str(PORTA), "--no-browser"],
            cwd=RAIZ, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            esperar_servidor(f"http://127.0.0.1:{PORTA}/")
            with sync_playwright() as p:
                navegador = p.chromium.launch(channel="msedge", headless=True)
                pagina = navegador.new_page(viewport={"width": 1100, "height": 1400})

                # Simula só a parte do YouTube; /api/cerebro/* vai ao servidor de verdade.
                pagina.route("**/api/expand", lambda r: r.fulfill(json={
                    "ok": True, "is_playlist": False, "title": "", "folder": None,
                    "videos": [{"url": f"https://www.youtube.com/watch?v={VIDEO}",
                                "video_id": VIDEO, "title": ""}]}))
                pagina.route("**/api/transcript",
                             lambda r: r.fulfill(json=resposta_transcricao()))

                pagina.goto(f"http://127.0.0.1:{PORTA}/")
                pagina.fill("#urls", f"https://www.youtube.com/watch?v={VIDEO}")
                pagina.click("#go")

                estado = pagina.locator(".cerebro-estado.ok")
                expect(estado).to_be_visible(timeout=180_000)
                print("tela:", estado.inner_text().strip())

                notas = list((Path(cofre_teste) / "Vídeos").glob("*.md"))
                assert len(notas) == 1, f"esperava 1 nota no cofre de teste, achei {len(notas)}"
                nota = notas[0]
                texto = nota.read_text(encoding="utf-8")
                marcadas = pagina.locator(".tags-grade input:checked")
                tags_tela = [marcadas.nth(i).get_attribute("value") for i in range(marcadas.count())]
                for tag in tags_tela:
                    assert f"  - {tag}\n" in texto, f"tag {tag} marcada na tela e ausente na nota"
                print("tags sugeridas:", tags_tela)

                pagina.locator(".cerebro").screenshot(path=str(SAIDA / "cerebro-claro.png"))
                pagina.click("#tema")
                pagina.wait_for_timeout(700)  # o fade de tema dura .4s
                pagina.locator(".cerebro").screenshot(path=str(SAIDA / "cerebro-escuro.png"))

                # Mexe nas caixinhas: desmarca a primeira sugerida e marca "leitura".
                corpo_antes = texto.split("\n---\n", 1)[1]
                pagina.locator(".tags-grade input:checked").first.uncheck()
                pagina.locator('.tags-grade input[value="leitura"]').check()
                pagina.click('[data-act="tags"]')
                expect(pagina.locator("#toast")).to_contain_text("Tags salvas", timeout=15_000)

                depois = nota.read_text(encoding="utf-8")
                esperadas = tags_tela[1:] + ["leitura"]
                bloco = "tags:\n" + "".join(f"  - {t}\n" for t in esperadas)
                assert bloco in depois, f"tags na nota não batem:\n{depois[:600]}"
                assert depois.split("\n---\n", 1)[1] == corpo_antes, "o corpo da nota mudou"
                print("depois de mexer:", esperadas)
                navegador.close()
        finally:
            servidor.terminate()
            servidor.wait(timeout=10)

    assert hashlib.sha256(lista_tags.read_bytes()).hexdigest() == hash_lista, \
        "config/tags.json foi alterado pelo teste"
    print("OK: nota criada no cofre de teste, tags conferidas, corpo preservado.")
    print(f"fotos em {SAIDA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
