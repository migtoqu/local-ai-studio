"""Servidor MCP (stdio) para que cualquier agente use los modelos locales.

Registro en Claude Code:
    bin/instalar
    claude mcp add -s user local-ai -- ~/.local/bin/localai-mcp
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP, Image

from . import core, sfx, voice

mcp = FastMCP(
    "local-ai",
    instructions=(
        "Modelos que corren en el propio ordenador, gratis y sin conexión. "
        "local_generate_text para texto (Ollama), local_generate_image para imágenes (mflux). "
        "La generación de imagen tarda varios minutos en un Mac de 8 GB; no la lances en paralelo. "
        "Voz (vía Voicebox, http://127.0.0.1:17493): local_list_voices, local_clone_voice para clonar "
        "una voz desde un audio o vídeo de 2-30 s, local_speak para locutar con ella (WAV), "
        "local_transcribe para texto o subtítulos SRT y local_voice_over_video para ponerle la "
        "locución a un vídeo. Pide consentimiento antes de clonar la voz de una persona real. "
        "Efectos de sonido: local_sfx_search (grabaciones reales con licencia abierta, Openverse) primero; "
        "local_sfx_make (earshot, sintetizado en código) si no hay buena grabación; luego "
        "local_sfx_mix_video para colocarlos en el instante exacto y local_audio_analyze para medir. "
        "Revisa y conserva la licencia/autoría de cada sonido descargado. "
        "Usa rutas absolutas. Lo mismo está en la CLI global `localai`; guía completa: "
        "~/.local/share/local-ai-studio/app/REFERENCE.md; diagnóstico: `localai doctor`."
    ),
)


@mcp.tool()
def local_generate_text(
    prompt: str,
    system: str | None = None,
    model: str | None = None,
    think: bool = False,
    temperature: float | None = None,
    max_tokens: int | None = None,
) -> str:
    """Genera texto con un LLM local (Ollama).

    Args:
        prompt: Instrucción o pregunta para el modelo.
        system: Mensaje de sistema opcional (rol, tono, formato).
        model: Nombre del modelo de Ollama (p. ej. "qwen3.5:4b", "gemma4:e2b-it-qat").
            Si se omite se usa el mejor disponible.
        think: Activa el razonamiento extendido (más lento; solo modelos que lo soportan).
        temperature: Creatividad (0 = determinista, 1 = creativo).
        max_tokens: Límite de tokens de salida.
    """
    return core.generate_text(prompt, model, system, think, temperature, max_tokens)


@mcp.tool()
def local_generate_image(
    prompt: str,
    width: int = 768,
    height: int = 512,
    model: str = core.DEFAULT_IMAGE_MODEL,
    steps: int | None = None,
    seed: int | None = None,
    return_image: bool = True,
) -> list:
    """Genera una imagen en local con mflux y devuelve la ruta del PNG.

    Args:
        prompt: Descripción de la imagen, preferiblemente en inglés y detallada.
        width: Ancho en píxeles (múltiplo de 16, 256-1536). Más grande = más lento.
        height: Alto en píxeles (múltiplo de 16, 256-1536).
        model: "z-image-turbo" (recomendado) o "flux2-klein-4b".
        steps: Pasos de difusión; por defecto el recomendado para el modelo.
        seed: Semilla para reproducir un resultado.
        return_image: Si es True, además de la ruta devuelve la imagen para verla.
    """
    path = core.generate_image(prompt, model, width, height, steps, seed)
    result: list = [f"Imagen guardada en {path}"]
    if return_image:
        result.append(Image(path=str(path)))
    return result


@mcp.tool()
def local_list_models() -> dict:
    """Lista los modelos locales disponibles de texto (Ollama) e imagen (mflux)."""
    try:
        text = core.list_text_models()
    except core.LocalAIError as e:
        text = [f"error: {e}"]
    return {
        "text": text,
        "image": {k: v.label for k, v in core.IMAGE_MODELS.items()},
    }


# ---------------------------------------------------------------- voz (Voicebox)


@mcp.tool()
def local_list_voices() -> list[dict]:
    """Lista las voces (perfiles) de Voicebox: id, nombre, idioma, muestras y motor por defecto."""
    return voice.list_voices()


@mcp.tool()
def local_clone_voice(
    name: str,
    audio_path: str,
    reference_text: str | None = None,
    language: str = "es",
    description: str | None = None,
    start: float = 0.0,
    duration: float | None = None,
) -> dict:
    """Clona una voz a partir de un audio o vídeo local y la guarda como perfil en Voicebox.

    Usa solo voces propias o de personas que hayan dado su consentimiento.

    Args:
        name: Nombre de la voz. Si ya existe, la muestra se añade a ese perfil. Todas se
            concatenan como referencia: usa solo audio limpio y de tono parecido (20-30 s en total).
        audio_path: Ruta absoluta a un audio (wav, mp3, m4a...) o vídeo (mp4, mov...).
        reference_text: Lo que se dice en el audio, literal. Si se omite, se transcribe con Whisper.
        language: Idioma de la voz (es, en, fr, de, it, pt, ...).
        description: Nota opcional sobre la voz.
        start: Segundo desde el que tomar la muestra.
        duration: Segundos a usar (máx. 30; lo ideal son 10-20 s de voz limpia, sin música).
    """
    return voice.clone_voice(name, audio_path, reference_text, language, description, start, duration)


@mcp.tool()
def local_speak(
    text: str,
    voice_name: str,
    language: str = "es",
    engine: str | None = None,
    model_size: str | None = None,
    seed: int | None = None,
    instruct: str | None = None,
    output_path: str | None = None,
) -> str:
    """Genera una locución con una voz de Voicebox y devuelve la ruta del WAV.

    Args:
        text: Texto a locutar. Puede ser largo: se trocea y se une solo. Escribe números y
            siglas como se pronuncian para mejor resultado.
        voice_name: Nombre o id de la voz (ver local_list_voices).
        language: Idioma del texto (es por defecto).
        engine: Motor TTS: "qwen" (por defecto, clona, español), "chatterbox" (23 idiomas),
            "kokoro" (voces predefinidas), etc.
        model_size: "1.7B" (por defecto, mejor calidad, ~80 s por frase corta en 8 GB) o
            "0.6B" (más rápido y ligero, para pruebas o si falta memoria).
        seed: Semilla para repetir una toma.
        instruct: Indicaciones de estilo (solo motores que lo admiten).
        output_path: Dónde guardar el WAV (por defecto outputs/voz/).
    """
    path = voice.speak(text, voice_name, language, engine, model_size, seed, instruct, output_path)
    return f"Locución guardada en {path} ({voice.media_duration(path):.1f} s)"


@mcp.tool()
def local_transcribe(audio_path: str, language: str | None = "es", format: str = "json",
                     output_path: str | None = None) -> str:
    """Transcribe un audio o vídeo con Whisper (local, en Voicebox).

    Args:
        audio_path: Ruta al audio o vídeo.
        language: Código de idioma o None para detectarlo.
        format: "json" (texto plano), "srt" o "vtt" (subtítulos con tiempos) o "txt".
        output_path: Si se da, guarda ahí el resultado y devuelve la ruta.
    """
    out = voice.transcribe(audio_path, language, format)
    if output_path:
        from pathlib import Path
        Path(output_path).expanduser().write_text(out, encoding="utf-8")
        return f"Guardado en {output_path}"
    return out


@mcp.tool()
def local_voice_over_video(video_path: str, audio_path: str, output_path: str | None = None,
                           keep_original: float = 0.0, audio_delay: float = 0.0) -> str:
    """Pone una locución (p. ej. la de local_speak) como audio de un vídeo, sin recodificar la imagen.

    Args:
        video_path: Vídeo de entrada.
        audio_path: Audio de la locución.
        output_path: Vídeo de salida (por defecto <video>_locucion.mp4).
        keep_original: Volumen del audio original de fondo (0 = quitarlo, 0.15 = ambiente suave).
        audio_delay: Segundos antes de que arranque la voz.
    """
    out = voice.voice_over_video(video_path, audio_path, output_path, keep_original, audio_delay)
    return f"Vídeo con locución en {out}"


# ---------------------------------------------------------------- efectos de sonido


@mcp.tool()
def local_sfx_search(query: str, limit: int = 8, max_seconds: float = 10.0, download: bool = False) -> list[dict]:
    """Busca efectos de sonido REALES en Openverse (+5 M, licencias cc0/pdm/by, sin clave).

    Args:
        query: Qué suena, en inglés ("whoosh", "mouse click", "paper rustle").
        limit: Número de resultados.
        max_seconds: Descarta sonidos más largos.
        download: Descarga el primer resultado a WAV y añade su ruta en "file".
    Devuelve licencia y autoría: con licencia "by" hay que atribuir al autor.
    """
    res = sfx.search(query, limit, max_seconds)
    if download and res:
        res[0]["file"] = sfx.fetch(res[0]["url"], res[0]["title"], trim=max_seconds)
    return res


@mcp.tool()
def local_sfx_fetch(url: str, name: str | None = None, max_seconds: float | None = None) -> str:
    """Descarga un resultado de local_sfx_search a WAV 48 kHz estéreo y devuelve la ruta."""
    return sfx.fetch(url, name, max_seconds)


@mcp.tool()
def local_sfx_make(request: str, duration: float | None = None, variations: int = 1,
                   output_path: str | None = None) -> dict:
    """Sintetiza un efecto en código con earshot (922 diseños: whooshes, clics, pasos, ambientes...).

    Args:
        request: Descripción en inglés: "a soft whoosh", "three knocks", "rain on a tent, no loop".
        duration: Segundos (para ambientes o colas largas).
        variations: Tomas distintas del mismo sonido.
        output_path: Dónde guardar (por defecto outputs/sfx/).
    """
    return sfx.make(request, output_path, duration, variations)


@mcp.tool()
def local_sfx_mix_video(video_path: str, cues: list[dict], output_path: str | None = None,
                        keep_original: float = 1.0, lead: float = 0.0) -> str:
    """Coloca efectos en instantes exactos de un vídeo (imagen sin recodificar).

    Args:
        video_path: Vídeo de entrada.
        cues: Lista de {"file": ruta_wav, "at": segundos, "volume": 0-1.5 (opcional)}.
        output_path: Salida (por defecto <video>_sfx.mp4).
        keep_original: Volumen del audio original (1 = intacto).
        lead: Segundos que el sonido se adelanta a la imagen (0.04-0.08 golpes y whooshes;
            0.3-1 para un J-cut). Cada cue puede llevar su propio "lead".
    """
    return f"Vídeo con efectos en {sfx.mix_into_video(video_path, cues, output_path, keep_original, lead)}"


@mcp.tool()
def local_audio_analyze(path: str) -> dict:
    """Mide un audio o vídeo: sonoridad (LUFS), pico, rango y silencios. Los «oídos» objetivos del agente."""
    return sfx.analyze(path)


def main():
    mcp.run()


if __name__ == "__main__":
    main()
