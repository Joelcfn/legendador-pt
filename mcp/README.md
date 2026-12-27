# MCP `legendador` (opcional)

O mesmo `scripts/legendador.py` é também um servidor **MCP stdio**:

```powershell
python scripts/legendador.py mcp
```

Ferramentas expostas (namespace `legendador`):

| Ferramenta | Uso |
|---|---|
| `legendar_video` | gera `.srt` PT-PT/PT-BR a partir de um vídeo (embutida → fallback) |
| `traduzir_srt` | traduz um `.srt` existente mantendo os tempos |
| `listar_streams` | lista áudio/legendas/vídeo do ficheiro |

Parâmetros principais de `legendar_video`: `video_path`, `target_lang` (`pt-PT`), `mode` (`auto`/`embed`/`transcribe`), `asr` (`gemini` por omissão — o Gemini ouve o áudio; `whisper` local), `out_dir`, `audio_track` (`-1`=japonês), `source_lang` (`ja`; usar `pt-BR` se o áudio já for português), `start_s`, `end_s`, `context`, `glossary`.
No DSH ficam disponíveis como `mcp__legendador__legendar_video`, etc.

## Opção A — bundle (recomendado, “set and forget”)

1. Copia `cordis.patch.example.yml` para `cordis.patch.yml` **fora deste repo** (ex.: `%USERPROFILE%\legendador-mcp\`) e substitui:
   - `<PYTHON>` pelo caminho do `python.exe` (ex.: `C:/Python314/python.exe`);
   - `<SKILL>` pela pasta onde está esta skill (ex.: `C:/Users/TEU/.dsh/skills/legendador-pt`).
2. Cria um `package.json` mínimo de bundle nessa pasta:

```json
{
  "name": "@local/legendador-mcp",
  "version": "1.0.0",
  "private": true,
  "type": "module",
  "dsh": { "bundle": { "patch": "./cordis.patch.yml" } }
}
```

3. Instala o bundle no DSH (Plugin Manager → adicionar plugin local, ou `plugin_manager install_bundle` com o diretório).
4. Verifica com uma chamada a `listar_streams` / `legendar_video`. Não é preciso adicionar nada na página “Servidores MCP personalizados”: o bundle é um cliente MCP direto e funciona, apenas não aparece nessa lista.

> Alternativa: se quiseres que apareça na página **Servidores MCP personalizados**, usa `@deepseek-ai/dsh-mcp-manager/server` em vez de `@deepseek-ai/dsh-mcp-client` no patch (o gestor MCP tem de estar montado — está por omissão no perfil desktop/web). O `serverName` tem de continuar `legendador`.

## Opção B — adicionar pelo formulário do DSH

Em **Conectores → Servidores MCP personalizados → Adicionar servidor MCP**:

| Campo | Valor |
|---|---|
| **Nome** | `legendador` |
| **Tipo de conexão** | `Comando local` (stdio) |
| **Comando de inicialização** | `C:/Python314/python.exe` (ou o teu `python.exe`) |
| **Argumentos** | `C:/.../legendador-pt/scripts/legendador.py` e, na linha seguinte, `mcp` |
| **Diretório de trabalho** | `C:/.../legendador-pt/scripts` |
| **Variáveis de ambiente** | `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8` (opcional mas recomendado) |

Ao guardar, o DSH avisa que vai executar um comando local. Confirma **só** se o caminho for teu e conhecido.
**Não faças as duas coisas ao mesmo tempo** (bundle + formulário): os nomes `legendador` colidem. Escolhe uma.

## Notas

- No script MCP, o trabalho pesado corre num subprocesso CLI com `stdin=subprocess.DEVNULL`; sem isso, `ffmpeg`/`ffprobe` herdavam o pipe do protocolo e bloqueavam.
- Chaves nunca vão no bundle nem no repo; o filho lê `~/.config/legendador/gemini_api_key.txt` (ou `GEMINI_API_KEY`).
- Timeout recomendado para a chamada: 30 min (`toolCallTimeoutMs: 1800000`) para vídeos longos; um clipe de 30 s com Gemini a ouvir leva ~7 s no total.
- A chave do `config.json` local (`default_video`) só existe no PC de origem; no repo é tudo genérico.
