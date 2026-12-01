# Plan Técnico — Spec 022: Consola en Vivo Smoked-Glass

**Especificación:** [spec.md](spec.md)  
**Alcance:** 7 archivos dentro del subsistema UI/Core (`src/backend/core.py`, `src/frontend/index.html`, `src/frontend/styles.css`, `src/frontend/app.js`, `src/frontend/expanded.html`, `src/frontend/expanded.css`, `src/frontend/expanded.js`), 0 dependencias nuevas, `src/backend/tray_manager.py` y `requirements.txt` 100% intactos.

---

## 1. Arquitectura de Archivos y Responsabilidades

| Archivo | Responsabilidades en Spec 022 | RF / RNF cubiertos |
| :--- | :--- | :--- |
| `src/backend/core.py` | Motor `LiveConsoleBuffer` (`deque(maxlen=400)`), `_StreamTee` (`stdout`/`stderr` seguros incluso cuando son `None` bajo `pythonw.exe`), `_ConsoleLogHandler`, coalescing batch 50 ms, estado dual `expanded_window_mode`, helper `_show_expanded_window()`, métodos IPC (`open_live_console`, `switch_expanded_mode`, `get_console_logs`, `copy_text_to_clipboard` Win32 UTF-16LE, `restart_akai_from_ui`), convivencia no intrusiva y cierre en Mini/Standby. | RF-1..RF-11, RNF-1, RNF-2, RNF-5, CL-1, CL-3, CL-4, CL-5 |
| `src/frontend/index.html` | Reemplazo quirúrgico de `#slot-live-console` por botón `<button id="btn-open-live-console" class="settings-slot-btn">` dentro de `#settings-future-slots`, conservando `#slot-voice-volume` y `#slot-voice-replay` sin cambios. | RF-1, RF-12, RNF-4 |
| `src/frontend/styles.css` | Estilos nativos *Smoked-Glass* para `.settings-slot-btn` manteniendo exactamente `height: 26px` y altura total `196 px` en `#settings-module` (cero overflow). | RF-1, RF-12, RNF-4 |
| `src/frontend/app.js` | Listener en `#btn-open-live-console` que repliega automáticamente `#settings-module` (`applySettingsOpenState(false)`) e invoca `pywebview.api.open_live_console()`. | RF-1 |
| `src/frontend/expanded.html` | Barra superior dual (`#expanded-mode-switcher` + `#console-toolbar` con filtro `Todos`/`Avisos`, `Copiar` y `Reiniciar`) y vista `#console-view` (`#console-scroll-area`, `#console-log-list`, `#console-empty-state`, `#btn-console-jump-bottom`). | RF-3..RF-10, RNF-4 |
| `src/frontend/expanded.css` | Estilos nativos *Smoked-Glass* para la barra de herramientas, botones segmentados, confirmación carmesí 2 clics en `#btn-console-restart`, filas monoespaciadas `.console-entry`, insignias `INFO`/`WARN`/`ERROR`, scrollbar carmesí, botón flotante `↓ Ir al final` y soporte `.dock-deep-focus`. | RF-3..RF-8, RNF-4 |
| `src/frontend/expanded.js` | Controlador dual (`enterConsoleMode`, `enterContentMode`, `appendConsoleEntries` con `textContent` anti-XSS, `setHasContentAvailable`), auto-scroll inteligente con histéresis de pausa, filtro por nivel sin pérdida de datos, copia al portapapeles (`"Copiado"` 1.5s), botón `Reiniciar` 2 clics (3s) y `Escape` cerrando solo la Consola. | RF-3..RF-10, RNF-1..RNF-5, CL-1..CL-5 |

---

## 2. Motor de Captura en RAM (`LiveConsoleBuffer` en `src/backend/core.py`)

### 2.1. Búfer Circular y Captura Silenciosa desde el Arranque (RF-2, RNF-1, CL-1)
- Inicializado inmediatamente después de `logging.basicConfig(...)` (alrededor de línea 635) para capturar desde el arranque incluso cuando `pythonw.exe` ejecuta con `sys.stdout is None` y `sys.stderr is None`:
  - `LiveConsoleBuffer(maxlen=400, max_line_chars=1500)`:
    - `_entries = collections.deque(maxlen=400)` (~50–150 KB máx., `< 256 KB`).
    - Cada entrada es un diccionario ligero: `{"id": int, "ts": "HH:MM:SS", "level": "INFO"|"WARNING"|"ERROR", "text": str}`.
    - `_lock = threading.Lock()`, `_ui_active = False`, `_pending_ui = collections.deque(maxlen=400)`, `_flush_timer: Optional[threading.Timer] = None`, `_emit_state = threading.local()`.
    - Deduplicación ligera (`_last_key`, `_last_ts`): si llega exactamente la misma `(level, text)` dentro de `80 ms` (ej. un punto que llama `print` y `logging.info` seguidos), evita duplicar la línea en la vista.
