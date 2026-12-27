---
name: legendador-pt
description: "Cria legendas em português para vídeos e DaVinci Resolve. Extrai primeiro as legendas PT-PT/PT-BR oficiais já embutidas no vídeo (instantâneo e qualidade humana); se não existirem, transcreve o áudio japonês com Whisper local e traduz para português europeu natural com o Gemini gratuito do Google AI Studio — ou, se o áudio já estiver em português (ex.: dublagem PT-BR), adapta-o para PT-PT. Gera um .srt alinhado e ajuda a importá-lo no Resolve. Usar para legendar anime/vídeos, traduzir SRT/legendas e preparar legendas para DaVinci."
whenToUse: "Pedidos para legendar, transcrever ou traduzir um vídeo/áudio para PT-PT ou PT-BR; importar, alinhar ou ajustar legendas no DaVinci Resolve; extrair legendas oficiais de MKV/MP4; usar o MCP legendador; escolher entre legenda embutida, Whisper local e Gemini grátis."
metadata:
  version: "1.1.0"
  language: "pt-PT"
  tested_on: "Windows 11; Python 3.14.2; faster-whisper 1.2.1; Gemini 3.1 Flash Lite (Google AI Studio, tier gratuito); DaVinci Resolve 21 free; 2026-12-25/27"
  result: "301 entradas PT-PT oficiais extraídas em 0,5 s; fallback de 60 s de áudio → 4 falas em 10,3 s"
---

# Legendador PT — legendas grátis para vídeo e DaVinci Resolve

Skill para gerar legendas em **português europeu (PT-PT)** — e opcionalmente PT-BR — pelo caminho mais barato, rápido e fiel possível.

## Regra zero — procurar PT embutido antes de traduzir

**A primeira tentativa é sempre a legenda oficial já embutida no vídeo.** Um MKV/MP4 pode trazer uma faixa `por` com título `Portugal` (ou `Brazil`). Nesse caso:

- extrai-se em **menos de 1 s**, sem rede e sem custo;
- a qualidade é humana (nomes, termos e piadas corretos);
- **não é preciso Whisper nem Gemini**.

O `--mode auto` já faz esta escolha. Nunca comeces por transcrever/traduzir se o vídeo tiver a legenda no idioma pedido. Só se não houver legenda PT é que passas ao fallback:

**Whisper local (áudio japonês) → Gemini 3.1 Flash Lite grátis (Google AI Studio) → PT-PT natural.**

**Áudio já em português?** Se o vídeo tiver uma dublagem em português (por exemplo PT-BR), passa `--source-lang pt-BR` com `--mode transcribe`. O Whisper transcreve em `pt` e o Gemini faz **adaptação PT-BR → PT-PT** (não finge que é japonês). Mantém os nomes e o sentido; usa formas europeias quando for natural. Não há legenda PT embutida para extrair neste caso.

## Fluxo de trabalho

Os comandos abaixo assumem a pasta desta skill como diretório atual. Usa sempre o caminho real do vídeo indicado pelo utilizador; se não o tiveres, pergunta. Não inventes caminhos.

1. **Vê as faixas do ficheiro** (opcional, barato):
   ```powershell
   python scripts/legendador.py streams "<video.mkv>"
   ```
   Confirma a faixa de áudio original (`jpn`) e as legendas disponíveis (`por` + `Portugal` = PT-PT; `Brazil` = PT-BR).

2. **Gera o SRT** (o caminho normal):
   ```powershell
   python scripts/legendador.py legendar "<video.mkv>" --target pt-PT --json
   ```
   O JSON diz `modo`: `embutida` (via rápida), `whisper+gemini` (fallback) ou `traducao-gemini`. Devolve `srt`, `entradas`, `segundos` e `avisos`.

   - **`modo=embutida`** → termina aqui; confirma o número de entradas e lê as primeiras linhas do `.srt`.
   - **Sem legenda PT** → o mesmo comando cai no fallback; para forçar: `--mode transcribe`. Para pedir PT-BR: `--target pt-BR`.
   - **Nome inválido/ambíguo?** não “corrijas” nomes próprios sem contexto; usa o glossário ou pergunta.

