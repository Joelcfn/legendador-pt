---
name: legendador-pt
description: "Cria legendas em português para vídeos e DaVinci Resolve. Extrai primeiro as legendas PT-PT/PT-BR oficiais já embutidas no vídeo (instantâneo e qualidade humana); se não existirem, o Gemini gratuito do Google AI Studio ouve o áudio e devolve PT-PT natural com timestamps — incluindo tradução do japonês ou adaptação de dublagem PT-BR para PT-PT. Inclui LEGENDAR.bat (arrastar o vídeo; só Gemini) e opção de queimar MP4. Usar para legendar anime/vídeos, traduzir SRT/legendas e preparar legendas para DaVinci."
whenToUse: "Pedidos para legendar, transcrever ou traduzir um vídeo/áudio para PT-PT ou PT-BR; importar, alinhar ou ajustar legendas no DaVinci Resolve; extrair legendas oficiais de MKV/MP4; usar o MCP legendador; escolher entre legenda embutida, Gemini a ouvir o áudio e Whisper local."
metadata:
  version: "1.3.2"
  language: "pt-PT"
  tested_on: "Windows 11; Python 3.14.2; faster-whisper 1.2.1; Gemini 3.1 Flash Lite (Google AI Studio, tier gratuito); DaVinci Resolve 21 free; 2026-12-25/27"
  result: "301 entradas PT-PT oficiais em 0,5 s; 30 s de áudio PT-BR → 8 falas PT-PT em 6,6 s (Gemini a ouvir, com QC)"
---

# Legendador PT — legendas grátis para vídeo e DaVinci Resolve

Skill para gerar legendas em **português europeu (PT-PT)** — e opcionalmente PT-BR — pelo caminho mais barato, rápido e fiel possível.

## Regra zero — procurar PT embutido antes de traduzir

**A primeira tentativa é sempre a legenda oficial já embutida no vídeo.** Um MKV/MP4 pode trazer uma faixa `por` com título `Portugal` (ou `Brazil`). Nesse caso:

- extrai-se em **menos de 1 s**, sem rede e sem custo;
- a qualidade é humana (nomes, termos e piadas corretos);
- **não é preciso ASR nem Gemini**.

O `--mode auto` já faz esta escolha. Nunca comeces por transcrever/traduzir se o vídeo tiver a legenda no idioma pedido. Só se não houver legenda PT é que passas ao fallback:

**Modo por omissão (`--asr gemini`): o Gemini 3.1 Flash Lite grátis ouve o áudio e devolve as falas já em PT-PT natural, com timestamps.** Se o áudio for japonês, transcreve e traduz numa só chamada; se já for português (por exemplo dublagem PT-BR), passa `--source-lang pt-BR` e o Gemini faz a adaptação PT-BR → PT-PT.

**Só Gemini é o modo por omissão e é estrito:** com `--asr gemini`, se o Gemini falhar ou não houver chave, o script **não usa Whisper** — dá erro claro. Áudios até 60 s vão num pedido WAV; os mais longos são divididos automaticamente em **blocos de ~90 s (MP3), cortados nas pausas**, para os timestamps não derraparem (testado num episódio de 25 min: 17 blocos, 89 s, 201 falas). Para fallback local usa `--asr auto` (Gemini → Whisper) ou `--asr whisper` (Whisper local + Gemini texto). O Whisper+VAD pode perder falas suaves/curtas — no teste de Sakamoto Days perdeu “Tudo certinho aí?” e “Ele se apaixonou perdidamente.”; o Gemini apanhou-as. Prefere `--asr gemini` e revê sempre o texto contra o áudio.

**Uso mais simples no Windows: `LEGENDAR.bat`** (na raiz da skill, no Desktop e em Downloads). Arrasta o vídeo para cima do BAT → escolhe o idioma do áudio e da legenda → gera o `.srt` ao lado do vídeo (só Gemini, sem Whisper) → pergunta se quer também o MP4 com legendas queimadas (`scripts/queimar.py`). Uso avançado: `LEGENDAR.bat "video.mp4" [ja|pt-br|pt-pt] [pt-pt|pt-br] [s|n]`.

