# legendador-pt — legendas PT-PT grátis para vídeo e DaVinci Resolve

[![Skill](https://img.shields.io/badge/DSH-skill-0b3b2e)](SKILL.md)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)

Repositório: <https://github.com/Joelcfn/legendador-pt>

> **Windows — queres só o BAT?** → [`LEGENDAR.bat`](LEGENDAR.bat) · [descarregar a release v1.3.2 (zip + BAT)](https://github.com/Joelcfn/legendador-pt/releases/tag/v1.3.2) · [como usar](#usar-o-legendar-bat-windows-sem-dsh)

Skill para **legendar vídeos em português europeu (PT-PT)** pelo caminho mais barato, rápido e fiel possível:

1. **Legenda oficial embutida no vídeo** (PT-PT/PT-BR) → extração instantânea, qualidade humana, sem rede.
2. Se não existir → **Gemini 3.1 Flash Lite grátis** (Google AI Studio) ouve o áudio e devolve as falas já em PT-PT natural, com timestamps. Se o áudio for japonês, traduz; se já for português (ex.: dublagem PT-BR), adapta para PT-PT com `--source-lang pt-BR`. O modo Gemini é **estrito** por omissão (sem Whisper); o local só entra se pedires `--asr auto`/`--asr whisper`.
3. Gera um `.srt` pronto para o **DaVinci Resolve** — e ajuda a alinhá-lo quando a timeline é um excerto.

> Custo zero: nenhuma API paga. No modo por omissão (`--asr gemini`) o áudio do clipe é enviado ao Gemini; com `--asr whisper` o áudio fica local e só o texto segue para o Gemini. A via da legenda oficial embutida não usa rede.

## Resultados testados (Windows 11, 25/12/2026)

| Caso | Resultado |
|---|---|
| Vídeo de 23:45 com legenda PT-PT oficial embutida | **301 entradas em ~0,5 s**, qualidade humana |
| Clipe de 30 s, áudio PT-BR — **Gemini a ouvir** (novo modo por omissão) | **6,58 s** no total; 7 falas; apanhou 2 falas que o Whisper+VAD perdeu; versão final com QC: **8 entradas PT-PT** |
| **Episódio completo (25:06) via `LEGENDAR.bat`** — PT-BR→PT-PT | **17 blocos · 89,4 s · 201 falas · 0 avisos**, SRT ordenado até 1425 s |
| Áudio japonês de 60 s sem legenda PT — modo Whisper+Gemini | **4 falas em 10,3 s** via MCP (Whisper 8,6 s + Gemini) |
| Tradução JP→PT-PT no Gemini 3.1 Flash Lite | ~2,5 s por lote de 4 falas; PT-PT natural |
| Clipe de 30 s, áudio PT-BR — modo Whisper+Gemini anterior | 6 entradas (VAD perdeu falas); 27,7 s Whisper + ~3 s Gemini |
| Timeline Resolve como excerto | `00:00:15:19` = **15,79 s**, não 15 min — alinhamento obrigatório |

Mais medições e armadilhas em [`references/testes-e-resultados.md`](references/testes-e-resultados.md).

## O que inclui

| Ficheiro | Conteúdo |
|---|---|
| [`SKILL.md`](SKILL.md) | Skill para o DeepSeek Harness (regras, fluxo, critério de pronto) |
| [`scripts/legendador.py`](scripts/legendador.py) | CLI + servidor MCP, sem caminhos pessoais |
| [`LEGENDAR.bat`](LEGENDAR.bat) | Windows: arrastar o vídeo para cima → menu → `.srt` → pergunta se queima MP4 (só Gemini) |
| [`scripts/queimar.py`](scripts/queimar.py) | Queima o `.srt` num MP4 com estilo adaptado à resolução (ffmpeg/libass) |
| `…LEIA-ME_DaVinci.txt` (gerado automático) | Ao lado de cada SRT: vídeo, legenda, nº de falas, modo, scripts e passos de importação no Resolve — [exemplo](examples/LEIA-ME_DaVinci.example.txt) |
| [`references/davinci-resolve.md`](references/davinci-resolve.md) | Importar, alinhar excertos, in-point, QC |
| [`references/gemini-gratis.md`](references/gemini-gratis.md) | Chave gratuita do AI Studio, modelos testados, limites |
| [`references/testes-e-resultados.md`](references/testes-e-resultados.md) | Medições, falhas e correções |
| [`mcp/`](mcp/) | Exemplo para usar o `legendador` como MCP no DSH |
| [`assets/icon.svg`](assets/icon.svg) | Ícone original |

## Instalar como skill do DSH

```powershell
git clone https://github.com/Joelcfn/legendador-pt.git "$env:USERPROFILE\.dsh\skills\legendador-pt"
python -m pip install -r "$env:USERPROFILE\.dsh\skills\legendador-pt\requirements.txt"
```

Numa sessão DSH, pede por exemplo:

> *“usa a skill legendador-pt para legendar `D:\videos\episodio.mkv` em PT-PT e importa no Resolve.”*

## Usar o `LEGENDAR.bat` (Windows, sem DSH)

**O mais fácil:** arrasta o vídeo para cima do `LEGENDAR.bat` (está na raiz da skill, no Desktop e em `Downloads`).

1. Escolhe o idioma do áudio: `1` japonês · `2` português (Brasil) · `3` português (Portugal).
2. Escolhe as legendas: `1` PT-PT · `2` PT-BR.
3. O BAT corre **só Gemini** (sem Whisper), cria o `.srt` ao lado do vídeo e pergunta se queres o **MP4 legendado** (queimado).

Uso avançado (testes/automação):

```bat
LEGENDAR.bat "D:\videos\episodio.mp4" pt-br pt-pt s
```

`pt-br`/`ja`/`pt-pt` = idioma do áudio; `pt-pt`/`pt-br` = idioma da legenda; `s`/`n` = queimar MP4.

Notas: precisa da chave Gemini no ficheiro/config acima; não usa Whisper nem muda de chave; se o Gemini falhar mostra o erro em vez de cair para outro motor.

## Requisitos

- **Python 3.10+** (testado em 3.14) e `pip install -r requirements.txt`
- **ffmpeg/ffprobe** no `PATH` — ou indicar a pasta em `config.json` (`ffmpeg_dir`)
- **Whisper** (só para `--asr whisper`/`--asr auto`): o modelo `small` (~460 MB em CTranslate2) é descarregado no primeiro uso
- **Chave Gemini grátis** (para o modo Gemini por omissão e fallback): cria em <https://aistudio.google.com/app/apikey> e guarda em
  `%USERPROFILE%\.config\legendador\gemini_api_key.txt` (ou define `GEMINI_API_KEY`). Sem cartão.

Configuração opcional em `%USERPROFILE%\.config\legendador\config.json`:

```json
{
  "ffmpeg_dir": "D:/Programas/ffmpeg/bin",
  "whisper_cache": "D:/Modelos/faster-whisper",
  "gemini_key_file": "C:/Users/TEU/.config/legendador/gemini_api_key.txt"
}
```

As chaves e configurações locais **nunca** entram no repositório (ver `.gitignore`).

## Usar pela linha de comandos

```powershell
cd "$env:USERPROFILE\.dsh\skills\legendador-pt"

# 1) ver o que o ficheiro tem (áudio japonês? legendas PT?)
python scripts/legendador.py streams "D:\videos\episodio.mkv"

# 2) gerar o SRT PT-PT (embutida primeiro; senão Gemini a ouvir o áudio, custo zero)
python scripts/legendador.py legendar "D:\videos\episodio.mkv" --target pt-PT --json

# 3) só um trecho de 30–90 s (Gemini por omissão; ou Whisper local com --asr whisper)
python scripts/legendador.py legendar "D:\videos\episodio.mkv" --mode transcribe --start 30 --end 90
python scripts/legendador.py legendar "D:\videos\episodio.mkv" --mode transcribe --asr whisper --start 30 --end 90

# 4) áudio já em português (dublagem PT-BR) → adaptar a PT-PT
python scripts/legendador.py legendar "D:\videos\episodio_pt-br.mp4" --mode transcribe --source-lang pt-BR --target pt-PT

# 5) a mesma dublagem PT-BR → legenda fiel em PT-BR (sem adaptar)
python scripts/legendador.py legendar "D:\videos\episodio_pt-br.mp4" --mode transcribe --source-lang pt-BR --target pt-BR

# 6) traduzir um SRT existente
python scripts/legendador.py traduzir "legenda.ja.srt" --target pt-PT --out "legenda.pt-PT.srt"
```

O `.srt` fica por omissão em `scripts/saida/`; usa `--out-dir` para outra pasta. O `LEGENDAR.bat` guarda-o **ao lado do vídeo**.

## Usar como MCP no DSH

O script também é um servidor MCP stdio (`python scripts/legendador.py mcp`) com as ferramentas
`legendar_video`, `traduzir_srt` e `listar_streams`. Vê o passo a passo em [`mcp/`](mcp/).

## DaVinci Resolve

1. Abre o projeto e a timeline.
2. **Media Pool → Importar legendas** (ou arrasta o `.srt`) para uma **track de subtítulos nova** acima do V1.
3. Se a timeline for um excerto do vídeo, **não importes o SRT completo**: alinha as entradas ao in-point primeiro — ver [`references/davinci-resolve.md`](references/davinci-resolve.md).
4. Não apagues nem substituas a ST1 existente sem o pedir.

O Resolve free não permite scripting externo (é só Studio); a importação é manual ou via automação de interface. Não há botão “legendar” dentro do Resolve.

Cada SRT gerado traz ao lado um **`<legenda>.LEIA-ME_DaVinci.txt`** com o nome do vídeo, da legenda, nº de falas, modo usado, caminho do MP4 legendado (se existir) e estes passos de importação. O `LEGENDAR.bat` e o `legendador.py` criam-no automaticamente; vê um [exemplo](examples/LEIA-ME_DaVinci.example.txt).

## Como funciona (resumo)

- `streams`: lê as faixas com `ffprobe`.
- `legendar --mode auto`: escolhe a faixa `por` (`Portugal` → PT-PT; `Brazil` → PT-BR) e extrai com `ffmpeg` sem recomprir o vídeo. **Fim.**
- Se não houver: extrai o áudio para WAV 16 kHz mono. Por omissão (`--asr gemini`, estrito), envia o áudio ao Gemini (`gemini-3.1-flash-lite`) e lê o JSON `{"falas":[{"inicio","fim","texto"}]}`; o texto já sai em PT-PT. Até 60 s vai num só pedido WAV; acima disso é dividido em **blocos de ~90 s em MP3, cortados nas pausas**, e os tempos são somados com o offset. Se o Gemini falhar, dá erro. Com `--asr auto`, sem chave/erro → `faster-whisper` local → lotes de 30 falas → Gemini texto → `.srt`.
- `--asr whisper` força o modo local de transcrição; o `ja.srt` original e o `pt-PT.srt` são guardados.
- O MCP passa o trabalho a um processo filho e usa `stdin=DEVNULL` (evita bloqueios do protocolo).

## Limitações

- O Gemini tem limites no tier gratuito; o script tenta de novo com espera.
- Whisper+VAD pode perder falas baixas/curtas e criar blocos longos; o Gemini a ouvir apanhou essas falas no teste de Sakamoto Days. Revê sempre a transcrição contra o áudio; a legenda oficial é sempre preferível.
- O modo Gemini aceita clipes e episódios completos (testado: 25 min → 17 blocos, 89 s, 201 falas). Alguns blocos podem juntar 2–3 frases numa entrada longa (há 6 entradas >8 s no teste); revê se precisares de legendas curtas. Uma chamada única de 25 min dá timestamps errados — não remover o chunking.
- Tradução automática pode errar humor, honoríficos e nomes; usa `--context` e `--glossary`.
- `--start/--end` aplica-se ao fallback; a legenda embutida é sempre extraída completa.
- Não inclui nem distribui filmes, áudio ou legendas de terceiros. Os testes foram feitos com ficheiros locais do utilizador.

## Licença

MIT — ver [`LICENSE`](LICENSE).

## Estrutura do repositório

```text
legendador-pt/
├── LEGENDAR.bat              ← Windows: arrastar o vídeo; menu; SRT + pergunta MP4
├── SKILL.md                  ← skill do DeepSeek Harness
├── README.md                 ← este ficheiro
├── CHANGELOG.md              ← versões (atual: 1.3.1)
├── LICENSE                   ← MIT
├── requirements.txt          ← faster-whisper, mcp
├── scripts/
│   ├── legendador.py         ← CLI + MCP (embutida → Gemini; blocos de 90 s)
│   └── queimar.py            ← SRT → ASS → MP4 legendado (ffmpeg/libass)
├── references/
│   ├── davinci-resolve.md    ← importar, in-point, alinhar excertos, QC
│   ├── gemini-gratis.md      ← chave, modelos, limites, ASR em blocos
│   └── testes-e-resultados.md← medições e bugs corrigidos
├── mcp/
│   ├── README.md             ← usar o legendador via MCP no DSH
│   └── cordis.patch.example.yml
├── examples/
│   ├── exemplo_pt-PT.srt
│   └── LEIA-ME_DaVinci.example.txt   ← modelo do TXT automático
└── assets/icon.svg
```

**Releases:** <https://github.com/Joelcfn/legendador-pt/releases> — o zip inclui o repo completo; `LEGENDAR.bat` também vai em anexo separado. Versão atual: **v1.3.2**.