3. **DaVinci Resolve** — ver `references/davinci-resolve.md`:
   - o mais comum é importar o `.srt` para uma **track de subtítulos nova** acima do V1 (Media Pool → Importar legendas, ou arrastar o `.srt`);
   - **não substituas nem apagues a track ST1 existente sem o pedido explícito do utilizador**;
   - se o projeto usa um **excerto** do vídeo (tempo de timeline menor que o vídeo), **não importes o SRT completo**: alinha-o ao in-point/duração da timeline primeiro;
   - o Resolve free não tem scripting externo (só Studio); a importação é manual ou por automação de interface. Não prometas um botão dentro do Resolve.

4. **Controlo de qualidade**:
   - confirma que o `.srt` é UTF-8 e tem timestamps `HH:MM:SS,mmm --> HH:MM:SS,mmm` ordenados;
   - verifica que a primeira fala cai no sítio certo e que a última não passa do fim do vídeo/timeline;
   - lê 3–4 linhas (principalmente nomes próprios e formas de tratamento);
   - informa o modo usado, tempo total e se o Gemini (Internet) foi usado.

## Opções de `legendar`

| Opção | Descrição |
|---|---|
| `--mode auto` | (omissão) legenda embutida primeiro; fallback apenas se não existir |
| `--mode embed` | só legenda embutida; falha se não existir |
| `--mode transcribe` | força Whisper local + Gemini (mesmo havendo legenda embutida) |
| `--target pt-PT` | PT-PT por omissão; `pt-BR` também suportado |
| `--out-dir <pasta>` | pasta de saída; omissão: `scripts/saida/` |
| `--audio-track N` | -1/omissão = escolhe a faixa japonesa; 0,1… = índice entre as faixas de áudio |
| `--source-lang ja` | idioma do áudio para o Whisper: `ja` (omissão) ou `pt`/`pt-BR` quando o áudio já é português; `pt-BR` ativa a adaptação PT-BR→PT-PT |
| `--whisper-model small` | modelo faster-whisper; `small` está testado e é rápido; modelos maiores exigem download |
| `--gemini-model gemini-3.1-flash-lite` | modelo de tradução; não mudar às cegas (ver `references/gemini-gratis.md`) |
| `--context "..."` | nomes/personagens/contexto da série; melhora a tradução natural |
| `--glossary "A=B; C=D"` | glossário de nomes/termos; também lê `scripts/glossario.txt` |
| `--start 30 --end 90` | **só no fallback**: processa apenas um trecho (em segundos) — a legenda embutida é sempre extraída completa |

Outros subcomandos:

```powershell
python scripts/legendador.py traduzir "legenda.ja.srt" --target pt-PT --out "legenda.pt-PT.srt"
python scripts/legendador.py mcp          # servidor MCP stdio (ferramentas legendar_video, traduzir_srt, listar_streams)
```

## Requisitos e configuração

- Python 3.10+ (testado em 3.14) e `pip install -r requirements.txt` (`faster-whisper`, `mcp`).
- `ffmpeg`/`ffprobe` no `PATH` **ou** no `config.json` (`ffmpeg_dir`).
- Modelo Whisper (`small` por omissão) na cache; o primeiro uso descarrega-o (~460 MB em CTranslate2).
- **Gemini grátis:** uma chave do Google AI Studio (sem cartão). Guarda-a fora do repo em
  `%USERPROFILE%\.config\legendador\gemini_api_key.txt` ou define `GEMINI_API_KEY`.
  **Nunca peças ao utilizador para colar a chave no chat, nunca a imprimas e nunca a comites.**
  Se não houver chave e for preciso fallback, explica onde criar e pede para a guardar em ficheiro; entretanto podes usar a legenda embutida.

Configuração opcional (fora do repo):

`%USERPROFILE%\.config\legendador\config.json` (ou variável `LEGENDADOR_CONFIG`):

```json
{
  "ffmpeg_dir": "C:/caminho/para/ffmpeg/bin",
  "whisper_cache": "C:/caminho/para/modelos/faster-whisper",
  "gemini_key_file": "C:/Users/TEU/.config/legendador/gemini_api_key.txt",
  "default_video": "C:/caminho/para/video-padrao.mkv"
}
```

