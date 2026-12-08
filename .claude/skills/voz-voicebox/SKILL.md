---
name: voz-voicebox
description: Clonar voces y generar locuciones en local con Voicebox desde Local AI Studio, y ponerlas en vídeos. Úsala cuando pidan "clona mi voz", "locución", "voz en off", "narración", "doblaje", "pon voz a este vídeo", "lee este texto con mi voz", "transcribe este audio/vídeo" o "genera audio de voz".
---

# Voz con Voicebox (local, gratis, sin conexión)

Voicebox (https://voicebox.sh, app en `/Applications/Voicebox.app`) expone una API en
`http://127.0.0.1:17493`. Local AI Studio la envuelve en `localai/voice.py`; si la app está
cerrada, el estudio la abre solo.

## Herramientas (por orden de preferencia)

1. MCP `local-ai`: `local_list_voices`, `local_clone_voice`, `local_speak`,
   `local_transcribe`, `local_voice_over_video`.
2. CLI: `bin/localai voices | clone | speak | transcribe | dub` (ver `bin/localai -h`).
3. MCP oficial `voicebox` (`voicebox_speak`, `voicebox_clone_voice`…): útil para que suene en
   la app, pero no devuelve el archivo; para vídeos usa el del estudio.

## Flujo para un vídeo

1. `local_list_voices`. Si la voz no existe, clónala:
   `local_clone_voice(name, audio_path)` con 10-20 s de voz limpia (sin música, un solo
   hablante). Vale un vídeo: usa `start`/`duration` para elegir el tramo. Sin
   `reference_text`, Whisper lo transcribe. Llamarla otra vez con el mismo nombre añade
   otra muestra y mejora el parecido.
2. Escribe el guion para el oído: frases cortas; números, siglas y años escritos como se
   dicen ("dos mil veintiséis", "pe erre e"). Un párrafo = una idea.
3. `local_speak(text, voice_name)` → WAV 24 kHz mono en `outputs/voz/`. Fija `seed` para
   repetir una toma; cambia la semilla si una toma suena rara.
4. `local_voice_over_video(video, audio, keep_original=0.1, audio_delay=0.5)` → MP4 sin
   recodificar la imagen. `keep_original=0` quita el sonido original.
5. Comprueba: `local_transcribe` sobre el resultado debe coincidir con el guion.

## Motores y memoria (Mac M1, 8 GB)

- Por defecto `engine="qwen"`, `model_size="1.7B"` (descargado, español OK, ~80 s por
  frase corta, ~3,5 GB en memoria: cierra apps pesadas). Para pruebas rápidas o borradores,
  `model_size="0.6B"` (~55 s, 1,2 GB). Un guion de 1 min con 1.7B tarda ~15 min.
- `chatterbox` = 23 idiomas; `kokoro` = voces predefinidas, no clona; `chatterbox_turbo` y
  `luxtts` solo inglés. Descarga otro con `voice.download_model("chatterbox-tts")`.
- El estudio libera Ollama y usa el bloqueo de GPU: no lances voz e imagen en paralelo.
- Subtítulos SRT/VTT: Voicebox 0.7.2 aún no los da (solo texto); llegan en la siguiente
  versión, y `local_transcribe(format="srt")` funcionará sin cambios.

## Ética

Clona solo la voz del usuario o de personas que hayan dado su permiso. No imites a
personajes públicos ni a terceros sin consentimiento, y no lo uses para engañar.
