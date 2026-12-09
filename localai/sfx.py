"""Efectos de sonido para vídeo: sintetizados con earshot + bancos libres vía Openverse.

Técnica (del reel de @diego.scendit): Claude no oye, así que el sonido se le da de tres formas:
  1. Openverse: búsqueda de grabaciones reales con licencia abierta (sin registro ni clave).
  2. earshot: genera el efecto en código (whoosh, clics, pasos...) cuando no hay grabación buena.
  3. Colocarlo en el instante exacto del vídeo (mix_into_video).
Siempre se devuelve la licencia y la autoría: hay que revisarlas antes de publicar.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import httpx

from . import core

SFX_DIR = core.OUTPUT_DIR / "sfx"
OPENVERSE = "https://api.openverse.org/v1/audio/"
# Licencias que permiten uso comercial y edición sin más condición que atribuir (o ninguna).
OPEN_LICENSES = "cc0,pdm,by"
UA = {"User-Agent": "local-ai-studio/0.1"}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "sfx"


def _earshot() -> str:
    exe = shutil.which("earshot") or str(Path.home() / ".local/bin/earshot")
    if not Path(exe).exists():
        raise RuntimeError(
            "earshot no está instalado: uv tool install "
            '"earshot[mcp] @ git+https://github.com/Leonxlnx/earshot"'
        )
    return exe


def make(request: str, output_path: str | None = None, duration: float | None = None,
         variations: int = 1) -> dict:
    """Genera un efecto con earshot a partir de una descripción en inglés ('a soft whoosh')."""
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(output_path).expanduser() if output_path else SFX_DIR / f"{time.strftime('%H%M%S')}_{_slug(request)}.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    text = request if variations <= 1 else f"{variations} variations of {request}"
    cmd = [_earshot(), "make", text, "-o", str(out)]
    if duration:
        cmd += ["--dur", str(duration)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f"earshot falló: {(r.stderr or r.stdout).strip()[-400:]}")
    # earshot numera (_1, _2...) si hay varias tomas
    files = sorted(str(p) for p in out.parent.glob(f"{out.stem}*{out.suffix}"))
    return {"files": files, "report": r.stdout.strip()}


def search(query: str, limit: int = 8, max_seconds: float = 10.0, licenses: str = OPEN_LICENSES) -> list[dict]:
    """Busca sonidos reales en Openverse (>5 M). Devuelve url, licencia, autoría y duración."""
    r = httpx.get(
        OPENVERSE, headers=UA, timeout=30,
        params={"q": query, "page_size": min(max(limit * 2, limit), 20), "license": licenses,
                "duration": "short" if max_seconds <= 10 else "medium"},
    )
    r.raise_for_status()
    res = []
    for it in r.json().get("results", []):
        secs = (it.get("duration") or 0) / 1000
        if max_seconds and secs and secs > max_seconds:
            continue
        res.append({
            "id": it["id"], "title": it.get("title"), "seconds": round(secs, 2) if secs else None,
            "license": f'{it.get("license")} {it.get("license_version") or ""}'.strip(),
            "license_url": it.get("license_url"), "creator": it.get("creator"),
            "source": it.get("source"), "page": it.get("foreign_landing_url"), "url": it.get("url"),
            "tags": [t["name"] for t in it.get("tags", [])][:6],
        })
    return res[:limit]


def fetch(url: str, name: str | None = None, trim: float | None = None) -> str:
    """Descarga un resultado de search() a WAV 48 kHz estéreo (opcionalmente recortado a `trim` s)."""
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    out = SFX_DIR / f"{_slug(name or url.rsplit('/', 1)[-1])}.wav"
    tmp = out.with_suffix(".src")
    with httpx.stream("GET", url, headers=UA, timeout=60, follow_redirects=True) as resp:
        resp.raise_for_status()
        tmp.write_bytes(b"".join(resp.iter_bytes()))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp)]
    if trim:
        cmd += ["-t", str(trim)]
    cmd += ["-ar", "48000", "-ac", "2", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    tmp.unlink(missing_ok=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg no pudo convertir el sonido: {r.stderr.strip()[-300:]}")
    return str(out)


def mix_into_video(video_path: str, cues: list[dict], output_path: str | None = None,
                   keep_original: float = 1.0, lead: float = 0.0) -> str:
    """Coloca efectos en instantes exactos de un vídeo, sin recodificar la imagen.

    cues: [{"file": "/ruta/whoosh.wav", "at": 2.4, "volume": 0.8}, ...]  (at en segundos)
    keep_original: volumen del audio original (1 = intacto, 0 = silenciarlo).
    lead: segundos que el sonido se ADELANTA a la imagen (por defecto, para todos los cues; cada
        cue puede llevar su propio "lead"). 0.04-0.08 s para golpes/whooshes; 0.3-1 s para una
        entrada tipo J-cut (el sonido de la escena siguiente suena antes de verla).
    """
    src = Path(video_path).expanduser()
    out = Path(output_path).expanduser() if output_path else src.with_name(f"{src.stem}_sfx.mp4")
    has_audio = bool(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
         "-of", "csv=p=0", str(src)], capture_output=True, text=True).stdout.strip())
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src)]
    for c in cues:
        cmd += ["-i", str(Path(c["file"]).expanduser())]
    parts, labels = [], []
    if has_audio:
        parts.append(f"[0:a]volume={keep_original}[o]")
        labels.append("[o]")
    for i, c in enumerate(cues, start=1):
        ms = max(0, int((float(c.get("at", 0)) - float(c.get("lead", lead))) * 1000))
        parts.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                     f"volume={c.get('volume', 1.0)},adelay={ms}|{ms}[s{i}]")
        labels.append(f"[s{i}]")
    parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=first,"
                 "alimiter=limit=0.95[a]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[a]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg falló: {r.stderr.strip()[-400:]}")
    return str(out)


def analyze(path: str) -> dict:
    """Medidas objetivas del audio de un archivo (sonoridad, pico, silencios) con ffmpeg."""
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(Path(path).expanduser()), "-vn",
         "-af", "ebur128=peak=true,silencedetect=n=-45dB:d=0.4", "-f", "null", "-"],
        capture_output=True, text=True)
    err = r.stderr
    def last(pat):
        m = re.findall(pat, err)
        return float(m[-1]) if m else None
    return {
        "loudness_lufs": last(r"I:\s+(-?[\d.]+) LUFS"),
        "true_peak_dbfs": last(r"Peak:\s+(-?[\d.]+) dBFS"),
        "loudness_range_lu": last(r"LRA:\s+([\d.]+) LU"),
        "silences": len(re.findall(r"silence_start", err)),
        "hint": "Objetivo web/redes: ~-14 LUFS y pico < -1 dBFS. Efectos: que no tapen la voz (≈ -6 a -12 dB bajo ella).",
    }


def doctor() -> dict:
    try:
        v = subprocess.run([_earshot(), "--version"], capture_output=True, text=True).stdout.strip()
    except Exception as e:  # noqa: BLE001
        v = f"no disponible: {e}"
    return {"earshot": v, "ffmpeg": bool(shutil.which("ffmpeg")), "output_dir": str(SFX_DIR),
            "openverse": "sin clave (API anónima)"}


if __name__ == "__main__":
    print(json.dumps(doctor(), indent=2, ensure_ascii=False))
