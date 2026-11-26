"""Testes do cerebro.py. A IA é sempre simulada: nenhum teste chama o Ollama."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cerebro

TRANSCRICAO = """---
title: "Amizade \\"de verdade\\" na vida adulta"
channel: "Canal Teste"
url: https://www.youtube.com/watch?v=abcdefghijk
video_id: abcdefghijk
---

# Amizade

> **Canal:** Canal Teste

## Transcrição

**[00:00](https://www.youtube.com/watch?v=abcdefghijk&t=0s)** amizade precisa de energia

**[00:39](https://www.youtube.com/watch?v=abcdefghijk&t=39s)** sem esforço não há amigos

**[01:18](https://www.youtube.com/watch?v=abcdefghijk&t=78s)** convide as pessoas
"""

TAGS = {"amizade": "amigos", "vida-adulta": "maturidade", "dinheiro": "finanças"}


def ler_exemplo(pasta: str) -> dict:
    arquivo = Path(pasta) / "amizade-abcdefghijk.md"
    arquivo.write_text(TRANSCRICAO, encoding="utf-8")
    return cerebro.ler_transcricao(arquivo)


class LeituraTests(unittest.TestCase):
    def test_le_frontmatter_e_paragrafos_com_tempo(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = ler_exemplo(tmp)
        self.assertEqual(t["meta"]["title"], 'Amizade "de verdade" na vida adulta')
        self.assertEqual(t["meta"]["video_id"], "abcdefghijk")
        self.assertEqual(len(t["paragrafos"]), 3)
        self.assertEqual(t["paragrafos"][1], (39, "00:39", "sem esforço não há amigos"))

    def test_amostra_curta_vai_inteira(self):
        paragrafos = [(i, "", f"p{i} palavra") for i in range(5)]
        self.assertEqual(cerebro.amostra(paragrafos, limite=100).split("\n\n"),
                         ["p0 palavra", "p1 palavra", "p2 palavra", "p3 palavra", "p4 palavra"])

    def test_amostra_longa_cobre_o_video_todo(self):
        # 100 parágrafos de 10 palavras = 1000 palavras; limite 200 → 1 a cada 5
        paragrafos = [(i, "", f"p{i} " + "x " * 9) for i in range(100)]
        partes = cerebro.amostra(paragrafos, limite=200).split("\n\n")
        self.assertEqual(len(partes), 20)
        self.assertTrue(partes[0].startswith("p0 "))
        self.assertTrue(partes[-1].startswith("p95 "))  # chega perto do fim do vídeo

    def test_sinonimo_acha_palavra_inteira_sem_acento(self):
        sinonimos = {"ia": ["ia"], "amizade": ["amizades"], "idiomas": ["ingles"]}
        achadas = cerebro.tags_por_sinonimo(
            ["6 VERDADES sobre AMIZADES", "como estudar inglês"], sinonimos)
        # "ia" não pode ser achado dentro de "verdades"/"amizades"
        self.assertEqual(achadas, ["amizade", "idiomas"])


class SugestaoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.transcricao = ler_exemplo(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_assuntos_da_ia_viram_tags_pelo_dicionario(self):
        resposta = {"assuntos": ["Amizade verdadeira", "finanças pessoais", "rotina social",
                                 "timidez", "outro assunto", "quinto é cortado"]}
        sinonimos = {"dinheiro": ["financas pessoais"]}
        with patch.object(cerebro, "_chamar", return_value=resposta) as chamar:
            r = cerebro.sugerir_tags(self.transcricao, TAGS, modelo="teste",
                                     pistas={}, sinonimos=sinonimos)
        self.assertEqual(chamar.call_count, 1)
        # o título ("Amizade ... na vida adulta") já traz amizade e vida-adulta pelo nome
        # das tags; dos assuntos da IA, "finanças pessoais" vira dinheiro pelo sinônimo
        self.assertEqual(r["tags_dicionario"], ["amizade", "vida-adulta"])
        self.assertEqual(r["tags"], ["amizade", "vida-adulta", "dinheiro"])
        self.assertEqual([n["tag"] for n in r["tags_novas"]], ["rotina-social", "timidez"])
        self.assertEqual(len(r["assuntos"]), 4)

    def test_ia_nao_ve_a_lista_de_tags(self):
        with patch.object(cerebro, "_chamar", return_value={"assuntos": []}) as chamar:
            cerebro.sugerir_tags(self.transcricao, TAGS, modelo="teste", pistas={},
                                 sinonimos={})
        sistema, mensagem = chamar.call_args.args[1], chamar.call_args.args[2]
        self.assertNotIn("dinheiro", sistema + mensagem)       # nenhuma tag da lista vai
        self.assertNotIn("segundo cérebro", sistema.lower())   # nem a palavra que enviesava
        self.assertIn("convide as pessoas", mensagem)          # a amostra do texto vai

    def test_ia_soma_no_maximo_duas(self):
        resposta = {"assuntos": ["dinheiro", "outra", "terceira"]}
        tags = {**TAGS, "outra": "x", "terceira": "y"}
        with patch.object(cerebro, "_chamar", return_value=resposta):
            r = cerebro.sugerir_tags(self.transcricao, tags, modelo="teste",
                                     pistas={"tags": []}, sinonimos={})
        # amizade e vida-adulta vêm do título; a IA soma só 2 (terceira fica fora)
        self.assertEqual(r["tags"], ["amizade", "vida-adulta", "dinheiro", "outra"])

    def test_palavras_do_youtube_entram_no_dicionario_e_na_mensagem(self):
        pistas = {"tags": ["amizades", "edson castro"], "hashtags": ["financas"]}
        sinonimos = {"amizade": ["amizades"], "dinheiro": ["financas"]}
        with patch.object(cerebro, "_chamar", return_value={"assuntos": []}) as chamar:
            r = cerebro.sugerir_tags(self.transcricao, TAGS, modelo="teste",
                                     pistas=pistas, sinonimos=sinonimos)
        self.assertEqual(r["tags"], ["amizade", "vida-adulta", "dinheiro"])  # ordem da lista
        self.assertIn("Palavras-chave do YouTube: amizades, edson castro, #financas",
                      chamar.call_args.args[2])

    def test_sem_ia_usa_so_o_dicionario(self):
        with patch.object(cerebro, "_chamar") as chamar:
            r = cerebro.sugerir_tags(self.transcricao, TAGS, pistas={"tags": ["amizades"]},
                                     sinonimos={"amizade": ["amizades"]}, usar_ia=False)
        chamar.assert_not_called()
        self.assertEqual(r["tags"], ["amizade", "vida-adulta"])
        self.assertEqual(r["modelo"], "")

    def test_sem_youtube_a_sugestao_segue(self):
        with patch.object(cerebro.core, "ytdlp_base_cmd", return_value=None):
            self.assertEqual(cerebro.pistas_do_youtube("abcdefghijk"),
                             {"tags": [], "hashtags": [], "categorias": []})


if __name__ == "__main__":
    unittest.main()
