# Testes e resultados reais

Ambiente: Windows 11, Python 3.14.2, `faster-whisper 1.2.1` (CPU `int8`, 8 threads), `mcp` SDK Python, DaVinci Resolve 21 free, 25/12/2026. **Não foi usada GPU**; os tempos variam com a máquina, duração e número de falas.

## 1) Via rápida — legenda PT-PT oficial embutida

Ficheiro de teste: episódio de ~23:45 com várias faixas `por` (título `Brazil` e `Portugal`).

| Operação | Resultado |
|---|---|
| `ffprobe` / `streams` | 34 faixas listadas; `por` Portugal no índice 27; `por` Brazil no 26 |
| `legendar` (CLI, portátil) | **301 entradas**, `.srt` UTF-8, **0,51 s** |
| `legendar_video` via MCP | 301 entradas, **~0,61 s** (uma chamada fria: 2,5 s) |
| Rede usada | nenhuma (só `ffmpeg` local) |

A legenda oficial inclui nomes/termos corretos (ex.: “Caliculus”, “Watamaki”) que o ASR pequeno e o tradutor automático podem errar. Por isso é **sempre** a primeira escolha.

## 2) Fallback — Whisper local + Gemini grátis

Entrada: 60 s de áudio japonês (trecho de 30–90 s do episódio de teste); 4 falas.

| Etapa | Tempo |
|---|---|
| `faster-whisper small` (carga + transcrição) | **8,6 s** (60 s de áudio; ≈7× tempo real) |
| Gemini 3.1 Flash Lite (4 falas, 1 lote) | ~2,5 s |
| **Total via MCP** | **10,33 s** |
| Total via CLI | 11,9 s (primeira medição; 21,4 s numa carga fria com `local_files_only`) |

Saída: `teste_jp_60s.ja.srt` + `teste_jp_60s.pt-PT.srt` com 4 entradas; exemplo de PT-PT natural obtido: “Porque é que está tudo preto?”, “O sistema foi abaixo.”, “Quê, o quê?”. Sem avisos de IDs em falta.

Notas:
- Whisper `small` ouviu “カリキュラス” e traduziu como “cálculo/Calculus”; a legenda oficial dizia “Caliculus”. É a limitação principal do fallback: usa `large-v3-turbo` ou contexto/glossário se precisares de nomes próprios.
- O `ja.srt` é guardado para conferência; não é obrigatório.

## 3) Modelos Gemini — comparações

| Experiência | Resultado |
|---|---|
| `gemini-2.5-flash` numa conta nova | HTTP 404 — modelo descontinuado para novos utilizadores |
| `gemini-3.1-flash-lite`, 4 falas, prompt simples | 2,55 s; PT-PT natural |
| `gemini-3.5-flash`, mesmo prompt | 13,99 s, `finishReason=MAX_TOKENS` (thinking) |
| `gemini-3.1-flash-lite` + `responseMimeType=application/json` + `responseSchema` | **77,2 s** (mesmas 4 falas) — rejeitado |
| `gemini-3.8-flash` com thinking budget 0 | erro 400 / timeout — não usado |
| `gemini-3.1-flash-lite`, linhas `[id] tradução` | 2,5 s; escolhido como omissão |

Conclusão: **linhas numeradas, sem JSON schema**; `gemini-3.1-flash-lite`. Um lote de 30 falas é o compromisso usado; o script faz retries em 429/5xx.

## 4) Falhas encontradas e correções

1. **`faster-whisper` + PyAV 19**: `TypeError: open() got an unexpected keyword argument 'metadata_errors'` ao passar o caminho do áudio.
   → Corrigido: `ffmpeg` extrai WAV 16 kHz mono; `wave` + numpy → array `float32` para `model.transcribe`.
2. **`from faster_whisper import WhisperModel`** pode demorar dezenas de segundos na primeira importação; o modelo `small` (~460 MB CTranslate2) é descarregado para a cache no primeiro uso.
3. **MCP + subprocessos**: `ffmpeg`/`ffprobe` herdavam o `stdin` do protocolo MCP e ficavam 300 s bloqueados; uma chamada MCP de fallback chegou a ficar ~30 min à espera.
   → Corrigido: `stdin=subprocess.DEVNULL` em todos os `subprocess.run` e, no MCP, o trabalho corre num processo filho (CLI `--json`) com o mesmo `DEVNULL`. Passou a: via embutida ~0,6 s, fallback 10,3 s.
