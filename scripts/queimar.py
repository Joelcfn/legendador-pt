#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Queima um .srt num MP4 (H.264/AAC) com estilo legível, via ffmpeg/libass.

Uso:
  python scripts/queimar.py "video.mp4" "legenda.pt-PT.srt"
  python scripts/queimar.py "video.mp4" "legenda.pt-PT.srt" --out "video_legendado.mp4"

Gera `video_legendado.mp4` ao lado do vídeo, por omissão.
O estilo adapta-se à resolução (720p: Arial 42, margem inferior 90 px, contorno 2.4).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from legendador import read_srt, run, tool_path  # noqa: E402


def probe_wh(video: Path):
    out = run([tool_path("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
               "stream=width,height", "-of", "json", video], timeout=60)
    st = (json.loads(out).get("streams") or [{}])[0]
    return int(st.get("width") or 1280), int(st.get("height") or 720)


def ass_time(ms: int) -> str:
    ms = max(0, int(ms))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return "%d:%02d:%02d.%02d" % (h, m, s, ms // 10)


def esc_text(t: str) -> str:
    t = t.replace("<i>", "{\\i1}").replace("</i>", "{\\i0}")
    t = t.replace("<b>", "{\\b1}").replace("</b>", "{\\b0}")
    t = t.replace("\r", "")
    return "\\N".join(line.strip() for line in t.split("\n")).strip()


def build_ass(entries, w: int, h: int, font: str = "Arial") -> str:
    fs = max(18, round(h * 42 / 720))
    mv = round(h * 90 / 720)
    mlr = round(w * 70 / 1280)
    outline = max(1.0, round(fs * 2.4 / 42, 1))
    header = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: %d" % w, "PlayResY: %d" % h,
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,%s,%d,&H00FFFFFF,&H000000FF,&H00111111,&H90000000,-1,0,0,0,100,100,0,0,1,%s,0,2,%d,%d,%d,1" % (font, fs, outline, mlr, mlr, mv),
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    rows = []
    for e in entries:
        rows.append("Dialogue: 0,%s,%s,Default,,0,0,0,,%s" % (ass_time(e["start_ms"]), ass_time(e["end_ms"]), esc_text(e["text"])))
    return "\n".join(header + rows) + "\n"


def queimar(video_path: str, srt_path: str, out_path: str | None = None, crf: int = 18, preset: str = "medium"):
    video = Path(video_path).expanduser(); srt = Path(srt_path).expanduser()
    if not video.exists():
        raise FileNotFoundError("Vídeo não encontrado: %s" % video)
    if not srt.exists():
        raise FileNotFoundError("SRT não encontrado: %s" % srt)
    entries = read_srt(srt)
    if not entries:
        raise RuntimeError("SRT vazio ou inválido: %s" % srt)
    w, h = probe_wh(video)
    out = Path(out_path).expanduser() if out_path else video.with_name(video.stem + "_legendado.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="legendador_burn_") as td:
        td = Path(td)
        (td / "sub.ass").write_text(build_ass(entries, w, h), encoding="utf-8")
        tmp_out = td / "out.mp4"
        cmd = [tool_path("ffmpeg"), "-y", "-v", "error", "-i", str(video.resolve()),
               "-vf", "ass=filename=sub.ass", "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp_out)]
        p = subprocess.run(cmd, cwd=str(td), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=3600)
        if p.returncode != 0:
            raise RuntimeError("ffmpeg falhou (%d): %s" % (p.returncode, (p.stderr or p.stdout)[-1500:]))
        shutil.copy2(tmp_out, out)
    # Se o legendador já criou o LEIA-ME_DaVinci.txt, atualiza a linha do MP4 legendado.
    txt = Path(str(srt.with_suffix("")) + ".LEIA-ME_DaVinci.txt")
    if txt.exists():
        try:
            lines = txt.read_text(encoding="utf-8-sig").splitlines()
            for i, ln in enumerate(lines):
                if ln.startswith("VÍDEO JÁ LEGENDADO"):
                    lines[i] = "VÍDEO JÁ LEGENDADO (opcional): %s  [já existe]" % out
                    break
            txt.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
        except Exception:
            pass
    return {"ok": True, "video": str(video), "srt": str(srt), "mp4": str(out), "entradas": len(entries), "resolucao": "%dx%d" % (w, h)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Queima um SRT num MP4 (ffmpeg/libass)")
    ap.add_argument("video"); ap.add_argument("srt")
    ap.add_argument("--out", default=None); ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="medium")
    a = ap.parse_args(argv)
    try:
        res = queimar(a.video, a.srt, a.out, a.crf, a.preset)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    except Exception as e:
        print("ERRO: " + str(e), file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