Não há legenda PT embutida neste caso.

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
   O JSON diz `modo`: `embutida` (via rápida), `gemini-audio` (o Gemini ouviu), `whisper+gemini` (Whisper local + Gemini texto) ou `traducao-gemini`. Também traz `asr`. Devolve `srt`, `entradas`, `segundos` e `avisos`.

   - **`modo=embutida`** → termina aqui; confirma o número de entradas e lê as primeiras linhas do `.srt`.
   - **Sem legenda PT** → o mesmo comando cai no fallback (Gemini a ouvir por omissão); para forçar: `--mode transcribe`; para forçar Whisper local: `--asr whisper`. Para pedir PT-BR: `--target pt-BR`.
   - **Nome inválido/ambíguo?** não “corrijas” nomes próprios sem contexto; usa o glossário ou pergunta.

3. **DaVinci Resolve** — ver `references/davinci-resolve.md`:
   - o mais comum é importar o `.srt` para uma **track de subtítulos nova** acima do V1 (Media Pool → Importar legendas, ou arrastar o `.srt`);
   - ao lado do SRT é criado automaticamente um **`<legenda>.LEIA-ME_DaVinci.txt`** com o vídeo, a legenda, nº de falas, modo usado, scripts e passos de importação — entrega-o juntamente com o SRT;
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
| `--mode transcribe` | força transcrição/tradução (mesmo havendo legenda embutida) |
| `--asr gemini` | **omissão e estrito**: o Gemini ouve o áudio (até 60 s num pedido; acima disso em blocos de ~90 s) e devolve o texto final; se falhar, erro — **sem Whisper** |
| `--asr auto` | Gemini a ouvir; se falhar/não houver chave/áudio longo, usa Whisper local como fallback |
| `--asr whisper` | Whisper local transcreve; o Gemini traduz/adapta o texto (áudio fica local) |
| `--target pt-PT` | PT-PT por omissão; `pt-BR` também suportado. Com `--asr gemini` e áudio PT-BR, `--target pt-BR` faz transcrição fiel (sem adaptar a PT-PT); com áudio JP traduz para PT-BR |
| `--out-dir <pasta>` | pasta de saída; omissão: `scripts/saida/` |
| `--audio-track N` | -1/omissão = escolhe a faixa japonesa; 0,1… = índice entre as faixas de áudio |
| `--source-lang ja` | idioma do áudio: `ja` (omissão) ou `pt`/`pt-BR` quando o áudio já é português; `pt-BR` ativa a adaptação PT-BR→PT-PT no prompt |
| `--whisper-model small` | modelo faster-whisper; `small` está testado e é rápido; modelos maiores exigem download |
| `--gemini-model gemini-3.1-flash-lite` | modelo que ouve/traduz; não mudar às cegas (ver `references/gemini-gratis.md`) |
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
- Modelo Whisper (`small` por omissão) na cache **só se usares `--asr whisper`/fallback**; o primeiro uso descarrega-o (~460 MB em CTranslate2).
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
- **Gemini a ouvir é a via preferida:** em Sakamoto Days E01 (30 s, PT-BR), o Gemini apanhou duas falas que o Whisper+VAD perdeu e devolveu timestamps bons. Para narração com pausas, confirma os tempos; se a pausa partir uma expressão, adapta a frase inteira em vez de mutilar a gramática. Acima de 60 s o script usa blocos de ~90 s em MP3 (cortes no ponto mais silencioso) e soma o offset; uma chamada única de 25 min deu timestamps errados (até 1623 s num vídeo de 1506 s), por isso os blocos são obrigatórios. Mesmo assim, revê entradas muito longas (o modelo pode juntar 2–3 frases numa só).
- **`faster-whisper` + PyAV 19:** passar o caminho do áudio diretamente pode dar `TypeError: metadata_errors`. O script já contorna: extrai WAV 16 kHz mono com ffmpeg e passa um array numpy (`wave` + numpy).
- **Subprocessos dentro do MCP:** herdam o `stdin` do protocolo e podem bloquear (ffmpeg/ffprobe 300 s, etc.). O script usa `stdin=subprocess.DEVNULL` em todos os subprocessos — não remover.
- **Modelo Gemini:** em 2026-12, `gemini-2.5-flash` dava 404 a contas novas; `gemini-3.5-flash` era lento (thinking) e `gemini-3.1-flash-lite` traduziu bem em ~2,5 s. Não uses `responseMimeType`/`responseSchema` só para JSON: no teste demorou 77 s; linhas numeradas `[01] ...` são rápidas. O script já o faz.
- **Tradução literal não serve.** O prompt já pede PT-PT natural, idiomático e curto; mantém nomes e honoríficos. Se houver legenda oficial, usa-a — é melhor que qualquer modelo.
- **Áudio já em português:** não uses o prompt de japonês. `--source-lang pt-BR` ativa o prompt de adaptação PT-BR→PT-PT; se o texto já estiver em PT-PT, basta revisão mínima. Diz sempre ao utilizador que o áudio é português, não japonês.
- **Tempos do VAD podem ser largos e omissos.** Em narração com pausas, o VAD pode juntar a frase num bloco de 10 s e saltar falas baixas; o Gemini tende a apanhá-las. Revê sempre: o que ouvires no áudio tem de estar nas legendas.
- **Texto no ecrã:** verifica se o vídeo já tem letreiros queimados no fundo (ex.: “APOSENTADORIA”); nesse caso sobe a margem inferior das legendas para não as sobrepor.
- **Free tier tem limites** (pedidos/minuto). O script faz novas tentativas com espera; se falhar, comunica o erro e não inventes traduções.
- **Privacidade:** no modo por omissão (`--asr gemini`) o **áudio do clipe é enviado ao Google/Gemini**; no `--asr whisper` só o texto segue para o Gemini e o áudio fica local; a via embutida não usa rede. Diz sempre ao utilizador qual foi usado.
- **Não alteres a timeline do Resolve** sem pedido: primeira escolha é criar track nova; preserva ST1 e o resto.

