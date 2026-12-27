# DaVinci Resolve — importar e alinhar legendas

> **TXT automático:** cada SRT criado pelo `legendador.py`/`LEGENDAR.bat` tem ao lado um **`<legenda>.LEIA-ME_DaVinci.txt`** com o vídeo, a legenda, nº de falas, modo usado, caminho do MP4 legendado e estes passos de importação. Usa-o como guia rápido; modelo em `examples/LEIA-ME_DaVinci.example.txt`.

## O que o Resolve faz e o que não faz

- **Resolve free:** importa `.srt` e permite editar estilo na track de subtítulos; **não** tem API de scripting externo (é só Studio) nem transcrição automática nativa (também Studio).
- O `legendador` corre **fora** do Resolve: gera o `.srt`, e depois importa-se:
  1. página **Edit**;
  2. **Media Pool → Importar legendas** (ou arrastar o ficheiro `.srt` para a timeline, acima do V1);
  3. escolher/criar uma **track de subtítulos nova**.
- A importação é manual ou por automação de interface (CUA). Não prometas um botão “legendar” dentro do Resolve.

## Regra de ouro: excerto ≠ episódio completo

Antes de importar, compara:

- **duração do vídeo de origem** (`ffprobe`/duração do ficheiro);
- **duração da timeline** (o Resolve mostra o timecode de duração; também se vê em frames, ex.: `Duration = 379`);
- **in-point do V1** se a timeline usa um trecho.

> **`00:00:15:19` no Resolve é 15 segundos e 19 frames — não 15 minutos.** Confirma o fps e converte para frames antes de calcular.

Um SRT oficial de um episódio de 23:45 **não pode** ser importado tal como está num excerto de 15,79 s: as entradas aparecem em tempos errados (ou o Resolve estende a timeline). É preciso **filtrar e deslocar** as entradas para o tempo relativo da timeline.

### Fórmulas para um excerto

Com `In` em frames de origem, `Duration` em frames da timeline, `fps_media` e `fps_timeline`:

```text
in_s        = In / fps_media
clip_dur_s  = Duration / fps_timeline
rel_start_s = start_s − in_s
rel_end_s   = end_s   − in_s
```

Manter as entradas que se sobrepõem a `[in_s, in_s + clip_dur_s)` e escrever os tempos relativos (`rel_*`). Descartar o resto.

### Exemplo real testado (25/12/2026)

- `In = 31213` frames, `fps_media = 24000/1001 ≈ 23,976` → `in_s ≈ 1301,842 s` (~21:41,84).
- `Duration = 379` frames a 24 fps → `clip_dur_s = 15,792 s` (o timecode `00:00:15:19`).
- A legenda oficial PT-PT do episódio tem 301 entradas até 23:45; **na janela do excerto só uma** se sobrepõe, com tempo relativo **5,381 → 7,884 s**.

De onde vem `In`/`Duration`:
- seleção do clipe no Resolve (in-point/fonte, duração);
- ou a base SQLite do projeto, **em cópia** (nunca com o Resolve aberto a editar a base): tabela `Sm2TiItem`, campos `In`, `Duration`, `MediaRef`/`Name`. Lê apenas para calcular; **não escrevas na base**.

Podes fazer o recorte com um pequeno script Python sobre o SRT (ler tempos em ms, filtrar, subtrair `in_s`, reescrever `HH:MM:SS,mmm`). Não importes o SRT completo “a ver no que dá”.

## Passo a passo depois de ter o `.srt` alinhado

1. Faz uma cópia/backup do projeto ou deixa o Resolve guardar (Ctrl+S).
2. Na página Edit, arrasta o `.srt` para a timeline ou **Media Pool → Importar legendas**.
3. Cria uma **track de subtítulos nova** (ex.: ST2) — **não substituas nem apagues a ST1 existente** sem o pedido explícito do utilizador.
4. Revê:
   - primeira fala no sítio certo (ex.: o tempo relativo calculado);
   - última fala antes do fim da timeline;
   - nomes próprios e formas de tratamento;
   - fonte/tamanho/posição e eventual fundo, se o estilo for ajustado no Resolve.
5. Confirma que o V1 e o áudio (A1) continuam iguais e que a duração da timeline não mudou. Se algo ficou mal, **Undo** ou remove só a track nova.

## Fallback e trechos

- `--start/--end` no `legendador` aplica-se **só ao fallback** (Whisper+Gemini): extrai esse intervalo do áudio, transcreve e já soma o offset de `start` aos timestamps (para alinhar ao vídeo original).
- A legenda **embutida** é sempre extraída completa; para um excerto, filtra-a e desloca-a como acima.
- Se a timeline começar no segundo 0 do vídeo e usar o vídeo todo, o SRT completo alinha diretamente.

## Limitações / avisos

- A API de scripting do Resolve (externo) não está disponível no free; não percas tempo a tentar `DaVinciResolveScript`/`scriptapp`.
- O Resolve 21 free tem legendas manuais e importação de SRT; a geração automática (“Create Subtitles from Audio”) é Studio.
- Testado no Resolve 21 free (Windows). Os nomes de menus podem variar ligeiramente com a versão/idioma da interface.
