# AGENTS.md — Constitución Permanente del Estudio de Producción Documental (HyperFrames + GSAP)

Estas instrucciones son **obligatorias y permanentes** para cualquier agente de IA (Claude Code, Cursor, Codex, Arena, etc.) que diseñe, programe, edite o renderice videos dentro de este repositorio.

---

## 1. Estándar Visual Obligatorio (16:9 · 1080p/4K a 60fps)
- **Formato maestro:** Todos los videos deben diseñarse en formato **horizontal 16:9 (`1920x1080` a `60fps`)**, listos para escalarse limpiamente a **4K (`3840x2160` a `60fps`)** mediante `--resolution 4k -f 60`.
- **Dirección de arte documental moderna:** Estética inspirada en **Vox**, **Johnny Harris** y **MagnatesMedia**:
  - Fondos con profundidad editorial (grillas cartográficas sutiles, viñetas suaves, degradados oscuros o papel documental texturizado, nunca colores planos sin intención).
  - Visualización de datos real: mapas con rutas animadas, gráficos de barras comparativos, líneas de tiempo, tarjetas de evidencia y contadores numéricos dinámicos.
  - Tipografía cinética de alto contraste respetando estrictamente las cajas seguras (**90% action-safe** y **80% title-safe**).
- **Regla de movimiento continuo (Regla de los 3 segundos):** **Está estrictamente prohibido dejar pantallas estáticas por más de 3 segundos.** Toda toma debe mantener vida visual constante mediante *camera drift* 2.5D (`scale` / `x` / `y` suaves en GSAP), micro-animaciones de datos, resaltados progresivos, trazado de líneas o transiciones editoriales antes de cumplir 3 segundos.

---

## 2. Lectura Obligatoria de Agent Skills (Antes de Escribir Código)
Antes de programar o modificar cualquier escena, **es obligatorio leer las skills oficiales instaladas en `.agents/skills/`** (también disponibles en `.claude/skills/`):
1. `.agents/skills/hyperframes/SKILL.md` — Contrato estricto de renderizado determinista HTML → MP4.
2. `.agents/skills/hyperframes/references/format.md` y `references/motion.md` — Estructura de escenas `<template>`, curvas GSAP, cortes y *lanes*.
3. `.agents/skills/hyperframes-registry/SKILL.md` — Componentes y bloques reutilizables antes de programar efectos desde cero.
4. `.agents/skills/media-use/SKILL.md` y `references/mixing.md` — Mezcla de audio, *auto-ducking* (`data-automation`) y tratamiento de medios.

### Reglas técnicas inquebrantables de HyperFrames + GSAP:
- Cada escena construye un único `gsap.timeline({ paused: true })` y lo registra en `window.__timelines["<data-composition-id>"] = tl`.
- Usar siempre `tl.fromTo(...)` (nunca `tl.from(...)` suelto dentro de sub-composiciones) y animar propiedades de composición GPU (`x`, `y`, `scale`, `scaleX`, `scaleY`, `rotation`, `opacity`), nunca `left`/`top`/`width`/`height`.
- Prohibido usar `Date.now()`, `Math.random()` sin semilla, `setInterval`/`setTimeout`, `repeat: -1` o peticiones de red externas; todo fotograma debe ser una función determinista del tiempo del timeline (`tl.seek(t)`).
- Ejecutar siempre `npm run lint` (`npx hyperframes lint`) tras cada edición y corregir cualquier error o advertencia (`0 errors, 0 warnings`).

---

## 3. Sincronización Estricta con Voiceover (`timestamps.json`)
- Flujo obligatorio al crear o actualizar un guion en `guion.txt`:
  1. `npm run voice` → Genera `/assets/voiceover/narration.mp3` (ElevenLabs principal o `edge-tts` de respaldo).
  2. `npm run sync` → Genera `/assets/voiceover/subtitles.srt` y `/assets/voiceover/timestamps.json`.
- **Prohibido adivinar tiempos a ojo:** Antes de animar cualquier escena, lee `/assets/voiceover/timestamps.json` (`words`, `segments` y el mapa `keywords`).
- Cada entrada de título cinético, incremento de contador numérico, despliegue de barra estadística, zoom en mapa o tarjeta documental debe dispararse en el **segundo exacto (`start`)** en que el narrador pronuncia la palabra o cifra clave correspondiente (restando el `data-start` de la escena cuando trabajes en tiempos locales de una sub-composición).

