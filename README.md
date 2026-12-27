# legendador-pt — legendas PT-PT grátis para vídeo e DaVinci Resolve

[![Skill](https://img.shields.io/badge/DSH-skill-0b3b2e)](SKILL.md)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)

Repositório: <https://github.com/Joelcfn/legendador-pt>

Skill para **legendar vídeos em português europeu (PT-PT)** pelo caminho mais barato, rápido e fiel possível:

1. **Legenda oficial embutida no vídeo** (PT-PT/PT-BR) → extração instantânea, qualidade humana, sem rede.
2. Se não existir → **Whisper local** transcreve o áudio japonês e o **Gemini 3.1 Flash Lite grátis** (Google AI Studio) traduz para PT-PT natural. Se o áudio já for português (ex.: dublagem PT-BR), o mesmo pipeline **transcreve e adapta para PT-PT** com `--source-lang pt-BR`.
3. Gera um `.srt` pronto para o **DaVinci Resolve** — e ajuda a alinhá-lo quando a timeline é um excerto.

> Custo zero: nenhuma API paga. O Whisper corre no teu PC; no fallback só o texto das legendas vai para o Gemini.

## Resultados testados (Windows 11, 25/12/2026)

| Caso | Resultado |
|---|---|
| Vídeo de 23:45 com legenda PT-PT oficial embutida | **301 entradas em ~0,5 s**, qualidade humana |
| Áudio japonês de 60 s sem legenda PT | **4 falas em 10,3 s** via MCP (Whisper 8,6 s + Gemini) |
| Tradução JP→PT-PT no Gemini 3.1 Flash Lite | ~2,5 s por lote de 4 falas; PT-PT natural |
| Clipe de 30 s, áudio PT-BR (Sakamoto Days E01, 116,5–146,5 s) | **6 entradas PT-PT**; 27,7 s Whisper + ~3 s Gemini; margem das legendas ajustada ao letreiro “APOSENTADORIA” |
| Timeline Resolve como excerto | `00:00:15:19` = **15,79 s**, não 15 min — alinhamento obrigatório |

Mais medições e armadilhas em [`references/testes-e-resultados.md`](references/testes-e-resultados.md).

## O que inclui

| Ficheiro | Conteúdo |
|---|---|
| [`SKILL.md`](SKILL.md) | Skill para o DeepSeek Harness (regras, fluxo, critério de pronto) |
| [`scripts/legendador.py`](scripts/legendador.py) | CLI + servidor MCP, sem caminhos pessoais |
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

## Requisitos

- **Python 3.10+** (testado em 3.14) e `pip install -r requirements.txt`
- **ffmpeg/ffprobe** no `PATH` — ou indicar a pasta em `config.json` (`ffmpeg_dir`)
- **Whisper**: o modelo `small` (~460 MB em CTranslate2) é descarregado no primeiro uso
- **Chave Gemini grátis** (só para o fallback): cria em <https://aistudio.google.com/app/apikey> e guarda em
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

# 2) gerar o SRT PT-PT (embutida primeiro; fallback Whisper+Gemini)
python scripts/legendador.py legendar "D:\videos\episodio.mkv" --target pt-PT --json

# 3) fallback forçado, só um trecho de 30–90 s
python scripts/legendador.py legendar "D:\videos\episodio.mkv" --mode transcribe --start 30 --end 90

# 4) áudio já em português (dublagem PT-BR) → adaptar a PT-PT
python scripts/legendador.py legendar "D:\videos\episodio_pt-br.mp4" --mode transcribe --source-lang pt-BR --target pt-PT

# 5) traduzir um SRT existente
python scripts/legendador.py traduzir "legenda.ja.srt" --target pt-PT --out "legenda.pt-PT.srt"
```

O `.srt` fica por omissão em `scripts/saida/`; usa `--out-dir` para outra pasta.

## Usar como MCP no DSH

O script também é um servidor MCP stdio (`python scripts/legendador.py mcp`) com as ferramentas
`legendar_video`, `traduzir_srt` e `listar_streams`. Vê o passo a passo em [`mcp/`](mcp/).

## DaVinci Resolve

1. Abre o projeto e a timeline.
2. **Media Pool → Importar legendas** (ou arrasta o `.srt`) para uma **track de subtítulos nova** acima do V1.
3. Se a timeline for um excerto do vídeo, **não importes o SRT completo**: alinha as entradas ao in-point primeiro — ver [`references/davinci-resolve.md`](references/davinci-resolve.md).
4. Não apagues nem substituas a ST1 existente sem o pedir.

O Resolve free não permite scripting externo (é só Studio); a importação é manual ou via automação de interface. Não há botão “legendar” dentro do Resolve.

## Como funciona (resumo)

- `streams`: lê as faixas com `ffprobe`.
- `legendar --mode auto`: escolhe a faixa `por` (`Portugal` → PT-PT; `Brazil` → PT-BR) e extrai com `ffmpeg` sem recomprir o vídeo. **Fim.**
- Se não houver: extrai o áudio japonês para WAV 16 kHz mono → `faster-whisper` local → lotes de 30 falas → Gemini (`gemini-3.1-flash-lite`, linhas `[id] tradução`, sem JSON schema) → `textwrap` e `.srt`.
- O modo `transcribe` mostra o `ja.srt` original e o `pt-PT.srt`.
- O MCP passa o trabalho a um processo filho e usa `stdin=DEVNULL` (evita bloqueios do protocolo).

## Limitações

- O Gemini tem limites no tier gratuito; o script tenta de novo com espera.
- Whisper `small` é rápido, mas pode errar nomes próprios/onomatopeias; a legenda oficial é sempre preferível.
- Tradução automática pode errar humor, honoríficos e nomes; usa `--context` e `--glossary`.
- `--start/--end` aplica-se ao fallback; a legenda embutida é sempre extraída completa.
- Não inclui nem distribui filmes, áudio ou legendas de terceiros. Os testes foram feitos com ficheiros locais do utilizador.

## Licença

MIT — ver [`LICENSE`](LICENSE).