Variáveis equivalentes: `LEGENDADOR_FFMPEG_DIR`, `LEGENDADOR_WHISPER_CACHE`,
`LEGENDADOR_KEY_FILE`, `LEGENDADOR_VIDEO`, `LEGENDADOR_CONFIG`.

## Armadilhas já apanhadas (não repetir)

- **`00:00:15:19` no Resolve é 15 s e 19 frames**, não 15 minutos. Confirma sempre `Duration` em frames e o fps antes de assumir a duração. Um excerto de 379 frames a 24 fps tem 15,79 s.
- **In-point:** se o V1 começa num frame `In` do vídeo, o tempo no timeline é `t_source − In/fps`. Legendas oficiais de um episódio de 23:45 não podem ser importadas tal como estão para um excerto de 15,79 s. Alinha primeiro (ver `references/davinci-resolve.md`).
- **`faster-whisper` + PyAV 19:** passar o caminho do áudio diretamente pode dar `TypeError: metadata_errors`. O script já contorna: extrai WAV 16 kHz mono com ffmpeg e passa um array numpy (`wave` + numpy).
- **Subprocessos dentro do MCP:** herdam o `stdin` do protocolo e podem bloquear (ffmpeg/ffprobe 300 s, etc.). O script usa `stdin=subprocess.DEVNULL` em todos os subprocessos — não remover.
- **Modelo Gemini:** em 2026-12, `gemini-2.5-flash` dava 404 a contas novas; `gemini-3.5-flash` era lento (thinking) e `gemini-3.1-flash-lite` traduziu bem em ~2,5 s. Não uses `responseMimeType`/`responseSchema` só para JSON: no teste demorou 77 s; linhas numeradas `[01] ...` são rápidas. O script já o faz.
- **Tradução literal não serve.** O prompt já pede PT-PT natural, idiomático e curto; mantém nomes e honoríficos. Se houver legenda oficial, usa-a — é melhor que qualquer modelo.
- **Áudio já em português:** não uses o prompt de japonês. `--source-lang pt-BR` ativa o prompt de adaptação PT-BR→PT-PT; se o texto já estiver em PT-PT, basta revisão mínima. Diz sempre ao utilizador que o áudio é português, não japonês.
- **Tempos do VAD podem ser largos.** Em narração com pausas (ex.: “Se… [11 s] …aposentou.”), o VAD pode juntar a frase num bloco de 10 s. Usa `word_timestamps=True` (fora do script) ou ajusta à mão pelo áudio; não deixes uma legenda de 10 s se há pausa. Se a pausa partir uma expressão, adapta a frase inteira para o tempo final em vez de mutilar a gramática (ex.: “Se aposentou” → “Aposentou-se.”).
- **Texto no ecrã:** verifica se o vídeo já tem letreiros queimados no fundo (ex.: “APOSENTADORIA”); nesse caso sobe a margem inferior das legendas para não as sobrepor.
- **Free tier tem limites** (pedidos/minuto). O script faz novas tentativas com espera; se falhar, comunica o erro e não inventes traduções.
- **Privacidade:** no fallback, só o texto das legendas é enviado ao Gemini; o áudio fica local (Whisper). A via embutida não usa rede.
- **Não alteres a timeline do Resolve** sem pedido: primeira escolha é criar track nova; preserva ST1 e o resto.

## Ficheiros desta skill

| Caminho | Conteúdo |
|---|---|
| `scripts/legendador.py` | CLI + servidor MCP (`legendar`, `streams`, `traduzir`, `mcp`) |
| `references/davinci-resolve.md` | importar legendas, alinhar excertos, in-point, QC |
| `references/gemini-gratis.md` | chave gratuita, modelos testados, prompts, custos/limites |
| `references/testes-e-resultados.md` | medições reais, falhas e correções |
| `mcp/` | exemplo de configuração do MCP `legendador` no DSH |
| `assets/icon.svg` | ícone original |

## Critério de pronto

- `.srt` existe, é UTF-8, timestamps ordenados e entradas conferidas;
- modo indicado: `embutida` (sem rede) ou `whisper+gemini` (fallback, com avisos);
- para Resolve: track nova/alinhamento confirmados e nada existente apagado sem autorização;
- custo zero: nunca foi usada uma API paga nem mostrada uma chave.
