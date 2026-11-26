"""Testes do cofre.py. Tudo em pasta temporária: nenhum teste toca no cofre real."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cerebro
import cofre
from test_cerebro import TRANSCRICAO

SUGESTAO = {"tags": ["amizade", "vida-adulta"], "tags_novas": [], "modelo": "gemma3:4b",
            "palavras_youtube": ["amizades", 'diz "oi"']}


class NotaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        raiz = Path(self.tmp.name)
        self.transcripts = raiz / "transcripts" / "avulsos"
        self.transcripts.mkdir(parents=True)
        arquivo = self.transcripts / "amizade-abcdefghijk.md"
        arquivo.write_text(TRANSCRICAO.replace("video_id: abcdefghijk",
                           "video_id: abcdefghijk\nduration: 17:38\nextracted_at: 2026-11-16 14:55"),
                           encoding="utf-8")
        self.transcricao = cerebro.ler_transcricao(arquivo)
        self.conf = {"pasta_cofre": str(raiz / "Cofre"), "pasta_videos": "Vídeos",
                     "modelo": "teste"}

    def tearDown(self):
        self.tmp.cleanup()

    def test_nome_da_nota_sem_caracteres_proibidos(self):
        self.assertEqual(cofre.nome_da_nota('COMO FLERTAR | 7 dicas: "fáceis"?'),
                         "COMO FLERTAR 7 dicas fáceis")
        self.assertEqual(cofre.nome_do_canal("Edson Castro [Oficial]"), "Edson Castro (Oficial)")

    def test_cria_nota_com_propriedades_e_transcricao(self):
        nota, criou = cofre.gravar_nota(self.transcricao, SUGESTAO, self.conf)
        texto = nota.read_text(encoding="utf-8")
        self.assertTrue(criou)
        self.assertEqual(nota.name, "Amizade de verdade na vida adulta.md")
        self.assertIn("video_id: abcdefghijk\n", texto)
        self.assertIn("tags:\n  - amizade\n  - vida-adulta\n", texto)
        self.assertIn('  - "diz \\"oi\\""', texto)  # aspas não quebram as propriedades
        self.assertIn("transcrito_em: 2026-11-16", texto)        # ISO para o Obsidian
        self.assertIn("transcrito em 16/11/2026", texto)         # BR para quem lê
        self.assertIn("[[Canal Teste]]", texto)
        self.assertIn("**[00:39](https://www.youtube.com/watch?v=abcdefghijk&t=39s)** sem esforço",
                      texto)

    def test_nota_existente_so_tem_as_propriedades_trocadas(self):
        nota, _ = cofre.gravar_nota(self.transcricao, SUGESTAO, self.conf)
        # outra ferramenta escreveu o resumo na nota
        nota.write_text(nota.read_text(encoding="utf-8") + "\n## Resumo\n\nTexto de terceiros.\n",
                        encoding="utf-8")
        outra = {**SUGESTAO, "tags": ["dinheiro"]}
        mesma, criou = cofre.gravar_nota(self.transcricao, outra, self.conf)
        texto = mesma.read_text(encoding="utf-8")
        self.assertFalse(criou)
        self.assertEqual(mesma, nota)
        self.assertIn("Texto de terceiros.", texto)
        self.assertIn("tags:\n  - dinheiro\n", texto)
        self.assertNotIn("  - amizade\n", texto)
        self.assertEqual(texto.count("---\n"), 2)  # um bloco de propriedades só

    def test_titulo_repetido_de_outro_video_ganha_o_id(self):
        cofre.gravar_nota(self.transcricao, SUGESTAO, self.conf)
        outro = {**self.transcricao, "meta": {**self.transcricao["meta"], "video_id": "zzzzzzzzzzz"}}
        nota, criou = cofre.gravar_nota(outro, SUGESTAO, self.conf)
        self.assertTrue(criou)
        self.assertEqual(nota.name, "Amizade de verdade na vida adulta (zzzzzzzzzzz).md")

    def test_trocar_tags_nao_mexe_no_resto(self):
        nota, _ = cofre.gravar_nota(self.transcricao, SUGESTAO, self.conf)
        antes = nota.read_text(encoding="utf-8")
        cofre.trocar_tags(nota, ["leitura"])
        depois = nota.read_text(encoding="utf-8")
        self.assertIn("tags:\n  - leitura\npalavras_youtube:", depois)
        self.assertEqual(antes.split("## Transcrição")[1], depois.split("## Transcrição")[1])

    def test_tags_revisadas_nao_sao_trocadas(self):
        nota, _ = cofre.gravar_nota(self.transcricao, SUGESTAO, self.conf)
        self.assertIn("tags_revisadas: false\n", nota.read_text(encoding="utf-8"))
        cofre.trocar_tags(nota, ["leitura"])                   # "Atualizar tags" na tela
        self.assertIn("tags_revisadas: true\n", nota.read_text(encoding="utf-8"))
        outra = {**SUGESTAO, "tags": ["dinheiro"]}
        cofre.gravar_nota(self.transcricao, outra, self.conf)  # transcreveu de novo
        self.assertEqual(cofre.tags_da_nota(nota.read_text(encoding="utf-8")),
                         (["leitura"], True))

    def test_propriedades_de_terceiros_sao_mantidas(self):
        nota, _ = cofre.gravar_nota(self.transcricao, SUGESTAO, self.conf)
        texto = nota.read_text(encoding="utf-8").replace(
            "\n---\n", "\nresumo_por: ferramenta-x\nlido: true\n---\n", 1)
        nota.write_text(texto, encoding="utf-8")
        cofre.gravar_nota(self.transcricao, {**SUGESTAO, "tags": ["dinheiro"]}, self.conf)
        depois = nota.read_text(encoding="utf-8")
        self.assertIn("resumo_por: ferramenta-x\nlido: true\n---\n", depois)
        self.assertIn("tags:\n  - dinheiro\n", depois)
        self.assertEqual(depois.count("\n---\n"), 1)

    def test_tags_sugeridas_ficam_na_nota(self):
        sug = {**SUGESTAO, "tags_novas": [{"tag": "causas-sociais", "motivo": "x"}]}
        nota, _ = cofre.gravar_nota(self.transcricao, sug, self.conf)
        self.assertIn("tags_sugeridas:\n  - causas-sociais\n", nota.read_text(encoding="utf-8"))

    def test_fila_da_tarefa_agendada(self):
        pasta = cofre.pasta_videos(self.conf)
        arquivo = next(self.transcripts.glob("*.md"))
        agora = arquivo.stat().st_mtime
        # recém-transcrito: fica para a próxima rodada (o app pode estar gravando)
        self.assertEqual(cofre.montar_fila([arquivo], pasta, agora=agora + 10), [])
        self.assertEqual(cofre.montar_fila([arquivo], pasta, agora=agora + 600), [arquivo])
        # nota feita só pelo dicionário: volta quando a IA estiver disponível
        cofre.gravar_nota(self.transcricao, {**SUGESTAO, "modelo": ""}, self.conf)
        self.assertEqual(cofre.montar_fila([arquivo], pasta, agora=agora + 600), [])
        self.assertEqual(cofre.montar_fila([arquivo], pasta, ia_disponivel=True,
                                           agora=agora + 600), [arquivo])
        # ... a não ser que as tags já tenham sido revisadas
        cofre.trocar_tags(cofre.achar_nota("abcdefghijk", pasta), ["leitura"])
        self.assertEqual(cofre.montar_fila([arquivo], pasta, ia_disponivel=True,
                                           agora=agora + 600), [])

    def test_tag_nova_aprovada_entra_na_lista(self):
        lista = Path(self.tmp.name) / "tags.json"
        lista.write_text(json.dumps({"tags": {"amizade": "amigos"}}), encoding="utf-8")
        feitas = cofre.acrescentar_tags_na_lista(
            [{"tag": "Causas Sociais", "motivo": "ONGs e voluntariado"},
             {"tag": "amizade", "motivo": "já existe"}], lista)
        self.assertEqual(feitas, ["causas-sociais"])
        self.assertEqual(json.loads(lista.read_text(encoding="utf-8"))["tags"]["causas-sociais"],
                         "ONGs e voluntariado")

    def test_processar_sem_ia_grava_com_o_dicionario(self):
        with patch.object(cofre, "TRANSCRIPTS_DIR", self.transcripts.parent), \
             patch.object(cofre, "configuracao", return_value=self.conf), \
             patch.object(cofre.cerebro, "ollama_disponivel", return_value=(False, "Ollama fora.")), \
             patch.object(cofre.cerebro, "pistas_do_youtube",
                          return_value={"tags": [], "hashtags": [], "categorias": []}):
            r = cofre.processar("abcdefghijk")
        self.assertTrue(r["ok"])
        self.assertIn("vida-adulta", r["tags"])          # achada no título pelo dicionário
        self.assertEqual(r["tags_por"], "dicionario")
        self.assertIn("Ollama fora.", r["aviso"])
        self.assertTrue(Path(r["nota"]).exists())

    def test_ids_invalidos_sao_recusados(self):
        self.assertIsNone(cofre.achar_transcricao("../../etc"))
        self.assertFalse(cofre.atualizar_tags("../x", [], [])["ok"])


if __name__ == "__main__":
    unittest.main()
