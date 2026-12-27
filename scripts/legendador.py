#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Legendador PT — legendas para DaVinci Resolve.

Prioridade (grátis e rápida):
  1. Extrai legendas PT-PT oficiais já embutidas no vídeo (MKV/MP4).
  2. Sem legenda PT embutida: Whisper local (faster-whisper) transcreve o áudio
     japonês e o Gemini 3.1 Flash Lite (tier gratuito do AI Studio) traduz para
     português europeu natural. Gera .srt pronto para importar no Resolve.

Uso CLI:
  python scripts/legendador.py legendar "<video.mkv>" --mode auto --target pt-PT
  python scripts/legendador.py streams "<video.mkv>"
  python scripts/legendador.py traduzir "<legenda.srt>" --target pt-PT
  python scripts/legendador.py mcp          # servidor MCP stdio

Configuração opcional: %USERPROFILE%\\.config\\legendador\\config.json (ou LEGENDADOR_CONFIG).
A chave Gemini é lida de %USERPROFILE%\\.config\\legendador\\gemini_api_key.txt
(ou GEMINI_API_KEY). Nunca é escrita em logs.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_FILE = Path(os.environ.get("LEGENDADOR_CONFIG") or (Path.home() / ".config" / "legendador" / "config.json"))
try:
    CONFIG = json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig")) if CONFIG_FILE.exists() else {}
    if not isinstance(CONFIG, dict):
        CONFIG = {}
except Exception:
    CONFIG = {}
DEFAULT_VIDEO = os.environ.get("LEGENDADOR_VIDEO") or CONFIG.get("default_video") or ""
FFDIR = Path(os.environ.get("LEGENDADOR_FFMPEG_DIR") or CONFIG.get("ffmpeg_dir") or "")
WHISPER_CACHE = Path(os.environ.get("LEGENDADOR_WHISPER_CACHE") or CONFIG.get("whisper_cache") or (Path.home() / ".cache" / "legendador" / "faster-whisper"))
KEY_FILE = Path(os.environ.get("LEGENDADOR_KEY_FILE") or CONFIG.get("gemini_key_file") or (Path.home() / ".config" / "legendador" / "gemini_api_key.txt"))
DEFAULT_MODEL = "gemini-3.1-flash-lite"
DEFAULT_TARGET = "pt-PT"
DEFAULT_ASR = "gemini"
GEMINI_ASR_DIRECT_MAX_S = 60.0      # até 60 s: um só pedido WAV inline
GEMINI_ASR_CHUNK_S = 90.0           # acima disso: blocos de ~90 s em MP3, cortados em pausas
BATCH_SIZE = 30

TARGET_LABEL = {
    "pt-PT": "português europeu (PT-PT)",
    "pt-BR": "português do Brasil (PT-BR)",
    "pt": "português europeu (PT-PT)",
}


def log(*a):
    print("[legendador]", *a, file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- ferramentas externas
def tool_path(name: str) -> str:
    exe = shutil.which(name)
    if exe:
        return exe
    if str(FFDIR):
        for cand in (FFDIR / (name + ".exe"), FFDIR / name):
            if cand.exists():
                return str(cand)
    raise FileNotFoundError("Não encontrei '%s'. Instala o ffmpeg (PATH), define LEGENDADOR_FFMPEG_DIR ou ffmpeg_dir no config.json." % name)


def run(cmd, timeout=300, cwd=None):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout, cwd=cwd,
                       stdin=subprocess.DEVNULL)
    if p.returncode != 0:
        raise RuntimeError("Comando falhou (%d): %s\n%s" % (p.returncode, " ".join(map(str, cmd[:6])), (p.stderr or p.stdout)[-1500:]))
    return p.stdout


def probe(video: Path) -> list[dict]:
    out = run([tool_path("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", video])
    return json.loads(out).get("streams", [])


def list_streams(video_path: str) -> dict:
    """Lista faixas de vídeo, áudio e legendas do ficheiro."""
    v = Path(video_path).expanduser()
    if not v.exists():
        raise FileNotFoundError(str(v))
    out = []
    for s in probe(v):
        t = s.get("codec_type", "")
        tags = s.get("tags", {}) or {}
        out.append({"tipo": t, "indice": s.get("index"), "lingua": tags.get("language", ""),
                    "titulo": tags.get("title", ""), "codec": s.get("codec_name", "")})
    return {"video": str(v), "streams": out}


# --------------------------------------------------------------------------- SRT
TIME_RE = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})")


def _to_ms(h, m, s, ms):
    return int(h) * 3600000 + int(m) * 60000 + int(s) * 1000 + int(ms.ljust(3, "0")[:3])


def fmt_ms(ms: int) -> str:
    ms = max(0, int(round(ms)))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def parse_srt(text: str) -> list[dict]:
    if text.startswith("\ufeff"):
        text = text[1:]
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    out = []
    for block in re.split(r"\n\s*\n", text):
        lines = block.split("\n")
        ti = next((i for i, l in enumerate(lines) if "-->" in l), None)
        if ti is None:
            continue
        m = TIME_RE.search(lines[ti])
        if not m:
            continue
        body = "\n".join(lines[ti + 1:]).strip()
        if not body:
            continue
        g = m.groups()
        start = _to_ms(*g[:4]); end = _to_ms(*g[4:])
        if end <= start:
            end = start + 800
        out.append({"idx": len(out) + 1, "start_ms": start, "end_ms": end, "text": body})
    return out


def read_srt(path) -> list[dict]:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return parse_srt(Path(path).read_text(encoding=enc))
        except UnicodeDecodeError:
            continue
    raise RuntimeError("Não consegui ler o SRT: " + str(path))


