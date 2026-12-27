# Gemini grátis (Google AI Studio) — chave, modelos e limites

## Porquê o Gemini e não tradução literal?

O modelo recebe as falas japonesas já transcritas e é instruído a traduzir para **português europeu natural, idiomático e conciso**, mantendo nomes próprios e honoríficos, adaptando registo e expressões — não palavra a palavra. É o passo que faz a diferença entre “tradução de máquina” e uma legenda que se lê bem.

## Criar a chave grátis (sem cartão)

1. Abre <https://aistudio.google.com/app/apikey> com a tua conta Google.
2. **Criar chave de API**; escolhe um projeto existente ou cria um novo.
3. Copia a chave e guarda-a em:
   `%USERPROFILE%\.config\legendador\gemini_api_key.txt`
   (ou define `GEMINI_API_KEY`; ou indicar `gemini_key_file` no `config.json`).
4. Nunca a coloques no chat, em prints, em issues, em commits ou em código. O `.gitignore` já bloqueia `*api_keys*`, `*gemini_api_key*`, `.env` e `config.json`.
5. Podes apagar/revogar a chave em qualquer altura na mesma página.

O tier gratuito do AI Studio não exige faturação/cartão. Portugal está na lista de regiões suportadas (verificado em 2026-12). Os limites de pedidos/minuto/dia e a disponibilidade de modelos podem mudar — vê o painel de limites do projeto; o modelo gratuito pode usar dados para melhorar produtos (confirma os termos atuais).

## Modelos testados (25/12/2026)

| Modelo | Resultado |
|---|---|
| `gemini-2.5-flash` | **404** “no longer available to new users” — não usar em contas novas |
| `gemini-3.1-flash-lite` | **~2,55 s** para 4 falas; tradução PT-PT natural; escolhido como omissão |
| `gemini-3.5-flash` | ~14 s e gastou tokens a “pensar”; não usar sem controlar thinking |
| `gemini-3.8-flash` | pedido sem controlo de thinking expirou/timeout no teste |
| JSON schema (`responseMimeType`/`responseSchema`) | 77,2 s para 4 falas — **lento**; evitar |
| Linhas numeradas `[01] …` (sem schema) | 2,5 s e fácil de validar — **usar** |

O script usa por defeito `gemini-3.1-flash-lite`, `temperature: 0.2`, `maxOutputTokens: 4096`, lotes de 30 falas e linhas `[id] tradução`. Se um modelo falhar, tenta o alternativo grátis e faz retries com espera em 429/5xx (até 4 tentativas, espera exponencial).

## Prompt (resumo)

- “És tradutor profissional de japonês para **português europeu (PT-PT)**, especializado em legendas de anime.”
- “Traduz de forma **natural, idiomática e concisa — NÃO literal**; mantém nomes próprios japoneses e honoríficos; adapta expressões, gírias, interjeições e registo ao contexto.”
- “Devolve **apenas** `[id] tradução`, uma por linha, pela mesma ordem; sem explicações nem Markdown; cada tradução curta.”
- Opcional: `context` (personagens, tom, série), `glossary` (`original = tradução`), últimas 4 traduções como contexto de coerência.
- O script valida os IDs; se faltarem, repete só os que faltam; no fim reporta `avisos`. Se não houver tradução para uma linha, mantém o texto original e avisa.

## Limites e resiliência

- O tier gratuito tem limites de pedidos/minuto e tokens; não há SLA. Em picos podes levar 429: o script espera e tenta de novo; se persistir, informa o utilizador em vez de inventar.
- Envias apenas **texto das legendas** no fallback. O áudio nunca sai do PC (Whisper local). A via da legenda oficial embutida **não usa rede**.
- Não há promessa de custo zero se mudares para um modelo pago ou ativares faturação num projeto: verifica o painel do AI Studio. O script não usa APIs pagas.
- Se não houver chave: a via embutida continua a funcionar; para fallback, pede ao utilizador para criar a chave e guardá-la em ficheiro (não colares no chat).
- Alternativas sem Internet: modelos locais via Ollama (ex.: Hy-MT2 1.8B) — testado só o Ollama instalado, não integrado nesta versão; a via embutida é sempre primeira.

## Quando o áudio já é português (PT-BR → PT-PT)

Se o vídeo tiver dublagem em português do Brasil, **não** uses o prompt de tradução JP→PT: passa `--source-lang pt-BR` (ou `pt`) em `legendar --mode transcribe`, ou `--source-lang pt-BR` em `traduzir`. O Whisper corre com `language=pt` e o Gemini recebe um prompt de **adaptação**:

- “És editor profissional de legendas de português do Brasil para português europeu (PT-PT).”
- “Adapta cada fala para PT-PT natural, idiomático e conciso — não deixes brasileirismos, mas mantém o sentido, os nomes próprios, os honoríficos, o registo e quem fala.”
- “Usa formas europeias quando soar natural (tu/te/ti, vocês/vosso, ‘com vontade de’ em vez de ‘a fim de’, ‘miúdo/puto’ em vez de ‘moleque’ quando adequado). Se já estiver natural, mantém.”
- Continua a devolver `[id] tradução`; os tempos são os do Whisper e podem ser afinados com word timestamps.

Testado num clipe de 30 s de Sakamoto Days (PT-BR): 6 entradas PT-PT, ~3 s de Gemini, sem avisos. O texto final e os tempos estão em `testes-e-resultados.md` §7.
