# Tareas de Implementación: Spec 017 — Screen View Skill & UI Formatting Guardrails

## Fase 1: Implementación de la Skill `akai-screen-view`
- [x] **T1.1:** Desarrollar `capture_screen.py` con soporte para multi-monitor virtual Win32 GDI y flag `--active-window`.
- [x] **T1.2:** Implementar gestión estricta de DPI Awareness V2 y liberación de GDI handles en bloques `finally`.
- [x] **T1.3:** Redactar `SKILL.md` con el protocolo de 3 fases (Captura -> Inspección -> Auto-limpieza).

## Fase 2: Directivas de Formato y Catálogo de Skills en `AGENTS.md`
- [x] **T2.1:** Añadir las directivas de compatibilidad de Markdown (prohibición de tablas y LaTeX) en `src/akai_brain/AGENTS.md`.
- [x] **T2.2:** Registrar formalmente la 4ª skill oficial (`akai-screen-view`) en el catálogo de habilidades de `AGENTS.md`.

## Fase 3: Verificación Técnica y Auditoría
- [x] **T3.1:** Verificar ejecución de captura completa del escritorio virtual (2560x3120).
- [x] **T3.2:** Verificar ejecución con flag `--active-window` para recorte de ventana activa.
- [x] **T3.3:** Validar auto-limpieza defensiva del archivo temporal en `%TEMP%`.