- `_StreamTee(original_stream, console_buffer, default_level)`:
  - Reenvía al `original_stream` si no es `None` (con `try/except` silencioso).
  - Acumula fragmentos en un buffer por línea hasta `\n`; clasifica `"ERROR"` si `default_level == "ERROR"` o el texto contiene `[ERROR]` / `Traceback`; `"WARNING"` si contiene `[WARNING]` o `WARN`; en otro caso `"INFO"`.
- `_ConsoleLogHandler(logging.Handler)`:
  - Nivel `logging.INFO`, formateador `[%(levelname)s] [%(name)s] %(message)s` (o mensaje con `[%(levelname)s]`), registrado en `logging.getLogger()` **sin** tocar el `FileHandler` existente de `logs/akai.log`.

### 2.2. Emisión por Lotes y Blindaje Anti-Recursión (RNF-1, RNF-2, RNF-5, CL-3)
- **Consola cerrada (`_ui_active == False`):** `record()` solo inserta en `_entries`. Cero timers, cero `evaluate_js`, `0%` CPU adicional.
- **Consola abierta (`_ui_active == True`):**
  - `record()` verifica `getattr(self._emit_state, "in_emit", False)`: si es `True`, retorna de inmediato para cortar cualquier recursión infinita (`CL-3`).
  - Añade la entrada a `_pending_ui` y, si `_flush_timer is None`, crea un único `threading.Timer(0.05, self._flush_pending_to_ui)` (`daemon=True`) para agrupar ráfagas en lotes cada `50 ms` (`CL-1`, `RNF-2`).
  - `_flush_pending_to_ui()` extrae todo `_pending_ui` bajo `_lock`, suelta `_lock`, marca `self._emit_state.in_emit = True` en `try/finally` y llama una sola vez:
    `expanded_window.evaluate_js(f"if(typeof window.appendConsoleEntries === 'function') window.appendConsoleEntries({json.dumps(batch)});")`
  - Toda excepción se absorbe silenciosamente (sin llamar `print` ni `logging` dentro de `in_emit`).

---

## 3. Máquina de Estados Dual de `expanded_window` y Contrato IPC (`src/backend/core.py`)

### 3.1. Estado Global y Helper Compartido
- Variable global: `expanded_window_mode: str = "content"` (`"content"` | `"console"`).
- Helper `_show_expanded_window()`:
  - Oculta `#preview-module` en `dock_window` (`clearSplitView()` + `set_dock_hit_region(has_left_module=False)`).
  - Restaura `session_expanded_state` (o `get_default_expanded_physical_geometry(scale)`), posiciona con `SetWindowPos(..., SWP_NOACTIVATE | SWP_SHOWWINDOW)`, llama `set_window_visible(expanded_window, True)` y `emergeFromTaskbar()`.

### 3.2. Nuevos Métodos en `AkaiApi`
1. `open_live_console(self) -> bool`:
   - Si `is_minimized` o `is_standby`, retorna `False`.
   - Repliega automáticamente `#settings-module` (`is_settings_open = False`, `dock_window.evaluate_js("if(typeof window.setSettingsPanelOpen === 'function') window.setSettingsPanelOpen(false);")`, `set_dock_geometry_mode(has_left_module=False)`).
   - Fija `is_expanded_open = True`, `expanded_window_mode = "console"`.
   - Llama `_show_expanded_window()`.
   - Obtiene `entries = live_console_buffer.get_entries()`, activa `live_console_buffer.set_ui_active(True)` e invoca:
     `expanded_window.evaluate_js(f"if(typeof window.enterConsoleMode === 'function') window.enterConsoleMode({json.dumps(entries)}, {json.dumps(bool(current_left_module_html))});")`
2. `switch_expanded_mode(self, mode: str) -> bool`:
   - Normaliza `mode` (`"console"` | `"content"`).
   - Si `mode == "content"`: si no existe `current_left_module_html`, retorna `False`; desactiva `live_console_buffer.set_ui_active(False)`, fija `expanded_window_mode = "content"` e invoca `enterContentMode(current_left_module_html, True)`.
   - Si `mode == "console"`: fija `expanded_window_mode = "console"`, activa `live_console_buffer.set_ui_active(True)` e invoca `enterConsoleMode(live_console_buffer.get_entries(), bool(current_left_module_html))`.
