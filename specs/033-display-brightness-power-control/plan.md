# Plan Técnico — Spec 033: Control Nativo de Brillo y Apagado de Pantallas

- **Spec de referencia:** [spec.md](spec.md)
- **Subsistema único:** `src/akai_brain/.agents/skills/akai-os-control/` + suite `tests/test_display_control.py` (`4` archivos, flujo `/sdd-lite`)
- **Invariantes:** `0` dependencias nuevas (`requirements.txt` intacto), `src/backend/core.py` y `src/backend/tray_manager.py` intactos, `0` ventanas CMD (`CREATE_NO_WINDOW`), `display_control.py <= 450` líneas con cada función `<= 80` líneas.

---

## 1. Arquitectura y Archivos a Crear / Modificar

1. **`src/akai_brain/.agents/skills/akai-os-control/scripts/display_control.py`** *(Nuevo, `<= 450` L, funciones `<= 80` L)*:
   - Enumeración Win32 con `user32.EnumDisplayMonitors` + `user32.GetMonitorInfoW` (`MONITORINFOF_PRIMARY = 1`, `rcMonitor` para ordenar: primario siempre índice `1`, secundarios por `(rc.top, rc.left)` o `(rc.left, rc.top)` -> regla exacta: clave `(0 if primary else 1, left, top)` para garantizar primario = 1 y secundarios de izquierda a derecha y arriba a abajo).
   - Control DDC/CI vía `dxva2.dll`: `GetNumberOfPhysicalMonitorsFromHMONITOR`, `GetPhysicalMonitorsFromHMONITOR`, `GetMonitorBrightness`, `SetMonitorBrightness`, y limpieza garantizada en bloque `finally` con `DestroyPhysicalMonitors` / `DestroyPhysicalMonitor`.
   - Respaldo WMI (únicamente cuando ningún monitor responde por DDC/CI): consulta/ajuste `WmiMonitorBrightness` y `WmiMonitorBrightnessMethods.WmiSetBrightness` mediante PowerShell con `creationflags=0x08000000` (`CREATE_NO_WINDOW`), `stdin=subprocess.DEVNULL` y `timeout=4`.
   - Apagado de pantallas (`power-off`): ejecución síncrona dentro del propio proceso (`sleep(delay)` con `default=0.5`, rango `[0.0, 10.0]`) e invocación Win32 segura para 64-bit (`SendMessageTimeoutW` con `c_size_t` / `SMTO_ABORTIFHUNG` y fallback `PostMessageW`, `HWND_BROADCAST`, `WM_SYSCOMMAND`, `SC_MONITORPOWER = 2`), inmune a terminación por Job Object (`KILL_ON_JOB_CLOSE`) de `run_command`. Soporta `--dry-run`.
2. **`src/akai_brain/.agents/skills/akai-os-control/SKILL.md`** *(Modificar)*:
   - Añadir la sección `## 3. Control de Pantallas y Brillo` con comandos exactos, parámetros (`--action`, `--monitor`, `--value`, `--delta`, `--delay`, `--dry-run`) y reglas de respuesta en el contrato JSON de 4 campos de Akai (`voz`, `texto_orbe`, `modulo_izquierdo`, `espera_respuesta`).
3. **`src/akai_brain/AGENTS.md`** *(Modificar línea ~44)*:
   - Actualizar el resumen de la skill `akai-os-control` para incluir explícitamente brillo de monitores y apagado de pantallas.
4. **`tests/test_display_control.py`** *(Nuevo, `unittest` stdlib)*:
   - Cobertura completa de lógica pura, escalado, ordenamiento, fallbacks, éxito parcial, `power-off --dry-run`/Popen mockeado y contrato CLI JSON.

---

## 2. Bloques Deterministas Obligatorios (`AGENTS.md` §2)

### Bloque 1 — Contrato Exacto de Entrada y Salida