---

## 4. Diseño Sonoro Profesional y Auto-Ducking
Toda composición maestra (`index.html`) debe incluir las tres capas de audio documentales:
1. **Voz en Off Protagonista (100% volumen):**
   - Montar `/assets/voiceover/narration.mp3` con `id="voiceover"`, `data-volume="1"` (`100%`), en su propio carril (`data-track-index`).
2. **Música Ambiental de Fondo (12% volumen base + Auto-Ducking):**
   - Montar la pista musical de `/assets/music/...` con `data-volume="0.12"` (12% base) y aplicar ***auto-ducking*** mediante `data-automation` para reducir sutilmente la música mientras habla el narrador y permitir que respire en las pausas dramáticas:
     ```html
     <audio
       id="bgm"
       class="clip"
       src="assets/music/ambient_bed.mp3"
       data-start="0"
       data-duration="20"
       data-track-index="2"
       data-volume="0.12"
       data-fade-in="0.6"
       data-fade-out="1.2"
       data-automation='{"version":1,"lanes":[{"target":"volume","points":[{"t":0,"v":0.16},{"t":0.1,"v":0.09},{"t":3.96,"v":0.09},{"t":4.15,"v":0.18},{"t":4.55,"v":0.18},{"t":4.65,"v":0.09}]}]}'
     ></audio>
     ```
3. **Efectos de Sonido Sutiles (SFX en cada transición):**
   - Acompañar cada transición visual, aparición de tarjeta, trazado de mapa o impacto numérico con efectos sutiles desde `/assets/music/` (`sfx_whoosh.mp3`, `sfx_pop.mp3`, `sfx_click.mp3`) a volumen moderado (`data-volume="0.22"` a `0.35`), cada `<audio>` con un `id` único.

---

## 5. Arquitectura Modular para Videos Largos (8 a 15 Minutos)
- **División obligatoria en micro-escenas de 20 a 30 segundos:** Nunca programes un documental completo dentro de un único archivo HTML gigante.
- Divide todo video largo (8 a 15 minutos) en escenas modulares independientes de **20 a 30 segundos** dentro de `/src/scenes/`:
  - Ejemplo: `/src/scenes/scene-01-hook.html` (`0s–24s`), `/src/scenes/scene-02-mapa.html` (`24s–52s`), `/src/scenes/scene-03-datos.html` (`52s–78s`), etc.
- **Composición maestra ligera (`index.html`):** `index.html` únicamente declara variables globales, monta secuencialmente los hosts `<div class="clip" data-composition-src="src/scenes/scene-XX.html" ...>` en el mismo `data-track-index` y gestiona las pistas globales de audio (`narration.mp3`, música con *auto-ducking* y SFX). Esto evita saturar la memoria RAM de Chromium/FFmpeg durante renderizados largos en 1080p60 o 4K60.

---

## 6. Estructura Oficial de Directorios y Comandos Rápidos
- `/src/scenes` → Escenas modulares codificadas (`20s–30s` cada una, dentro de `<template>`).
- `/assets/voiceover` → `narration.mp3`, `subtitles.srt` y `timestamps.json`.
- `/assets/music` → Música ambiental de fondo y efectos SFX (`whoosh`, `pop`, `click`).
- `/assets/media` → Imágenes, mapas vectoriales, capturas o clips de apoyo.
- `/scripts` → `generate-voice.py`, `sync-subtitles.py` y utilidades de automatización.
- `/output` → Entregables finales renderizados en MP4.

### Flujo de comandos estándar:
1. `npm run voice` → Genera `/assets/voiceover/narration.mp3` desde `guion.txt`.
2. `npm run sync` → Genera `/assets/voiceover/subtitles.srt` y `/assets/voiceover/timestamps.json`.
3. `npm run lint` → Verifica el contrato HyperFrames (`0 errors, 0 warnings`).
4. `npm run render` (o `npm run render:1080p` / `npm run render:4k`) → Renderiza el MP4 final a `60fps` en `/output/`.