def write_srt(entries: list[dict], path, wrap: bool = False, width: int = 44) -> Path:
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for i, e in enumerate(entries, 1):
        txt = re.sub(r"[ \t]+", " ", e["text"]).strip()
        if wrap and "\n" not in txt:
            txt = "\n".join(textwrap.wrap(txt, width=width, break_long_words=False, break_on_hyphens=False)) or txt
        lines.append(str(i))
        lines.append("%s --> %s" % (fmt_ms(e["start_ms"]), fmt_ms(e["end_ms"])))
        lines.extend(txt.split("\n"))
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


# --------------------------------------------------------------------------- legenda embutida
def choose_embedded_subtitle(streams: list[dict], target: str = "pt-PT"):
    target = normalize_target(target)
    cands = []
    for s in streams:
        if s.get("codec_type") != "subtitle":
            continue
        tags = s.get("tags", {}) or {}
        lang = (tags.get("language") or "").lower()
        title = (tags.get("title") or "").lower()
        score = None
        if target == "pt-PT":
            if lang in ("por", "pt", "pt-pt") and ("portugal" in title or "pt-pt" in title or "pt_pt" in title):
                score = 0
            elif lang in ("por", "pt") and not any(k in title for k in ("brazil", "brasil", "pt-br", "pt_br")):
                score = 1
            elif lang in ("por", "pt"):
                score = 2
        elif target == "pt-BR":
            if lang in ("por", "pt") and any(k in title for k in ("brazil", "brasil", "pt-br", "pt_br")):
                score = 0
            elif lang in ("por", "pt"):
                score = 1
        elif target == "en":
            if lang in ("eng", "en") and "sdh" not in title:
                score = 0
            elif lang in ("eng", "en"):
                score = 2
        if score is not None:
            cands.append((score, s.get("index"), s, title, lang))
    if not cands:
        return None
    cands.sort(key=lambda x: x[0])
    return cands[0][2]


def extract_embedded(video: Path, stream_index: int, out: Path) -> list[dict]:
    run([tool_path("ffmpeg"), "-y", "-v", "error", "-i", video, "-map", "0:%d" % stream_index, "-c:s", "srt", out], timeout=300)
    entries = read_srt(out)
    if not entries:
        raise RuntimeError("A faixa de legenda existe mas está vazia.")
    return entries


# --------------------------------------------------------------------------- áudio + Whisper
def normalize_target(t: str) -> str:
    t = (t or "pt-PT").strip().replace("_", "-").lower()
    if t in ("pt", "pt-pt", "ptpt", "portugal", "por"):
        return "pt-PT"
    if t in ("pt-br", "ptbr", "brazil", "brasil"):
        return "pt-BR"
    if t in ("en", "eng", "english"):
        return "en"
    return t


def choose_audio_stream(streams: list[dict], audio_track: int | None, source_lang: str):
    aud = [s for s in streams if s.get("codec_type") == "audio"]
    if not aud:
        raise RuntimeError("O ficheiro não tem faixa de áudio.")
    if audio_track is not None and audio_track >= 0:
        if audio_track >= len(aud):
            raise ValueError("audio_track=%d inválido; há %d faixas de áudio." % (audio_track, len(aud)))
        return aud[audio_track]
    sl = (source_lang or "ja").lower()
    want = "por" if sl.startswith("pt") else {"ja": "jpn", "en": "eng"}.get(sl)
    for s in aud:
        if want and (s.get("tags", {}) or {}).get("language", "").lower() == want:
            return s
    return aud[0]


def extract_audio(video: Path, wav: Path, stream_index: int, start_s=None, end_s=None):
    cmd = [tool_path("ffmpeg"), "-y", "-v", "error"]
    if start_s:
        cmd += ["-ss", str(start_s)]
    if end_s:
        cmd += ["-t", str((end_s - (start_s or 0)))]
    cmd += ["-i", video, "-map", "0:%d" % stream_index, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav]
    run(cmd, timeout=300)


def read_wav16k(path: Path):
    import numpy as np
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate(); ch = w.getnchannels(); sw = w.getsampwidth(); raw = w.readframes(w.getnframes())
    if sr != 16000 or ch != 1 or sw != 2:
        raise RuntimeError("WAV inesperado: %s Hz, %s canais, %s bytes." % (sr, ch, sw))
    return np.frombuffer(raw, dtype=np.int16).astype("float32") / 32768.0


def transcribe_wav(wav: Path, whisper_model="small", language="ja", hint=""):
    from faster_whisper import WhisperModel
    t0 = time.time()
    kw_model = dict(device="cpu", compute_type="int8", cpu_threads=min(8, os.cpu_count() or 4),
                    download_root=str(WHISPER_CACHE))
    try:
        # usa só a cache local: evita esperar pela rede do Hugging Face quando o modelo já está descarregado
        model = WhisperModel(whisper_model, local_files_only=True, **kw_model)
    except Exception:
        model = WhisperModel(whisper_model, local_files_only=False, **kw_model)
    audio = read_wav16k(wav)
    kw = dict(language=language, beam_size=5, vad_filter=True, condition_on_previous_text=False)
    if hint:
        kw["initial_prompt"] = hint
    segs, info = model.transcribe(audio, **kw)
    entries = []
    for s in segs:
        txt = (s.text or "").strip()
        if not txt:
            continue
        entries.append({"idx": len(entries) + 1, "start_ms": int(round(s.start * 1000)),
                        "end_ms": int(round(s.end * 1000)), "text": txt})
    log("Whisper %s: %d segmentos em %.1fs (áudio %.1fs)" % (whisper_model, len(entries), time.time() - t0, info.duration))
    return entries, {"model": whisper_model, "language": info.language, "language_probability": round(float(info.language_probability), 3),
                     "duration_s": round(float(info.duration), 2), "seconds": round(time.time() - t0, 2)}


# --------------------------------------------------------------------------- Gemini (free tier AI Studio)
def gemini_key() -> str:
    k = os.environ.get("GEMINI_API_KEY", "").strip()
    if k:
        return k
    if KEY_FILE.exists():
        k = KEY_FILE.read_text(encoding="utf-8").strip()
        if k:
            return k
    raise RuntimeError("Sem chave Gemini. Cria uma em https://aistudio.google.com/app/apikey e guarda-a em %s (ou define GEMINI_API_KEY)." % KEY_FILE)


