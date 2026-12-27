# Changelog

## [1.2.1] — 2026-12-27

### Corrigido
- `--target pt-BR` no modo `--asr gemini` com áudio já em português: o prompt passa a pedir **transcrição fiel em PT-BR** (sem adaptar brasileirismos nem traduzir para PT-PT). Com áudio japonês, `--target pt-BR` continua a traduzir JP→PT-BR.

### Testado
- Sakamoto Days E01, 30 s, áudio PT-BR: `--target pt-BR` → 6 entradas em 2,13 s, “Tudo certinho aí?”, “Ele se apaixonou perdidamente,”, “se aposentou.”; entrega final com QC: 8 entradas PT-BR.
- Entrega PT-PT + PT-BR do mesmo clipe: mesmos tempos (0,35–2,80 … 28,90–29,95 s), dois MP4 legendados (`_legendado.mp4` PT-PT e `_legendado_BR.mp4` PT-BR).

## [1.2.0] — 2026-12-27

### Adicionado
- **Gemini ASR (novo modo por omissão):** `--asr gemini` envia o áudio do clipe (WAV 16 kHz, inline até ~14 MB / ≈7 min) ao `gemini-3.1-flash-lite` e recebe diretamente as falas em PT-PT com timestamps, em JSON. Traduz JP→PT e adapta PT-BR→PT-PT na mesma chamada.
- `--asr whisper` força o modo local anterior (Whisper + Gemini texto); é também o fallback automático se o Gemini falhar, não houver chave ou o áudio for longo.
- `modo: "gemini-audio"`, `asr` e `asr_info` no resultado JSON; parâmetro `asr` no MCP.

### Testado (Sakamoto Days E01, clipe 30 s, áudio PT-BR)
- `--asr gemini` por omissão: **6,58 s no total, 7 falas**, sem avisos.
- O Gemini apanhou duas falas que o Whisper+VAD tinha perdido: “Tudo certinho aí?” e “Ele se apaixonou perdidamente.”.
- Versão final com QC manual: 8 entradas PT-PT; “Tudo certinho aí?” → “Está tudo bem por aí?”; “Se aposentou” → “Aposentou-se.”.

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
