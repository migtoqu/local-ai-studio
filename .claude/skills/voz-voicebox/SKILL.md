---
name: voz-voicebox
description: Clonar voces y generar locuciones en local con Voicebox desde Local AI Studio, y ponerlas en vídeos. Úsala cuando pidan "clona mi voz", "locución", "voz en off", "narración", "doblaje", "pon voz a este vídeo", "lee este texto con mi voz", "con mi voz", "transcribe este audio/vídeo" o "genera audio de voz".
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

## La voz del usuario: «Mi voz»

El usuario ya tiene su propia voz clonada (con su permiso) en Voicebox como el perfil
**`Mi voz`** (idioma `es`, motor `qwen`).

- Cuando pida «con mi voz», «mi voz en off», «narra mi vídeo» o similar, usa
  `voice_name="Mi voz"`. No vuelvas a clonarla ni crees otro perfil.
- Ejemplo MCP: `local_speak(text=guion, voice_name="Mi voz")`. CLI:
  `bin/localai speak "texto" --voice "Mi voz"`.
- Versión actual (v2, elegida por el usuario el 9-12-2026): audio claro y sin ruido del
  9 de diciembre. Tiene 5 tramos, unos 25 s, con registro normal, alegre y grave.
- Su tono medio generado (~132 Hz) coincide con la voz real del usuario (~127 Hz). Las
  frases cortas o con preguntas suben algo, a unos 150 Hz.
- «Mi voz (nota antigua)» es la primera versión: nota de voz informal, 75 s. Sale más
  aguda (~184 Hz) que la voz real. No la uses salvo que la pidan.
- Con 1.7B, una frase de 6-10 s tarda ~100-150 s. `seed=7` da buenas tomas.
- No añadas muestras a «Mi voz» sin comparar antes (ver «Cómo clonar bien»). Nunca
  subas ni compartas las muestras.
- Si `local_list_voices` no muestra «Mi voz» (Voicebox reinstalado o datos borrados), dile
  al usuario que el perfil no está y pídele una grabación para volver a clonarla.
  Los datos viven en `~/Library/Application Support/sh.voicebox.app/`.

## Cómo clonar bien (aprendido con «Mi voz»)

**Clave:** el modelo no se entrena con la voz, la imita. Con varias muestras, Voicebox las
concatena en una sola referencia, y el resultado copia su timbre y su entonación. Por eso
más audio no es mejor: se gana con una referencia limpia, de unos 20-30 s y con
entonaciones variadas. Mezclar grabaciones de distinta calidad o tono desplaza la voz. Al
añadir la nota antigua a la v2, el tono subió de 132 a 163 Hz.

1. Mide la grabación y sus pausas:
   `ffmpeg -i audio -af silencedetect=noise=-35dB:d=0.6 -f null -`. Con habla seguida,
   baja a `noise=-30dB:d=0.25` para encontrar las frases.
2. Elige frases claras que sumen unos 20-30 s, empezando y acabando en pausas. Incluye
   frases con cambios de entonación. Cada una es una muestra (`start`/`duration`).
3. El texto de cada muestra debe ser exacto. Whisper base falla en español coloquial
   («kiobu» por «kiwi»), así que transcribe con Whisper Turbo (ya descargado):
   `voice.transcribe(ref, "es", model="turbo")`, y pásalo como `reference_text`.
4. Escribe cifras y símbolos como se dicen («veinte euros», «cien por cien»).
5. Antes de sustituir una voz, crea el perfil candidato con otro nombre («Mi voz v2») y
   genera la misma frase y semilla con cada versión. Mide el tono y compáralo con la
   grabación real; luego que el usuario escuche y elija. Para medir el tono, numpy está en
   `~/.local/share/uv/tools/mflux/bin/python`: autocorrelación y mediana en Hz.
6. Comprueba con `local_transcribe` que se entiende.

## Registros (alegre, serio…)

Un perfil copia la entonación de su referencia, así que para variar el registro hacen
falta perfiles distintos, por ejemplo «Mi voz alegre» o «Mi voz seria». Cada uno necesita
15-20 s seguidos en ese registro (con 2 s no basta). Elige el perfil según la escena y
ayuda con la puntuación: `¡…!`, `¿…?`, comas y frases cortas. El motor `qwen` base ignora
`instruct`. Hoy solo existe «Mi voz»: si quieren más registros, pide esas grabaciones.

## Flujo para un vídeo

1. `local_list_voices`. Para la voz del usuario usa «Mi voz». Si la voz pedida no existe, clónala:
   `local_clone_voice(name, audio_path)` con 10-20 s de voz limpia (sin música, un solo
   hablante). Vale un vídeo: usa `start`/`duration` para elegir el tramo. Sin
   `reference_text`, Whisper lo transcribe. Llamarla otra vez con el mismo nombre añade
   otra muestra, que se concatena a la referencia: hazlo solo con audio de calidad y tono
   parecidos.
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