def gemini_generate(parts: list, model: str = DEFAULT_MODEL, temperature: float = 0.2,
                    max_tokens: int = 4096, timeout: int = 240, retries: int = 4) -> str:
    key = gemini_key()
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}}
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    url = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % model
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers={"x-goog-api-key": key, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                j = json.load(r)
            cand = (j.get("candidates") or [{}])[0]
            txt = "".join(p.get("text", "") for p in (cand.get("content", {}) or {}).get("parts", []))
            if txt.strip():
                return txt
            last = RuntimeError("Gemini devolveu resposta vazia (%s)" % cand.get("finishReason"))
        except urllib.error.HTTPError as e:
            err = e.read().decode("utf-8", "replace")[:700]
            last = RuntimeError("Gemini HTTP %s: %s" % (e.code, err))
            if e.code not in (429, 500, 502, 503, 504):
                raise last
        except Exception as e:
            last = e
        if attempt < retries:
            wait = min(60, 8 * (2 ** attempt))
            log("Gemini erro temporário (%s); nova tentativa em %ds" % (str(last)[:180], wait))
            time.sleep(wait)
    raise last or RuntimeError("Gemini falhou")


def gemini_call(prompt: str, model: str = DEFAULT_MODEL, timeout: int = 240, retries: int = 4) -> str:
    return gemini_generate([{"text": prompt}], model=model, timeout=timeout, retries=retries)


def _json_from_text(txt: str):
    """Extrai o primeiro objeto JSON de uma resposta (mesmo com ```json ... ```)."""
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def _gemini_asr_prompt(source_lang: str, target_lang: str, context: str = "") -> str:
    target = normalize_target(target_lang)
    lab = TARGET_LABEL.get(target, "português europeu (PT-PT)")
    sl = str(source_lang or "ja").lower()
    if sl.startswith("pt"):
        origem = "português do Brasil (PT-BR)" if "br" in sl else "português"
        if target == "pt-BR":
            head = ("Ouve este áudio com atenção. O áudio está em %s. Transcreve fielmente as falas em %s "
                    "natural e idiomático — sem mudar o sentido, os nomes próprios, os honoríficos, quem fala "
                    "nem a variante do português. Revê apenas pontuação e repetições involuntárias; não "
                    "traduzas para PT-PT." % (origem, lab))
        else:
            head = ("Ouve este áudio com atenção. O áudio está em %s. Devolve as falas já em %s natural, "
                    "idiomático e conciso — adapta brasileirismos sem mudar o sentido, os nomes próprios, "
                    "os honoríficos nem quem fala. Usa formas europeias quando soar natural (tu/te/ti, "
                    "vocês/vosso, 'com vontade de' em vez de 'a fim de', 'miúdo/puto' em vez de 'moleque' "
                    "quando adequado). Se uma fala já estiver natural em PT-PT, mantém-na." % (origem, lab))
    elif sl.startswith("en"):
        head = ("Ouve este áudio com atenção. O áudio está em inglês. Traduz cada fala para %s natural, "
                "idiomático e conciso — NÃO literal —, mantendo nomes próprios e o registo." % lab)
    else:
        head = ("Ouve este áudio com atenção. O áudio está em japonês. Traduz cada fala para %s natural, "
                "idiomático e conciso — NÃO literal —, mantendo nomes próprios japoneses e honoríficos; "
                "adapta expressões e registo ao contexto." % lab)
    extra = ""
    if context:
        extra = "\nContexto da cena/série: " + context.replace("\n", " ")
    return head + extra + '''

Devolve APENAS um objeto JSON válido, sem markdown nem comentários, exatamente com esta forma:
{"falas":[{"inicio":0.35,"fim":2.8,"texto":"..."}]}

Regras:
- inicio e fim em segundos, relativos ao início DESTE áudio (0 = início do ficheiro).
- Tempos precisos, a partir do áudio. Não uses blocos longos que incluam silêncios; se a frase tiver uma pausa longa, divide em duas entradas.
- Cada entrada deve ter texto completo e natural; nunca cortes uma frase a meio.
- Mantém nomes próprios e formas de tratamento. Texto curto: idealmente até 80 caracteres, no máximo 2 linhas.
- Não inventes falas nem transcrevas música/efeitos que não sejam fala.
- Não escrevas mais nada antes ou depois do JSON.'''


def _parse_gemini_falas(txt, dur):
    """Converte a resposta JSON do Gemini em [(inicio, fim, texto)] relativo ao áudio enviado."""
    data = _json_from_text(txt)
    if not isinstance(data, dict) or not isinstance(data.get("falas"), list):
        raise ValueError("JSON inválido do Gemini: " + txt[:220].replace("\n", " "))
    raw_f = []
    for item in data["falas"]:
        if not isinstance(item, dict):
            continue
        try:
            a = float(item.get("inicio", item.get("inicio_seg", item.get("start", 0))))
            b = float(item.get("fim", item.get("fim_seg", item.get("end", 0))))
        except Exception:
            continue
        text = " ".join(str(item.get("texto", item.get("text", ""))).split()).strip()
        if not text:
            continue
        a = max(0.0, min(dur, a)); b = max(0.0, min(dur, b))
        if b <= a:
            b = min(dur, a + 0.5)
        if b > a:
            raw_f.append((a, b, text))
    raw_f.sort(key=lambda x: (x[0], x[1]))
    return raw_f


def _gemini_audio_call(parts, dur, model, timeout=300, tries=2):
    """Envia um pedido de áudio ao Gemini e devolve falas relativas ao início desse áudio."""
    last_err = None
    for attempt in range(tries):
        try:
            txt = gemini_generate(parts, model=model, temperature=0.1, max_tokens=4096, timeout=timeout)
            vals = _parse_gemini_falas(txt, dur)
            if vals:
                return vals
            last_err = RuntimeError("Gemini não devolveu falas.")
        except Exception as e:
            last_err = e
        if attempt + 1 < tries:
            log("Gemini ASR: resposta inválida (%s); nova tentativa…" % str(last_err)[:160])
            time.sleep(2)
    raise last_err or RuntimeError("Gemini ASR falhou.")


def _choose_chunk_bounds(audio, sr=16000, target=GEMINI_ASR_CHUNK_S, min_tail=20.0):
    """Escolhe fronteiras de blocos nos pontos mais silenciosos perto de cada alvo de ~90 s."""
    import numpy as np
    dur = len(audio) / float(sr)
    bounds = [0.0]
    prev = 0.0
    t = target
    while dur - t > min_tail:
        lo = max(prev + 25.0, t - 18.0)
        hi = min(dur - 5.0, t + 18.0)
        if hi <= lo:
            break
        w = int(0.25 * sr)
        s = int(lo * sr); e = int(hi * sr)
        seg = audio[s:e]
        n = len(seg) // w
        if n <= 0:
            break
        rms = np.sqrt(np.mean(seg[:n * w].reshape(n, w) ** 2, axis=1))
        i = int(np.argmin(rms))
        b = (s + i * w + w / 2.0) / sr
        if b <= prev + 20.0:
            b = t
        b = round(min(max(b, prev + 20.0), dur), 3)
        bounds.append(b)
        prev = b
        t = b + target
    bounds.append(round(dur, 3))
    return bounds


def transcribe_wav_gemini(wav: Path, model: str = DEFAULT_MODEL, source_lang: str = "ja",
                          target_lang: str = "pt-PT", context: str = ""):
    """Gemini ouve o áudio e devolve falas no idioma-alvo com timestamps (sem Whisper).

    Até 60 s: um só pedido WAV inline. Acima disso: blocos de ~90 s em MP3, cortados
    nos pontos mais silenciosos perto de cada alvo, para os timestamps não derraparem.
    """
    t0 = time.time()
    import numpy as np
    with wave.open(str(wav), "rb") as f:
        dur = f.getnframes() / float(f.getframerate())
    prompt = _gemini_asr_prompt(source_lang, target_lang, context)

    if dur <= GEMINI_ASR_DIRECT_MAX_S:
        raw = wav.read_bytes()
        parts = [{"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(raw).decode()}}, {"text": prompt}]
        rel = _gemini_audio_call(parts, dur, model, timeout=300)
        vals = [(a, b, text) for a, b, text in rel]
        chunks_info = []
    else:
        audio = read_wav16k(wav)
        bounds = _choose_chunk_bounds(audio)
        vals = []
        chunks_info = []
        with tempfile.TemporaryDirectory(prefix="legendador_chunks_") as td:
            for ci in range(len(bounds) - 1):
                s, e = bounds[ci], bounds[ci + 1]
                cwav = Path(td) / ("c%02d.wav" % ci)
                cmp3 = Path(td) / ("c%02d.mp3" % ci)
                # corta o WAV com precisão de amostra e codifica em MP3 pequeno (24 kbps mono 16 kHz)
                run([tool_path("ffmpeg"), "-y", "-v", "error", "-ss", "%.3f" % s, "-t", "%.3f" % (e - s),
                     "-i", str(wav), "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(cwav)], timeout=120)
                run([tool_path("ffmpeg"), "-y", "-v", "error", "-i", str(cwav), "-ac", "1", "-ar", "16000",
                     "-c:a", "libmp3lame", "-b:a", "24k", str(cmp3)], timeout=120)
                b64 = base64.b64encode(cmp3.read_bytes()).decode()
                parts = [{"inlineData": {"mimeType": "audio/mpeg", "data": b64}}, {"text": prompt}]
                log("Gemini ASR: bloco %d/%d (%.1f–%.1f s)…" % (ci + 1, len(bounds) - 1, s, e))
                rel = _gemini_audio_call(parts, e - s, model, timeout=300)
                for a, b, text in rel:
                    vals.append((min(dur, a + s), min(dur, b + s), text))
                chunks_info.append({"inicio": round(s, 2), "fim": round(e, 2), "falas": len(rel)})
                try:
                    cwav.unlink(); cmp3.unlink()
                except Exception:
                    pass
        vals.sort(key=lambda x: (x[0], x[1]))

    entries = []
    for a, b, text in vals:
        entries.append({"idx": len(entries) + 1, "start_ms": int(round(a * 1000)),
                        "end_ms": int(round(b * 1000)), "text": text})
    if not entries:
        raise RuntimeError("Gemini não devolveu nenhuma fala legível.")
    secs = time.time() - t0
    log("Gemini ASR %s: %d falas em %.1fs (áudio %.1fs, %d blocos)" % (model, len(entries), secs, dur, max(1, len(chunks_info))))
    return entries, {"model": model, "language": source_lang, "duration_s": round(dur, 2), "seconds": round(secs, 2),
                     "falas": len(entries), "blocos": chunks_info or 1}


def _prompt_for(batch, target, glossary, context, prev, only_missing=False, source_lang="ja"):
    lab = TARGET_LABEL.get(target, "português europeu (PT-PT)")
    if str(source_lang or "").lower().startswith("pt"):
        # O áudio já está em português (ex.: dublagem PT-BR). Isto é adaptação, não tradução de japonês.
        if target == "pt-PT":
            head = [
                "És editor profissional de legendas de português do Brasil para português europeu (PT-PT).",
                "Recebes a transcrição de um áudio já em português (normalmente PT-BR). Adapta cada fala para PT-PT natural, idiomático e conciso — NÃO deixes brasileirismos, mas mantém o sentido, os nomes próprios, os honoríficos, o registo e quem fala. Usa formas europeias quando soar natural (tu/te/ti, vocês/vosso, 'com vontade de' em vez de 'a fim de', 'miúdo/puto' em vez de 'moleque' quando adequado). Se uma fala já estiver natural em PT-PT, mantém-na. Não acrescentes informação.",
                "Devolve APENAS linhas no formato [id] tradução, pela mesma ordem, uma linha por entrada. Não expliques nada; não uses Markdown. Mantém cada tradução curta (idealmente até ~80 caracteres).",
            ]
        else:
            head = [
                "És revisor profissional de legendas em português. Recebes a transcrição de um áudio em português e limpas apenas o essencial (repetições involuntárias, pontuação), mantendo exatamente o sentido e a variante pedida (%s)." % lab,
                "Devolve APENAS linhas no formato [id] tradução, pela mesma ordem, uma linha por entrada. Não expliques nada; não uses Markdown. Mantém cada linha curta.",
            ]
    else:
        head = [
            "És tradutor profissional de japonês para %s, especializado em legendas de anime." % lab,
            "Traduz cada fala de forma natural, idiomática e concisa — NÃO literal. Mantém nomes próprios japoneses e honoríficos quando existirem; adapta expressões, gírias, interjeições e o registo (informal/formal) ao contexto. Usa português europeu autêntico (PT-PT), não português do Brasil.",
            "Devolve APENAS linhas no formato [id] tradução, pela mesma ordem, uma linha por entrada. Não expliques nada; não uses Markdown. Mantém cada tradução curta (idealmente até ~80 caracteres).",
        ]
    if context:
        head.append("Contexto da cena/série: " + context.replace("\n", " "))
    if glossary:
        head.append("Glossário obrigatório (origem = tradução):\n" + glossary.strip())
    if prev:
        head.append("Traduções imediatamente anteriores, só para coerência (não repetir):\n" +
                    "\n".join("[%03d] %s" % (i, t) for i, t in prev[-4:]))
    head.append("Falas a traduzir:\n" + "\n".join("[%03d] %s" % (e["idx"], e["text"].replace("\n", " ")) for e in batch))
    return "\n\n".join(head)


def _parse_numbered(text, expected):
    out = {}
    cur = None
    for raw in text.replace("\r", "").split("\n"):
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^\[(\d{1,4})\]\s*(.*)$", line)
        if m:
            cur = int(m.group(1))
            out[cur] = m.group(2).strip()
        elif cur is not None:
            out[cur] = (out.get(cur, "") + " " + line).strip()
    res = {}
    for i in expected:
        v = out.get(i, "").strip().strip('"“”')
        if v:
            res[i] = v
    return res


def translate_entries(entries: list[dict], target="pt-PT", model=DEFAULT_MODEL, context="", glossary="",
                      batch_size=BATCH_SIZE, source_lang="ja"):
    """Traduz entradas (já com idx global 1..N). Devolve (novas_entradas, avisos)."""
    target = normalize_target(target)
    if target not in ("pt-PT", "pt-BR"):
        raise ValueError("Tradução automática só suporta pt-PT/pt-BR neste momento.")
    if not glossary:
        try:
            gf = ROOT / "glossario.txt"
            if gf.exists():
                glossary = gf.read_text(encoding="utf-8").strip()
        except Exception:
            glossary = ""
    out = [dict(e) for e in entries]
    warnings = []
    batches = [entries[i:i + batch_size] for i in range(0, len(entries), batch_size)]
    prev = []
    for bi, batch in enumerate(batches, 1):
        log("Gemini %s: lote %d/%d (%d falas)…" % (model, bi, len(batches), len(batch)))
        p = _prompt_for(batch, target, glossary, context, prev, source_lang=source_lang)
        try:
            txt = gemini_call(p, model=model)
        except Exception as e:
            # fallback: tenta o modelo alternativo grátis
            alt = "gemini-3.1-flash-lite-preview" if model == "gemini-3.1-flash-lite" else "gemini-3.1-flash-lite"
            log("Falhou %s (%s); a tentar %s…" % (model, str(e)[:160], alt))
            txt = gemini_call(p, model=alt)
            model = alt
        got = _parse_numbered(txt, [e["idx"] for e in batch])
        missing = [e for e in batch if e["idx"] not in got]
        if missing:
            log("Faltam %d ids (%s); nova tentativa focada…" % (len(missing), [e["idx"] for e in missing][:8]))
            p2 = _prompt_for(missing, target, glossary, context, prev, source_lang=source_lang)
            try:
                txt2 = gemini_call(p2, model=model)
                got.update(_parse_numbered(txt2, [e["idx"] for e in missing]))
            except Exception as e:
                warnings.append("Falha a traduzir ids %s: %s" % ([e["idx"] for e in missing], str(e)[:120]))
        for e in batch:
            if e["idx"] in got:
                out[e["idx"] - 1]["text"] = got[e["idx"]]
            else:
                warnings.append("Sem tradução para [%03d] %s" % (e["idx"], e["text"][:50]))
        prev.extend((e["idx"], got.get(e["idx"], e["text"])) for e in batch[-4:])
    return out, warnings


# --------------------------------------------------------------------------- pipeline principal
REPO_URL = "https://github.com/Joelcfn/legendador-pt"


def write_davinci_txt(video: Path, srt: Path, target: str, entries: list, mode: str) -> Path:
    """Escreve um LEIA-ME_DaVinci.txt ao lado do SRT, ligado a este vídeo e legenda."""
    srt = Path(srt); video = Path(video)
    txt = Path(str(srt.with_suffix("")) + ".LEIA-ME_DaVinci.txt")
    vdur = ""
    try:
        s = run([tool_path("ffprobe"), "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=nw=1:nk=1", video], timeout=30).strip()
        if s:
            sec = float(s.splitlines()[0]); vdur = "%02d:%02d:%05.2f" % (int(sec)//3600, (int(sec)%3600)//60, sec % 60)
    except Exception:
        pass
    if mode == "embutida":
        modo = "Legenda oficial já embutida no vídeo (sem IA, sem rede, extração ffmpeg)"
    elif str(mode).startswith("gemini-audio"):
        modo = "Gemini a ouvir o áudio diretamente (Google AI Studio, grátis" + (", em blocos de ~90 s" if "blocos" in str(mode) else "") + ")"
    elif "whisper" in str(mode):
        modo = "Whisper local a transcrever + Gemini no texto (fallback local)"
    else:
        modo = str(mode)
    first = fmt_ms(entries[0]["start_ms"]) if entries else "?"
    last = fmt_ms(entries[-1]["end_ms"]) if entries else "?"
    bol = video.with_name(video.stem + "_legendado.mp4")
    lines = [
        "LEIA-ME — LEGENDAS PARA O DAVINCI RESOLVE",
        "==========================================",
        "Gerado automaticamente pelo Legendador PT (skill legendador-pt).",
        "",
        "VÍDEO: " + str(video),
        "DURAÇÃO DO VÍDEO: " + (vdur or "?"),
        "LEGENDA (SRT): " + str(srt),
        "IDIOMA DA LEGENDA: " + target,
        "ENTRADAS: %d" % len(entries),
        "MODO: " + modo,
        "PRIMEIRA FALA: " + first,
        "ÚLTIMA FALA: " + last,
        "VÍDEO JÁ LEGENDADO (opcional): " + str(bol) + ("  [já existe]" if bol.exists() else "  [não criado; escolhe 's' no LEGENDAR.bat para o gerar]"),
        "GERADO EM: " + time.strftime("%d/%m/%Y %H:%M"),
        "",
        "COMO IMPORTAR NO DAVINCI RESOLVE (free)",
        "---------------------------------------",
        "1. Abre o projeto e a timeline na página Edit.",
        "2. Guarda o projeto (Ctrl+S) e, se quiseres, faz uma cópia de segurança.",
        "3. Media Pool → Importar legendas → escolhe o ficheiro SRT indicado acima.",
        "   (alternativa: arrasta o .srt para a timeline, acima do V1)",
        "4. Usa uma track de subtítulos NOVA (ex.: ST2). NÃO substituas nem apagues a ST1 existente sem querer.",
        "5. Reproduz o início e confirma a primeira fala; confere o fim e as falas principais.",
        "6. Se a timeline for um EXCERTO do vídeo, NÃO importes o SRT completo tal como está:",
        "   alinha primeiro ao in-point do V1:  tempo_no_timeline = tempo_no_vídeo − (frame In / fps).",
        "   Guia: references/davinci-resolve.md no repositório.",
        "7. Se já existir o MP4 legendado acima, podes simplesmente abri-lo e usar esse vídeo.",
        "",
        "SCRIPTS DESTA PIPELINE",
        "----------------------",
        "- scripts/legendador.py — gera o SRT (legenda embutida → Gemini a ouvir → blocos de ~90 s)",
        "- scripts/queimar.py — gera o MP4 com legendas queimadas (SRT → ASS → ffmpeg/libass)",
        "- LEGENDAR.bat — Windows: arrasta o vídeo para cima; faz o SRT e pergunta se queima o MP4",
        "- Repositório: " + REPO_URL,
        "- Para repetir noutro vídeo: arrasta-o para LEGENDAR.bat (ou usa scripts/legendador.py).",
        "",
        "O script NÃO altera o projeto do Resolve; a importação é manual (o Resolve free não tem API de scripting).",
        "",
    ]
    txt.write_text("\n".join(lines), encoding="utf-8-sig")
    return txt


def legendar(video_path: str = DEFAULT_VIDEO, target_lang: str = "pt-PT", mode: str = "auto",
             out_dir: str | None = None, audio_track: int | None = None, source_lang: str = "ja",
             whisper_model: str = "small", gemini_model: str = DEFAULT_MODEL, context: str = "",
             glossary: str = "", start_s: float | None = None, end_s: float | None = None,
             strict_embedded: bool = False, asr: str = DEFAULT_ASR) -> dict:
    t0 = time.time()
    target = normalize_target(target_lang)
    if not str(video_path).strip():
        raise ValueError("Indica o vídeo: legendar \"<video.mkv>\" ou define LEGENDADOR_VIDEO / default_video no config.json.")
    video = Path(video_path).expanduser()
    if not video.exists():
        raise FileNotFoundError("Vídeo não encontrado: %s" % video)
    if out_dir is None:
        out_dir = ROOT / "saida"
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    stem = video.stem
    if start_s is not None or end_s is not None:
        stem += ".parcial"
    streams = probe(video)
    target_mode = (mode or "auto").lower()
    warnings = []

    # 1) legenda embutida
    if target_mode in ("auto", "embed") and target in ("pt-PT", "pt-BR", "en"):
        sub = choose_embedded_subtitle(streams, target)
        if sub is not None:
            out = out_dir / ("%s.%s.srt" % (stem, target))
            entries = extract_embedded(video, sub["index"], out)
            tags = sub.get("tags", {}) or {}
            txtd = write_davinci_txt(video, out, target, entries, "embutida")
            result = {"ok": True, "modo": "embutida", "video": str(video), "target": target,
                      "srt": str(out), "txt_davinci": str(txtd), "entradas": len(entries), "stream_index": sub["index"],
                      "stream_lang": tags.get("language", ""), "stream_title": tags.get("title", ""),
                      "duracao_s": round((entries[-1]["end_ms"]) / 1000.0, 1),
                      "segundos": round(time.time() - t0, 2), "avisos": warnings,
                      "primeiras": [e["text"] for e in entries[:4]]}
            (out_dir / ("%s.legendador.json" % stem)).write_text(json.dumps({k: v for k, v in result.items() if k != "primeiras"}, ensure_ascii=False, indent=2), encoding="utf-8")
            log("Legenda %s oficial embutida extraída: %s (%d entradas, %.1fs)" % (target, out, len(entries), time.time() - t0))
            return result
        if target_mode == "embed" or strict_embedded:
            raise RuntimeError("Não há legenda %s embutida; usa --mode transcribe ou --mode auto." % target)
        if target == "en":
            raise RuntimeError("Sem legenda EN embutida; a tradução automática só suporta pt-PT/pt-BR.")

    # 2) transcrição (Gemini ouve o áudio por omissão; Whisper local como fallback) + tradução/adapt.
    aud = choose_audio_stream(streams, audio_track, source_lang)
    offset = int(round((start_s or 0) * 1000))
    asr_mode = (asr or DEFAULT_ASR).lower()
    asr_used = "whisper"
    with tempfile.TemporaryDirectory(prefix="legendador_") as td:
        wav = Path(td) / "audio16k.wav"
        extract_audio(video, wav, aud["index"], start_s, end_s)
        if asr_mode in ("gemini", "auto"):
            try:
                ents, info = transcribe_wav_gemini(wav, model=gemini_model, source_lang=source_lang,
                                                    target_lang=target, context=context)
                asr_used = "gemini"
            except Exception as e:
                if asr_mode == "auto":
                    msg = "Gemini ASR falhou (%s); usei Whisper local." % str(e)[:200]
                    warnings.append(msg)
                    log(msg)
                else:
                    raise RuntimeError("Gemini ASR falhou (modo só Gemini, sem fallback): %s" % str(e)[:400])
        if asr_used != "gemini":
            whisper_lang = "pt" if str(source_lang).lower().startswith("pt") else source_lang
            ents, info = transcribe_wav(wav, whisper_model=whisper_model, language=whisper_lang, hint=context[:200])
    if offset:
        for e in ents:
            e["start_ms"] += offset; e["end_ms"] += offset
    if asr_used == "gemini":
        # O Gemini já devolve o texto no idioma-alvo (PT-PT/PT-BR); não se traduz outra vez.
        tx = [dict(e) for e in ents]
        out = write_srt(tx, out_dir / ("%s.%s.srt" % (stem, target)), wrap=True)
        mode_txt = "gemini-audio (blocos)" if isinstance(info.get("blocos"), list) and len(info.get("blocos")) > 1 else "gemini-audio"
        txtd = write_davinci_txt(video, out, target, tx, mode_txt)
        result = {"ok": True, "modo": "gemini-audio", "asr": "gemini", "video": str(video), "target": target,
                  "srt": str(out), "txt_davinci": str(txtd), "entradas": len(tx),
                  "audio_stream_index": aud["index"], "audio_lang": (aud.get("tags", {}) or {}).get("language", ""),
                  "asr_info": info, "gemini_model": gemini_model, "segundos": round(time.time() - t0, 2),
                  "avisos": warnings, "primeiras": [e["text"] for e in tx[:4]]}
        (out_dir / ("%s.legendador.json" % stem)).write_text(json.dumps({k: v for k, v in result.items() if k != "primeiras"}, ensure_ascii=False, indent=2), encoding="utf-8")
        log("Feito (Gemini áudio): %s (%d entradas, %.1fs)" % (out, len(tx), time.time() - t0))
        return result
    ja_path = out_dir / ("%s.%s.srt" % (stem, source_lang))
    write_srt(ents, ja_path, wrap=False)

    tx, warns = translate_entries(ents, target=target, model=gemini_model, context=context, glossary=glossary, source_lang=source_lang)
    warnings.extend(warns)
    out = write_srt(tx, out_dir / ("%s.%s.srt" % (stem, target)), wrap=True)
    txtd = write_davinci_txt(video, out, target, tx, "whisper+gemini")
    result = {"ok": True, "modo": "whisper+gemini", "asr": "whisper", "video": str(video), "target": target,
              "srt": str(out), "txt_davinci": str(txtd), "srt_original": str(ja_path), "entradas": len(tx),
              "audio_stream_index": aud["index"], "audio_lang": (aud.get("tags", {}) or {}).get("language", ""),
              "asr_info": info, "whisper": info, "gemini_model": gemini_model, "segundos": round(time.time() - t0, 2),
              "avisos": warnings, "primeiras": [e["text"] for e in tx[:4]]}
    (out_dir / ("%s.legendador.json" % stem)).write_text(json.dumps({k: v for k, v in result.items() if k != "primeiras"}, ensure_ascii=False, indent=2), encoding="utf-8")
    log("Feito: %s (%d entradas, %.1fs)" % (out, len(tx), time.time() - t0))
    return result


def traduzir_srt(srt_path: str, target_lang: str = "pt-PT", out_path: str | None = None,
                 gemini_model: str = DEFAULT_MODEL, context: str = "", glossary: str = "",
                 source_lang: str = "ja") -> dict:
    t0 = time.time(); src = Path(srt_path).expanduser()
    if not src.exists():
        raise FileNotFoundError(str(src))
    entries = read_srt(src)
    target = normalize_target(target_lang)
    tx, warns = translate_entries(entries, target=target, model=gemini_model, context=context, glossary=glossary, source_lang=source_lang)
    out = Path(out_path) if out_path else src.with_name(src.stem + "." + target + ".srt")
    write_srt(tx, out, wrap=True)
    return {"ok": True, "modo": "traducao-gemini", "srt": str(out),
            "entradas": len(tx), "gemini_model": gemini_model, "segundos": round(time.time() - t0, 2),
            "avisos": warns, "primeiras": [e["text"] for e in tx[:4]]}


# --------------------------------------------------------------------------- MCP
def run_mcp():
    from mcp.server.fastmcp import FastMCP
    srv = FastMCP("legendador")

    def _cli_json(args):
        """Corre a CLI num processo filho; stdin=DEVNULL para não herdar o pipe do protocolo MCP."""
        p = subprocess.run([sys.executable, str(Path(__file__).resolve()), *args], cwd=str(ROOT),
                           stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if p.returncode != 0:
            raise RuntimeError(((p.stderr or "") + "\n" + (p.stdout or ""))[-2000:].strip() or "legendador falhou")
        try:
            return json.loads(p.stdout)
        except Exception:
            raise RuntimeError("Resposta inválida da CLI: " + p.stdout[:500])

    @srv.tool()
    def listar_streams(video_path: str = DEFAULT_VIDEO) -> dict:
        """Lista as faixas de vídeo, áudio e legendas de um ficheiro de vídeo."""
        return list_streams(video_path)

    @srv.tool()
    def legendar_video(video_path: str = DEFAULT_VIDEO, target_lang: str = "pt-PT", mode: str = "auto",
                       out_dir: str = "", audio_track: int = -1, source_lang: str = "ja", asr: str = DEFAULT_ASR,
                       whisper_model: str = "small", gemini_model: str = DEFAULT_MODEL,
                       context: str = "", glossary: str = "", start_s: float = 0, end_s: float = 0) -> dict:
        """Gera um .srt em português para um vídeo (ou extrai a legenda PT-PT oficial embutida, se existir).
        mode: auto (embutida primeiro), embed (só embutida) ou transcribe (transcrição+tradução).
        asr: gemini (omissão; o Gemini ouve o áudio e devolve PT-PT direto) ou whisper (local).
        out_dir vazio = pasta ./saida. audio_track: -1 = automático (japonês); 0..N = índice entre as faixas de áudio.
        start_s/end_s (0 = não usar) permitem testar só um trecho no fallback; a legenda embutida é extraída completa.
        Devolve o caminho do SRT e estatísticas."""
        args = ["legendar", video_path, "--target", target_lang, "--mode", mode,
                "--source-lang", source_lang, "--asr", asr,
                "--whisper-model", whisper_model, "--gemini-model", gemini_model, "--json"]
        if out_dir:
            args += ["--out-dir", out_dir]
        if audio_track is not None and audio_track >= 0:
            args += ["--audio-track", str(audio_track)]
        if context:
            args += ["--context", context]
        if glossary:
            args += ["--glossary", glossary]
        if start_s:
            args += ["--start", str(start_s)]
        if end_s:
            args += ["--end", str(end_s)]
        return _cli_json(args)

    @srv.tool(name="traduzir_srt")
    def mcp_traduzir_srt(srt_path: str, target_lang: str = "pt-PT", out_path: str = "",
                         gemini_model: str = DEFAULT_MODEL, context: str = "", glossary: str = "",
                         source_lang: str = "ja") -> dict:
        """Traduz um .srt existente (japonês → PT-PT/PT-BR) com o Gemini gratuito, mantendo os tempos.
        Devolve o caminho do novo SRT e estatísticas."""
        args = ["traduzir", srt_path, "--target", target_lang, "--gemini-model", gemini_model, "--source-lang", source_lang]
        if out_path:
            args += ["--out", out_path]
        if context:
            args += ["--context", context]
        if glossary:
            args += ["--glossary", glossary]
        return _cli_json(args)

    srv.run(transport="stdio")


# --------------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description="Legendador PT — legendas PT-PT para DaVinci Resolve")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("legendar", help="gera .srt (embutida primeiro; senão Gemini a ouvir o áudio, fallback Whisper)")
    p.add_argument("video", nargs="?", default=DEFAULT_VIDEO)
    p.add_argument("--target", default="pt-PT"); p.add_argument("--mode", default="auto", choices=["auto", "embed", "transcribe"])
    p.add_argument("--out-dir", default=None); p.add_argument("--audio-track", type=int, default=None)
    p.add_argument("--source-lang", default="ja"); p.add_argument("--whisper-model", default="small")
    p.add_argument("--asr", default=DEFAULT_ASR, choices=["gemini", "whisper", "auto"],
                   help="gemini (omissão; só Gemini), whisper (local), auto (Gemini com fallback Whisper)")
    p.add_argument("--gemini-model", default=DEFAULT_MODEL); p.add_argument("--context", default="")
    p.add_argument("--glossary", default=""); p.add_argument("--start", type=float, default=None)
    p.add_argument("--end", type=float, default=None); p.add_argument("--strict-embedded", action="store_true")
    p.add_argument("--json", action="store_true"); p.set_defaults(func=lambda a: legendar(a.video, target_lang=a.target, mode=a.mode, out_dir=a.out_dir, audio_track=a.audio_track, source_lang=a.source_lang, asr=a.asr, whisper_model=a.whisper_model, gemini_model=a.gemini_model, context=a.context, glossary=a.glossary, start_s=a.start, end_s=a.end, strict_embedded=a.strict_embedded))

    s = sub.add_parser("streams", help="lista faixas do ficheiro"); s.add_argument("video", nargs="?", default=DEFAULT_VIDEO)
    s.set_defaults(func=lambda a: list_streams(a.video))

    t = sub.add_parser("traduzir", help="traduz um SRT existente"); t.add_argument("srt")
    t.add_argument("--target", default="pt-PT"); t.add_argument("--out", default=None)
    t.add_argument("--gemini-model", default=DEFAULT_MODEL); t.add_argument("--context", default=""); t.add_argument("--glossary", default="")
    t.add_argument("--source-lang", default="ja")
    t.set_defaults(func=lambda a: traduzir_srt(a.srt, target_lang=a.target, out_path=a.out, gemini_model=a.gemini_model, context=a.context, glossary=a.glossary, source_lang=a.source_lang))

    sub.add_parser("mcp", help="servidor MCP stdio")
    args = ap.parse_args(argv)
    if args.cmd == "mcp":
        run_mcp(); return
    if not getattr(args, "func", None):
        ap.print_help(); return
    try:
        res = args.func(args)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    except Exception as e:
        print("ERRO: " + str(e), file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
