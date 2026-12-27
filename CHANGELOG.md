# Changelog

## [1.3.2] — 2026-12-27

### Adicionado
- **`<legenda>.LEIA-ME_DaVinci.txt` automático:** criado ao lado de cada SRT pelo `legendar.py` (e portanto pelo `LEGENDAR.bat`). Contém o nome/caminho do vídeo, duração, nome do SRT, idioma, nº de falas, modo usado, primeira/última fala, caminho do MP4 legendado (se existir), data, passos de importação no DaVinci Resolve e os scripts usados (`legendador.py`, `queimar.py`, `LEGENDAR.bat`, link do repo).
- `queimar.py` atualiza a linha do MP4 legendado no TXT quando o vídeo é queimado.
- `examples/LEIA-ME_DaVinci.example.txt` — modelo sanitizado no repo.

### Testado
- BAT com 30 s e `s`: TXT criado (2163 bytes); linha do MP4 atualizada para `[já existe]` após queimar.
- TXT gerado para o SRT completo (201 entradas) e para os SRT PT-PT/PT-BR do clipe de 30 s, todos ao lado dos respetivos SRT.

## [1.3.1] — 2026-12-27

### Corrigido
- **`LEGENDAR.bat` falhava no episódio completo:** o WAV do ficheiro real (25 min) tem ~48 MB e excedia o limite de envio inline do Gemini; o modo estrito mostrava “WAV … excede o limite (14 MB)” e não gerava SRT.
- **Gemini ASR em blocos:** até 60 s continua um pedido WAV inline; acima disso o áudio é dividido em blocos de ~90 s em MP3 24 kbps, com fronteiras escolhidas nos pontos mais silenciosos perto de cada alvo (±18 s), e o offset é somado aos timestamps.
- Uma chamada única de 25 min devolveu texto bom mas **timestamps errados** (até 1623 s num vídeo de 1506 s); o modo em blocos foi adicionado por isso.

### Testado
- Episódio completo (25:06, 1506 s), BAT do Desktop, PT-BR→PT-PT: **17 blocos, 89,4 s, 201 falas**, 0 avisos, SRT ordenado até 1425,5 s.
- Narração aos ~108 s caiu em 107,9 s; “Está tudo bem por aí?” em 136,7 s; “Ele apaixonou-se perdidamente” em 142,2 s.
- Clipe de 30 s continua no caminho direto: 2,5 s, 6 falas.
- 6 entradas ficaram com >8 s (o modelo juntou 2–3 frases em alguns blocos); a maior tem 19 s. Revê se precisares de legendas mais curtas.
- Ficheiros de mídia/legendas do teste não estão no repo; o SRT de teste ficou em `Downloads` do utilizador.

## [1.3.0] — 2026-12-27

### Adicionado
- **`LEGENDAR.bat`** (Windows): arrastar o vídeo para cima → menu de idioma do áudio/legenda → corre **só Gemini** (sem Whisper) → cria o `.srt` ao lado do vídeo → pergunta se gera MP4 com legendas queimadas. Também aceita argumentos: `LEGENDAR.bat "video.mp4" pt-br pt-pt s`.
- **`scripts/queimar.py`**: gera `.ass` com estilo adaptado à resolução (720p: Arial 42, margem 90 px, contorno 2.4) e queima no MP4 via ffmpeg/libass (H.264/AAC, faststart).
- `--asr auto`: Gemini a ouvir com fallback Whisper (comportamento antigo de fallback).

### Alterado
- **`--asr gemini` (omissão) é agora estrito:** se o Gemini falhar, não houver chave ou o áudio exceder ~7 min, o script dá erro claro e **não** usa Whisper. Para o fallback local, usar `--asr auto` ou `--asr whisper`.

### Testado (Windows 11, 27/12/2026)
- `LEGENDAR.bat` com argumentos (`pt-br pt-pt s`): 6 falas em 22,8 s, SRT + `_legendado.mp4` gerados.
- Menu interativo do BAT (input redirecionado: áudio PT-PT → PT-PT, sem queimar): 8 falas em 4,1 s, SRT criado.
- Bugs apanhados no BAT: (1) parênteses não escapados num `echo` dentro de bloco `if (...)`; (2) `%~dp1` termina em `\` e `--out-dir "C:\pasta\"` passava a aspa ao Python — removida a barra final; (3) `chcp 65001` impedia `set /p` de ler input redirecionado — removido (o BAT é ASCII).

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
