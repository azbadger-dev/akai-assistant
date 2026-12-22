# Tareas de Implementación — Spec 023: Visor de Uso de Tokens en Consola ("Tokens") y Fail-Safe de Cuota en Akai

**Plan Técnico:** [plan.md](plan.md)  
**Flujo:** `/sdd-lite` (`sdd-developer` + `sdd-qa`)

---

## Fase A — Backend: Monitor de Cuota e Intercepción 429

- [x] **T1 — Crear `src/backend/quota_monitor.py` (`0` tokens, parsing `/usage`, horarios ES y cooldown):**
  - Implementar ejecución silenciosa (`CREATE_NO_WINDOW`, timeout `15s`) de `agy -p "/usage" --output-format json --print-timeout 15s` (resolviendo ejecutable con `shutil.which`).
  - Parsear el grupo `"Gemini Models"` (`gemini-5h` y `gemini-weekly`), evaluando umbrales oficiales (`optimal` Blanco, `warning` `#FF7A8A`, `critical` `#D60B0B`) y manejando `100%` / `reset_time <= 1970` como `"Sin consumo activo"`.
  - Implementar formateador local en español (`"hoy a las 10:00 PM"`, `"mañana a las ..."`, `"martes 8 de diciembre a las 5:00 PM"`), parser de respaldo `Resets in XdXhXmXs`, debounce `>= 3.0s`, gestión de `quota_blocked_until` y generador de payload compuesto (`voz`, `texto_orbe`, `modulo_izquierdo`).

- [x] **T2 — Actualizar `src/backend/antigravity_daemon.py` para detectar `429` / `RESOURCE_EXHAUSTED`:**
  - Capturar texto de `stderr` disponible cuando `agy.exe` falle o cierre prematuramente y revisar tanto eventos `stdout` como `stderr` con `is_quota_exhausted_text(...)` (`RESOURCE_EXHAUSTED`, `429`, `Individual quota reached`, `Resets in ...`).
  - Retornar diccionario tipado con `"quota_exceeded": True` y `"quota_error_text"` sin caer en el mensaje genérico de *"tuve una pequeña interrupción en mi núcleo"*.

- [x] **T3 — Integrar `QuotaMonitor`, IPC y Fail-Safe `429` en `src/backend/core.py`:**
  - Exponer en `Api`: `get_usage_quota(force=False)` y `set_console_tab(tab)`.
  - Recordar `console_active_tab` en `open_live_console` / `switch_expanded_mode("console")` y detener timer JS (`pauseTokensTimer()`) al colapsar, entrar en Mini o Standby.
  - En `on_command_detected`: mantener **Fast-Path Router** 100% prioritario; antes de Track A/B verificar `quota_monitor.get_active_cooldown()` para responder localmente en `< 150 ms`; manejar `response.get("quota_exceeded")` con `/usage` + fallback `Resets in ...`, reversión de `HIGH -> LOW` si aplica y refresco post-turno solo cuando la pestaña `Tokens` está visible.

## Fase B — Frontend *Smoked-Glass*: Pestaña `Tokens` y Gráficas SVG Nativas

- [x] **T4 — Añadir botón `Tokens`, botón `↻ Actualizar` y vista `#console-tokens-view` en `src/frontend/expanded.html`:**
  - Incorporar `#btn-filter-tokens` dentro de `#console-toolbar` (`Todos` | `Avisos` | `Tokens`) y `#btn-console-refresh` (`↻ Actualizar`) junto a `#btn-console-copy` y `#btn-console-restart`.
  - Crear la estructura semántica de `#console-tokens-view` dentro de `#console-view` con los dos anillos SVG (`5 horas` y `1 semana`), porcentajes restante/usado, cuenta regresiva, renovación local y estado/pie informativo.

- [x] **T5 — Estilizar `#console-tokens-view` en `src/frontend/expanded.css` (Skill `frontend-design`):**
  - Aplicar estética *Smoked-Glass* coherente con `expanded.css` y paleta estricta (`#FFFFFF`/`#E5E4E2` óptimo, `#FF7A8A` precaución, `#D60B0B`/`#9E0808` crítico, cero naranja).
  - Alternar `#btn-console-copy` ↔ `#btn-console-refresh` en modo `is-tokens-tab`, adaptar a `.dock-deep-focus`, responsive bajo ancho compacto y `@media (prefers-reduced-motion: reduce)`.

- [x] **T6 — Implementar lógica de estado, SVG y temporizador `1s` en `src/frontend/expanded.js`:**
  - Soportar `currentConsoleTab` (`'all' | 'warn' | 'tokens'`), sincronización con Python (`set_console_tab`), actualización inicial desde `enterConsoleMode(..., activeTab)`, render seguro vía `textContent`, animación `stroke-dashoffset`, cuenta regresiva JS cada `1s` detenida en `pauseTokensTimer()` / cambio de tab / ocultamiento, botón `↻ Actualizar` y método `window.updateTokensSnapshot(data)`.

## Fase C — Verificación Base de Compilación e Higiene

- [x] **T7 — Verificación previa a revisión:**
  - Ejecutar `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs` verificando compilación limpia y `0` diffs en `tray_manager.py` / `requirements.txt`.
