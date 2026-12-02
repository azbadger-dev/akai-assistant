# Plan Técnico — Spec 023: Visor de Uso de Tokens en Consola ("Tokens") y Fail-Safe de Cuota en Akai

**Especificación:** [spec.md](spec.md)  
**Estado:** Aprobado para implementación (`/sdd-lite`)

---

## 1. Arquitectura y Alcance (6 Archivos — 1 Subsistema)

Se mantiene estrictamente la arquitectura híbrida **Python + PyWebView** sin dependencias nuevas ni cambios en `tray_manager.py` o `requirements.txt`.

| Archivo | Rol en Spec 023 | Rango / Zona Principal |
| :--- | :--- | :--- |
| `src/backend/quota_monitor.py` *(nuevo)* | Ejecución asíncrona de `agy -p "/usage" --output-format json --print-timeout 15s` (`0` tokens, `CREATE_NO_WINDOW`), parsing de `Gemini Models` (`gemini-5h`, `gemini-weekly`), formateo local en español de hora/día, parser de respaldo `Resets in ...`, evaluación de umbrales (`optimal` / `warning` / `critical`) y estado `quota_blocked_until`. | Módulo nuevo completo (~240 líneas) |
| `src/backend/antigravity_daemon.py` | Intercepción específica de errores `RESOURCE_EXHAUSTED` / `429` / `Individual quota reached` / `Resets in ...` en `stdout`/`stderr` de `agy.exe`, retornando payload tipado `quota_exceeded` en lugar del mensaje genérico de núcleo. | Líneas `250–265` y `485–580` |
| `src/backend/core.py` | Integración del `QuotaMonitor`: API IPC (`get_usage_quota`, `set_console_tab`), refresco post-turno solo cuando `expanded_window` está abierta en consola + tab `tokens` con debounce `>= 3s`, comprobación de `quota_blocked_until` antes de Deep Brain manteniendo Fast-Path intacto, y despacho del Fail-Safe compuesto (voz + orbe + tarjeta `modulo_izquierdo`). | Líneas `56–65`, `865–895`, `1669–1745`, `1764–2015`, `2417–2580` |
| `src/frontend/expanded.html` | Tercer botón segmentado `Tokens` en `#console-toolbar`, botón `#btn-console-refresh` (`↻ Actualizar`) para alternar con `Copiar`, y sección `#console-tokens-view` con stage dual de anillos SVG nativos para `5h` y `1 semana`. | Líneas `57–98` |
| `src/frontend/expanded.css` | Diseño *Smoked-Glass* del visor `Tokens` (paleta oficial `#FFFFFF`/`#E5E4E2`, `#FF7A8A`, `#D60B0B`/`#9E0808`), alternancia toolbar `Copiar` ↔ `↻ Actualizar`, anillos SVG calibrados, `.dock-deep-focus` y `@media (prefers-reduced-motion: reduce)`. | Líneas `575–825` |
| `src/frontend/expanded.js` | Gestión de `currentConsoleTab` (`'all' \| 'warn' \| 'tokens'`) recordada en sesión, temporizador local `1s` de cuenta regresiva (`clearInterval` inmediato al salir de `Tokens`/ocultar/Standby), render SVG nativo con handling de `100%`/`1970`, y recarga manual/automática. | Líneas `1–604` |

---

## 2. Diseño Detallado por Componente

### 2.1. `src/backend/quota_monitor.py`
1. **Excepción / Resultado tipado y constantes:**
   - `QUOTA_PATTERNS`: regex compilada para detectar `RESOURCE_EXHAUSTED`, `\b429\b`, `Individual quota reached`, `quota.*exhaust`, `Resets in\s+([0-9dhms\s]+)`.
   - **Umbrales oficiales:**
     - `evaluate_bucket_severity(bucket_id, remaining_pct)`:
       - `gemini-5h`: `< 15.0` → `"critical"`, `< 30.0` → `"warning"`, si no `"optimal"`.
       - `gemini-weekly`: `< 10.0` → `"critical"`, `< 20.0` → `"warning"`, si no `"optimal"`.
     - `overall_severity`: el más severo entre ambos cubos (`critical` > `warning` > `optimal`).
2. **Formateo local de `reset_time` (CL-1, CL-7):**
   - Función `format_reset_datetime_es(reset_iso_utc: str, now_local: Optional[datetime] = None) -> Dict[str, Any]`:
     - Convierte ISO UTC (`...Z` o `+00:00`) a `datetime.astimezone()` (zona horaria local de Windows).
     - Si año `<= 1970` o `delta_seconds <= 0` cuando `remaining_pct >= 99.9`: marca `is_idle_cycle = True`, `reset_label = "Sin consumo activo"`, `countdown_seconds = 0`.
     - Si es futuro:
       - `time_str` en formato 12h limpio (`"10:00 PM"`, `"5:00 PM"` sin cero inicial redundante).
       - Si `target_local.date() == now_local.date()`: `"hoy a las {time_str}"` (y capitalizado `"Hoy a las ..."` para UI).
       - Si `target_local.date() == now_local.date() + timedelta(days=1)`: `"mañana a las {time_str}"`.
       - En otro caso: `"{dia_semana} {dia} de {mes} a las {time_str}"` (con nombres en español en minúscula: lunes..domingo, enero..diciembre).
