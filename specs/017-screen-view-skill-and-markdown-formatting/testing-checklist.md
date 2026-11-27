# Planilla de Pruebas y QA: Spec 017 — Screen View Skill & UI Formatting Guardrails

## Casos de Prueba (QA Checklist)

- [x] **TC-01: Captura de Escritorio Virtual Completo (Multi-Monitor)**
  - **Procedimiento:** Ejecutar `python src/akai_brain/.agents/skills/akai-screen-view/scripts/capture_screen.py`.
  - **Resultado:** Retorna `status: ok`, `width: 2560`, `height: 3120`, `mode: virtual_screen`. Pasa.

- [x] **TC-02: Captura de Ventana Activa en Primer Plano**
  - **Procedimiento:** Ejecutar `python src/akai_brain/.agents/skills/akai-screen-view/scripts/capture_screen.py --active-window`.
  - **Resultado:** Retorna `status: ok`, con dimensiones de la ventana en foco y `mode: active_window`. Pasa.

- [x] **TC-03: Auto-Limpieza Previa y Posterior (Zero Clutter)**
  - **Procedimiento:** Verificar que `%TEMP%\akai_screen_capture.png` es eliminado automáticamente al llamar el comando de limpieza y que no persisten archivos temporales.
  - **Resultado:** Pasa.

- [x] **TC-04: Registro y Coherencia en `AGENTS.md`**
  - **Procedimiento:** Inspeccionar `src/akai_brain/AGENTS.md` para validar la existencia de las 4 skills oficiales y la directiva de compatibilidad markdown.
  - **Resultado:** Documentado correctamente. Pasa.

- [x] **TC-05: No-Regresión Zero-Bloatware**
  - **Procedimiento:** Medir recursos y tiempo de ejecución de la captura.
  - **Resultado:** Tiempo de captura < 150 ms, tamaño optimizado < 1 MB, 0 handles GDI filtrados. Pasa.
