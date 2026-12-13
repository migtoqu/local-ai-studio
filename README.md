# Local AI Studio

Modelos de IA que se ejecutan **en tu propio ordenador**, gratis, sin conexión y sin claves,
usables de cuatro formas: un chat en el navegador, un servidor MCP para agentes (Claude Code,
Claude Desktop, Cursor…), una CLI y una API HTTP.

| Tipo | Motor | Modelos instalados |
|---|---|---|
| Texto | [Ollama](https://github.com/ollama/ollama) | `gemma4:e2b-it-qat` (por defecto, ~21 tok/s) · `qwen3.5:4b` (~13 tok/s) |
| Imagen | [mflux](https://github.com/filipstrand/mflux) (MLX) | Z-Image Turbo 4-bit (por defecto, ~4–5 min a 768×512) · FLUX.2 Klein 4B (experimental) |
| Efectos | [earshot](https://github.com/Leonxlnx/earshot) (CPU) + [Openverse](https://openverse.org) | 922 sonidos sintetizados · +5 M grabaciones libres |
| Voz | [Voicebox](https://voicebox.sh) 0.7.2 (MLX) | Qwen3-TTS 1.7B (por defecto) y 0.6B (clonación de voz, español) · Whisper base (transcripción) |

Velocidades medidas en un MacBook M1 con 8 GB.

> **¿Lo vas a usar desde otro repositorio o eres un agente?** Lee [REFERENCE.md](REFERENCE.md): qué puede
> hacer, cómo se llama (MCP o comando `localai`) y qué hacer si falla.

---

## Inicio rápido

```bash
cd ~/Desktop/Repositorios/local-ai-studio
./start.sh
```

Se abre http://127.0.0.1:8777. Arriba eliges **Texto** o **Imagen** y el modelo.

- **Texto**: escribe y pulsa Enter. «Razonar» activa el razonamiento extendido (más lento; si el modelo no lo soporta, se ignora).
- **Imagen**: describe la imagen (mejor en inglés) o escribe tu idea en español y pulsa
  **Mejorar prompt** para que el LLM la reescriba. Elige formato y, si quieres repetir un
  resultado, una semilla. **Galería** muestra todo lo generado (se guarda en `outputs/`).

Para pararlo: `Ctrl+C` en la terminal.

---

## Usarlo desde Claude Code (MCP)

### Instalación y registro

```bash
bin/instalar
```

```bash
claude mcp add -s user local-ai -- ~/.local/bin/localai-mcp
```

El registro es a nivel de usuario (`~/.claude.json`), así que vale para **todos los proyectos**. Las
sesiones de Claude Code ya abiertas no lo cargan: abre una nueva.

`bin/instalar` copia el código y el entorno de Python a `~/.local/share/local-ai-studio`, **fuera de
iCloud**, y crea los comandos globales `localai`, `localai-mcp` y `localai-web`. **Repítelo después de
cambiar el código**: el MCP y los comandos globales usan esa copia. Los de `bin/` usan el código del repo.

Para comprobar que todo responde:

```bash
localai doctor
```

### Herramientas disponibles

| Herramienta | Qué hace | Parámetros principales |
|---|---|---|
| `local_generate_text` | Respuesta de un LLM local | `prompt`, `system`, `model`, `think`, `temperature`, `max_tokens` |
| `local_generate_image` | Genera un PNG y lo devuelve (ruta + imagen) | `prompt`, `width`, `height`, `seed`, `steps`, `model` |
| `local_list_models` | Lista modelos de texto e imagen | — |

Faltan aquí las de voz, sonido y vídeo: la lista completa está en [REFERENCE.md](REFERENCE.md).

Ejemplos de peticiones a Claude:

> «Con local_generate_text y el modelo qwen3.5:4b, escribe 3 eslóganes para una cuadra de PRE»
>
> «Genera con local-ai una imagen horizontal de una yegua torda en un picadero al atardecer y
> guárdala en `public/img/` de este proyecto»

No hace falta tener nada arrancado: si Ollama está apagado, el MCP lo arranca solo.

### Registrarlo en otro cliente

Ejecuta `bin/instalar` y añade esto a la configuración MCP del cliente (`claude_desktop_config.json` en
Claude Desktop), con la ruta completa de tu carpeta de usuario:

```json
"local-ai": {
  "type": "stdio",
  "command": "/Users/migueltoquerobaron/.local/bin/localai-mcp",
  "args": []
}
```

Para darlo de baja: `claude mcp remove -s user local-ai`, o borra esa entrada.

---

## CLI (scripts y agentes sin MCP)

```bash
bin/localai text "Escribe un eslogan para una cuadra de PRE"
bin/localai text "Resume en 3 viñetas" --model qwen3.5:4b --system "Eres un copywriter ecuestre"
cat ficha.txt | bin/localai text - --system "Corrige la ortografía"
bin/localai image "grey andalusian mare trotting, golden hour" --width 768 --height 512 --seed 7
bin/localai models
```

`text` imprime solo la respuesta e `image` solo la ruta del PNG, así que se pueden encadenar:

```bash
cp "$(bin/localai image 'black friesian stallion portrait')" ~/Desktop/
```

## API HTTP (con `./start.sh` en marcha)

```bash
curl -s localhost:8777/api/text -H 'content-type: application/json' \
  -d '{"prompt":"Hola","model":"qwen3.5:4b"}'
curl -sN localhost:8777/api/image -H 'content-type: application/json' \
  -d '{"prompt":"a foal in a meadow","width":640,"height":640}'   # NDJSON con el progreso
```

Otros endpoints: `GET /api/status`, `GET /api/images`, `POST /api/chat` (streaming NDJSON).

## Python

```python
import sys; sys.path.insert(0, "/Users/migueltoquerobaron/Desktop/Repositorios/local-ai-studio")
from localai import generate_text, generate_image

generate_text("Hola", model="qwen3.5:4b")           # -> str
generate_image("a grey horse", width=768, height=512)  # -> Path del PNG
```

---

## Voz: clonar voces y locuciones (Voicebox)

[Voicebox](https://github.com/jamiepine/voicebox) está instalado en `/Applications/Voicebox.app`
y ofrece una API local en `http://127.0.0.1:17493`. El estudio la usa desde `localai/voice.py`
(si la app está cerrada, la abre solo). Todo ocurre en el Mac, sin claves ni conexión.

```bash
bin/localai clone "Mi voz" ~/Desktop/nota-de-voz.m4a            # 10-20 s de voz limpia (audio o vídeo)
bin/localai clone "Mi voz" entrevista.mp4 --start 12 --duration 15  # un tramo de un vídeo
bin/localai voices
bin/localai speak "Bienvenidos a la cuadra" --voice "Mi voz"     # -> outputs/voz/....wav
cat guion.txt | bin/localai speak - --voice "Mi voz" --seed 7     # guion largo, toma repetible
bin/localai dub video.mp4 locucion.wav --keep-original 0.1 --delay 0.5   # -> video_locucion.mp4
bin/localai transcribe video.mp4                                  # texto (Whisper)
```

- **MCP `local-ai`**: `local_list_voices`, `local_clone_voice`, `local_speak`, `local_transcribe`,
  `local_voice_over_video`. Ejemplo: «Clona mi voz con ~/Desktop/yo.m4a y locuta este guion
  para el vídeo `promo.mp4`».
- **MCP oficial `voicebox`** (registrado en Claude Code a nivel de usuario, HTTP en
  `http://127.0.0.1:17493/mcp`): `voicebox_speak`, `voicebox_clone_voice`, … Suena en la app,
  pero no devuelve el archivo, así que para vídeos usa el del estudio.
- **API HTTP** (con `./start.sh`): `GET /api/voices`, `POST /api/speak {"text","voice"}`,
  `POST /api/clone {"name","audio_path"}`.
- **Skill** `.claude/skills/voz-voicebox`: cómo escribir guiones para voz, flujo de vídeo y ética.
- **Motores**: por defecto `qwen` 1.7B (~80 s por frase corta en el M1; cierra apps pesadas).
  `--size 0.6B` es más rápido (~55 s) y ligero, útil para pruebas;
  `--engine chatterbox` habla 23 idiomas. Los modelos se descargan desde la app o con
  `voice.download_model("chatterbox-tts")`. Variables: `VOICEBOX_URL`, `LOCALAI_TTS_ENGINE`,
  `LOCALAI_TTS_SIZE`.
- **Subtítulos SRT/VTT**: Voicebox 0.7.2 solo devuelve texto; `--format srt` avisará hasta que
  actualices a la siguiente versión.
- Clona solo tu voz o la de personas que te hayan dado permiso.

### Tu voz clonada: «Mi voz»

Tu voz ya está clonada en Voicebox con el nombre **`Mi voz`**. Son 5 frases claras, unos
25 s, con registro normal, alegre y grave, transcritas con Whisper Turbo. Su tono generado
(~132 Hz) coincide con tu voz real (~127 Hz). La primera versión, sacada de una nota de voz
informal, se conserva como `Mi voz (nota antigua)`, pero sonaba más aguda (~184 Hz).

```bash
bin/localai speak "Hola, esta es mi voz clonada." --voice "Mi voz"        # frase suelta
cat guion.txt | bin/localai speak - --voice "Mi voz" --out locucion.wav     # guion completo
bin/localai dub video.mp4 locucion.wav --keep-original 0.1 --delay 0.5     # ponerla en un vídeo
```

A Claude basta con pedirle «haz la voz en off de este vídeo con mi voz». La skill
`voz-voicebox` le dice qué perfil usar. Ojo: Voicebox une todas las muestras de un perfil
en una sola referencia y la imita, así que añadir audio de otra calidad o tono empeora el
parecido. Para otros registros (alegre, serio…) graba 15-20 s en ese tono y se crea un
perfil aparte («Mi voz alegre»).
Las muestras se quedan en `~/Library/Application Support/sh.voicebox.app/` y no salen
del Mac: si reinstalas Voicebox o borras sus datos, habrá que volver a clonarla.

## Efectos de sonido (Openverse + earshot)

Claude no oye, así que los sonidos de un vídeo se le dan con herramientas (técnica del reel de
[@diego.scendit](https://www.instagram.com/p/DfC0fX_RGyt/)). Orden recomendado:

1. **Openverse** (`local_sfx_search`, `bin/localai sfx-search`): +5 M de grabaciones reales con
   licencia abierta (cc0/pdm/by), sin registro ni clave. Es lo primero que se intenta.
2. **[earshot](https://github.com/Leonxlnx/earshot)** (`local_sfx_make`, `sfx-make`): sintetiza el efecto
   en código (922 diseños: whooshes, clics, pasos, ambientes) cuando no hay buena grabación. Se instala
   aparte con `uv tool install "earshot[mcp] @ git+https://github.com/Leonxlnx/earshot"` (~350 MB).
   Pide el sonido **en inglés**.
3. **Colocarlo en su cuadro** (`local_sfx_mix_video`, `sfx-mix video.mp4 whoosh.wav@2.4`) y
   **medirlo** (`local_audio_analyze`, `analyze`): LUFS, pico y silencios. Objetivo: ~-14 LUFS y
   efectos 6-12 dB por debajo de la voz.

Revisa y conserva la licencia/autoría que devuelve cada búsqueda (con `by` hay que atribuir).
Opcional, no instalado: `earshot[listen]` (~2,2 GB) para que earshot *escuche* y critique el audio
(`describe`, `compare`, `timeline`); en un Mac de 8 GB mejor dejarlo para más adelante.

### Skill `video-enganche`

[skills/video-enganche/SKILL.md](skills/video-enganche/SKILL.md) reúne el J-cut (`--lead`), el gancho de
3 s, el bucle abierto con la solución al final y la mezcla profesional. Para usarla en Claude Code:

```bash
cp -R skills/video-enganche ~/.claude/skills/
```

## Añadir o cambiar modelos

- **Texto**: `ollama pull <modelo>` y aparecerá solo en el chat y en las herramientas. En 8 GB
  solo caben modelos de ~4–5 GB. Por ejemplo, `gemma4:e4b` **no cabe** (pesa 9,5 GB en Mac).
  El orden de preferencia está en `PREFERRED_TEXT_MODELS` de `localai/core.py`.
- **Imagen**: se añaden en `IMAGE_MODELS` de `localai/core.py`. Los pesos se descargan en
  `~/.cache/huggingface` la primera vez que se usan.

## Estructura

```
localai/core.py        núcleo: generate_text / generate_image (lo usa todo lo demás)
localai/server.py      servidor web + API HTTP (puerto 8777)
localai/mcp_server.py  servidor MCP (stdio)
localai/cli.py         CLI
localai/voice.py       voz: clonar, locutar, transcribir y montar en vídeo (Voicebox)
localai/sfx.py         efectos de sonido (Openverse, earshot) y medición
localai/doctor.py      diagnóstico (`localai doctor`)
REFERENCE.md           guía para usarlo desde otros repositorios
web/index.html         chat
bin/                   instalar + lanzadores (localai, localai-web, localai-mcp)
outputs/               imágenes generadas (ignorado por git)
```

## Notas y solución de problemas

- **Memoria (8 GB)**: antes de generar una imagen se liberan de memoria los modelos de texto, y
  un bloqueo (`~/.local/share/local-ai-studio/gpu.lock`) impide que se generen dos imágenes a la vez desde la web, el
  MCP o la CLI. Cierra el navegador y otras aplicaciones pesadas para ir más rápido.
- **«model requires X GiB but only Y GiB are available»**: el modelo no cabe en memoria. Usa uno
  más pequeño o cierra aplicaciones.
- **Las herramientas MCP no aparecen o «connection timed out»**: ejecuta `localai doctor`. Si marca
  `✗ mcp`, repite `bin/instalar`; si marca `✓`, abre una sesión nueva. El fallo original era que el
  entorno estaba en `.venv/`, dentro del Escritorio, e iCloud había retirado archivos del disco: Python
  se quedaba esperando al importar. Esa `.venv/` ya no se usa y se puede borrar.
- **Variables de entorno**: `LOCALAI_PORT` (puerto), `LOCALAI_OUTPUT_DIR` (carpeta de imágenes),
  `OLLAMA_URL` (otra instancia de Ollama).
- **Instalación desde cero**: `brew install ollama uv`, `uv tool install mflux`,
  `ollama pull gemma4:e2b-it-qat`, `ollama pull qwen3.5:4b`, y `bin/instalar` en esta carpeta.
- Se ejecuta con `python -m` desde `bin/`, sin instalación editable: en carpetas sincronizadas
  con iCloud, macOS marca los `.pth` como ocultos y Python 3.13 los ignora. La dependencia `mcp`
  está fijada a `<2` porque la versión 2 cambió la API.
