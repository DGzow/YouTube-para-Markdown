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


class LeituraTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.arquivo = Path(self.tmp.name) / "amizade-abcdefghijk.md"
        self.arquivo.write_text(TRANSCRICAO, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_le_frontmatter_e_paragrafos_com_tempo(self):
        t = cerebro.ler_transcricao(self.arquivo)
        self.assertEqual(t["meta"]["title"], 'Amizade "de verdade" na vida adulta')
        self.assertEqual(t["meta"]["video_id"], "abcdefghijk")
        self.assertEqual(len(t["paragrafos"]), 3)
        self.assertEqual(t["paragrafos"][1], (39, "00:39", "sem esforço não há amigos"))

    def test_blocos_nao_cortam_paragrafo(self):
        paragrafos = [(i, "", "palavra " * 40) for i in range(10)]
        blocos = cerebro._blocos(paragrafos, limite=100)
        self.assertEqual([len(b) for b in blocos], [2, 2, 2, 2, 2])

    def test_converte_tempo(self):
        self.assertEqual(cerebro._segundos("01:18"), 78)
        self.assertEqual(cerebro._segundos("[1:02:03]"), 3723)
        self.assertEqual(cerebro._segundos("[00:39] - [01:18]"), 39)  # intervalo: o início
        self.assertIsNone(cerebro._segundos("logo no começo"))

    def test_sinonimo_acha_palavra_inteira_sem_acento(self):
        sinonimos = {"ia": ["ia"], "amizade": ["amizades"], "idiomas": ["ingles"]}
        achadas = cerebro.tags_por_sinonimo(
            ["6 VERDADES sobre AMIZADES", "como estudar inglês"], sinonimos)
        # "ia" não pode ser achado dentro de "verdades"/"amizades"
        self.assertEqual(achadas, ["amizade", "idiomas"])


class AnaliseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        arquivo = Path(self.tmp.name) / "amizade-abcdefghijk.md"
        arquivo.write_text(TRANSCRICAO, encoding="utf-8")
        self.transcricao = cerebro.ler_transcricao(arquivo)

    def tearDown(self):
        self.tmp.cleanup()

    def test_confere_tags_e_encaixa_tempos(self):
        resposta = {
            "resumo": " Amizade exige energia. ",
            "ideias": [
                {"ideia": "Amizade precisa de energia.", "tempo": "00:50"},  # meio de parágrafo
                {"ideia": "Convide as pessoas.", "tempo": "sem tempo"},
                {"ideia": "  ", "tempo": "00:00"},  # vazia: descartada
            ],
            "tags": ["amizade", "Amizade", "inventada"],
            "tags_novas": [
                {"tag": "Vida Adulta", "motivo": "já existe"},  # vai para tags
                {"tag": "Rotina Social", "motivo": "falta na lista"},
                {"tag": "terceira", "motivo": "passa do limite de 2"},
            ],
        }
        with patch.object(cerebro, "_chamar", return_value=resposta) as chamar:
            r = cerebro.analisar(self.transcricao, TAGS, modelo="teste",
                                 pistas={}, sinonimos={})

        self.assertEqual(chamar.call_count, 1)  # vídeo curto: uma chamada só
        self.assertEqual(r["resumo"], "Amizade exige energia.")
        self.assertEqual(r["tags"], ["amizade", "vida-adulta"])
        self.assertEqual(r["tags_novas"], [{"tag": "rotina-social", "motivo": "falta na lista"}])
        self.assertEqual(r["ideias"][0], {"ideia": "Amizade precisa de energia.",
                                          "segundos": 39, "tempo": "00:39"})
        self.assertEqual(r["ideias"][1]["segundos"], None)
        self.assertEqual(len(r["ideias"]), 2)

    def test_video_longo_faz_mapa_e_reducao(self):
        final = {"resumo": "r", "ideias": [], "tags": ["amizade"], "tags_novas": []}
        respostas = [{"ideias": [{"ideia": "a", "tempo": "00:00"}]}] * 3 + [final]
        with patch.object(cerebro, "PALAVRAS_POR_BLOCO", 4), \
             patch.object(cerebro, "_chamar", side_effect=respostas) as chamar:
            r = cerebro.analisar(self.transcricao, TAGS, modelo="teste",
                                 pistas={}, sinonimos={})
        self.assertEqual(chamar.call_count, 4)  # 3 blocos + 1 junção
        self.assertIn("[00:00] a", chamar.call_args_list[-1].args[2])
        self.assertEqual(r["tags"], ["amizade"])

    def test_tags_do_dicionario_vem_primeiro_e_ficam(self):
        resposta = {"resumo": "r", "ideias": [], "tags": ["dinheiro"], "tags_novas": []}
        pistas = {"tags": ["amizades", "edson castro"], "hashtags": ["vidaadulta"]}
        sinonimos = {"amizade": ["amizades"], "vida-adulta": ["vida adulta"]}
        with patch.object(cerebro, "_chamar", return_value=resposta) as chamar:
            r = cerebro.analisar(self.transcricao, TAGS, modelo="teste",
                                 pistas=pistas, sinonimos=sinonimos)
        # título tem "vida adulta"; tags do YouTube têm "amizades"; IA acrescenta dinheiro
        self.assertEqual(r["tags"], ["amizade", "vida-adulta", "dinheiro"])  # ordem do dicionário
        self.assertEqual(r["tags_dicionario"], ["amizade", "vida-adulta"])
        self.assertIn("Palavras-chave do YouTube: amizades, edson castro, #vidaadulta",
                      chamar.call_args.args[2])

    def test_sem_youtube_a_analise_segue(self):
        with patch.object(cerebro.core, "ytdlp_base_cmd", return_value=None):
            self.assertEqual(cerebro.pistas_do_youtube("abcdefghijk"),
                             {"tags": [], "hashtags": [], "categorias": []})


class AcabamentoTests(unittest.TestCase):
    def test_corrige_nomes_errados_pela_legenda(self):
        correcoes = {"Cloud Code": "Claude Code", "cloud.md": "CLAUDE.md"}
        self.assertEqual(cerebro.corrigir("Use o cloud code e o Cloud.md.", correcoes),
                         "Use o Claude Code e o CLAUDE.md.")
        self.assertEqual(cerebro.corrigir("Cloud Codes", correcoes), "Cloud Codes")

    def test_tira_tempo_repetido_e_limita_ideias(self):
        transcricao = {"paragrafos": [(0, "00:00", "a"), (39, "00:39", "b")]}
        bruto = {"resumo": "Cloud Code ajuda.", "tags": [], "tags_novas": [],
                 "ideias": [{"ideia": f"Ideia {i} (00:39)", "tempo": "00:39"}
                            for i in range(12)]}
        r = cerebro._arrumar(bruto, TAGS, transcricao, "teste", 1.0,
                             {"Cloud Code": "Claude Code"})
        self.assertEqual(len(r["ideias"]), cerebro.MAX_IDEIAS)
        self.assertEqual(r["ideias"][0]["ideia"], "Ideia 0")
        self.assertEqual(r["resumo"], "Claude Code ajuda.")


if __name__ == "__main__":
    unittest.main()
