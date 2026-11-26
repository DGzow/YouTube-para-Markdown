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

    def test_confere_as_tags_da_ia(self):
        resposta = {
            "tags": ["amizade", "Amizade", "inventada"],
            "tags_novas": [
                {"tag": "Dinheiro", "motivo": "já existe"},  # vai para as tags
                {"tag": "Rotina Social", "motivo": "falta na lista"},
                {"tag": "terceira", "motivo": "passa do limite de 2"},
            ],
        }
        with patch.object(cerebro, "_chamar", return_value=resposta) as chamar:
            r = cerebro.sugerir_tags(self.transcricao, TAGS, modelo="teste",
                                     pistas={}, sinonimos={})
        self.assertEqual(chamar.call_count, 1)
        self.assertEqual(r["tags"], ["amizade", "dinheiro"])
        self.assertEqual(r["tags_novas"], [{"tag": "rotina-social", "motivo": "falta na lista"}])
        self.assertEqual(r["modelo"], "teste")

    def test_tags_do_dicionario_vem_primeiro_e_ficam(self):
        resposta = {"tags": ["dinheiro"], "tags_novas": []}
        pistas = {"tags": ["amizades", "edson castro"], "hashtags": ["vidaadulta"]}
        sinonimos = {"amizade": ["amizades"], "vida-adulta": ["vida adulta"]}
        with patch.object(cerebro, "_chamar", return_value=resposta) as chamar:
            r = cerebro.sugerir_tags(self.transcricao, TAGS, modelo="teste",
                                     pistas=pistas, sinonimos=sinonimos)
        # título tem "vida adulta"; tags do YouTube têm "amizades"; IA acrescenta dinheiro
        self.assertEqual(r["tags"], ["amizade", "vida-adulta", "dinheiro"])  # ordem do dicionário
        self.assertEqual(r["tags_dicionario"], ["amizade", "vida-adulta"])
        mensagem = chamar.call_args.args[2]
        self.assertIn("Palavras-chave do YouTube: amizades, edson castro, #vidaadulta", mensagem)
        self.assertIn("convide as pessoas", mensagem)  # a amostra do texto vai junto

    def test_sem_ia_usa_so_o_dicionario(self):
        with patch.object(cerebro, "_chamar") as chamar:
            r = cerebro.sugerir_tags(self.transcricao, TAGS, pistas={"tags": ["amizades"]},
                                     sinonimos={"amizade": ["amizades"]}, usar_ia=False)
        chamar.assert_not_called()
        self.assertEqual(r["tags"], ["amizade"])
        self.assertEqual(r["modelo"], "")

    def test_sem_youtube_a_sugestao_segue(self):
        with patch.object(cerebro.core, "ytdlp_base_cmd", return_value=None):
            self.assertEqual(cerebro.pistas_do_youtube("abcdefghijk"),
                             {"tags": [], "hashtags": [], "categorias": []})


if __name__ == "__main__":
    unittest.main()
