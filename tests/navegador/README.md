# tests/navegador/

Testes de **tela**, no Edge de verdade, com Playwright para Python. Ficam fora do
`unittest discover` (esta pasta não tem `__init__.py`) e fora do CI, porque precisam
do Edge instalado e do Ollama aberto.

| Arquivo | O que confere |
|---|---|
| `e2e_cerebro.py` | Transcreveu → a nota aparece no cofre com as tags sugeridas → mexer nas caixinhas regrava só as tags. Fotos do painel nos dois temas. |

## Como rodar

```
.venv\Scripts\python.exe -m pip install playwright   (uma vez; usa o Edge já instalado)
.venv\Scripts\python.exe tests\navegador\e2e_cerebro.py
```

## Regras

- **Nunca grava no cofre de verdade:** o app sobe com `YT_COFRE` apontando para uma
  pasta temporária, apagada no fim.
- **Não transcreve do YouTube:** `/api/expand` e `/api/transcript` são simulados com
  `page.route`, devolvendo uma transcrição que já existe em `transcripts/`. Só as tags
  passam pelo caminho real (dicionário + Ollama).
- O teste confere que `config/tags.json` saiu igual. Se precisar testar "tag nova
  entra na lista", faça numa cópia da lista, nunca na real.
- Fotos em `saida/` (fora do Git).
