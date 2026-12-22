# Hotfix HF-023: Alinear Skills y Directivas del Cerebro de Akai (`src/akai_brain/`) con Spec 030 y MCP Actual

- **Estado:** VERIFICADO
- **Fecha:** 2026-12-11
- **Archivos Afectados:** `src/akai_brain/.agents/skills/akai-screen-view/SKILL.md`, `src/akai_brain/AGENTS.md`, `src/akai_brain/.agents/skills/akai-os-control/SKILL.md`, `src/backend/core.py` (comentarios internos)
- **Área:** Brain / Skills / Documentación Operativa

## 1. Síntoma o Requisito Express
Tras implementar la **Spec 030** (tablas GFM, LaTeX/KaTeX offline, callouts, checklists y bloques de código interactivos), se detectó en `docs/akai_ideas.md` (Idea #11) una contradicción directa en `src/akai_brain/.agents/skills/akai-screen-view/SKILL.md` (línea 53), donde seguía vigente la prohibición obsoleta *"sin tablas Markdown ni LaTeX"*. Además, se solicitó auditar todo el setup interno de Akai (`src/akai_brain/`), sus skills y el repositorio para corregir cualquier desajuste adicional respecto al comportamiento actual.

## 2. Causa Raíz & Intervención Quirúrgica
- **Causa Raíz:**
  1. `src/akai_brain/.agents/skills/akai-screen-view/SKILL.md` (línea 53) conservaba la restricción anterior a la Spec 030 (*"tarjetas Glassmorphism [1], [2], viñetas •, sin tablas Markdown ni LaTeX"*), generando conflicto con `src/akai_brain/AGENTS.md`.
  2. La auditoría completa de `src/akai_brain/` reveló además micro-desajustes en `src/akai_brain/AGENTS.md`: omisión de los delimitadores KaTeX `\(...\)`/`\[...\]` y citas estándar `>`, mención heredada a *"tarjetas Glassmorphism"* (reemplazada en Spec 029 por *Flat Matte Dark*), invocaciones de ejemplo con alias antiguos `tuya_*` en lugar de las herramientas principales `light_*` de `magichome_mcp/server.py`, y desfase en el color hex de `modo_normal` (`#FF7878` vs `#FF9696` en `lighting_scenes.json` / `blueprints/lighting_scenes.blueprint.json`).
- **Intervención:**
  1. Actualizada la línea 53 de `src/akai_brain/.agents/skills/akai-screen-view/SKILL.md` para habilitar explícitamente tablas GFM, bloques de código con lenguaje, callouts, listas/checklists, tarjetas numeradas y notación LaTeX/KaTeX en `modulo_izquierdo`, eliminando la prohibición obsoleta.
  2. Actualizado `src/akai_brain/AGENTS.md`: incluidas guías para `\(...\)`/`\[...\]` y citas estándar `>`, alineado el esquema de `modulo_izquierdo` y ejemplos con *Flat Matte Dark* (tarjetas numeradas), y unificados los ejemplos MCP (`light_set_power`, `light_save_scene`, `light_list_scenes`) y el color real `#FF9696` de `modo_normal`.
  3. Actualizado el estado de la Idea #11 en `docs/akai_ideas.md` a `Aplicada en Hotfix HF-023`.
  4. Limpiados los hallazgos menores en `src/akai_brain/.agents/skills/akai-os-control/SKILL.md` (línea 27: `"tarjetas Glassmorphism numeradas"` → `"tarjetas numeradas"`) y en comentarios/docstrings internos de `src/backend/core.py` (líneas 3571 y 3943). `src/backend/llm_client.py` (módulo legado sin importaciones desde Spec 007) se conserva intacto por seguridad.

## 3. Tareas Atómicas
- [x] T1: Auditar todo `src/akai_brain/`, skills (`.agents/skills/`), MCP (`magichome_mcp/`), `blueprints/` y referencias residuales del repositorio.
- [x] T2: Corregir `src/akai_brain/.agents/skills/akai-screen-view/SKILL.md` (línea 53) y alinear `src/akai_brain/AGENTS.md` con Spec 029/030 y el servidor MCP actual, marcando Idea #11 en `docs/akai_ideas.md`.
- [x] T3: Auditoría técnica (`tools/qa_baseline.py --all --strict-tray --strict-reqs`, `unittest`, chequeo de contradicciones, `logs/akai.log` y procesos).

## 4. Harness de Auditoría (QA Checklist)
- [x] `tools/qa_baseline.py --all --strict-tray --strict-reqs` = `PASS`.
- [x] `python -m unittest tests/test_markdown_parser.py` = `OK`.
- [x] `0` coincidencias contradictorias de `sin tablas` / `ni LaTeX` / `tuya_` en directivas activas de `src/akai_brain/`.
- [x] Cero excepciones o trazas nuevas en `logs/akai.log`.
- [x] Cero procesos zombi en segundo plano (`pythonw.exe` / `python.exe`).
- [x] Comprobación ejecutada y comandos de validación en Git Bash listos.