4. **Chave/config com BOM**: `Set-Content -Encoding utf8` (PowerShell 5) pode escrever BOM; `json.loads` do config falhava em silêncio.
   → Ler com `utf-8-sig`; regravar sem BOM.
5. **Modelos inexistentes**: `gemini-2.5-flash` 404 → validar sempre com uma chamada pequena antes de assumir.

## 5) Alinhamento do excerto no Resolve

- Timeline 13: `Duration = 379` frames a 24 fps → **15,792 s** (= `00:00:15:19`).
- `In = 31213` frames a 23,976 fps → **1301,842 s** (~21:41,84) do episódio.
- O SRT oficial tem 301 entradas até 23:45; **uma** se sobrepõe à janela:
  - relativa ao timeline: **5,381 → 7,884 s**.
- Conclusão: o SRT completo **não** se importa tal como está num excerto de 15,79 s. Ver `davinci-resolve.md`.

## 6) O que não foi testado

- GPU/CUDA, modelos Whisper maiores (`medium`, `large-v3-turbo`), ou `kotoba-whisper` em anime.
- Outros idiomas de origem/tradução além de JA → PT-PT/PT-BR.
- Importação automática de SRT no Resolve via API (não existe no free); o teste foi só geração/validação do `.srt` e verificação do alinhamento por cálculo.
- MCP no Windows com outro terminal/ambiente (o teste foi no DSH e num cliente MCP Python direto).

Os ficheiros de mídia/legendas usados nos testes **não** estão neste repositório (conteúdo de terceiros e dados do utilizador).

## 7) Teste de 27/12/2026 — áudio já em português (PT-BR → PT-PT)

Caso real: `Sakamoto Days - T1 EP.1 - 720p.mp4` (1280×720, 23,976 fps, ~25 min, **sem legendas embutidas**, uma única faixa de áudio `und` detectada como **português do Brasil**).

- O ficheiro **não** tinha áudio japonês; o Whisper detetou `pt` com confiança 1.0. Portanto, não se aplicou tradução JP→PT: correu `--mode transcribe --source-lang pt-BR --target pt-PT`.
- Corte escolhido: **116,5 → 146,5 s** do original (30,0 s; narração de abertura completa terminada em “Aposentou-se.”). O clipe final tem 30,071 s, 7,2 MB, H.264/AAC 720p.
- Whisper `small` (CPU, `language=pt`): 27,7 s (inclui carga fria; `language_probability=1.0`).
- Gemini 3.1 Flash Lite: adaptação PT-BR→PT-PT em ~3 s; 0 avisos.
- O VAD devolveu blocos largos (ex.: “Se aposentou.” de 19,3 a 30,05 s). Os tempos foram refeitos com `word_timestamps=True` sobre o áudio original:

| # | Tempo no clipe | Texto PT-PT final |
|---|---|---|
| 1 | 0,35–2,80 s | Chamava-se Taro Sakamoto. |
| 2 | 6,45–7,75 s | Ele foi o mais forte. |
| 3 | 7,78–10,98 s | Era temido por todos os malfeitores, sem exceção. |
| 4 | 11,10–14,80 s | E não havia assassino algum que não o admirasse. |
| 5 | 15,75–17,90 s | Porém, certo dia... |
| 6 | 28,95–30,00 s | Aposentou-se. |

- A pausa entre “Porém, certo dia...” e “Aposentou-se.” é do áudio original (~11 s). Em PT-PT, “Se aposentou” (ordem PT-BR) passou a “Aposentou-se.”; não se mostrou “Se...” sozinho durante a pausa.
- **QC visual:** na primeira render das legendas queimadas, “Aposentou-se.” ficava por cima do letreiro já embutido **“APOSENTADORIA”**. A margem inferior do ASS foi subida de 30 → 90 px; a nova render ficou legível, com “Aposentou-se.” acima do letreiro. Frames revistos em 1,5 / 9,5 / 29,4 s.
- Saídas: clipe limpo `.mp4`, versão `_legendado.mp4`, `.pt-PT.srt`, `.pt-PT.ass` e transcrição PT-BR original. Os ficheiros de mídia não são publicados no repositório.

