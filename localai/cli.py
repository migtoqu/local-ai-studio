"""CLI para scripts y agentes sin MCP.

    bin/localai text "Resume esto..." [--model qwen3.5:4b] [--system "..."] [--think]
    bin/localai image "a grey andalusian horse..." [--width 768 --height 512 --seed 7]
    bin/localai models
    bin/localai voices
    bin/localai clone "Mi voz" grabacion.m4a [--text "lo que digo"] [--start 3 --duration 15]
    bin/localai speak "Hola, bienvenidos" --voice "Mi voz" [--out locucion.wav]
    bin/localai transcribe video.mp4 [--format srt] > subtitulos.srt
    bin/localai dub video.mp4 locucion.wav [--keep-original 0.15] [--out final.mp4]
    bin/localai sfx-search "whoosh" [--limit 8] [--download]      # Openverse, con licencia
    bin/localai sfx-make "a soft whoosh" [--dur 1.5] [--n 3]       # earshot, sintetizado
    bin/localai sfx-mix video.mp4 whoosh.wav@2.4 click.wav@5.1:0.7 [--out final.mp4]
    bin/localai analyze video.mp4                                  # LUFS, pico, silencios
    bin/localai doctor                                             # qué funciona y qué no

Desde otros repositorios el comando es `localai` a secas (lo instala bin/instalar).

`text` imprime solo la respuesta; `image` imprime solo la ruta del PNG,
así que la salida se puede encadenar directamente.
"""

from __future__ import annotations

import argparse
import json
import sys

