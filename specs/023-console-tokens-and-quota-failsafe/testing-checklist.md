# Testing Checklist — Spec 023: Visor de Uso de Tokens en Consola ("Tokens") y Fail-Safe de Cuota en Akai

**Estado:** Certificada por QA (17/17 PASA)  
**Especificación:** [spec.md](spec.md)  
**Plan Técnico:** [plan.md](plan.md)  
**Tareas:** [tasks.md](tasks.md)

---

## 1. Guía de Ejecución para el Tester (`sdd-qa`)

- **Objetivo:** Certificar E2E todos los criterios de aceptación (`CA-00` a `CA-10`) y pruebas de resiliencia/borde (`PF-01` a `PF-06`) en Python y ventanas PyWebView reales sin mocks ciegos en frontend.
- **Entorno y Convenciones (`ENVIRONMENT.md`):**
  - Terminal de referencia para usuario: **Git Bash**. Intérprete: `./.venv/Scripts/python.exe`.
  - Prohibido usar `tasklist` (usar `Get-Process`). Prohibido usar `pytest`/`unittest`. Prohibido hacer `git commit`.
  - Limpiar procesos previos y posteriores por Mutex Win32:
    ```bash
    taskkill //F //IM pythonw.exe 2>/dev/null || true; taskkill //F //IM python.exe 2>/dev/null || true
    ```
  - Toda prueba que lance `core.py` o `expanded.html` en PyWebView debe usar `NotificationTimeoutSeconds` (`30–60s`) y bloque `try/finally`.
  - Purgar archivos temporales en `scratch/` antes de cerrar.

---

## 2. Paso 1 Obligatorio — Auditoría Base (`CA-00`)

- [x] **CA-00: Verificación integral `qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies` (RF-8, RNF-1)**
  - **Condición de prueba:** Ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies`.
  - **Comportamiento esperado:** `[PASS] compile`, `[PASS] static`, `[PASS] git`, `[PASS] resources`, `VEREDICTO: PASS`; `tray_manager.py` y `requirements.txt` intactos; `0` zombis; `0.0 MB` VRAM en RTX 2060.
  - **Pasa / Falla:** **PASA** si retorna código `0` y `VEREDICTO: PASS`. **FALLA** ante cualquier error o diff prohibido.

---

## 3. Checklist de Criterios de Aceptación (`CA-01` a `CA-10`)

- [x] **CA-01: Consulta oficial `/usage` con `0` tokens y parsing local de `Gemini Models` (RF-1, RNF-1)**
  - **Condición de prueba:** Invocar `QuotaMonitor.get_usage(force=True)` contra el binario real `agy` (fuera de sandbox si requiere red/auth).
  - **Comportamiento esperado:** Retorna `ok=True`, `total_tokens == 0`, cubos `gemini-5h` y `gemini-weekly` con `remaining_pct`, `used_pct`, `severity`, `countdown_seconds` y `reset_label` en español coherente con la zona horaria local.
  - **Pasa / Falla:** **PASA** si lee los datos reales con `0` tokens consumidos y fecha local exacta. **FALLA** si falla el parsing o consume tokens.

- [x] **CA-02: Tercera pestaña `Tokens` en `#console-toolbar` y alternancia `Copiar` ↔ `↻ Actualizar` (RF-3)**
  - **Condición de prueba:** Abrir la Consola en vivo en PyWebView real; inspeccionar `#console-toolbar` (`Todos` | `Avisos` | `Tokens`), pulsar `Tokens` y luego volver a `Todos` / `Avisos`.
  - **Comportamiento esperado:** Al entrar en `Tokens`, `#btn-console-copy` se oculta, `#btn-console-refresh` (`↻ Actualizar`) aparece visible, `#btn-console-restart` sigue visible y funcional, `#console-scroll-area` se oculta y `#console-tokens-view` se muestra; al volver a `Todos`/`Avisos`, se restauran `Copiar` y las entradas previas sin pérdida.
  - **Pasa / Falla:** **PASA** si la alternancia visual y funcional es limpia. **FALLA** si se pierden logs o falla la toolbar.

- [x] **CA-03: Gráficas SVG nativas *Smoked-Glass* y paleta de 3 umbrales (RF-4, RNF-3)**
  - **Condición de prueba:** Renderizar en `expanded.html` real 3 escenarios de snapshot (`optimal`, `warning` `#FF7A8A`, `critical` `#D60B0B`), verificando estilos computados (`stroke`, colores de badge, `stroke-dashoffset`, presencia de `0` librerías externas de gráficas y ausencia total de naranja).
  - **Comportamiento esperado:** Anillos SVG duales lado a lado (`5 horas` y `1 semana`), arco proporcional al `% restante`, color exacto según umbral (`#FFFFFF`/`#E5E4E2`, `#FF7A8A`, `#D60B0B`), `% usado` visible y adaptación correcta en `.dock-deep-focus`.
  - **Pasa / Falla:** **PASA** si los 3 umbrales, arcos y geometría cumplen la especificación visual. **FALLA** si hay solapes, naranja o arcos rotos.