3. `get_console_logs(self) -> list`:
   - Retorna `live_console_buffer.get_entries()`.
4. `copy_text_to_clipboard(self, text: str) -> bool`:
   - Implementación nativa Win32 vía `ctypes` (`user32.OpenClipboard`, `EmptyClipboard`, `kernel32.GlobalAlloc(0x0002, size_bytes)`, `GlobalLock`, `ctypes.memmove`, `GlobalUnlock`, `SetClipboardData(13, h_mem)`, `CloseClipboard`) con UTF-16LE + terminador nulo, y liberación segura de `h_mem` si `SetClipboardData` falla.
   - Protegido en `try/except` silencioso retornando `bool` (cero popups).
5. `restart_akai_from_ui(self) -> bool`:
   - Desactiva `live_console_buffer.set_ui_active(False)` y lanza `threading.Thread(target=restart_akai, daemon=True).start()` para no bloquear el callback WebView2.

### 3.3. Convivencia y Ciclo de Vida (`RF-9`, `RF-10`, `RF-11`)
- **`expand_to_large()`:** fija `expanded_window_mode = "content"`, `live_console_buffer.set_ui_active(False)` y llama `window.enterContentMode(current_left_module_html, True)` antes/junto con mostrar la ventana.
- **`on_command_detected()` (rama `elif is_expanded_open:`):**
  - Si `expanded_window_mode == "console"`: NO reemplaza la consola ni llama `updateExpandedContent`; deja guardado `current_left_module_html` y notifica `expanded_window.evaluate_js("if(typeof window.setHasContentAvailable === 'function') window.setHasContentAvailable(true);")`.
  - Si `expanded_window_mode == "content"`: mantiene la actualización normal de `updateExpandedContent`.
- **`collapse_to_dock()`:** fija `is_expanded_open = False`, `expanded_window_mode = "content"`, `live_console_buffer.set_ui_active(False)`, guarda `session_expanded_state` vía `GetWindowRect`, oculta `expanded_window` y restaura `#preview-module` en Dock si `current_left_module_html` no es nulo.
- **`minimize_to_mini()`, `request_standby()`, `standby_completed()` y standby verbal en `on_command_detected()`:** ejecutan `live_console_buffer.set_ui_active(False)`, resetean `expanded_window_mode = "content"` y ocultan `expanded_window` (preservando intacto `_entries` en RAM).

---

## 4. Activación en Panel Modular (`index.html`, `styles.css`, `app.js`)

- En `src/frontend/index.html`, reemplazar `<div id="slot-live-console" ...>` por:
  ```html
  <button id="btn-open-live-console" class="settings-slot-btn" type="button" title="Abrir consola de diagnóstico en vivo">
    <span class="settings-slot-left">
      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <polyline points="4 17 10 11 4 5"></polyline>
        <line x1="12" y1="19" x2="20" y2="19"></line>
      </svg>
      <span class="settings-slot-title">Consola en vivo</span>
    </span>
    <span class="settings-slot-action">Abrir</span>
  </button>
  ```
- En `src/frontend/styles.css`, `.settings-slot-btn` mantiene exactamente `height: 26px`, `width: 100%`, estética `.settings-action-btn` sutil con borde sólido carmesí tenue y `:hover` coherente, garantizando `scrollHeight <= clientHeight` en `#settings-module` (`196 px` invariante).
- En `src/frontend/app.js`, al hacer clic en `#btn-open-live-console`: cierra el panel modular (`applySettingsOpenState(false)`) e invoca `window.pywebview.api.open_live_console()`.

---

## 5. Interfaz *Smoked-Glass* de la Consola (`expanded.html`, `expanded.css`, `expanded.js`)

1. **Barra Superior (`expanded.html`, `expanded.css`):**
   - **Izquierda (`.top-bar-controls`):** `#btn-collapse` (`↘`), `#drag-handle` (`• • •`) y `#expanded-mode-switcher` (grupo segmentado `#btn-mode-console` `Consola` / `#btn-mode-content` `Contenido`, oculto cuando solo hay contenido sin necesidad de cambio o visible siempre en `.mode-console` cuando `hasContentAvailable` es `true`, y también disponible en `.mode-content` como botón discreto para ir a Consola si se desea). *Nota precisa:* en `.mode-console`, `#btn-mode-content` solo se habilita/muestra si `hasContentAvailable === true`.
   - **Derecha (`#console-toolbar`, visible únicamente con `#expanded-window.mode-console`):**
     - Grupo filtro: `#btn-filter-all` (`Todos`) y `#btn-filter-warn` (`Avisos`).
     - `#btn-console-copy`: copia registros visibles via `pywebview.api.copy_text_to_clipboard(text)` (con fallback `navigator.clipboard.writeText`), cambia su texto a `"Copiado"` por `1500 ms`.
     - `#btn-console-restart`: 1er clic añade `.is-confirming` y cambia etiqueta a `"¿Confirmar?"` con temporizador `3000 ms`; 2do clic dentro de 3s invoca `pywebview.api.restart_akai_from_ui()`. Al expirar 3s o cerrar/cambiar de vista, revierte a `"Reiniciar"`.
