# CLAUDE.md — Instrucciones del Estudio Documental HyperFrames + GSAP

Lee y cumple estrictamente todas las reglas permanentes definidas en **`AGENTS.md`** y en las skills instaladas en **`.agents/skills/`** (`.claude/skills/`):

- **Estándar Visual:** `1920x1080` (16:9) a `60fps` (escalable a 4K), estética documental estilo Vox / Johnny Harris / MagnatesMedia. **Prohibido dejar pantallas estáticas por más de 3 segundos.**
- **Skills Obligatorias:** Leer `.agents/skills/hyperframes/SKILL.md`, `references/format.md`, `references/motion.md` y `.agents/skills/media-use/SKILL.md` antes de escribir escenas.
- **Sincronización Exacta:** Ejecutar `npm run voice` y `npm run sync` y anclar cada animación GSAP a los tiempos exactos de `/assets/voiceover/timestamps.json`.
- **Diseño de Audio:** `narration.mp3` al `100%` (`data-volume="1"`), música ambiental al `12%` (`data-volume="0.12"`) con *auto-ducking* (`data-automation`) y SFX sutiles (`whoosh`, `pop`, `click`) en cada transición.
- **Arquitectura Modular:** Dividir videos largos (8–15 min) en escenas independientes de `20–30s` en `/src/scenes/` montadas en `index.html`.
