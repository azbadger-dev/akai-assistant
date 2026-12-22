# Checklist de Implementación — Spec 034: Fast-Path de Control de Pantallas, Brillo y Paso de Rutina `display`

## Bloque 1 — Módulo Puro de Pantallas Fast-Path
- [x] Crear `src/backend/fastpath_display.py` (`<= 450` líneas, funciones `<= 50` líneas, 0 imports PyWebView/UI/Mutex):
  - [x] Helper `_load_display_control_module(repo_root)` cacheado apuntando a `src/akai_brain/.agents/skills/akai-os-control/scripts/display_control.py`.
  - [x] `DisplayIntent`, parser numérico/presets en español (`0..100`, `mínimo`/`mitad`/`máximo`), selectores de monitor (`all` por defecto, `principal`/`secundario`/`tercero`/`cuarto`/`monitor N`/`todos`).
  - [x] `parse_display_intent(clean, lighting_aliases)` con guardas estrictas anti-colisión (`lighting` + alias, `shutdown`, `volumen`, negaciones, temporizadores, `silencio`, preguntas abiertas).
  - [x] `evaluate_display_command(...)` para `set`, `adjust` (`±20%` por defecto), `get` y `power-off` (hilo daemon `delay=1.5s` sin confirmación).
  - [x] `execute_display_routine_step(...)` para ejecución determinista y tolerante a fallos desde `RoutineExecutor`.

## Bloque 2 — Router, Configuración Modular, Rutinas y Blueprint
- [x] Editar `src/backend/fast_path_router.py` (respetando cap `1920` L):
  - [x] Integrar bloque 2.5 de evaluación `"display"` en `evaluate_and_execute()` pasando alias de iluminación reales.
  - [x] Integrar detección autónoma y resolución de `clarify_power_off` (`"las pantallas"`, `"los monitores"`, etc.) en `resolve_clarification()`.
  - [x] Habilitar `clarify_power_off` cuando `display` esté activo aunque `lighting` esté en pausa si corresponde sin romper tests existentes.
- [x] Editar `src/backend/fastpath_config.py` (manteniendo `< 700` L y funciones `<= 120` L):
  - [x] Añadir `"display"` a `FASTPATH_MODULES` manteniendo `REQUIRED_V1_MODULES` retrocompatible en `validate_fastpath_config`.
  - [x] Añadir `"display"` a `ALLOWED_STEP_TYPES` y extraer `_validate_display_step` llamada desde `validate_routine_steps`.
- [x] Editar `src/backend/routine_executor.py` para ejecutar pasos `type == "display"` vía `execute_display_routine_step`.
- [x] Editar `src/backend/routine_catalog.py` para validar salud y etiquetar pasos `"display"` (`"Brillo ..."` / `"Apagar pantallas"`).
- [x] Editar `src/backend/core.py` (+2 líneas exactas en `get_fastpath_state`) para incluir `"display": True` en los fallbacks.
- [x] Editar `blueprints/fast_path_config.blueprint.json` (+1 línea `"display": true` en `enabled_modules`).

## Bloque 3 — Frontend Pág. 3, Consola Rutinas y Skill
- [x] Editar `src/frontend/index.html` para agregar `#btn-fp-display` (`data-module="display"`) en `#fastpath-domains-row-2` con icono SVG limpio `11×11`.
- [x] Editar `src/frontend/app.js` para registrar `display` en `fastPathEnabledModules`, `FASTPATH_MODULE_LABELS` y `anyRow2`.
- [x] Editar `src/frontend/expanded.js` para registrar `display: 'Pantalla'` en `STEP_TYPE_LABELS`.
- [x] Actualizar `src/akai_brain/.agents/skills/akai-fastpath-manager/SKILL.md` documentando dominio `"display"` y el 6.º tipo de paso `"display"` con ejemplos JSON.

## Bloque 4 — Pruebas Unitarias y Compilación
- [x] Crear `tests/test_fastpath_display.py` cubriendo parsing, desambiguación, router, aclaración `clarify_power_off`, fallos/parcialidad, retrocompatibilidad v1 y pasos `"display"` en `RoutineExecutor` / `routine_catalog`.
- [x] Ejecutar `./.venv/Scripts/python.exe -B -m unittest tests.test_fastpath_display -v` y `./.venv/Scripts/python.exe -B tools/qa_baseline.py --all --strict-tray --strict-reqs`.
