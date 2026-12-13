# Local AI Studio: referencia para agentes

Qué puede hacer este estudio y cómo llamarlo **desde cualquier repositorio** de este Mac. Todo corre en
local, gratis y sin claves; solo la búsqueda de sonidos (Openverse) sale a internet.

## Cómo se llama

| Vía | Cuándo | Cómo |
|---|---|---|
| **MCP `local-ai`** | Primera opción en Claude Code | Herramientas `mcp__local-ai__local_*` |
| **CLI `localai`** | Scripts, o si el MCP no está conectado | `localai <orden>` en la terminal |
| API HTTP | Páginas o apps locales | `localai-web` y `http://127.0.0.1:8777` |

La CLI no depende del MCP: **si el MCP falla, usa la CLI y sigue con la tarea.** Si el comando no está en
el PATH, llámalo por su ruta: `~/.local/bin/localai`.

## Qué puede hacer

| Necesito… | MCP | CLI |
|---|---|---|
| Texto con un LLM local | `local_generate_text` | `localai text "…" [--model M] [--system "…"] [--think] [--max-tokens N]` |
| Una imagen | `local_generate_image` | `localai image "prompt en inglés" --width 768 --height 512 [--seed 7]` |
| Ver los modelos | `local_list_models` | `localai models` |
| Ver las voces | `local_list_voices` | `localai voices` |
| Una locución (WAV) | `local_speak` | `localai speak "…" --voice "Mi voz" --out /ruta/voz.wav [--seed 7]` |
| Clonar una voz | `local_clone_voice` | `localai clone "Nombre" audio.m4a [--start 3 --duration 15]` |
| Transcribir audio o vídeo | `local_transcribe` | `localai transcribe video.mp4` |
| Poner la locución a un vídeo | `local_voice_over_video` | `localai dub video.mp4 voz.wav [--keep-original 0.15] [--delay 0.5] [--out final.mp4]` |
| Buscar un sonido real | `local_sfx_search` | `localai sfx-search "whoosh" [--download]` |
| Descargar un sonido encontrado | `local_sfx_fetch` | (con `--download`, el primero) |
| Sintetizar un sonido | `local_sfx_make` | `localai sfx-make "a soft whoosh" [--dur 1.5] [--n 3] [--out /ruta/s.wav]` |
| Colocar sonidos en un vídeo | `local_sfx_mix_video` | `localai sfx-mix video.mp4 whoosh.wav@2.4 clic.wav@5.1:0.7 [--lead 0.05] [--out final.mp4]` |
| Medir LUFS, pico y silencios | `local_audio_analyze` | `localai analyze video.mp4` |
| Saber qué funciona | — | `localai doctor [--json]` |

`localai <orden> --help` da todas las opciones. `text`, `image`, `speak`, `dub` y `sfx-mix` imprimen solo
el resultado o su ruta, así que se encadenan: `cp "$(localai image '…')" public/img/hero.png`.

**No hace**: vídeo generativo, música, edición de imágenes ni subtítulos SRT (Voicebox 0.7.2 solo
devuelve el texto).

## Reglas

1. **Un trabajo pesado a la vez** (imagen o voz): el Mac tiene 8 GB. Un bloqueo los pone en cola, así que
   lanzarlos en paralelo no acelera nada.
2. **Cuenta con la espera.** Una imagen de 768×512 tarda 4-5 min y una frase de voz ~80 s o más. Desde la
   terminal, en segundo plano o con un límite de 10 min o más.
3. **Rutas absolutas** en el MCP. En la CLI las relativas parten de la carpeta actual.
4. **Las salidas van a `outputs/` de local-ai-studio** (`outputs/`, `outputs/voz/`, `outputs/sfx/`) si no
   indicas otra. Copia al proyecto lo que uses, y las imágenes de una web conviértelas a WebP o AVIF.
5. **Idioma**: prompts de imagen y de sonido en inglés; locuciones en español por defecto. Escribe los
   números y las siglas como se pronuncian.
6. **Voz**: «Mi voz» es la del dueño de este Mac. Clona otras solo con permiso de la persona.
7. **Licencias**: guarda la autoría y la licencia que devuelve `sfx-search`; con `by` hay que atribuir.
8. `analyze` necesita al menos 0,4 s de audio: en sonidos más cortos da −70 LUFS; fíate del pico.
9. Ollama y Voicebox se abren solos si están cerrados.

## Si algo falla

```bash
~/.local/bin/localai doctor
```

Comprueba el MCP y cada motor, y dice cómo arreglar lo que falte.

- **El MCP no conecta**: si `doctor` marca `✓ mcp`, abre una sesión nueva de Claude Code; mientras, usa la
  CLI. Si marca `✗`, reinstala con la orden de abajo.
- **Falta el comando o el código está desactualizado**:

```bash
~/Desktop/Repositorios/local-ai-studio/bin/instalar
```

- **Dar de alta el MCP** (una vez por Mac, vale para todos los repositorios):

```bash
claude mcp add -s user local-ai -- ~/.local/bin/localai-mcp
```