- [x] **CA-04: Cuenta regresiva JS cada `1s`, cero polling en reposo y limpieza de intervalo (RF-2, RNF-1, CL-5)**
  - **Condición de prueba:** Estando en `Tokens` con un `reset_time` futuro, verificar que la cuenta regresiva decrece cada `1s` sin llamadas nuevas a `get_usage_quota`; luego cambiar a `Todos`, cambiar a `Contenido`, o ejecutar `collapse_to_dock()` / `minimize_to_mini()` / `standby_completed()` y comprobar que el intervalo JS quedó detenido.
  - **Comportamiento esperado:** Decrementa cada `1s` en vivo sin subprocesos y detiene el timer inmediatamente al salir/ocultar/Standby.
  - **Pasa / Falla:** **PASA** si actualiza cada 1s en visible y detiene al salir. **FALLA** si deja timers vivos o lanza subprocesos periódicos.

- [x] **CA-05: Memoria de sub-pestaña en sesión y refresco post-turno condicional con debounce 3s (RF-2, CL-4, CL-8)**
  - **Condición de prueba:** Seleccionar `Tokens`, colapsar la Consola y volver a abrir `open_live_console()`; verificar que reabre directamente en `Tokens` y dispara refresco; verificar además `debounce` (`< 3s` no re-invoca `agy` salvo `force=True` desde `↻ Actualizar`) y llegada de `appendConsoleEntries` mientras `Tokens` está abierto.
  - **Comportamiento esperado:** Recuerda `Tokens` en sesión, los logs entrantes no roban foco ni corrompen `Tokens`, y el debounce evita llamadas duplicadas.
  - **Pasa / Falla:** **PASA** si respeta memoria de tab, debounce y logs en segundo plano. **FALLA** en caso contrario.

- [x] **CA-06: Intercepción de `429` / `RESOURCE_EXHAUSTED` en `AntigravityDaemon` (RF-5)**
  - **Condición de prueba:** Simular salida de `agy.exe` con `RESOURCE_EXHAUSTED` / `code 429` / `Individual quota reached` / `Resets in 2h15m30s` en `stdout` y en `stderr` durante `send_instruction()`.
  - **Comportamiento esperado:** `AntigravityDaemon.send_instruction()` retorna `quota_exceeded=True` con `quota_error_text`, y nunca retorna el mensaje genérico *"Tuve una pequeña interrupción en mi núcleo"*.
  - **Pasa / Falla:** **PASA** si clasifica ambos canales (`stdout` y `stderr`) como `quota_exceeded`. **FALLA** si cae en recuperación genérica.

- [x] **CA-07: Fail-Safe conversacional compuesto (voz + orbe + tarjeta) con hora y día exactos (RF-6, CL-3)**
  - **Condición de prueba:** Ejecutar `on_command_detected` cuando `daemon.send_instruction` devuelve `quota_exceeded=True` (probando también activación previa en modo `HIGH` / `Neon High`).
  - **Comportamiento esperado:** Akai genera locución con Vivienne + `texto_orbe` + tarjeta en `modulo_izquierdo` indicando exactamente hasta qué hora y qué día local regresa la nube y recordando que los comandos locales siguen activos; si estaba en `HIGH`, revierte limpiamente a `LOW` (`set_deep_focus_ui(False)`).
  - **Pasa / Falla:** **PASA** si los 3 canales informan hora/día exactos y no queda atascado en `THINKING`/`REASONING_HIGH`. **FALLA** en caso contrario.

- [x] **CA-08: Cooldown inmediato `< 150 ms` y supervivencia 100% del Fast-Path Router (RF-7, RNF-2)**
  - **Condición de prueba:** Con `quota_blocked_until` activo en el futuro: (1) enviar orden local (ej. *"qué hora es"*) y verificar ejecución normal por Fast-Path; (2) enviar consulta de nube (ej. *"explícame la relatividad"*) midiendo tiempo de despacho y verificando que `daemon.send_instruction` NO es invocado ni se lanza acuse RAM.
  - **Comportamiento esperado:** El comando local pasa sin bloqueos; la consulta nube se intercepta y despacha en `< 150 ms` con el recordatorio de renovación exacto.
  - **Pasa / Falla:** **PASA** si Fast-Path funciona y el bloqueo responde `< 150 ms` sin tocar `agy.exe`. **FALLA** si bloquea comandos locales o llama a `agy.exe`.