> **Nota:** o resultado do §7 foi obtido com Whisper+VAD e ficou incompleto — o VAD perdeu duas falas. A versão corrigida, só com Gemini a ouvir, está no §8.

## 8) Teste de 27/12/2026 — Gemini a ouvir o áudio (novo modo por omissão)

O utilizador pediu para refazer o mesmo clipe de 30 s **só com Gemini**. Enviou-se o WAV 16 kHz mono do clipe como `inlineData` ao `gemini-3.1-flash-lite`, com prompt para ouvir e devolver PT-PT + timestamps em JSON (`falas[].inicio/fim/texto`). **Nenhum Whisper foi usado para gerar o texto desta versão.**

- 1.ª leitura (30 s de áudio): 17,5 s; devolveu 7 falas (11,28 s de narração + pausa + falas novas).
- O Gemini incluiu duas falas que o Whisper+VAD tinha cortado:
  - “Tudo certinho aí?” (~20–22 s; Aoi a cumprimentar Sakamoto);
  - “Ele se apaixonou perdidamente.” (~24,5–28 s).
- Leituras focadas (18–24,5 s e 24–30 s; ~1,2–16,7 s): 3 leituras concordaram em “Tudo certinho aí?”; a narração foi confirmada como “Ele se apaixonou perdidamente.” e “Se aposentou.”.
- O “Huh?” (~18,2 s) é interjeição/onomatopeia e não foi legendado.
- Texto final PT-PT: “Chamado” → “Chamava-se”; “Tudo certinho aí?” → “Está tudo bem por aí?”; “Ele se apaixonou” → “Ele apaixonou-se”; “Se aposentou” → “Aposentou-se”.
- Tempos finais: 0,35–2,80; 6,45–7,75; 7,78–10,98; 11,10–14,80; 15,75–17,90; 20,05–22,10; 24,55–27,95; 28,90–29,95 s (8 entradas; QC manual para separar frases e a pausa).
- **Script (novo `--asr gemini` por omissão):** clipe de 30 s → **6,58 s no total**, 7 falas, 0 avisos; o texto do modelo foi revisto no QC (o script devolve “Chamado…”, “Ele era o mais forte.”, “Reformou-se.”; a entrega final usa as formas revistas).
- **PT-BR fiel (`--target pt-BR`, mesmo modo Gemini):** 6 entradas em 2,13 s; textos “Tudo certinho aí?”, “Ele se apaixonou perdidamente,”, “se aposentou.”; a entrega final PT-BR usa 8 entradas com os mesmos tempos da PT-PT, para leitura confortável.
- QC visual: frames em 9,5 / 21,0 / 26,5 / 29,4 s; margem inferior 90 px para não tapar “APOSENTADORIA”.
- Ficheiros finais (fora do repo): `Sakamoto_Days_E01_excerto_30s_legendado.mp4`, `.pt-PT.srt`, `.pt-PT.ass`, `preview_4frames.jpg`.

**Conclusão:** para áudio PT-BR (e provavelmente JP), ouvir diretamente com o Gemini foi melhor que Whisper+VAD: apanhou falas baixas e deu tempos mais coerentes. O Whisper local fica como fallback (sem chave, falha do Gemini ou áudio > ~7 min).

## 9) Teste de 27/12/2026 — `LEGENDAR.bat`

Teste num vídeo de 30 s (cópia do clipe de Sakamoto Days) em `%TEMP%\legendador_bat_test\teste_bat.mp4`, com `LEGENDAR.bat` copiado da raiz da skill:

| Teste | Resultado |
|---|---|
| Argumentos: `LEGENDAR.bat teste_bat.mp4 pt-br pt-pt s` | 6 falas; 22,8 s no total; `teste_bat.pt-PT.srt` + `teste_bat_legendado.mp4` (7,19 MB) criados |
| Menu interativo (input `3`→`1`→`n`; áudio PT-PT → PT-PT) | 8 falas em 4,1 s; SRT criado; sem queimar (opção `n`) |
| `queimar.py` isolado | `.ass` 1280×720 com Arial 42, margem inferior 90 px; MP4 H.264/AAC; frames revistos |