* **Invocación CLI:**
  ```powershell
  ..\..\.venv\Scripts\python.exe .agents\skills\akai-os-control\scripts\display_control.py --action <list|get|set|adjust|power-off> [--monitor <all|primary|1..N>] [--value <0..100>] [--delta <-100..100>] [--delay <0.0..10.0>] [--dry-run]
  ```
* **Validación de argumentos:**
  * `--action set` requiere `--value <int>` (si falta, exit `0` con JSON `status: "error"` o `argparse` limpio manejado en JSON).
  * `--action adjust` requiere `--delta <int>` (ej. `15` o `-20`).
  * `--monitor` acepta `"all"` *(defecto)*, `"primary"`, o entero positivo `"1".."N"`. Cualquier otro valor o índice fuera de rango devuelve `status: "error"`.
  * `--delay` se acota al rango `[0.0, 10.0]` segundos (defecto `0.5`).

* **Esquema JSON de salida para `--action list` / `--action get`:**
  ```json
  {
    "status": "ok",
    "action": "get",
    "backend": "ddc_ci",
    "monitor_count": 3,
    "monitors": [
      {
        "index": 1,
        "name": "G27q-20",
        "primary": true,
        "bounds": {"left": 0, "top": 0, "right": 1463, "bottom": 823},
        "supported": true,
        "backend": "ddc_ci",
        "brightness": 81,
        "raw_min": 0,
        "raw_current": 81,
        "raw_max": 100
      }
    ],
    "message": "Se detectaron 3 monitores (2 compatibles con control de brillo)."
  }
  ```

* **Esquema JSON de salida para `--action set` / `--action adjust`:**
  * `status`: `"ok"` (todos los objetivos compatibles actualizados, 0 incompatibles en la selección), `"partial"` (al menos 1 actualizado y al menos 1 `unsupported` o `failed`), `"unsupported"` (0 compatibles en la selección / ni DDC/CI ni WMI disponibles), o `"error"` (argumento/índice inválido o fallo crítico).
  ```json
  {
    "status": "partial",
    "action": "set",
    "target": "all",
    "requested_value": 60,
    "updated": [
      {"index": 1, "name": "G27q-20", "primary": true, "previous": 81, "brightness": 60, "backend": "ddc_ci"},
      {"index": 2, "name": "Generic PnP Monitor", "primary": false, "previous": 100, "brightness": 60, "backend": "ddc_ci"}
    ],
    "unsupported": [
      {"index": 3, "name": "Generic Non-PnP Monitor", "primary": false, "reason": "ddc_ci_unsupported"}
    ],
    "failed": [],
    "message": "Brillo ajustado en 2 monitores (1 monitor no es compatible con control por hardware)."
  }
  ```

* **Esquema JSON de salida para `--action power-off`:**
  ```json
  {
    "status": "ok",
    "action": "power-off",
    "delay_seconds": 0.5,
    "dry_run": false,
    "executed": true,
    "message": "Pantallas apagadas tras 0.5 segundos."
  }
  ```

---

### Bloque 2 — Modos de Fallo y Fallbacks

1. **Monitor individual sin DDC/CI (`GetMonitorBrightness == 0`):**
   * Se marca `"supported": false`, `"reason": "ddc_ci_unsupported"`. No detiene el bucle sobre los demás monitores (`updated` + `unsupported` -> `status: "partial"`).
   * Los handles físicos (`hPhysicalMonitor`) se liberan siempre dentro de `try ... finally` vía `DestroyPhysicalMonitors` para evitar fugas Win32.
2. **Setup sin soporte DDC/CI (p. ej. pantalla integrada de laptop):**
   * Si ningún monitor DDC/CI reporta soporte tras la enumeración Win32, se consulta WMI (`Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness`) en subproceso oculto (`CREATE_NO_WINDOW`, `stdin=DEVNULL`, `timeout=4s`).
   * Si WMI responde, el sistema opera sobre el monitor `WMI` (`WmiSetBrightness(1, <value>)`) y devuelve `backend: "wmi"`.
   * Si WMI tampoco está disponible o falla por timeout/permisos, se captura silenciosamente la excepción y se responde `status: "unsupported"` sin tracebacks.
