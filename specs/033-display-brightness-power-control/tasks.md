# Tasks — Spec 033: Control Nativo de Brillo y Apagado de Pantallas

- **Flujo:** `/sdd-lite` (`sdd-developer` -> Grill-Me de Intención -> `sdd-qa`)
- **Plan de diseño:** [plan.md](plan.md)

## Tareas de Implementación (`sdd-developer`)

- [x] **T1 — Crear módulo `src/akai_brain/.agents/skills/akai-os-control/scripts/display_control.py`**
  - [x] Implementar utilidades puras de normalización/escalado (`clamp_percentage`, `raw_to_percent`, `percent_to_raw`), ordenamiento de monitores (`sort_monitors_primary_first`: primario = 1, secundarios por `(left, top)`), y selección de objetivos (`select_target_monitors`).
  - [x] Implementar enumeración y control DDC/CI vía Win32 (`user32.EnumDisplayMonitors`, `GetMonitorInfoW`, `dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR`, `GetPhysicalMonitorsFromHMONITOR`, `GetMonitorBrightness`, `SetMonitorBrightness`, `DestroyPhysicalMonitors` en `finally`).
  - [x] Implementar fallback WMI silencioso (`CREATE_NO_WINDOW`, `stdin=DEVNULL`, `timeout=4s`) cuando ningún monitor responda a DDC/CI, y acciones `--action list|get|set|adjust` con soporte de `status: "ok" | "partial" | "unsupported" | "error"`.
  - [x] Implementar `--action power-off` con retardo acotado `[0.0, 10.0]` (`1.5s` por defecto), `--dry-run`, y subproceso desacoplado (`CREATE_NO_WINDOW | DETACHED_PROCESS`, `SendMessageTimeoutW` con `SC_MONITORPOWER = 2`).
  - [x] Validar regla de modularidad (`<= 450` líneas totales y toda función `<= 80` líneas).

- [x] **T2 — Actualizar documentación de la Skill y del Cerebro**
  - [x] Añadir sección `## 3. Control de Pantallas y Brillo` en `src/akai_brain/.agents/skills/akai-os-control/SKILL.md` con ejemplos exactos de comandos, manejo de éxito parcial y contrato JSON de 4 campos de Akai (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`).
  - [x] Actualizar la línea `akai-os-control` en `src/akai_brain/AGENTS.md` para reflejar el soporte de brillo y apagado de pantallas.

- [x] **T3 — Crear suite unitaria `tests/test_display_control.py` (`unittest` stdlib)**
  - [x] Añadir pruebas deterministas de clamping/escalado, ordenamiento de monitores, selección/errores de objetivo, `set`/`adjust` con éxito parcial multi-monitor, fallback WMI, estado `unsupported`, `power-off --dry-run`/Popen mockeado y contrato JSON de `main()`.

- [x] **T4 — Verificación previa del Developer**
  - [x] Ejecutar `./.venv/Scripts/python.exe -B tools/qa_baseline.py --check-compile --check-unit --check-modularity` confirmando `PASS` y `0` advertencias nuevas de modularidad.
  - [x] Confirmar que `src/backend/core.py`, `src/backend/tray_manager.py` y `requirements.txt` permanecen sin cambios.