### Bugs do BAT e correções

1. **Parênteses não escapados dentro de `if (...)`:** um `echo` com `(so Gemini, sem Whisper)` fechou o bloco antes do tempo → removidos os parênteses.
2. **Barra final do `%~dp1`:** `--out-dir "C:\pasta\"` fazia o Python receber a aspa no fim do caminho → `WinError 123`; removida a barra final antes de passar ao script.
3. **`chcp 65001` + `set /p`:** com stdin redirecionado, `chcp 65001` fazia o `set /p` ler vazio; removido o `chcp` (o BAT é ASCII) e os menus passaram a usar `set /p` em vez de `choice`.
4. **Não podemos testar o duplo-clique/arrasto via CUA:** testou-se o mesmo fluxo oferecendo o caminho como argumento e o menu via input redirecionado; o arrasto é o mesmo `%~1`.

O BAT usa `--asr gemini` estrito: se o Gemini falhar, mostra erro e não cai para Whisper. Para fallback automático: `--asr auto`; para forçar local: `--asr whisper`. Não há rotação de chaves nem uso de contas/chaves diferentes para contornar limites.

## 10) Teste de 27/12/2026 — episódio completo e blocos de ~90 s

O BAT falhou quando testado com o **ficheiro real** de 25 min (não o clipe de 30 s):

```text
ERRO: Gemini ASR falhou (modo só Gemini, sem fallback):
WAV com 48.2 MB excede o limite do modo Gemini (14 MB)
```

Causa: o BAT testara só 30 s; o WAV de 16 kHz mono do episódio tem ~48 MB e o envio inline do Gemini estava limitado a ~14 MB. O modo estrito não cai para Whisper (por opção), por isso o BAT parou.

### Tentativa A — chamada única de 25 min (rejeitada)

MP3 do episódio completo: 4,31 MB (24 kbps, 16 kHz mono, 1505,65 s). Enviado como `audio/mpeg` inline ao `gemini-3.1-flash-lite`:

- resposta em **25,8 s**, 223 falas, 6672 tokens de saída;
- **texto bom, mas timestamps errados**: “Tempos atrás…” (real 108 s) aparecia aos 148 s; “Tudo certinho aí?” (real ~136 s) aos 217 s; “Ele se apaixonou…” (real ~141 s) aos 219 s; último fim aos 1623 s num vídeo de 1506 s.

Conclusão: uma chamada muito longa não serve para temporização.

### Solução — blocos com cortes em pausas

- Até 60 s: um só pedido WAV inline (30 s testado: 6 falas em 2,5 s).
- Acima de 60 s: escolhe-se uma fronteira perto de cada 90 s (busca ±18 s do ponto de menor RMS numa janela de 0,25 s), corta-se o WAV nesse ponto, codifica-se cada bloco em MP3 24 kbps mono 16 kHz e pede-se ao Gemini o JSON de falas **relativo ao início do bloco**; soma-se o offset.
- Prompt continua a pedir PT-PT natural, todas as falas, frases completas, sem resumir.

Resultado no BAT do Desktop, episódio completo, PT-BR→PT-PT:

- **17 blocos, 89,4 s no total, 201 falas, 0 avisos**; SRT ordenado, primeiro 36,25 s, último fim 1425,55 s.
- Narração: “Tempos atrás…” 107,88–118,97; “Ele foi…” 122,88–127,28; “Está tudo bem por aí?” 136,68–138,38; “Ele apaixonou-se…” 142,18–144,47; “se aposentou,” 145,38–146,38.
- Blocos típicos: 15–23 falas; primeiro 0–108 s: 2 falas (cold open/action, sem fala); blocos com 6 falas (148–200, 200–282) incluem OP/transições; o último 1422,75–1505,65: 1 fala (créditos).
- Limitação: 6 entradas >8 s; a maior 19 s (o modelo juntou 2–3 frases nalguns blocos). O texto é natural mas pode precisar de divisão manual para publicar.
- SRT de teste copiado para `C:\Users\Escola\Downloads\Sakamoto Days - T1 EP.1 - 720p.pt-PT.srt`.
