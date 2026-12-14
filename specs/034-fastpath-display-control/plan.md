# Plan Técnico Determinista — Spec 034: Fast-Path de Control de Pantallas, Brillo y Paso de Rutina `display`

**Spec de Referencia:** [spec.md](file:///C:/Users/Admin/Workspace/personal-projects/A.K.A.I.%20%28Azbadger%E2%80%99s%20Kernel%20Automated%20Intelligence%29/specs/034-fastpath-display-control/spec.md)  
**Estrategia de Modularidad:** Toda la lógica pura nueva de parsing, desambiguación, formateo de voz y ejecución de rutinas de pantalla reside en el módulo nuevo `src/backend/fastpath_display.py` (`<= 450` líneas), reutilizando como única fuente de verdad el script `src/akai_brain/.agents/skills/akai-os-control/scripts/display_control.py` (Spec 033). Se mantiene estrictamente el techo anti-monolito en `fast_path_router.py` (`<= 1920` L), `core.py` (`<= 5020` L) y `fastpath_config.py` (`< 700` L / funciones `<= 120` L).

---

## 1. Contrato Exacto de Entrada / Salida de Datos

### A. Nuevo Módulo `src/backend/fastpath_display.py`
- **`DisplayIntent` (dataclass):**
  ```python
  @dataclass(frozen=True)
  class DisplayIntent:
      action: str              # "get" | "set" | "adjust" | "power-off"
      monitor: str = "all"     # "all" | "1" | "2" | ...
      value: Optional[int] = None   # 0..100 cuando action == "set"
      delta: Optional[int] = None   # -100..100 cuando action == "adjust" (default +-20)
  ```
- **`parse_display_intent(clean: str, lighting_aliases: Optional[Iterable[str]] = None) -> Optional[DisplayIntent]`**
  - **Entrada:** `clean` ya normalizado por `normalize_text()` (`minúsculas`, ASCII sin tildes, sin puntuación), opcionalmente alias de iluminación normalizados.
  - **Salida:** `DisplayIntent` si la frase pertenece inequívocamente al dominio de pantallas/brillo y supera todas las guardas anti-colisión (`RF-05`), o `None` en caso contrario.
- **`evaluate_display_command(clean: str, *, lighting_aliases: Optional[Iterable[str]] = None, display_backend: Any = None, repo_root: Optional[str] = None, async_power_off: bool = True, power_off_delay: float = 1.5) -> Optional[FastPathResult]`**
  - **Entrada:** texto normalizado + dependencias opcionales inyectables para testing (`display_backend` con `handle_list_or_get(action, target)`, `handle_set_or_adjust(action, target, value, delta)`, `handle_power_off(delay)`).
  - **Salida:** `None` si `parse_display_intent` retorna `None`; o `FastPathResult(voz=..., texto_orbe=..., espera_respuesta=False, action="display:<action>")`:
    - `power-off`: dispara en hilo daemon `handle_power_off(delay=power_off_delay)` (si `async_power_off=True`) o directo (`async_power_off=False`), retorna `voz="Listo, apagando las pantallas."`, `texto_orbe="Apagando pantallas"`, `action="display:power-off"`.
    - `set` / `adjust`: invoca `handle_set_or_adjust(action=intent.action, target=intent.monitor, value=intent.value, delta=intent.delta)`:
      - `status == "ok"` o `"partial"` (al menos 1 monitor en `updated`): confirma por voz natural y breve (`"Listo, brillo de las pantallas compatibles ajustado al XX%."` / `"Listo, brillo del monitor N ajustado al XX%."`).
      - `status == "unsupported"`: informa amablemente que la(s) pantalla(s) seleccionada(s) no soportan DDC/CI ni WMI.
      - `status == "error"`: si trae `available_monitors`, informa monitores disponibles; si hubo error de hardware, informa de forma concisa.
    - `get`: invoca `handle_list_or_get(action="get", target=intent.monitor)` y lee en voz natural el porcentaje de brillo de los monitores soportados.
- **`execute_display_routine_step(step: Dict[str, Any], *, display_backend: Any = None, repo_root: Optional[str] = None, async_power_off: bool = True) -> Tuple[bool, Optional[str]]`**
  - **Entrada:** `step` validado (`action`, `monitor="all"`, `value`, `delta`, `delay=1.5`).
  - **Salida:** `(True, None)` si `status in ("ok", "partial")` (o `power-off` lanzado con éxito), `(False, reason)` si `"unsupported"` / `"error"` / excepción.

### B. Esquema JSON v1 y Pasos de Rutina (`fastpath_config.py` & `blueprints/fast_path_config.blueprint.json`)
- **`FASTPATH_MODULES`:** `("apps", "datetime", "weather", "telemetry", "lighting", "display", "routines")`.
- **Retrocompatibilidad v1 (`validate_fastpath_config`):** `REQUIRED_V1_MODULES = ("apps", "datetime", "weather", "telemetry", "lighting", "routines")` siguen siendo obligatorias; `"display"` es opcional en archivos v1 legados (si existe debe ser `bool`; si falta, `compile_fastpath_config` la asume `True`).
- **`ALLOWED_STEP_TYPES`:** `("app", "file", "url", "scene", "wait", "display")`.
- **Paso `"display"` válido en rutinas:**
  - `{"type": "display", "action": "set", "value": 0..100, "monitor": "all" | "1".."N"}` (`monitor` opcional, default `"all"`)
  - `{"type": "display", "action": "adjust", "delta": -100..100 (!= 0), "monitor": "all" | "1".."N"}`
  - `{"type": "display", "action": "power-off", "delay": 0.0..10.0}` (`delay` opcional, default `1.5`)

### C. Contratos IPC y UI
- **`AkaiApi.get_fastpath_state()` (`src/backend/core.py`):** retorna `enabled_modules` incluyendo `"display": bool` tanto en operación normal como en diccionarios fallback.
- **`AkaiApi.toggle_fastpath_module("display", enabled)`:** persiste atómicamente `"enabled_modules.display"` en `src/akai_brain/fast_path_config.json` y emite `window.setFastPathState(payload)`.
- **Panel Pág. 3 (`src/frontend/index.html` + `app.js`):** botón `#btn-fp-display` (`class="auto-pause-switch fastpath-module-switch"`, `data-module="display"`) dentro de `#fastpath-domains-row-2` (`Sistema`).
- **Consola `Rutinas` (`routine_catalog.py` + `expanded.js`):** `STEP_TYPE_LABELS.display = 'Pantalla'`, descripción legible (`"Brillo 30% (todos)"`, `"Brillo -20% (Mon 1)"`, `"Apagar pantallas"`).

---

## 2. Modos de Fallo y Fallbacks Cubiertos

| Modo de Fallo | Comportamiento / Fallback Determinista |
| :--- | :--- |
| **`display_control.py` ausente o error al importar** | `_load_display_control_module` captura excepción, registra `[FastPathDisplay] ERROR` en `logs/akai.log` y retorna `FastPathResult` cortés (`"No pude acceder al controlador de pantallas en este momento."`) sin popup ni bloqueo. |
| **Éxito parcial multi-monitor (`status == "partial"`, ej. Mon 3 AzDesktop sin DDC/CI)** | Si `updated` tiene `>= 1` monitor, confirma en voz breve y natural para pantallas compatibles (`"Listo, brillo de las pantallas compatibles ajustado al XX%."`) y `action="display:set"`. En rutinas retorna `(True, None)` registrando advertencia menor si aplica. |
| **0 monitores compatibles (`status == "unsupported"`)** | Responde `"Ninguna de las pantallas seleccionadas es compatible con control de brillo."` (`texto_orbe="Brillo no compatible"`). En rutinas retorna `(False, reason)` para que el paso se marque fallido y la rutina continúe con el resto de pasos. |
| **Monitor fuera de rango (`"monitor 9"`, `status == "error"` con `available_monitors`)** | Responde `"No encontré el monitor N. Tienes M pantallas disponibles."` (`texto_orbe="Monitor no encontrado"`). |
| **Fallo de hardware o Win32 en hilo daemon (`power-off`)** | Captura `Exception` o `executed == False` dentro de `_run_power_off_safe` y registra en `logs/akai.log` sin lanzar excepciones no capturadas ni popups. |
| **`fast_path_config.json` v1 legado sin clave `"display"`** | `validate_fastpath_config` pasa sin errores; `compile_fastpath_config` rellena `enabled_modules["display"] = True`. |
| **Paso `"display"` malformado en rutina** | `_validate_display_step` en `fastpath_config.py` bloquea guardado inválido; en `routine_catalog.py` marca `status="warning"` y `issue` descriptivo en Consola `Rutinas`. |
| **Colisión verbal con luces/shutdown/volumen/preguntas** | Guardas en `parse_display_intent` devuelven `None`, permitiendo que `_evaluate_shutdown`, `_evaluate_lighting` o Deep Brain atiendan el comando con cero interferencia. |

---

## 3. Pruebas Deterministas Reproducibles

1. **Suite Unitaria (`tests/test_fastpath_display.py`, `unittest` stdlib, `0` dependencias externas):**
   - `FakeDisplayBackend` inyectado (cero llamadas `dxva2.dll` / WMI / `SC_MONITORPOWER` reales).
   - Casos cubiertos:
     - Parsing `set`, `adjust` (default `±20%` y delta explícito), `get`, `power-off`, palabras numéricas en español (`cero`..`cien`, presets `minimo`/`mitad`/`maximo`) y selectores de monitor (`all`, `1..4`, `principal`, `secundario`, `todos`).
     - Guardas anti-colisión (luces + alias custom, shutdown PC, volumen, preguntas abiertas, negaciones, temporizadores, `silencio`).
     - Integración completa en `FastPathRouter` (`evaluate_and_execute` con módulo `"display"` activo e inactivo, y `resolve_clarification` con `clarify_power_off` -> `"las pantallas"`).
     - Fallos y éxito parcial (`partial`, `unsupported`, `error` con `available_monitors`, backend ausente/excepción).
     - Retrocompatibilidad v1 sin `"display"` en `fast_path_config.json` y `toggle_module("display", False/True)`.
     - Validación (`validate_routine_steps`), catálogo (`build_routines_catalog`) y ejecución (`RoutineExecutor`) de pasos `"display"` (`set`, `adjust`, `power-off`, más casos inválidos).
2. **Baseline QA Integral Obligatorio:**
   - `./.venv/Scripts/python.exe -B tools/qa_baseline.py --all --strict-tray --strict-reqs` -> `PASS` (`0` warns nuevos de modularidad, `0` leaks estáticos, toda la suite `unittest` verde).
3. **Verificación Real PyWebView e Integración Viva AzDesktop (Fase 5 QA):**
   - Arranque controlado de `core.py` con `BypassSandbox: true` y cierre limpio en `try/finally`: verificar renderizado de `#btn-fp-display` en Pág. 3 (`#fastpath-domains-row-2` dentro de `210×212 px` sin desbordamiento) y conmutación IPC real persistiendo `enabled_modules.display`.
   - Prueba en vivo en AzDesktop de `FastPathRouter.evaluate_and_execute` para `"qué brillo tiene el monitor 1"`, ajuste reversible en Mon 1 restaurando su porcentaje original, y verificación segura de paso `"display"` en catálogo de Consola `Rutinas`.