- [x] **CA-09: Auto-limpieza de cooldown al vencer o al refrescar en `Tokens` (RF-7)**
  - **Condición de prueba:** (1) Configurar `quota_blocked_until` en el pasado y llamar `get_active_cooldown()`; (2) con bloqueo activo, simular respuesta `/usage` con cuota renovada (`> 0%`) vía `get_usage_quota(force=True)`.
  - **Comportamiento esperado:** En ambos casos `quota_blocked_until` se limpia automáticamente y se restablece el acceso normal a Deep Brain.
  - **Pasa / Falla:** **PASA** si limpia el bloqueo en ambos escenarios. **FALLA** si queda bloqueado indefinidamente.

- [x] **CA-10: Preservación de `Escape`, Bandeja del Sistema y cierre sin zombis (RF-8)**
  - **Condición de prueba:** Con `Tokens` activo en `expanded_window`, pulsar `Escape` (debe cerrar solo `expanded_window`, no la app) y al finalizar todo el QA ejecutar `tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies`.
  - **Comportamiento esperado:** `Escape` cierra solo la consola/ventana sin matar Akai, `tray_manager.py` y `requirements.txt` intactos, `0` zombis y `scratch/` vacío.
  - **Pasa / Falla:** **PASA** si pasa limpio al 100%. **FALLA** si mata la app o deja residuos.

---

## 4. Pruebas de Borde y Resiliencia (`PF-01` a `PF-06`)

- [x] **PF-01: Formateo local en cambio de día UTC vs Local (`CL-1`)**
  - **Condición de prueba:** Evaluar `format_reset_datetime_es` con `reset_time` UTC del día siguiente que aún es `"hoy"` en UTC-5 (ej. `2026-12-02T03:00:59Z` siendo `2026-12-01 18:10` local), con `"mañana"`, y con `+7 días`.
  - **Comportamiento esperado:** Devuelve `"hoy a las 10:00 PM"`, `"mañana a las ..."` y `"<día> <num> de <mes> a las ..."`.
  - **Pasa / Falla:** **PASA** si las 3 ramas locales son exactas. **FALLA** si usa fecha UTC cruda.

- [x] **PF-02: Ventana al 100% / `reset_time` en 1970 (`CL-7`)**
  - **Condición de prueba:** Renderizar cubo con `remaining_fraction: 1.0` y `reset_time: "1970-01-01T00:00:00Z"`.
  - **Comportamiento esperado:** Muestra `"Sin consumo activo"` / `"Lista para usar"`, anillo al `100%` en `#FFFFFF`, nunca fecha de 1970 ni cuenta negativa.
  - **Pasa / Falla:** **PASA** si muestra estado limpio sin 1970. **FALLA** si muestra año 1970 o negativos.

- [x] **PF-03: Solo 1 ventana crítica (`gemini-5h = 0%`, `gemini-weekly = 85%`) (`CL-2`)**
  - **Condición de prueba:** Evaluar y renderizar snapshot mixto `5h=0%` y `weekly=85%`.
  - **Comportamiento esperado:** Anillo 5h en rojo oscuro `#D60B0B`, anillo semanal en blanco `#FFFFFF`, badge global del grupo en `Crítico`.
  - **Pasa / Falla:** **PASA** si cada cubo conserva su color y el global refleja `critical`. **FALLA** en caso contrario.

- [x] **PF-04: Variantes de `Resets in` en parser de respaldo (`CL-6`)**
  - **Condición de prueba:** Probar `parse_resets_in_duration` con `"Resets in 3h50m12s"`, `"Resets in 45m10s"`, `"Resets in 1d2h"`, `"Resets in 20s"`.
  - **Comportamiento esperado:** Todas parsean los segundos totales exactos y producen fecha/hora local futura coherente.
  - **Pasa / Falla:** **PASA** si las 4 variantes parsean exacto. **FALLA** si alguna retorna `None`.

- [x] **PF-05: Fallo / timeout / JSON corrupto en `agy -p "/usage"` (`RNF-4`)**
  - **Condición de prueba:** Simular `TimeoutExpired`, código de salida `!= 0` o stdout no-JSON al llamar `get_usage` y al renderizar el error en `#console-tokens-view`.
  - **Comportamiento esperado:** No lanza excepción no controlada ni diálogo SO; la UI muestra estado de error recuperable con botón de reintento y el Fail-Safe usa `Resets in ...` como respaldo.
  - **Pasa / Falla:** **PASA** si degrada graciosamente. **FALLA** si congela o rompe JS/Python.

- [x] **PF-06: Seguridad anti-XSS en vista `Tokens` y tarjeta `429`**
  - **Condición de prueba:** Inyectar `<img src=x onerror="window.__xss_tok=1">` dentro de `error_message` o `reset_label` simulado en `updateTokensSnapshot`.
  - **Comportamiento esperado:** Se renderiza como texto literal (`window.__xss_tok === undefined`).
  - **Pasa / Falla:** **PASA** si no ejecuta HTML/JS. **FALLA** si dispara XSS.