3. **Parser de respaldo `parse_resets_in_duration(text: str)` (CL-6):**
   - Extrae `(?P<d>\d+)d`, `(?P<h>\d+)h`, `(?P<m>\d+)m`, `(?P<s>\d+)s` tras `Resets in`, calcula `timedelta`, suma a `datetime.now().astimezone()` y genera la misma estructura `reset_label` y `blocked_until_ts`.
4. **Consulta oficial `/usage` (`0` tokens):**
   - `fetch_usage_sync(timeout: float = 15.0)` y `async def fetch_usage_async(timeout: float = 15.0)`:
     - Ejecuta `["agy", "-p", "/usage", "--output-format", "json", "--print-timeout", "15s"]` (resolviendo `agy.exe` o `agy.cmd`/`agy` vía `shutil.which("agy.exe") or shutil.which("agy") or "agy"`) con `creationflags=0x08000000`.
     - Verifica `command.data.groups` → `"Gemini Models"` → cubos `gemini-5h` y `gemini-weekly`.
     - Guarda `last_snapshot`, `last_fetch_monotonic` (para debounce `>= 3.0s`) y, si ambos cubos tienen cuota positiva (`> 0%`) y no hay bloqueo vigente manual por `429`, limpia `quota_blocked_until`.
5. **Estado de Cooldown (`QuotaMonitor` singleton):**
   - `activate_cooldown(blocked_until_dt, window_label, reset_text_es)`
   - `get_active_cooldown() -> Optional[Dict[str, Any]]`: si `now >= blocked_until`, limpia automáticamente el cooldown y retorna `None`.
   - `clear_cooldown_if_recovered(snapshot)`: si `/usage` reporta `remaining_pct > 0.5` en la ventana que estaba bloqueada (o en ambas si se desconoce), limpia el cooldown.
   - `build_quota_exhausted_payload(...) -> Dict[str, Any]`: genera `voz`, `texto_orbe` (`<= 7` palabras), `modulo_izquierdo` (Markdown limpio que `parse_markdown_to_html` convierte en tarjeta) con ventana afectada, hora/día exactos y nota de comandos locales activos.

### 2.2. `src/backend/antigravity_daemon.py`
1. Añadir `self._stderr_tail: deque[str] = deque(maxlen=20)` o lectura asíncrona segura no bloqueante de `stderr` en paralelo durante `send_instruction` / al detectar salida temprana del proceso:
   - Cuando `agy.exe` devuelve un evento `error`/`result` con texto de cuota, o termina prematuramente (`returncode != 0` / EOF en `stdout`), leer rápidamente el remanente disponible de `stderr` (con `asyncio.wait_for(..., timeout=0.6)`) para capturar mensajes como `RESOURCE_EXHAUSTED`, `429`, `Individual quota reached` o `Resets in XhYmZs`.
2. Si cualquiera de `raw_response`, `event_data` o `stderr_text` coincide con `is_quota_exhausted_text(...)`:
   - Registrar `WARNING` en `self.logger` (sin stacktrace alarmista).
   - Reiniciar el proceso limpio si murió (`await self._stop_unlocked()`, sin bloquear esperando otro turno fallido).
   - Retornar un diccionario estructurado:
     ```python
     {
         "voz": "",
         "texto_orbe": "Cuota agotada",
         "modulo_izquierdo": None,
         "espera_respuesta": False,
         "quota_exceeded": True,
         "quota_error_text": combined_error_text,
     }
     ```
   - Esto evita por completo que `send_instruction` caiga en el `except Exception` genérico (*"Tuve una pequeña interrupción en mi núcleo..."*).

### 2.3. `src/backend/core.py`
1. **Instancia global y estado de pestaña:**
   - `quota_monitor = QuotaMonitor()`
   - `console_active_tab: str = "all"` (`"all" | "warn" | "tokens"`) para recordar la última sub-pestaña en sesión y saber si `Tokens` está visible.
2. **Nuevos métodos en `Api`:**
   - `set_console_tab(self, tab: str) -> bool`: actualiza `console_active_tab` (`"all" | "warn" | "tokens"`).
   - `get_usage_quota(self, force: bool = False) -> Dict[str, Any]`: ejecuta en el loop asíncrono (o hilo de respaldo con `run_sync`) `quota_monitor.get_usage(force=force)` y si confirma recuperación de cuota limpia el cooldown activo.
   - `open_live_console` y `switch_expanded_mode("console")`: pasan `console_active_tab` a `window.enterConsoleMode(entries, hasContent, console_active_tab)` para que recuerde la sub-pestaña en sesión (CL-8).
   - En `collapse_to_dock`, `minimize_to_mini`, `request_standby`, `standby_completed`: llamar a `expanded_window.evaluate_js("if(typeof window.pauseTokensTimer === 'function') window.pauseTokensTimer();")` para garantizar que el intervalo JS de `1s` se detenga al instante (`0%` CPU en reposo).
