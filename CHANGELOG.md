# Changelog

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
