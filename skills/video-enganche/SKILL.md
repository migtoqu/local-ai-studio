---
name: video-enganche
description: Hacer vídeos cortos (reels, anuncios, promos) más profesionales y adictivos — sonido que se adelanta a la imagen (J-cut), whooshes y golpes sincronizados, gancho en 3 s y bucle abierto cuyo cierre/solución se da al final. Úsala al montar, revisar o mejorar un vídeo, o cuando pidan "que enganche más", "más profesional", "gancho", "retención" o "sonido de película".
---

# Vídeo que engancha

Herramientas del proyecto `local-ai-studio` (`bin/localai` o MCP `local-ai`): `sfx-search` (Openverse, real y con licencia), `sfx-make` (earshot, sintetizado, en inglés), `sfx-mix` (colocar en segundos exactos, con `--lead`), `analyze` (LUFS/pico/silencios).

## 1. El sonido entra antes que la imagen
- **J-cut**: el audio de la escena siguiente empieza 0.3–1 s antes de que se vea (`--lead 0.5`). Crea anticipación y suaviza el corte; el espectador "ya está dentro" cuando llega la imagen. El L-cut (audio que sobrevive al corte) sirve para sostener una emoción.
- **Golpes, whooshes, clics**: adelántalos 1–3 fotogramas (`--lead 0.04`–`0.08`) respecto al impacto visual; se perciben sincronizados y con más pegada. Ajusta según el ataque del sonido y mira el resultado: son valores de práctica habitual, no una regla fija.
- Whoosh en el corte: que termine justo en el cambio de plano, no que empiece ahí.

## 2. Estructura que retiene
1. **0–3 s gancho**: promesa concreta o contradicción ("Claude edita como pro pero el audio sale mal"). Sin logo ni presentación. Sonido desde el primer fotograma.
2. **Bucle abierto**: plantea una pregunta/problema que solo se cierra viendo el final ("3 herramientas", "el truco que usan las películas").
3. **Ritmo**: un cambio visual o sonoro cada 2–4 s; los efectos marcan cada cambio.
4. **Cierre/solución al final**: no la adelantes; entrega el payoff en los últimos segundos y deja una llamada a la acción corta. Si prometes N cosas, enséñalas todas.
5. **Mini-ganchos** a mitad ("pero lo mejor es el nº 3") si pasa de ~20 s.

## 3. Mezcla profesional
- Voz ≈ -14 LUFS; efectos 6–12 dB por debajo de la voz; pico < -1 dBFS. Comprueba con `analyze`.
- Capas: ambiente sutil + efectos puntuales + música baja. Silencio breve antes del golpe fuerte da más impacto.
- Revisa y conserva licencia y autoría de cada sonido de Openverse (`by` obliga a atribuir).

## Flujo
1. Define gancho, bucle y solución en una frase cada uno.
2. Lista de cues (qué suena y en qué segundo) siguiendo los cortes.
3. `sfx-search` primero; si no hay buena grabación, `sfx-make`.
4. `sfx-mix ... --lead` y `analyze`; revisa y reajusta.