3. **Interceptación en `on_command_detected` (RF-6, RF-7):**
   - **Orden estricto:**
     1. Confirmaciones pendientes (`shutdown`, `reasoning`) y **Fast-Path Router** (`fast_path_router.evaluate_and_execute`) se ejecutan **PRIMERO** como siempre (`< 150 ms` 100% operativo).
     2. **Justo antes** de elevar a `HIGH` / emitir Track A (Instant ACK) / Track B (Deep Brain `agy.exe`):
        - Verificar `active_cd = quota_monitor.get_active_cooldown()`.
        - Si hay cooldown activo: despachar inmediatamente con un helper local `_dispatch_quota_cooldown_response(active_cd, texto, current_id, audio)` (que usa Vivienne `synthesize_speech_bytes` + `texto_orbe` + tarjeta `modulo_izquierdo`, sin acuse RAM y sin llamar a `agy.exe`, en `< 150 ms`).
     3. Durante Track B (`response = await daemon.send_instruction(...)`):
        - Si `response.get("quota_exceeded")`:
          - Consultar `await quota_monitor.handle_quota_exhausted(response.get("quota_error_text", ""), current_model=daemon.current_model)` (intenta `/usage` con timeout corto `8s`, o usa `Resets in ...` como respaldo inmediato), activa `quota_blocked_until`, reemplaza `voz`, `texto_orbe`, `modulo_izquierdo` y `espera_respuesta=False`, y revierte `current_reasoning_mode = "LOW"` + `set_deep_focus_ui(False)` si estaba en `HIGH` (CL-3).
          - Si la pestaña `Tokens` está visible (`is_expanded_open and expanded_window_mode == "console" and console_active_tab == "tokens"`), empujar los datos actualizados a `expanded_window.evaluate_js("window.updateTokensSnapshot(...)")`.
     4. Al concluir normalmente un turno Deep Brain (sin error):
        - Si `is_expanded_open and expanded_window_mode == "console" and console_active_tab == "tokens"`: disparar refresco asíncrono no bloqueante `quota_monitor.get_usage(force=False)` (respetando debounce `>= 3s`) y notificar a `expanded_window`.

### 2.4. `src/frontend/expanded.html`, `expanded.css`, `expanded.js`
- **`#console-toolbar`:**
  - Grupo segmentado: `Todos` (`#btn-filter-all`) | `Avisos` (`#btn-filter-warn`) | `Tokens` (`#btn-filter-tokens`).
  - Botón `#btn-console-copy` visible en `Todos`/`Avisos`, oculto cuando `Tokens` está activo; botón `#btn-console-refresh` (`↻ Actualizar`) visible únicamente cuando `Tokens` está activo; `#btn-console-restart` (`Reiniciar`) siempre visible.
- **`#console-tokens-view`:**
  - Dentro de `#console-view` (alternando visibilidad con `#console-scroll-area` según `currentFilter === 'tokens'`).
  - Header compacto con nombre de grupo (`Gemini Models`), subtítulo operativo (`Hydrogen High · Neon High`) y píldora de estado (`Óptimo` / `Precaución` / `Crítico` / `Consultando...`).
  - Grilla dual de 2 bahías de telemetría (5 horas y 1 semana):
    - SVG circular (`viewBox="0 0 140 140"`, track sutil, ticks cardinales discretos, arco de progreso animado por `stroke-dashoffset` con `stroke-linecap="round"`), porcentaje restante centrado en `JetBrains Mono` `tabular-nums`, badge de `% usado`, cuenta regresiva viva cada `1s` y línea clara de renovación local (*"Hoy a las 10:00 PM"* / *"Sin consumo activo"*).
  - Pie discreto con marca temporal de última lectura + `"0 tokens consumidos"` + aviso de fallback/error con acción rápida si `/usage` falló.

---

## 3. Riesgos y Mitigaciones
- **`agy -p "/usage"` lento o timeout en red:** Timeout estricto de `15s` en consulta manual y `8s` en Fail-Safe `429`, con parser `Resets in ...` como fallback determinista sin bloquear PyWebView.
- **Timer JS activo cuando la ventana se oculta:** `pauseTokensTimer()` llamado tanto en JS (`collapseToTaskbar`, cambio de tab, cambio a Contenido, `Escape`) como desde Python (`collapse_to_dock`, `minimize_to_mini`, `request_standby`, `standby_completed`).
- **Inyección HTML / XSS:** Todo texto de error o fechas se inserta vía `textContent` en DOM, nunca por concatenación HTML cruda.