2. **Listado y Auto-Scroll (`expanded.js`):**
   - `#console-view` oculto por defecto; visible con `#expanded-window.mode-console #console-view { display: flex; }` mientras `#expanded-scroll-area` se oculta (`display: none`).
   - Cada fila `.console-entry` se construye con `document.createElement` y `textContent` (`0` uso de `innerHTML` sobre contenido de log — inmunidad XSS `RNF-3`).
   - Clases por severidad: `.level-info` (platino), `.level-warning` (ámbar `#F5B041`), `.level-error` (carmesí `#FF6B6B` + borde izquierdo `2px solid #D60B0B` + tinte carmesí sutil).
   - Auto-scroll: `isAutoScrollEnabled = true` mientras `scrollHeight - scrollTop - clientHeight <= 24`; si el usuario sube más allá de 24 px, se pausa y muestra `#btn-console-jump-bottom` (`↓ Ir al final`). Al pulsar ese botón o volver abajo manualmente, se reanuda.
   - `MAX_DOM_ENTRIES = 400`: al recibir lotes en `appendConsoleEntries`, si el array en memoria excede `400`, descarta los más antiguos del DOM y del estado local.
3. **Tecla `Escape` (`expanded.js`, `RF-10`):**
   - Si `currentViewMode === 'console'`: previene propagación, resetea confirmación de reinicio e invoca `pywebview.api.collapse_to_dock()` sin llamar `close_all()`.
   - Si `currentViewMode === 'content'`: conserva `pywebview.api.close_all()`.

---

## 6. Decisiones Justificadas y Alternativas Descartadas

| Decisión adoptada | Alternativa descartada | Justificación |
| :--- | :--- | :--- |
| Reutilizar `expanded_window` con modo dual `"content"`/`"console"` | Crear una 3.ª ventana `webview.create_window` para la consola | Una 3.ª ventana WebView2 añadiría ~60–80 MB de RAM y duplicaría código de arrastre/resize Win32; reutilizar `expanded_window` mantiene `0 MB` RAM extra. |
| Puente Win32 `ctypes` (`CF_UNICODETEXT`) para copiar al portapapeles | Depender solo de `navigator.clipboard.writeText` | En WebView2 sobre `file://` local, `navigator.clipboard` puede fallar por contexto no seguro o pérdida de foco; Win32 `SetClipboardData(CF_UNICODETEXT)` es 100% determinista con Unicode/emojis. |
| Batch coalescing de `50 ms` con `threading.Timer` bajo demanda (`_ui_active`) | Llamar `evaluate_js` síncrono en cada `print()` / `logging` | Llamar `evaluate_js` por cada línea causaría cuelgues o recursión bajo ráfagas (`CL-1`, `CL-3`); agrupar cada 50 ms solo cuando la consola está abierta mantiene `0%` CPU con consola cerrada y fluidez bajo ráfagas. |
| Construcción del DOM con `createElement` + `textContent` | Plantillas HTML con `innerHTML` | Evita por diseño cualquier inyección XSS cuando el log contiene `<script>`, XML o trazas HTML (`RNF-3`). |

---

## 7. Estrategia de Validación Manual (Zero-Bloatware)

1. `./.venv/Scripts/python.exe tools/qa_baseline.py --all --strict-tray --strict-reqs --strict-zombies`.
2. Pruebas reales en PyWebView (`core.py`): apertura desde `#btn-open-live-console` (verificando repliegue de `⚙`), captura con `stdout/stderr=None`, flujo en vivo sin bloqueos, auto-scroll y pausa al subir, filtro `Todos`/`Avisos`, copia `CF_UNICODETEXT` real, confirmación 2 clics de `Reiniciar`, convivencia con nueva respuesta + conmutador `Consola`/`Contenido`, `Escape` cerrando solo consola, ocultamiento en Mini/Standby y auditoría anti-XSS/recursos.