3. **Índice de monitor inválido o fuera de rango (`--monitor 9`):**
   * Devuelve `status: "error"` indicando `available_monitors: [1..N]` y un `message` claro en español.
4. **Valores fuera de rango (`--value -10`, `--value 150`, o `--action adjust` que rebasa `0..100`):**
   * Se aplica `clamp(value, 0, 100)` antes de escalar linealmente al rango físico `[raw_min, raw_max]` (`round(raw_min + (pct / 100.0) * (raw_max - raw_min))`) y al calcular el porcentaje leído desde hardware (`round(((cur - raw_min) / (raw_max - raw_min)) * 100)`).
5. **Fallo parcial de `SetMonitorBrightness` o ventana bloqueada en `power-off`:**
   * Si `SetMonitorBrightness` devuelve `0` en un monitor compatible, se registra en `failed` sin abortar el resto.
   * `power-off` ejecuta de forma síncrona `SendMessageTimeoutW(..., SMTO_ABORTIFHUNG = 0x0002, 2000, byref(c_size_t(0)))` con fallback `PostMessageW` dentro del proceso actual para que el Job Object de `run_command` nunca mate la señal antes de ejecutarse.
6. **Errores inesperados en CLI (`main()`):**
   * Wrapper global en `main()` que captura cualquier `argparse` / `ValueError` / `OSError` imprevisto y emite JSON válido `{"status": "error", ...}` en `stdout`.

---

### Bloque 3 — Pruebas Deterministas Reproducibles

1. **Suite `unittest` estándar (`tests/test_display_control.py`, 0 dependencias externas):**
   - `clamp_percentage` y `raw_to_percent` / `percent_to_raw` con rangos `0..100` y `0..255` (incluyendo `raw_max == raw_min`).
   - Ordenamiento determinista de monitores (primario siempre `index == 1`, secundarios por `(left, top)`).
   - Selección por `--monitor all`, `--monitor primary`, `--monitor 2` y error limpio ante `--monitor 99` o `"abc"`.
   - `set` y `adjust` (`+20` clampeado a `100`, `-50` clampeado a `0`) sobre mock multi-monitor heterogéneo (`2` DDC/CI + `1` Non-PnP -> `status: "partial"`).
   - Fallback automático a WMI cuando DDC/CI reporta `0` monitores compatibles.
   - Respuesta `status: "unsupported"` cuando fallan DDC/CI y WMI.
   - `power-off --dry-run` (sin llamar `sleep_fn` ni `power_off_fn`), `power-off` síncrono (orden `sleep` -> `power_off`, manejo de error `executed: False`), `_send_monitor_power_off` 64-bit (`SendMessageTimeoutW` + fallback `PostMessageW`) y clamping de `--delay`.
   - Ejecución de `main()` capturando `stdout` JSON válido ante éxito y error de argumentos.
2. **Pruebas Reales en Hardware AzDesktop (`BypassSandbox: true`):**
   - `./.venv/Scripts/python.exe src/akai_brain/.agents/skills/akai-os-control/scripts/display_control.py --action get` -> confirma detección de los 3 monitores reales con `G27q-20` como `Monitor 1` (`primary: true`) y reporte correcto de compatibilidad DDC/CI.
   - Prueba controlada no destructiva de cambio y restauración inmediata en Monitor 1: leer brillo inicial `B0`, aplicar `--action adjust --monitor 1 --delta -5`, verificar lectura `B0 - 5`, y restaurar `--action set --monitor 1 --value B0` confirmando retorno exacto a `B0`.
   - `./.venv/Scripts/python.exe src/akai_brain/.agents/skills/akai-os-control/scripts/display_control.py --action power-off --dry-run --delay 0.5` -> JSON válido `dry_run: true`, `executed: false`, sin apagar pantalla.
3. **Harness QA Baseline:**
   - `./.venv/Scripts/python.exe -B tools/qa_baseline.py --all --strict-tray --strict-reqs` -> `VEREDICTO: PASS` con `0` nuevas advertencias en `modularity`.