## Ficheiros desta skill

| Caminho | Conteúdo |
|---|---|
| `scripts/legendador.py` | CLI + servidor MCP (`legendar`, `streams`, `traduzir`, `mcp`) |
| `LEGENDAR.bat` | Windows: arrastar o vídeo → menu de idiomas → SRT + pergunta se queima MP4 (só Gemini) |
| `scripts/queimar.py` | Queima um `.srt` num MP4 H.264/AAC com estilo legível (ffmpeg/libass), adaptado à resolução |
| `*.LEIA-ME_DaVinci.txt` (automático) | Criado ao lado de cada SRT: nomes do vídeo/legenda, stats, scripts e guia de importação no Resolve |
| `references/davinci-resolve.md` | importar legendas, alinhar excertos, in-point, QC |
| `references/gemini-gratis.md` | chave gratuita, modelos testados, prompts, custos/limites |
| `references/testes-e-resultados.md` | medições reais, falhas e correções |
| `mcp/` | exemplo de configuração do MCP `legendador` no DSH |
| `assets/icon.svg` | ícone original |

## Critério de pronto

- `.srt` existe, é UTF-8, timestamps ordenados e entradas conferidas;
- modo indicado: `embutida` (sem rede), `gemini-audio` (Gemini ouviu) ou `whisper+gemini` (fallback, com avisos);
- para Resolve: track nova/alinhamento confirmados e nada existente apagado sem autorização;
- custo zero: nunca foi usada uma API paga nem mostrada uma chave.
