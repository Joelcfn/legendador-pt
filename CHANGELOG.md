# Changelog

## [1.1.0] — 2026-12-27

### Adicionado
- **Áudio já em português:** `--source-lang pt-BR` (ou `pt`) transcreve o áudio em `pt` e adapta PT-BR → PT-PT com prompt próprio, em vez de o tratar como japonês.
- `traduzir`/`traduzir_srt` aceitam `--source-lang` (para adaptar SRT PT-BR → PT-PT).

### Testado
- Sakamoto Days T1 EP1, clipe de 30 s (116,5–146,5 s), áudio PT-BR: 6 entradas PT-PT; tempos corrigidos por word timestamps; margem inferior subida para não tapar o letreiro “APOSENTADORIA”.
- `--source-lang pt-BR`: Whisper `small` em `pt` (27,7 s para 30 s de áudio, carga fria), adaptação Gemini em ~3 s.
- `--mode auto` continua a preferir legenda embutida quando existe; testado 301 entradas em ~0,5 s.

## [1.0.0] — 2026-12-26

Primeira versão pública da skill **legendador-pt**.

### Adicionado
- `scripts/legendador.py` — CLI + servidor MCP (stdio) com:
  - prioridade a **legendas PT-PT/PT-BR oficiais embutidas** no MKV/MP4;
  - fallback local **faster-whisper** (transcrição japonesa) + **Gemini 3.1 Flash Lite** do tier gratuito do Google AI Studio;
  - tradução natural para PT-PT (prompt não literal, lotes de 30, linha `[id] tradução`, sem JSON schema);
  - subcomandos `streams`, `legendar`, `traduzir`, `mcp`;
  - `stdin=DEVNULL` nos subprocessos (corrige bloqueios do protocolo MCP);
  - config local fora do repo, sem chaves/caminhos pessoais no código.
- `SKILL.md` — skill para o DeepSeek Harness.
- `references/davinci-resolve.md`, `references/gemini-gratis.md`, `references/testes-e-resultados.md`.
- `mcp/` — exemplo de bundle MCP para o DSH.
- `assets/icon.svg` — ícone original.

### Testado
- Legenda PT-PT oficial embutida: 301 entradas em ~0,5 s.
- Fallback: 60 s de áudio japonês → 4 falas em 10,3 s via MCP.
- Alinhamento de excerto: 379 frames a 24 fps = 15,79 s; in-point = 31213 frames a 23,976 fps = 1301,842 s.
