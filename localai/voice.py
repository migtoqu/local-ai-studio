"""Voz: clonar voces y generar locuciones con Voicebox (https://voicebox.sh).

Voicebox es una app de escritorio que expone una API REST local en
http://127.0.0.1:17493 (sin claves ni conexión). Este módulo la envuelve para que
el estudio (web, MCP, CLI) pueda:

  - clone_voice()       crear un perfil de voz a partir de un audio o vídeo (2-30 s)
  - speak()             generar una locución con una voz clonada -> WAV en outputs/voz/
  - transcribe()        pasar audio/vídeo a texto o subtítulos SRT/VTT (Whisper)
  - voice_over_video()  poner una locución generada como pista de audio de un vídeo

Por defecto usa Qwen3-TTS 1.7B (mejor calidad, ~3,5 GB, habla español); con
LOCALAI_TTS_SIZE=0.6B se usa el modelo ligero (1,2 GB, más rápido). Antes
de generar se liberan los modelos de Ollama y se usa el mismo bloqueo que la
generación de imagen, para que no compitan por la memoria.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

from .core import OUTPUT_DIR, LocalAIError, gpu_lock, unload_text_models

VOICEBOX_URL = os.environ.get("VOICEBOX_URL", "http://127.0.0.1:17493")
VOICEBOX_APP = Path(os.environ.get("VOICEBOX_APP", "/Applications/Voicebox.app"))
VOICE_DIR = OUTPUT_DIR / "voz"

# Valores por defecto: calidad 1.7B y español (0.6B si falta memoria o prisa).
DEFAULT_ENGINE = os.environ.get("LOCALAI_TTS_ENGINE", "qwen")
DEFAULT_MODEL_SIZE = os.environ.get("LOCALAI_TTS_SIZE", "1.7B")
DEFAULT_LANGUAGE = "es"

# Motores de Voicebox: (tamaños, idiomas resumidos, clona voces). Lista completa en GET /engines.
ENGINES = {
    "qwen": "Qwen3-TTS base 0.6B/1.7B · 10 idiomas (es incl.) · clona voces · recomendado",
    "chatterbox": "Chatterbox Multilingual · 23 idiomas · clona voces",
    "chatterbox_turbo": "Chatterbox Turbo 350M · solo inglés · etiquetas [laugh] [sigh]",
    "luxtts": "LuxTTS · solo inglés · 48 kHz",
    "tada": "TADA 1B/3B · 10 idiomas · pesado",
    "kokoro": "Kokoro 82M · voces predefinidas (es: ef_dora, em_alex) · no clona",
    "qwen_custom_voice": "Qwen CustomVoice · voces predefinidas con instrucciones de estilo",
    "qwen_voice_design": "Qwen VoiceDesign 1.7B · diseña una voz desde una descripción",
}

MIN_REF_SECONDS, MAX_REF_SECONDS = 2.0, 30.0


# ---------------------------------------------------------------- conexión


def _client(timeout: float | None = 30) -> httpx.Client:
    return httpx.Client(base_url=VOICEBOX_URL, timeout=timeout)


def health() -> dict | None:
    try:
        r = httpx.get(f"{VOICEBOX_URL}/health", timeout=3)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPError:
        return None


def ensure_voicebox(wait: float = 90) -> dict:
    """Devuelve /health; si Voicebox no responde, abre la app en segundo plano y espera."""
    if (h := health()) is not None:
        return h
    is_local = "127.0.0.1" in VOICEBOX_URL or "localhost" in VOICEBOX_URL
    if not is_local or not VOICEBOX_APP.exists():
        raise LocalAIError(
            f"Voicebox no responde en {VOICEBOX_URL}. Instálalo desde https://voicebox.sh "
            "(o `bin/localai-voicebox-install`) y ábrelo."
        )
    subprocess.Popen(["open", "-g", "-a", str(VOICEBOX_APP)])
    deadline = time.time() + wait
    while time.time() < deadline:
        time.sleep(1.5)
        if (h := health()) is not None:
            return h
    raise LocalAIError(f"Abrí Voicebox pero su API no respondió en {wait:.0f} s.")


def _check(r: httpx.Response, what: str) -> httpx.Response:
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail", r.text)
        except ValueError:
            detail = r.text
        raise LocalAIError(f"Voicebox {what}: {r.status_code} {detail}")
    return r


# ---------------------------------------------------------------- audio (ffmpeg)


def _ffmpeg() -> str:
    path = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if not Path(path).exists():
        raise LocalAIError("Falta ffmpeg: `brew install ffmpeg`.")
    return path


def media_duration(path: Path) -> float:
    probe = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
    out = subprocess.run(
        [probe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    try:
        return float(json.loads(out.stdout)["format"]["duration"])
    except (KeyError, ValueError):
        raise LocalAIError(f"No puedo leer la duración de {path}: {out.stderr[-300:]}")


def prepare_reference(src: Path, start: float = 0.0, duration: float | None = None) -> Path:
    """Extrae de un audio o vídeo un WAV mono 24 kHz de 2-30 s, sin silencios en los bordes.

    Sirve para clonar desde una grabación del móvil, una nota de voz o un clip de vídeo.
    """
    src = Path(src).expanduser()
    if not src.exists():
        raise LocalAIError(f"No existe {src}")
    length = min(duration or MAX_REF_SECONDS, MAX_REF_SECONDS)
    out = Path(tempfile.mkdtemp(prefix="vb-ref-")) / "referencia.wav"
    trim = ("silenceremove=start_periods=1:start_threshold=-45dB,"
            "areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
            "loudnorm=I=-18:TP=-2")
    cmd = [_ffmpeg(), "-y", "-v", "error", "-ss", str(start), "-i", str(src), "-t", str(length),
           "-vn", "-ac", "1", "-ar", "24000", "-af", trim, str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out.exists():
        raise LocalAIError(f"ffmpeg no pudo preparar la referencia: {proc.stderr[-500:]}")
    secs = media_duration(out)
    if secs < MIN_REF_SECONDS:
        raise LocalAIError(f"La referencia dura {secs:.1f} s; hacen falta al menos {MIN_REF_SECONDS:.0f} s de voz.")
    return out


# ---------------------------------------------------------------- voces


def list_voices() -> list[dict]:
    ensure_voicebox()
    with _client() as c:
        profiles = _check(c.get("/profiles"), "listar perfiles").json()
    return [
        {k: p.get(k) for k in ("id", "name", "language", "voice_type", "default_engine",
                               "sample_count", "generation_count", "description")}
        for p in profiles
    ]


def find_voice(voice: str) -> dict:
    """Busca un perfil por id o por nombre (sin distinguir mayúsculas)."""
    voices = list_voices()
    for v in voices:
        if voice == v["id"] or voice.lower() == (v["name"] or "").lower():
            return v
    names = ", ".join(v["name"] for v in voices) or "ninguna"
    raise LocalAIError(f"No hay ninguna voz «{voice}». Disponibles: {names}")


def transcribe(src: Path, language: str | None = DEFAULT_LANGUAGE, fmt: str = "json",
               model: str | None = None) -> str:
    """Transcribe audio o vídeo con Whisper (dentro de Voicebox).

    fmt: "json" (texto plano devuelto), "srt", "vtt" o "txt" (subtítulos listos para guardar).
    """
    ensure_voicebox()
    src = Path(src).expanduser()
    tmp = None
    if src.suffix.lower() not in {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac", ".webm", ".opus"}:
        tmp = Path(tempfile.mkdtemp(prefix="vb-stt-")) / "audio.wav"
        proc = subprocess.run([_ffmpeg(), "-y", "-v", "error", "-i", str(src), "-vn", "-ac", "1",
                               "-ar", "16000", str(tmp)], capture_output=True, text=True)
        if proc.returncode != 0:
            raise LocalAIError(f"ffmpeg no pudo extraer el audio: {proc.stderr[-400:]}")
        src = tmp
    data = {"format": fmt}
    if fmt in ("srt", "vtt"):
        data["timestamps"] = "segments"
    if language:
        data["language"] = language
    if model:
        data["model"] = model
    with _client(timeout=None) as c, open(src, "rb") as f:
        r = _check(c.post("/transcribe", files={"file": (src.name, f)}, data=data), "transcribir")
    is_json = r.headers.get("content-type", "").startswith("application/json")
    if fmt in ("json", "txt"):
        return _clean_text(r.json()["text"] if is_json else r.text)
    if not is_json:
        return r.text  # Voicebox ya devuelve el SRT/VTT tal cual
    raise LocalAIError(
        "Esta versión de Voicebox solo devuelve texto, sin tiempos, así que no puede hacer "
        f"subtítulos {fmt.upper()}. Actualiza Voicebox (los subtítulos llegan después de la 0.7.2) "
        "o pide el texto con format='json'."
    )


def _clean_text(text: str) -> str:
    """Quita los puntos de relleno que Whisper añade al final de los silencios."""
    return re.sub(r"\.{4,}", "…", re.sub(r"\.{2,}\s*$", ".", text.strip()))


def clone_voice(name: str, audio: Path, reference_text: str | None = None,
                language: str = DEFAULT_LANGUAGE, description: str | None = None,
                start: float = 0.0, duration: float | None = None) -> dict:
    """Crea (o amplía) un perfil de voz clonada a partir de un audio o vídeo.

    Si ya existe una voz con ese nombre, añade la muestra a ese perfil. Voicebox concatena
    todas las muestras en una sola referencia y la imita: conviene que sumen 20-30 s de
    audio limpio y de tono parecido. Si no se da `reference_text`, se transcribe con Whisper.
    """
    health_info = ensure_voicebox()
    ref = prepare_reference(Path(audio), start, duration)
    if not reference_text:
        reference_text = transcribe(ref, language)
    reference_text = _clean_text(reference_text)
    if not reference_text.strip():
        raise LocalAIError("No se ha entendido ninguna palabra en la referencia; usa un audio con voz clara.")

    existing = None
    try:
        existing = find_voice(name)
    except LocalAIError:
        pass

    with _client(timeout=None) as c:
        if existing:
            profile_id = existing["id"]
        else:
            body = {"name": name, "language": language, "voice_type": "cloned",
                    "default_engine": DEFAULT_ENGINE}
            if description:
                body["description"] = description[:500]
            profile_id = _check(c.post("/profiles", json=body), "crear perfil").json()["id"]
        with open(ref, "rb") as f:
            sample = _check(
                c.post(f"/profiles/{profile_id}/samples",
                       files={"file": ("referencia.wav", f, "audio/wav")},
                       data={"reference_text": reference_text}),
                "subir muestra",
            ).json()
    return {
        "id": profile_id,
        "name": name,
        "language": language,
        "sample_id": sample["id"],
        "reference_text": reference_text,
        "reference_seconds": round(media_duration(ref), 1),
        "added_to_existing": bool(existing),
        "backend": health_info.get("backend_type"),
    }


def delete_voice(voice: str) -> str:
    v = find_voice(voice)
    with _client() as c:
        _check(c.delete(f"/profiles/{v['id']}"), "borrar perfil")
    return v["name"]


# ---------------------------------------------------------------- locución


def _wait_generation(c: httpx.Client, gen_id: str, timeout: float) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        g = _check(c.get(f"/history/{gen_id}"), "consultar generación").json()
        status = g.get("status") or "completed"
        if status == "completed":
            return g
        if status == "failed":
            raise LocalAIError(f"Voicebox no pudo generar la voz: {g.get('error')}")
        time.sleep(1)
    c.post(f"/generate/{gen_id}/cancel")
    raise LocalAIError(f"La locución no terminó en {timeout:.0f} s (cancelada).")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower())[:40].strip("-") or "voz"


def speak(text: str, voice: str, language: str = DEFAULT_LANGUAGE,
          engine: str | None = None, model_size: str | None = None,
          seed: int | None = None, instruct: str | None = None,
          output: Path | None = None, timeout: float = 1800) -> Path:
    """Genera una locución con una voz de Voicebox y devuelve la ruta del WAV.

    voice: nombre o id del perfil. Los textos largos se trocean y se unen solos.
    instruct: indicaciones de estilo (solo motores que lo admiten, p. ej. qwen_custom_voice).
    """
    ensure_voicebox()
    profile = find_voice(voice)
    engine = engine or profile.get("default_engine") or DEFAULT_ENGINE
    body: dict = {"profile_id": profile["id"], "text": text, "language": language, "engine": engine}
    if engine in ("qwen", "qwen_custom_voice", "tada"):
        body["model_size"] = model_size or (DEFAULT_MODEL_SIZE if engine != "tada" else "1B")
    if seed is not None:
        body["seed"] = seed
    if instruct:
        body["instruct"] = instruct

    with gpu_lock():
        unload_text_models()
        with _client(timeout=None) as c:
            gen = _check(c.post("/generate", json=body), "generar").json()
            gen = _wait_generation(c, gen["id"], timeout)
            audio = _check(c.get(f"/audio/{gen['id']}"), "descargar audio")

    suffix = Path(gen.get("audio_path") or "x.wav").suffix or ".wav"
    if output is None:
        VOICE_DIR.mkdir(parents=True, exist_ok=True)
        output = VOICE_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}_{_slug(profile['name'])}_{_slug(text)}{suffix}"
    output = Path(output).expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(audio.content)
    return output


def voice_over_video(video: Path, audio: Path, output: Path | None = None,
                     keep_original: float = 0.0, audio_delay: float = 0.0) -> Path:
    """Pone `audio` como locución de `video` (sin recodificar la imagen).

    keep_original: volumen del sonido original de fondo (0 = quitarlo, 0.15 = ambiente bajo).
    audio_delay: segundos de espera antes de que empiece la locución.
    """
    video, audio = Path(video).expanduser(), Path(audio).expanduser()
    if output is None:
        output = video.with_name(f"{video.stem}_locucion.mp4")
    delay_ms = int(audio_delay * 1000)
    vo = f"[1:a]adelay={delay_ms}|{delay_ms},aresample=48000[vo]"
    if keep_original > 0:
        graph = f"{vo};[0:a]volume={keep_original}[bg];[bg][vo]amix=inputs=2:duration=first:normalize=0[a]"
    else:
        graph = f"{vo};[vo]apad[a]"
    cmd = [_ffmpeg(), "-y", "-v", "error", "-i", str(video), "-i", str(audio),
           "-filter_complex", graph, "-map", "0:v:0", "-map", "[a]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(output)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 and keep_original > 0 and "matches no streams" in proc.stderr:
        return voice_over_video(video, audio, output, 0.0, audio_delay)  # vídeo sin audio
    if proc.returncode != 0:
        raise LocalAIError(f"ffmpeg no pudo montar la locución: {proc.stderr[-600:]}")
    return Path(output)


# ---------------------------------------------------------------- modelos


def model_status() -> list[dict]:
    ensure_voicebox()
    with _client() as c:
        models = _check(c.get("/models/status"), "estado de modelos").json()["models"]
    return [{k: m.get(k) for k in ("model_name", "engine", "downloaded", "downloading", "size_mb",
                                   "loaded", "available")} for m in models]


def download_model(model_name: str = "qwen-tts-1.7B", wait: bool = True, timeout: float = 3600) -> dict:
    """Descarga un modelo de Voicebox (p. ej. qwen-tts-0.6B, whisper-base, chatterbox-tts)."""
    ensure_voicebox()
    with _client() as c:
        _check(c.post("/models/download", json={"model_name": model_name}), "descargar modelo")
    if not wait:
        return {"model_name": model_name, "status": "downloading"}
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(3)
        m = next((m for m in model_status() if m["model_name"] == model_name), None)
        if m and m["downloaded"] and not m["downloading"]:
            return m
    raise LocalAIError(f"La descarga de {model_name} sigue en curso tras {timeout:.0f} s.")
