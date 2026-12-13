"""Diagnóstico: qué funciona y qué no, sin arrancar ni descargar nada.

    localai doctor          informe legible; sale con código 1 si falla lo esencial
    localai doctor --json   lo mismo para agentes
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx

from . import core, voice

INSTALLED_APP = Path.home() / ".local/share/local-ai-studio/app"
MCP_COMMAND = Path.home() / ".local/bin/localai-mcp"


def _mcp(limit: float = 25) -> tuple[bool, str]:
    """Arranca el servidor MCP instalado, lo saluda y cuenta sus herramientas."""
    if not MCP_COMMAND.exists():
        return False, "sin instalar: ejecuta bin/instalar en el repo local-ai-studio"
    start = time.time()
    p = subprocess.Popen([str(MCP_COMMAND)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, cwd="/")
    timer = threading.Timer(limit, p.kill)
    timer.start()
    try:
        for msg in (
            {"id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-06-18", "capabilities": {},
                "clientInfo": {"name": "doctor", "version": "1"}}},
            {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/list"},
        ):
            p.stdin.write(json.dumps({"jsonrpc": "2.0", **msg}) + "\n")
            p.stdin.flush()
        for line in p.stdout:
            data = json.loads(line)
            if data.get("id") == 2:
                n = len(data["result"]["tools"])
                return True, f"{n} herramientas, responde en {time.time() - start:.1f} s"
        return False, f"no respondió en {limit:.0f} s (Claude Code corta a los 30 s)"
    except (OSError, ValueError, KeyError) as e:
        return False, f"error: {e}"
    finally:
        timer.cancel()
        p.kill()
        p.wait()


def _app() -> tuple[bool, str]:
    """Compara la copia instalada con el repo solo por fecha y tamaño: no lee archivos de iCloud."""
    repo = Path(os.environ.get("LOCALAI_REPO", core.ROOT))
    sig = lambda p: (int(p.stat().st_mtime), p.stat().st_size) if p.exists() else None  # noqa: E731
    sources = [*repo.glob("localai/*.py"), repo / "web/index.html", repo / "REFERENCE.md"]
    old = [s.name for s in sources if sig(s) != sig(INSTALLED_APP / s.relative_to(repo))]
    if old:
        return False, f"desactualizado ({', '.join(old)}): ejecuta {repo}/bin/instalar"
    return True, str(INSTALLED_APP)


def _ollama() -> tuple[bool, str]:
    try:
        models = httpx.get(f"{core.OLLAMA_URL}/api/tags", timeout=3).json().get("models", [])
        return bool(models), ", ".join(m["name"] for m in models) or "sin modelos: ollama pull qwen3.5:4b"
    except httpx.HTTPError:
        ok = bool(shutil.which("ollama"))
        return ok, "apagado, se arranca solo al usarlo" if ok else "falta: brew install ollama"


def _voicebox() -> tuple[bool, str]:
    if voice.health() is not None:
        return True, "en marcha"
    ok = voice.VOICEBOX_APP.exists()
    return ok, "cerrado, se abre solo al usarlo" if ok else "falta: https://voicebox.sh"


def _binary(name: str, install: str) -> tuple[bool, str]:
    path = shutil.which(name)
    return bool(path), path or f"falta: {install}"


def check() -> dict[str, dict]:
    results = {
        "mcp": _mcp(),
        "codigo": _app(),
        "texto": _ollama(),
        "imagen": _binary(core.IMAGE_MODELS[core.DEFAULT_IMAGE_MODEL].command, "uv tool install mflux"),
        "voz": _voicebox(),
        "efectos": _binary("earshot", 'uv tool install "earshot[mcp] @ git+https://github.com/Leonxlnx/earshot"'),
        "video": _binary("ffmpeg", "brew install ffmpeg"),
    }
    return {k: {"ok": ok, "detalle": detail} for k, (ok, detail) in results.items()}


def main(as_json: bool = False) -> int:
    results = check()
    if as_json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        for name, r in results.items():
            print(f"{'✓' if r['ok'] else '✗'} {name:8} {r['detalle']}")
    sys.stdout.flush()
    return 0 if all(r["ok"] for r in results.values()) else 1