from . import core, doctor, sfx, voice


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="localai", description="Modelos locales de texto e imagen")
    sub = p.add_subparsers(dest="cmd", required=True)

    t = sub.add_parser("text", help="Genera texto con Ollama")
    t.add_argument("prompt", help="Prompt; usa '-' para leer de stdin")
    t.add_argument("--model")
    t.add_argument("--system")
    t.add_argument("--think", action="store_true")
    t.add_argument("--temperature", type=float)
    t.add_argument("--max-tokens", type=int)

    i = sub.add_parser("image", help="Genera una imagen con mflux")
    i.add_argument("prompt")
    i.add_argument("--model", default=core.DEFAULT_IMAGE_MODEL, choices=list(core.IMAGE_MODELS))
    i.add_argument("--width", type=int, default=768)
    i.add_argument("--height", type=int, default=512)
    i.add_argument("--steps", type=int)
    i.add_argument("--seed", type=int)

    sub.add_parser("models", help="Lista modelos disponibles (JSON)")

    sub.add_parser("voices", help="Lista las voces de Voicebox (JSON)")

    c = sub.add_parser("clone", help="Clona una voz desde un audio o vídeo (Voicebox)")
    c.add_argument("name")
    c.add_argument("audio")
    c.add_argument("--text", help="Transcripción literal del audio (si no, Whisper)")
    c.add_argument("--language", default="es")
    c.add_argument("--description")
    c.add_argument("--start", type=float, default=0.0)
    c.add_argument("--duration", type=float)

    s = sub.add_parser("speak", help="Genera una locución con una voz (Voicebox)")
    s.add_argument("text", help="Texto; usa '-' para leer de stdin")
    s.add_argument("--voice", required=True)
    s.add_argument("--language", default="es")
    s.add_argument("--engine")
    s.add_argument("--size", dest="model_size")
    s.add_argument("--seed", type=int)
    s.add_argument("--instruct")
    s.add_argument("--out")

    tr = sub.add_parser("transcribe", help="Transcribe audio/vídeo (Whisper en Voicebox)")
    tr.add_argument("audio")
    tr.add_argument("--language", default="es")
    tr.add_argument("--format", default="json", choices=["json", "txt", "srt", "vtt"])

    d = sub.add_parser("dub", help="Pone una locución como audio de un vídeo (ffmpeg)")
    d.add_argument("video")
    d.add_argument("audio")
    d.add_argument("--out")
    d.add_argument("--keep-original", type=float, default=0.0)
    d.add_argument("--delay", type=float, default=0.0)

    ss = sub.add_parser("sfx-search", help="Busca efectos reales en Openverse (JSON con licencias)")
    ss.add_argument("query")
    ss.add_argument("--limit", type=int, default=8)
    ss.add_argument("--max-seconds", type=float, default=10.0)
    ss.add_argument("--download", action="store_true", help="Descarga el primero a WAV")

    sm = sub.add_parser("sfx-make", help="Sintetiza un efecto con earshot")
    sm.add_argument("request", help='En inglés: "a soft whoosh"')
    sm.add_argument("--dur", type=float)
    sm.add_argument("--n", type=int, default=1, help="Número de variaciones")
    sm.add_argument("--out")

    mx = sub.add_parser("sfx-mix", help="Coloca efectos en un vídeo: archivo@segundo[:volumen]")
    mx.add_argument("video")
    mx.add_argument("cues", nargs="+")
    mx.add_argument("--out")
    mx.add_argument("--keep-original", type=float, default=1.0)
    mx.add_argument("--lead", type=float, default=0.0,
                    help="Segundos que el sonido se adelanta a la imagen (0.05 golpes; 0.5 J-cut)")

    an = sub.add_parser("analyze", help="Mide LUFS, pico y silencios de un audio o vídeo")
    an.add_argument("path")

    dr = sub.add_parser("doctor", help="Comprueba el MCP y cada motor, sin arrancar nada")
    dr.add_argument("--json", action="store_true")

    a = p.parse_args(argv)
    if a.cmd == "doctor":
        return doctor.main(a.json)
    try:
        if a.cmd == "text":
            prompt = sys.stdin.read() if a.prompt == "-" else a.prompt
            print(core.generate_text(prompt, a.model, a.system, a.think, a.temperature, a.max_tokens))
        elif a.cmd == "image":
            print(core.generate_image(a.prompt, a.model, a.width, a.height, a.steps, a.seed))
        elif a.cmd == "voices":
            print(json.dumps(voice.list_voices(), indent=2, ensure_ascii=False))
        elif a.cmd == "clone":
            print(json.dumps(voice.clone_voice(a.name, a.audio, a.text, a.language, a.description,
                                               a.start, a.duration), indent=2, ensure_ascii=False))
        elif a.cmd == "speak":
            text = sys.stdin.read() if a.text == "-" else a.text
            print(voice.speak(text, a.voice, a.language, a.engine, a.model_size, a.seed,
                              a.instruct, a.out))
        elif a.cmd == "transcribe":
            print(voice.transcribe(a.audio, a.language, a.format))
        elif a.cmd == "dub":
            print(voice.voice_over_video(a.video, a.audio, a.out, a.keep_original, a.delay))
        elif a.cmd == "sfx-search":
            res = sfx.search(a.query, a.limit, a.max_seconds)
            if a.download and res:
                res[0]["file"] = sfx.fetch(res[0]["url"], res[0]["title"], trim=a.max_seconds)
            print(json.dumps(res, indent=2, ensure_ascii=False))
        elif a.cmd == "sfx-make":
            r = sfx.make(a.request, a.out, a.dur, a.n)
            print(r["report"])
        elif a.cmd == "sfx-mix":
            cues = []
            for c in a.cues:
                f, _, rest = c.partition("@")
                at, _, vol = rest.partition(":")
                cues.append({"file": f, "at": float(at or 0), "volume": float(vol or 1)})
            print(sfx.mix_into_video(a.video, cues, a.out, a.keep_original, a.lead))
        elif a.cmd == "analyze":
            print(json.dumps(sfx.analyze(a.path), indent=2, ensure_ascii=False))
        else:
            print(json.dumps({
                "text": core.list_text_models(),
                "image": list(core.IMAGE_MODELS),
            }, indent=2))
    except (core.LocalAIError, RuntimeError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
